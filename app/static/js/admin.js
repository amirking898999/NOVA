/* Admin: confirm destructive actions without inline handlers (CSP friendly). */
document.addEventListener("submit", (event) => {
  const message = event.target.closest("form")?.dataset.confirm;
  if (message && !window.confirm(message)) event.preventDefault();
});
