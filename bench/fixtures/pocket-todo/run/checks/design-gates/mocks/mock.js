// Mock-only helper (an external file, so the CSP's script-src 'self' allows it): opens the
// confirmation <dialog> as a modal and puts focus where the built app puts it in that state.
// The built app does this in React; this file is not part of the app.
document.querySelectorAll("dialog[data-mock-modal]").forEach((dialog) => dialog.showModal());
const target = document.querySelector("[data-mock-focus]");
if (target && !document.querySelector("dialog[open]")) {
  target.focus();
  if (target.dataset.mockFocus === "select") target.select();
}
