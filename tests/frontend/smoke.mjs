import { JSDOM } from "jsdom";
import fs from "node:fs";
import assert from "node:assert/strict";
const root = new URL("../../app/static/js/", import.meta.url).pathname;
const dom = new JSDOM(fs.readFileSync(process.env.NOVA_HOME_HTML, "utf8"), { url: "http://localhost/", pretendToBeVisual: true });
const { window } = dom;
window.matchMedia = (q) => ({ matches: false, media: q, addEventListener() {}, removeEventListener() {} });
let fetched = null;
window.fetch = async (url, opts) => { fetched = { url, opts }; return { ok: false, status: 422, json: async () => ({ ok: false, errors: { email: ["Enter a valid email address."] }, message: "Check the highlighted fields and try again." }) }; };
for (const k of ["window", "document", "navigator", "FormData", "ResizeObserver", "IntersectionObserver"]) {
  if (k in window) Object.defineProperty(globalThis, k, { value: window[k], configurable: true, writable: true });
}
globalThis.window = window; globalThis.document = window.document; globalThis.fetch = window.fetch;
globalThis.requestAnimationFrame = (f) => setTimeout(() => f(performance.now()), 0);
const results = [];
const ok = (name) => results.push("PASS " + name);

// --- nav
const { initNav } = await import(root + "nav.js"); initNav();
const toggle = document.querySelector("[data-nav-toggle]"), nav = document.querySelector("[data-nav]");
assert.equal(toggle.getAttribute("aria-expanded"), "false");
toggle.click();
assert.equal(toggle.getAttribute("aria-expanded"), "true"); assert.equal(nav.dataset.open, "true"); assert.ok(document.body.classList.contains("nav-open"));
ok("nav toggle opens, sets aria-expanded and body lock");
document.dispatchEvent(new window.KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
assert.equal(toggle.getAttribute("aria-expanded"), "false"); assert.equal(document.activeElement, toggle);
ok("Escape closes the menu and returns focus to the toggle");
toggle.click(); nav.querySelector("a").click();
assert.equal(toggle.getAttribute("aria-expanded"), "false");
ok("choosing a link closes the menu");

// --- filters
const { initFilters } = await import(root + "filter.js"); initFilters();
const bar = document.querySelector("[data-filters]"); assert.equal(bar.hidden, false); ok("filter bar revealed by JS");
const items = [...document.querySelectorAll("[data-category]")];
bar.querySelector('[data-filter="E-commerce"]').click();
assert.equal(items.filter((i) => !i.hidden).length, 1); assert.equal(bar.querySelector('[data-filter="E-commerce"]').getAttribute("aria-pressed"), "true");
assert.match(document.querySelector("[data-filter-status]").textContent, /Showing 1 project in E-commerce/);
bar.querySelector('[data-filter="all"]').click();
assert.equal(items.filter((i) => !i.hidden).length, items.length);
ok("category filter hides, restores, updates aria-pressed and live status");

// --- form
const { initForm } = await import(root + "form.js"); initForm();
const form = document.querySelector("[data-contact-form]");
document.querySelector('[data-project-type="E-commerce Experiences"]').click();
assert.equal(form.querySelector("select[name=project_type]").value, "E-commerce Experiences"); ok("service CTA preselects project type");
form.dispatchEvent(new window.Event("submit", { cancelable: true, bubbles: true }));
assert.ok(form.querySelector("[data-submit]").disabled); assert.ok(form.classList.contains("is-sending")); ok("submit shows busy state");
await new Promise((r) => setTimeout(r, 30));
assert.equal(fetched.opts.headers["X-Requested-With"], "fetch");
assert.equal(form.querySelector('[data-error-for="email"]').textContent, "Enter a valid email address.");
assert.equal(form.querySelector("[name=email]").getAttribute("aria-invalid"), "true");
assert.match(form.querySelector("[data-form-status]").textContent, /Check the highlighted/);
assert.equal(form.querySelector("[data-submit]").disabled, false);
ok("server errors render inline, set aria-invalid and re-enable the button");

// --- hero fallback
const { initHero } = await import(root + "hero3d.js");
window.HTMLCanvasElement.prototype.getContext = () => null;
await initHero();
assert.equal(document.querySelector(".hero-canvas"), null); assert.ok(document.querySelector(".sculpture-fallback")); assert.ok(!document.querySelector("[data-hero3d]").classList.contains("is-3d"));
ok("no WebGL: hero keeps the CSS fallback and adds no canvas");
console.log(results.join("\n"));
process.exit(0);
