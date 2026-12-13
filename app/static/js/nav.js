/* Responsive navigation: accessible toggle, focus handling, scroll-aware header. */
export function initNav() {
  const header = document.querySelector("[data-header]");
  const nav = document.querySelector("[data-nav]");
  const toggle = document.querySelector("[data-nav-toggle]");
  if (!header || !nav || !toggle) return;

  const mobile = window.matchMedia("(max-width: 859px)");
  const focusable = () => [toggle, ...nav.querySelectorAll("a")];

  function setOpen(open, returnFocus = true) {
    toggle.setAttribute("aria-expanded", String(open));
    nav.dataset.open = String(open);
    document.body.classList.toggle("nav-open", open);
    if (open) nav.querySelector("a")?.focus();
    else if (returnFocus) toggle.focus();
  }
  const isOpen = () => toggle.getAttribute("aria-expanded") === "true";

  toggle.addEventListener("click", () => setOpen(!isOpen()));
  nav.addEventListener("click", (e) => { if (e.target.closest("a") && isOpen()) setOpen(false, false); });
  document.addEventListener("keydown", (e) => {
    if (!isOpen()) return;
    if (e.key === "Escape") { setOpen(false); return; }
    if (e.key === "Tab") { // keep focus inside the open menu
      const items = focusable();
      const first = items[0], last = items[items.length - 1];
      if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
    }
  });
  mobile.addEventListener("change", () => { if (!mobile.matches && isOpen()) setOpen(false, false); });

  // Header: solid after the hero starts to scroll, hides on scroll down, returns on scroll up.
  let lastY = window.scrollY, ticking = false;
  function update() {
    const y = window.scrollY;
    header.classList.toggle("is-solid", y > 24);
    const goingDown = y > lastY + 4, goingUp = y < lastY - 4;
    const keepVisible = isOpen() || header.contains(document.activeElement);
    if (y > 160 && goingDown && !keepVisible) header.classList.add("is-hidden");
    else if (goingUp || y <= 160 || keepVisible) header.classList.remove("is-hidden");
    lastY = y;
    ticking = false;
  }
  window.addEventListener("scroll", () => { if (!ticking) { ticking = true; requestAnimationFrame(update); } }, { passive: true });
  header.addEventListener("focusin", () => header.classList.remove("is-hidden"));
  update();
}
