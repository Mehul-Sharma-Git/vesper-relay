---
title: Light threat model
tags: [security, threat model, stride, trust, reachability, assets, template]
last_checked: 2026-12-06
sources: [https://owasp.org/www-community/Threat_Modeling_Process, https://learn.microsoft.com/en-us/azure/security/develop/threat-modeling-tool-threats]
licence: Our own words; STRIDE is Microsoft's published mnemonic (idea, not text)
---
# Light threat model

A threat model the owner can read in two minutes. The planner records the owner's choice in
`planning.json` `threat_model` (trusted, in scope, out of scope); the technical lead's
reachability sweep (`technical-lead.md`) lists every actor and channel against it.

## Template

```markdown
## Threat model
Assets: what is worth protecting (the owner's data, accounts, money, availability).
Trusted: who and what we trust (the owner's devices, the host's network...).
Entry points: every way in (each HTTP route, file upload, webhook, admin shell, CI).
In scope: threats we defend against, each with the gate that proves it.
Out of scope: threats we do not, each as a proposed risk with its reason for the owner.
```

## Walk each entry point with STRIDE

| Letter | Ask | Typical answer |
| --- | --- | --- |
| Spoofing | Can someone act as another user or site? | Auth on every route; Origin and Host checks; CSRF defence |
| Tampering | Can data be changed in transit or at rest by the wrong party? | TLS when hosted; constraints in the database; signed webhooks |
| Repudiation | Can someone deny an action we need to prove? | Request IDs and an audit log for writes that matter |
| Information disclosure | Can someone read what they should not? | Least data in responses; no secrets in logs or the client; private by default |
| Denial of service | Can someone exhaust the app cheaply? | Body size limits, timeouts, rate limits, pagination |
| Elevation of privilege | Can a user do an admin's work? | Authorise each action on the server, never by hiding a button |

Hosted apps add: secrets in the host's variables (never the repository), the database reachable
only with TLS and a password from the host, CORS limited to the site's origin, and the free
tier's own limits (hosting.md) as an availability risk the owner accepts.
