// Reveals replay on every visit. Each [data-reveal] element gets .is-revealed once enough of it
// is in view (see needed()), and css/motion.css plays its reveal; it loses the class once its
// section is fully off screen, so the next visit plays it again. The cover's elements ship with
// the class, so the cover plays on load from CSS alone.
// Resets follow the section, not the element: a reveal starts fully clipped, and Chrome's
// IntersectionObserver counts an element's own clip-path, so watching the element itself would
// reset it the moment its reveal starts.
const SECTIONS = ".intro, main > section, footer#contact";

// How much of an element must be in view before it reveals: 20%, but a drawn line waits until
// 90% of it is, so the whole path is in sight while it draws. A line taller than the screen
// can't get there, so it waits until it fills 90% of the screen instead.
function needed(entry) {
  if (entry.target.dataset.reveal !== "draw") return 0.2;
  const screen = entry.rootBounds?.height ?? innerHeight;
  return Math.min(0.9, (0.9 * screen) / entry.boundingClientRect.height);
}
const STEPS = Array.from({ length: 101 }, (_, i) => i / 100);   // report every 1% change

export function initReveal() {
  const items = [...document.querySelectorAll("[data-reveal]")];
  const reveal = (el) => el.classList.add("is-revealed");

  if (!window.IntersectionObserver) {
    // No observer: show everything now, at its end state, rather than leave it hidden.
    for (const el of items) {
      reveal(el);
      el.getAnimations?.({ subtree: true }).forEach((a) => a.finish());
    }
    return;
  }

  const sectionOf = new Map(items.map((el) => [el, el.closest(SECTIONS) ?? el]));
  // Section -> on screen or not. A section the observer hasn't reported on yet is in neither
  // state, so nothing resets or reveals there (the two observers may report in either order).
  const onScreen = new Map();
  const ready = new Set();   // elements with enough of themselves in view
  const stateOf = (el) => onScreen.get(sectionOf.get(el));

  function update() {
    for (const el of items) {
      if (stateOf(el) === false) el.classList.remove("is-revealed");
    }
    for (const el of items) {
      if (ready.has(el) && stateOf(el) === true) reveal(el);
    }
  }

  // A section that only touches the screen's edge counts as gone.
  const sections = new IntersectionObserver((entries) => {
    for (const entry of entries) onScreen.set(entry.target, entry.isIntersecting);
    update();
  }, { rootMargin: "-2px 0px" });
  new Set(sectionOf.values()).forEach((section) => sections.observe(section));

  const elements = new IntersectionObserver((entries) => {
    for (const entry of entries) {
      if (entry.intersectionRatio >= needed(entry)) ready.add(entry.target);
      else ready.delete(entry.target);
    }
    update();
  }, { threshold: STEPS });
  items.forEach((el) => elements.observe(el));
}
