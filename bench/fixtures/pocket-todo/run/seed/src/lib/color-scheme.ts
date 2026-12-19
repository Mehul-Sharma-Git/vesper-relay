/** Puts the `dark` class on <html> while the system prefers a dark scheme (theme.css's dark tokens). */
export function followColorScheme(root: HTMLElement = document.documentElement) {
  const query = window.matchMedia("(prefers-color-scheme: dark)");
  const apply = () => {
    root.classList.toggle("dark", query.matches);
  };
  apply();
  query.addEventListener("change", apply);
  return () => {
    query.removeEventListener("change", apply);
  };
}
