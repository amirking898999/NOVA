/* Contact form: sends with fetch, shows field errors inline, falls back to a normal post. */
export function initForm() {
  const form = document.querySelector("[data-contact-form]");
  if (!form) return;
  const status = form.querySelector("[data-form-status]");
  const button = form.querySelector("[data-submit]");
  const label = form.querySelector("[data-submit-label]");
  const idleText = label.textContent;

  // "Discuss this service" links pre-select the matching project type.
  document.querySelectorAll("[data-project-type]").forEach((link) => {
    link.addEventListener("click", () => {
      const select = form.querySelector("select[name=project_type]");
      const wanted = link.dataset.projectType;
      if (select && [...select.options].some((o) => o.value === wanted)) select.value = wanted;
      setTimeout(() => form.querySelector("input[name=name]")?.focus({ preventScroll: true }), 700);
    });
  });

  function clearErrors() {
    form.querySelectorAll("[data-error-for]").forEach((el) => { el.textContent = ""; });
    form.querySelectorAll("[aria-invalid]").forEach((el) => el.setAttribute("aria-invalid", "false"));
    form.querySelectorAll(".has-error").forEach((el) => el.classList.remove("has-error"));
  }
  function showErrors(errors) {
    let first = null;
    Object.entries(errors || {}).forEach(([name, messages]) => {
      const slot = form.querySelector(`[data-error-for="${name}"]`);
      const input = form.querySelector(`[name="${name}"]`);
      if (!slot || !input) return;
      slot.textContent = messages[0];
      input.setAttribute("aria-invalid", "true");
      input.closest(".field")?.classList.add("has-error");
      first = first || input;
    });
    first?.focus();
  }
  function setStatus(text, isError) {
    status.textContent = text;
    status.classList.toggle("is-error", Boolean(isError));
  }
  function setBusy(busy) {
    button.disabled = busy;
    button.setAttribute("aria-busy", String(busy));
    form.classList.toggle("is-sending", busy);
    label.textContent = busy ? "Sending" : idleText;
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearErrors();
    setStatus("");
    setBusy(true);
    try {
      const response = await fetch(form.action, {
        method: "POST",
        body: new FormData(form),
        headers: { "X-Requested-With": "fetch", Accept: "application/json" },
        credentials: "same-origin",
      });
      let data = {};
      try { data = await response.json(); } catch { /* non-JSON error page */ }
      if (response.ok && data.ok) {
        setStatus("Sent. Taking you to the confirmation page.");
        window.location.assign(data.redirect);
        return;
      }
      showErrors(data.errors);
      setStatus(data.message || "Something went wrong. Please try again.", true);
    } catch {
      setStatus("The enquiry could not be sent. Check your connection and try again.", true);
    }
    setBusy(false);
  });
}
