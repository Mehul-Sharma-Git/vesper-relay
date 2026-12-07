"""Approved packages (P4-T14): a candidate adds only packages an accepted owner decision approves.

A library decision in plan/planning.json lists the packages it approves (`"packages"`), and a
decision may name a registry other than the public npm registry (`"registries"`). Before build
setup and the gates (Runner.verify), the runner reads every file in the candidate that a package
manager reads to decide what to fetch, outside the contract's ignored build directories:

    package.json         the four dependency fields, overrides, resolutions, pnpm.overrides,
                         pnpm.packageExtensions, packageManager
    pnpm-workspace.yaml  overrides, catalog, catalogs, configDependencies, packageExtensions,
                         registries and hooks
    package.yaml/.json5  sent back: Vesper reads package.json as the project manifest
    .npmrc, .yarnrc.yml  registries; hook files (pnpmfile, yarnPath, plugins) are sent back
    .pnpmfile.cjs/.mjs   sent back when added or changed, since their hooks rewrite any dependency
    go.mod, go.work      direct requires, tool directives, replace and use

What a name points at counts, not the name: an npm: alias, a catalog: spec, an override or a Go
replace adds the package it points at. Pointers inside the candidate (workspace:, a file: or link:
path, a Go replace or use to a directory inside it) are fine. Transitive dependencies (lockfiles,
`// indirect` requires) are never checked. Standard library only; what the package manager would
decode (a YAML escape, tag, anchor or merge key; an escape in a quoted .npmrc entry or a quoted Go
path) is sent back rather than guessed at.
"""
import json
import posixpath
import re
from pathlib import PurePosixPath

from .contracts import BuilderError

NPM_FIELDS = ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies")
PUBLIC_REGISTRY = "https://registry.npmjs.org"
PNPMFILES = (".pnpmfile.cjs", ".pnpmfile.mjs")
# pnpm also takes a project manifest as package.yaml or package.json5; Vesper reads package.json only.
OTHER_MANIFESTS = ("package.yaml", "package.json5")
READ = {"package.json", "pnpm-workspace.yaml", ".npmrc", ".yarnrc.yml", "go.mod", "go.work", *PNPMFILES,
        *OTHER_MANIFESTS}
NPM_NAME = re.compile(r"(?:@[a-z0-9][a-z0-9._~-]*/)?[a-z0-9][a-z0-9._~-]*")
GO_MODULE = re.compile(r"[a-z0-9][a-z0-9.-]*\.[a-z]{2,}(?:/[A-Za-z0-9._~+-]+)*")
# A source outside a registry: approved only when a decision lists the spec itself.
# Any scheme (git+ssh:, ssh:, github:, sourcehut:, https:, jsr: ..., in any case) or an scp-style
# user@host:path. workspace:, file:, link:, npm: and catalog: are read before this.
SOURCE = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*:\S*|[^/@\s:]+@[^/:\s]+:\S*")
GITHUB_SHORTHAND = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:#\S*)?")
PACKAGE_MANAGER = re.compile(r"(?:npm|pnpm|yarn|bun)@\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?(?:\+sha\d+\.[0-9a-f]+)?")
TARBALLS = (".tgz", ".tar.gz", ".tar", ".zip")
REGISTRY = re.compile(r"https://[A-Za-z0-9.-]+(?::\d+)?(?:/\S*)?")


def contains(parent, folder):
    """True when folder is parent or inside it (both normalised, "." for the candidate's root)."""
    return parent == "." or folder == parent or folder.startswith(parent + "/")


def basename(name):
    """A file's name as a package manager looks for it: on macOS's case-insensitive file system
    pnpm and Go open Package.json for package.json, so case is ignored."""
    return PurePosixPath(name).name.lower()


class DependenciesRefused(BuilderError):
    """A candidate with a package or source no accepted decision approves (failure kind `dependencies`)."""


def valid_package(name):
    """A package a decision may approve: an npm name, a Go module path, or a source spec."""
    return isinstance(name, str) and bool(NPM_NAME.fullmatch(name) or GO_MODULE.fullmatch(name)
                                          or SOURCE.fullmatch(name))


def normal_registry(url):
    return url.rstrip("/").lower()


def approved(manifest):
    """(packages, registries) every accepted decision approves, or None for a run whose plan has no
    version-2 manifest (legacy and pre-P2-T5 runs have no decisions, so they are not checked)."""
    if not isinstance(manifest, dict) or manifest.get("version", 1) < 2:
        return None
    packages, registries = set(), set()
    for item in manifest.get("decisions") or []:
        if item.get("record") != "open":
            packages.update(item.get("packages", ()))
            registries.update(normal_registry(url) for url in item.get("registries", ()))
    return packages, registries


# ---- a small YAML reader -------------------------------------------------------------------------

class Unreadable(ValueError):
    pass


def yaml_scalar(text):
    text = text.strip()
    if not text:
        return None
    if text[0] in "'\"":
        quote = text[0]
        end = text.find(quote, 1)
        while quote == "'" and end != -1 and text[end + 1:end + 2] == "'":
            end = text.find(quote, end + 2)
        if end == -1 or text[end + 1:].strip():
            raise Unreadable(f"an unclosed or trailing quote: {text}")
        body = text[1:end]
        if quote == '"' and "\\" in body:
            raise Unreadable(f"an escape in a double-quoted string: {text}")  # YAML decodes it
        return body.replace("''", "'") if quote == "'" else body
    if text in ("{}", "[]"):
        return {} if text == "{}" else []
    if text[0] in "&*!|>[]{}%@`?,#<":
        raise Unreadable(f"anchors, tags, flow and block scalars are not read: {text}")
    return text


def strip_comment(line):
    """The line without a # comment (outside quotes)."""
    quote = None
    for index, char in enumerate(line):
        if quote:
            if char == quote:
                quote = None
        elif char in "'\"":
            quote = char
        elif char == "#" and (index == 0 or line[index - 1] in " \t"):
            return line[:index]
    return line


def split_key(content):
    """(key, rest) of a mapping line. A key YAML would decode or resolve (an escape, a tag, an
    anchor, an alias, a complex or merge key) is Unreadable rather than read as plain text."""
    if content[0] in "'\"":
        quote = content[0]
        end = content.find(quote, 1)
        if end == -1 or content[end + 1:end + 2] != ":" or (quote == '"' and "\\" in content[1:end]):
            raise Unreadable(f"cannot read the key in: {content}")
        return content[1:end], content[end + 2:]
    if content[0] in "&*!|>[]{}%@`?,#<" or content.startswith("- "):
        raise Unreadable(f"cannot read the key in: {content}")
    match = re.match(r"([^:]+?):(?:\s+(.*)|$)", content)
    if not match:
        raise Unreadable(f"cannot read: {content}")
    return match.group(1).strip(), match.group(2) or ""


def read_yaml(text):
    """Block mappings and sequences of plain or quoted scalars: what pnpm-workspace.yaml and
    .yarnrc.yml hold. Anything else raises Unreadable."""
    lines = []
    for raw in text.splitlines():
        if "\t" in raw[:len(raw) - len(raw.lstrip())]:
            raise Unreadable("a tab in the indentation")
        content = strip_comment(raw).rstrip()
        if content.strip() and content.strip() != "---":
            lines.append((len(content) - len(content.lstrip()), content.strip()))

    def block(index, indent):
        if index >= len(lines):
            return None, index
        if lines[index][1].startswith("- ") or lines[index][1] == "-":
            items = []
            while index < len(lines) and lines[index][0] == indent and lines[index][1][:1] == "-":
                rest = lines[index][1][1:].strip()
                if re.match(r"[^'\"]+?:(\s|$)", rest):
                    raise Unreadable(f"a mapping inside a sequence: {rest}")
                items.append(yaml_scalar(rest))
                index += 1
            return items, index
        mapping = {}
        while index < len(lines) and lines[index][0] == indent:
            key, rest = split_key(lines[index][1])
            if key in mapping:
                raise Unreadable(f"{key} appears twice")
            index += 1
            if rest.strip():
                mapping[key] = yaml_scalar(rest)
            elif index < len(lines) and (lines[index][0] > indent
                                         or (lines[index][0] == indent and lines[index][1][:1] == "-")):
                mapping[key], index = block(index, lines[index][0])
            else:
                mapping[key] = None
        return mapping, index

    if not lines:
        return {}
    value, index = block(0, lines[0][0])
    if index != len(lines):
        raise Unreadable(f"cannot read the indentation near: {lines[index][1]}")
    return value


def ini_unquote(text):
    """An .npmrc key or value as npm's ini parser reads it: a quoted one loses its quotes; an
    escape in it (which ini decodes) is Unreadable."""
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "'\"":
        text = text[1:-1]
        if "\\" in text:
            raise Unreadable(f"an escape in a quoted .npmrc entry: {text}")
    return text


# ---- what each file points at --------------------------------------------------------------------

class Reader:
    """Collects every item a candidate's package-manager files point at: (kind, subject, where).

    kind is npm, go, tool, source or registry (approved by a decision), refused (always sent back),
    or unreadable (a file Vesper stopped reading; sent back, and in Git mode unless unchanged)."""

    def __init__(self, root, files):
        self.root, self.files, self.items = root, files, []
        # Go: each go.mod's own module; each file's local replaces as (module, version or None);
        # each go.work's used folders.
        self.own, self.replaces, self.uses = {}, {}, {}

    def add(self, kind, subject, where):
        self.items.append((kind, subject, where))

    def text(self, name):
        """The file as text, a leading byte-order mark dropped as pnpm, npm and Go drop it (so it
        cannot hide the first setting). Text that is not UTF-8 raises UnicodeDecodeError, which
        guarded() records as a refusal."""
        return (self.root / name).read_bytes().decode("utf-8-sig")

    def inside(self, folder, path):
        """True when path, relative to folder (both relative to the candidate), stays inside it."""
        path = path.replace("\\", "/")
        if path.startswith(("/", "~")) or re.match(r"[A-Za-z]:/", path):
            return False
        joined = posixpath.normpath(posixpath.join(folder, path))
        return joined != ".." and not joined.startswith("../")

    # npm ------------------------------------------------------------------------------------------

    def spec(self, name, spec, folder, where, catalogs):
        if not isinstance(spec, str):
            self.add("refused", f"{where}: {name} has a version spec that is not text", where)
            return
        spec = spec.strip()
        if spec.startswith("workspace:"):
            return
        if spec.startswith(("file:", "link:")):
            self.local(name, spec, spec.split(":", 1)[1], folder, where)
            return
        # As npm-package-arg: ., ~/, / or \\ starts a path; ~1.2.3 is a tilde range, not a path.
        if spec.startswith((".", "/", "~/", "~\\", "\\")) or re.match(r"[A-Za-z]:[\\/]", spec):
            self.local(name, spec, spec, folder, where)
            return
        if spec.startswith("npm:"):
            target = spec[4:]
            at = target.rfind("@")
            self.spec(target[:at] if at > 0 else target, target[at + 1:] if at > 0 else "*", folder,
                      f"{where} ({name} is an alias of {spec})", catalogs)
            return
        if spec.startswith("catalog:"):
            catalog = spec[len("catalog:"):] or "default"
            entry = catalogs.get(catalog, {}) if isinstance(catalogs.get(catalog), dict) else {}
            if name not in entry:
                self.add("refused", f"{where}: {name} names catalog {catalog}, which has no entry for it", where)
            return  # each catalog entry is itself checked where the catalog is read
        if SOURCE.match(spec):
            self.add("source", spec, f"{where} ({name})")
            return
        # npm and pnpm read a tarball name, then a spec with a slash that is no GitHub shorthand
        # (user/repo), as a local path; a registry range or tag never holds a slash.
        if spec.lower().endswith(TARBALLS) or (("/" in spec or "\\" in spec) and not GITHUB_SHORTHAND.fullmatch(spec)):
            self.local(name, spec, spec, folder, where)
            return
        if GITHUB_SHORTHAND.fullmatch(spec):
            self.add("source", spec, f"{where} ({name})")
            return
        self.add("npm", name, where)

    def local(self, name, spec, path, folder, where):
        """A dependency on a path: fine when it is a folder inside the candidate (its package.json
        is read where it sits). A tarball's package.json is not read, so a tarball is a source a
        decision must approve; a path outside the candidate is sent back."""
        if not self.inside(folder, path):
            self.add("refused", f"{where}: {name} points outside the candidate ({spec})", where)
            return
        target = posixpath.normpath(posixpath.join(folder, path.replace("\\", "/")))
        if target.lower().endswith(TARBALLS) or self.files.get(target, [None])[0] is not None:
            self.add("source", spec, f"{where} ({name}, a tarball whose own dependencies Vesper cannot read)")

    def target(self, selector):
        """The package an override selector names: the last one in `a>b`, `**/b`, `a/b`, `b@1`."""
        last = selector.split(">")[-1].strip()
        parts, names = [part for part in last.split("/") if part and part != "**"], []
        while parts:
            part = parts.pop(0)
            names.append(f"{part}/{parts.pop(0)}" if part.startswith("@") and parts else part)
        name = names[-1] if names else last
        at = name.rfind("@")
        return name[:at] if at > 0 else name

    def overrides(self, table, folder, where, catalogs, nested=False):
        if not isinstance(table, dict):
            self.add("refused", f"{where} is not a table", where)
            return
        for key, value in table.items():
            name = self.target(key) if key != "." else None
            if isinstance(value, dict) and nested:
                if "." in value:
                    self.spec(name, value["."], folder, f"{where} {key}", catalogs)
                self.overrides({k: v for k, v in value.items() if k != "."}, folder, f"{where} {key}", catalogs,
                               nested)
            elif value == "-":
                continue  # pnpm: removes the dependency
            else:
                self.spec(name, value, folder, f"{where} {key}", catalogs)

    def extensions(self, table, folder, where, catalogs):
        if not isinstance(table, dict):
            self.add("refused", f"{where} is not a table", where)
            return
        for key, extension in table.items():
            if not isinstance(extension, dict):
                self.add("refused", f"{where} {key} is not a table", where)
                continue
            for field in NPM_FIELDS:
                added = extension.get(field) or {}
                if not isinstance(added, dict):
                    self.add("refused", f"{where} {key} {field} is not a table", where)
                    continue
                for name, spec in added.items():
                    self.spec(name, spec, folder, f"{where} {key} {field}", catalogs)

    def package_json(self, name, catalogs):
        folder = posixpath.dirname(name)
        text = self.text(name)
        try:
            data = json.loads(text)
        except ValueError:
            self.add("unreadable", f"{name} is not valid JSON", name)
            return
        if not isinstance(data, dict):
            self.add("unreadable", f"{name} is not a JSON object", name)
            return
        for field in NPM_FIELDS:
            table = data.get(field) or {}
            if not isinstance(table, dict):
                self.add("refused", f"{name} {field} is not a table", name)
                continue
            for package, spec in table.items():
                self.spec(package, spec, folder, f"{name} {field}", catalogs)
        if "overrides" in data:
            self.overrides(data["overrides"], folder, f"{name} overrides", catalogs, nested=True)
        if "resolutions" in data:
            self.overrides(data["resolutions"], folder, f"{name} resolutions", catalogs)
        pnpm = data.get("pnpm") or {}
        if isinstance(pnpm, dict):
            if "overrides" in pnpm:
                self.overrides(pnpm["overrides"], folder, f"{name} pnpm.overrides", catalogs)
            if "packageExtensions" in pnpm:
                self.extensions(pnpm["packageExtensions"], folder, f"{name} pnpm.packageExtensions", catalogs)
        manager = data.get("packageManager")
        if manager is not None and not (isinstance(manager, str) and PACKAGE_MANAGER.fullmatch(manager)):
            self.add("refused", f"{name} packageManager must name a plain name@version, like the seeds' "
                                f"(pnpm@12.21.0): {manager!r}", name)

    def workspace(self, name):
        """pnpm-workspace.yaml: its catalogs, and the overrides and settings it holds."""
        folder = posixpath.dirname(name)
        try:
            data = read_yaml(self.text(name)) or {}
            if not isinstance(data, dict):
                raise Unreadable("the top level is not a mapping")
        except Unreadable as exc:
            self.add("unreadable", f"{name}: Vesper cannot read it safely ({exc}); use plain block mappings", name)
            return {}
        catalogs = {}
        if "catalog" in data:
            catalogs["default"] = data["catalog"] or {}
        named = data.get("catalogs") or {}
        if not isinstance(named, dict):
            self.add("refused", f"{name} catalogs is not a mapping of catalogs", name)
            named = {}
        for key, value in named.items():
            if key == "default" and "catalog" in data:
                self.add("refused", f"{name} defines the default catalog twice", name)
            catalogs[key] = value or {}
        for catalog, entries in catalogs.items():
            if not isinstance(entries, dict):
                self.add("refused", f"{name} catalog {catalog} is not a mapping", name)
                continue
            for package, spec in entries.items():
                self.spec(package, spec, folder, f"{name} catalog {catalog}", {})
        if "overrides" in data:
            self.overrides(data["overrides"] or {}, folder, f"{name} overrides", catalogs)
        if "packageExtensions" in data:
            self.extensions(data["packageExtensions"] or {}, folder, f"{name} packageExtensions", catalogs)
        config = data.get("configDependencies") or {}  # fetched first; a plugin may bring a pnpmfile
        if not isinstance(config, dict):
            self.add("refused", f"{name} configDependencies is not a mapping", name)
        else:
            for package, spec in config.items():
                self.spec(package, spec, folder, f"{name} configDependencies", {})
        for key in ("pnpmfile", "globalPnpmfile"):
            if key in data:
                self.add("refused", f"{name} names a hook file with {key}", name)
        self.registries(name, {key: value for key, value in data.items()
                               if key == "registry" or (key.startswith("@") and key.endswith(":registry"))})
        if isinstance(data.get("registries"), dict):
            self.registries(name, data["registries"])
        return catalogs

    def registries(self, name, settings):
        for key, url in settings.items():
            if not isinstance(url, str):
                self.add("refused", f"{name} {key} is not a URL", name)
            elif normal_registry(url) != PUBLIC_REGISTRY:
                self.add("registry", normal_registry(url), f"{name} {key}")

    def npmrc(self, name):
        settings = {}
        for line in self.text(name).splitlines():
            line = line.strip()
            if not line or line[0] in "#;" or "=" not in line:
                continue
            try:  # npm's ini parser unquotes a quoted key or value
                key, value = (ini_unquote(part.strip()) for part in line.split("=", 1))
            except Unreadable as exc:
                self.add("refused", f"{name}: Vesper cannot read it safely ({exc})", name)
                continue
            if key in ("pnpmfile", "global-pnpmfile"):
                self.add("refused", f"{name} names a hook file with {key}", name)
            elif key == "registry" or re.fullmatch(r"@[^:]+:registry", key):
                settings[key] = value
        self.registries(name, settings)

    def yarnrc(self, name):
        try:
            data = read_yaml(self.text(name)) or {}
            if not isinstance(data, dict):
                raise Unreadable("the top level is not a mapping")
        except Unreadable as exc:
            self.add("unreadable", f"{name}: Vesper cannot read it safely ({exc})", name)
            return
        for key in ("yarnPath", "plugins"):
            if key in data:
                self.add("refused", f"{name} sets {key}, which runs code Vesper has not approved", name)
        if "npmRegistryServer" in data:
            self.registries(name, {"npmRegistryServer": data["npmRegistryServer"]})
        scopes = data.get("npmScopes") or {}
        if not isinstance(scopes, dict):
            self.add("refused", f"{name} npmScopes is not a mapping", name)
            scopes = {}
        for scope, settings in scopes.items():
            if isinstance(settings, dict) and "npmRegistryServer" in settings:
                self.registries(name, {f"npmScopes.{scope}.npmRegistryServer": settings["npmRegistryServer"]})
        if "packageExtensions" in data:
            self.extensions(data["packageExtensions"] or {}, posixpath.dirname(name), f"{name} packageExtensions",
                            {})

    # Go -------------------------------------------------------------------------------------------

    @staticmethod
    def directives(text):
        """[(verb, words, indirect)] of a go.mod or go.work, blocks unfolded."""
        found, verb = [], None
        for raw in text.splitlines():
            line, _, comment = raw.partition("//")
            indirect = comment.strip() == "indirect" or comment.strip().startswith("indirect;")
            # Go's lexer reads ( and ) as tokens of their own: `require(` opens a block too.
            words = [word.strip('"`') for word in line.replace("(", " ( ").replace(")", " ) ").split()]
            if not words:
                continue
            if verb:
                if words == [")"]:
                    verb = None
                else:
                    found.append((verb, words, indirect))
            elif words[-1] == "(" and len(words) == 2:
                verb = words[0]
            else:
                found.append((words[0], words[1:], indirect))
        return found

    def go_file(self, name):
        folder = posixpath.dirname(name)
        text = self.text(name)
        if re.search(r'"[^"\n]*\\', text):  # Go unquotes it with strconv.Unquote
            self.add("refused", f"{name}: Vesper cannot read it safely (an escape in a quoted path); write paths "
                                "and module paths plainly", name)
        entries = self.directives(text)
        for verb, words, _ in entries:
            if verb == "module" and words:
                self.own[name] = words[0]
            elif verb == "replace" and "=>" in words:
                arrow = words.index("=>")
                old, new = words[0], words[arrow + 1:]
                if not new:
                    continue
                if new[0].startswith(("./", "../", "/")) or new[0] in (".", ".."):
                    if self.inside(folder, new[0]):
                        version = words[1] if arrow == 2 else None  # replace X v1 => ./x: that version only
                        self.replaces.setdefault(name, set()).add((old, version))
                    else:
                        self.add("refused", f"{name}: replace {old} points outside the candidate ({new[0]})", name)
                else:
                    self.add("go", new[0], f"{name} replace {old}")
            elif verb == "use" and words:
                if not self.inside(folder, words[0]):
                    self.add("refused", f"{name}: use points outside the candidate ({words[0]})", name)
                    continue
                self.uses.setdefault(name, set()).add(posixpath.normpath(posixpath.join(folder, words[0])))
        return entries

    def module_in(self, folder):
        """The module path the go.mod in folder declares, or None."""
        path = posixpath.normpath(posixpath.join(folder, "go.mod"))
        if path not in self.files or self.files[path][0] is None:
            return None
        return next((words[0] for verb, words, _ in self.directives(self.text(path)) if verb == "module" and words),
                    None)

    def covered(self, name):
        """The modules inside the candidate for a go.mod, as Go resolves them: its own local
        replaces (for the version each names), and, when the nearest go.work in its folder or a
        parent (the one Go uses) lists its folder, that go.work's local replaces and the modules
        of the folders it uses."""
        found = set(self.replaces.get(name, ()))
        folder = posixpath.normpath(posixpath.dirname(name) or ".")
        works = [work for work, (digest, _) in self.files.items() if digest is not None and basename(work) == "go.work"
                 and contains(posixpath.normpath(posixpath.dirname(work) or "."), folder)]
        if works:
            nearest = max(works, key=lambda work: len(posixpath.normpath(posixpath.dirname(work) or ".")))
            folders = self.uses.get(nearest, set())
            if folder in folders:
                found |= self.replaces.get(nearest, set())
                found |= {(module, None) for module in map(self.module_in, folders) if module}
        return found

    def go_requires(self, name, entries):
        """After every go.mod and go.work is read (so the modules inside the candidate are known):
        a direct require of another module, and a tool outside this file's own module."""
        covered = self.covered(name)
        inside = {module for module, _ in covered} | ({self.own[name]} if name in self.own else set())
        for verb, words, indirect in entries:
            if verb == "require" and words and not indirect and not (
                    (words[0], None) in covered or (words[0], words[1] if len(words) > 1 else None) in covered):
                self.add("go", words[0], f"{name} require")
            elif verb == "tool" and words and not any(words[0] == module or words[0].startswith(module + "/")
                                                       for module in inside):
                self.add("tool", words[0], f"{name} tool")

    # all ------------------------------------------------------------------------------------------

    def guarded(self, name, read, *args, fallback=None):
        """read(name, *args), with a shape no branch expected (a list where a table belongs, say)
        recorded as a refusal rather than a crash: the candidate is sent back, never the run."""
        try:
            return read(name, *args)
        except (AttributeError, TypeError, ValueError, KeyError, IndexError, RecursionError) as exc:
            self.add("unreadable", f"{name}: Vesper cannot read it safely ({type(exc).__name__})", name)
            return fallback

    def read(self):
        names = sorted(name for name, (digest, _) in self.files.items()
                       if digest is not None and basename(name) in READ)
        catalogs = {}
        for name in names:
            if basename(name) == "pnpm-workspace.yaml":
                catalogs[posixpath.dirname(name)] = self.guarded(name, self.workspace, fallback={})
        go = {}
        for name in names:
            base = basename(name)
            if base == "package.json":
                self.guarded(name, self.package_json, self.catalogs_for(name, catalogs))
            elif base == ".npmrc":
                self.guarded(name, self.npmrc)
            elif base == ".yarnrc.yml":
                self.guarded(name, self.yarnrc)
            elif base in ("go.mod", "go.work"):
                go[name] = self.guarded(name, self.go_file, fallback=[])
            elif base in OTHER_MANIFESTS:
                self.add("refused", f"{name}: Vesper reads only package.json as a project manifest; write the "
                                    "dependencies there", name)
        for name, entries in go.items():
            self.guarded(name, self.go_requires, entries)
        return list(self.items)

    @staticmethod
    def catalogs_for(name, catalogs):
        """The catalogs of the nearest pnpm-workspace.yaml at or above the package.json."""
        folder = posixpath.dirname(name)
        while True:
            if folder in catalogs:
                return catalogs[folder]
            if not folder:
                return {}
            folder = posixpath.dirname(folder)


def approves(packages, kind, subject):
    """A tool directive names a package path: approved when it is an approved module or inside one."""
    if kind == "tool":
        return any(subject == module or subject.startswith(module + "/") for module in packages)
    return subject in packages


def unapproved(items, packages, registries, files):
    """(key, line) for each item no accepted decision approves. A file Vesper stopped reading
    (unreadable) is keyed by its content too, so in Git mode an unchanged one matches the
    baseline's while a changed one, which may hide anything added, never does."""
    for kind, subject, where in items:
        if kind == "refused":
            yield (kind, subject), subject
        elif kind == "unreadable":
            yield (kind, subject, files.get(where, [None])[0]), subject
        elif kind == "registry" and subject not in registries:
            yield (kind, subject), f"{where}: registry {subject} (only the public npm registry, or one a decision names)"
        elif kind in ("npm", "go", "source", "tool") and not approves(packages, kind, subject):
            yield (kind, subject), f"{where}: {subject}"


def check(root, files, packages, registries, *, baseline, git_mode=False):
    """Every problem with the candidate at root (its inventory `files`, ignored build directories
    already left out), as plain-language lines; [] when it adds nothing unapproved. baseline is
    (root, inventory) of the accepted snapshot: a pnpmfile counts when it is added or changed, and
    in Git mode only what the candidate adds over it counts."""
    base_root, base_files = baseline
    found = list(unapproved(Reader(root, files).read(), packages, registries, files))
    for name, (digest, _) in sorted(files.items()):
        if digest is not None and basename(name) in PNPMFILES and base_files.get(name, [None])[0] != digest:
            found.append((("refused", name), f"{name} is added or changed; its hooks can rewrite any dependency"))
    if git_mode:
        before = {key for key, _ in unapproved(Reader(base_root, base_files).read(), packages, registries,
                                               base_files)}
        found = [(key, line) for key, line in found if key not in before]
    lines = []
    for _, line in found:
        if line not in lines:
            lines.append(line)
    return lines


def refusal(problems):
    return ("Packages no accepted owner decision approves (P4-T14): " + "; ".join(problems)
            + ". Ask the planner: the owner approves a package through a decision's packages in "
              "plan/planning.json (team/skills/owner-decisions/SKILL.md); never add one on your own.")
