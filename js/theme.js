const KEY = "theme";
const WIPE_MS = 650;
const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
let wiping = null;   // the theme switch now animating, if any

function apply(button, theme) {
  document.documentElement.dataset.theme = theme;
  button.setAttribute("aria-label", `Switch to ${theme === "dark" ? "light" : "dark"} theme`);
}

// The new theme grows out of the toggle as a circle over the old one, after Skiper UI's
// "skiper26" (credited in the footer). Without view transitions, or with reduced motion,
// the theme switches at once.
function wipe(button, change) {
  if (!document.startViewTransition || reduceMotion.matches) return change();
  const root = document.documentElement;
  const box = button.getBoundingClientRect();
  const x = box.left + box.width / 2;
  const y = box.top + box.height / 2;
  const radius = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y));
  root.classList.add("theme-wipe");   // components.css: no crossfade, the circle does it
  const t = (wiping = document.startViewTransition(change));
  t.ready
    .then(() => root.animate(
      { clipPath: [`circle(0px at ${x}px ${y}px)`, `circle(${radius}px at ${x}px ${y}px)`] },
      { duration: WIPE_MS, easing: "cubic-bezier(0.16, 1, 0.3, 1)", pseudoElement: "::view-transition-new(root)" },
    ))
    .catch(() => {});   // skipped by a second switch: the change still happened
  t.finished.catch(() => {}).finally(() => {
    if (wiping === t) root.classList.remove("theme-wipe");   // not while a newer one runs
  });
}

export function initTheme() {
  const button = document.getElementById("theme-toggle");
  if (!button) return;
  // Kept here, not read back from the page: a wipe applies its theme a frame later, so a
  // second press before then would read the old theme and switch to the same one again.
  let theme = document.documentElement.dataset.theme === "light" ? "light" : "dark";
  apply(button, theme);
  button.addEventListener("click", () => {
    const next = (theme = theme === "light" ? "dark" : "light");
    wipe(button, () => apply(button, next));
    try {
      localStorage.setItem(KEY, next);
    } catch (e) {
      /* storage blocked: the theme still changes for this visit */
    }
  });
}
