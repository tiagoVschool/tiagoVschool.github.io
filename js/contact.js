// Contact: assemble the address (kept out of the HTML source), copy it, and confirm success.
const SUCCESS_MS = 900;

export function initContact() {
  const link = document.querySelector("a.email-link");
  if (!link) return;
  const { user, domain } = link.dataset;
  const address = `${user}@${domain}`;
  link.href = `mailto:${address}`;
  // The only place the address may wrap is before the "@" (css: overflow-wrap: normal).
  link.replaceChildren(user, document.createElement("wbr"), `@${domain}`);

  const status = document.querySelector("[data-copy-status]");
  const timers = new WeakMap();

  function succeed(el) {
    clearTimeout(timers.get(el));
    el.classList.add("is-success");
    timers.set(el, setTimeout(() => el.classList.remove("is-success"), SUCCESS_MS));
  }

  function selectAddress() {
    const range = document.createRange();
    range.selectNodeContents(link);
    const sel = getSelection();
    sel.removeAllRanges();
    sel.addRange(range);
  }

  document.querySelector("button.copy-email")?.addEventListener("click", async (e) => {
    const btn = e.currentTarget;
    try {
      await navigator.clipboard.writeText(address);
    } catch {
      selectAddress(); // no clipboard access: leave the address selected to copy by hand
      return;
    }
    succeed(btn);
    if (status) {
      status.textContent = "";
      requestAnimationFrame(() => { status.textContent = "Email copied"; });
    }
  });

  document.querySelectorAll("a.resume-link").forEach((a) =>
    a.addEventListener("click", () => succeed(a)));
}
