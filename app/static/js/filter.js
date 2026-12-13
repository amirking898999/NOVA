/* Portfolio category filter. Without JavaScript every project simply stays visible. */
export function initFilters() {
  const bar = document.querySelector("[data-filters]");
  const grid = document.querySelector("[data-work-grid]");
  if (!bar || !grid) return;
  const items = [...grid.querySelectorAll("[data-category]")];
  const status = document.querySelector("[data-filter-status]");
  bar.hidden = false;

  bar.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-filter]");
    if (!btn) return;
    const value = btn.dataset.filter;
    bar.querySelectorAll("[data-filter]").forEach((b) => b.setAttribute("aria-pressed", String(b === btn)));
    let shown = 0;
    items.forEach((item) => {
      const match = value === "all" || item.dataset.category === value;
      item.hidden = !match;
      if (match) shown += 1;
    });
    grid.classList.toggle("is-filtered", value !== "all");
    if (status) status.textContent = `Showing ${shown} ${shown === 1 ? "project" : "projects"}${value === "all" ? "" : " in " + value}.`;
  });
}
