// Reveals replay on every visit. Each [data-reveal] element gets .is-revealed once 20% of it is
// in view, and css/motion.css plays its reveal; it loses the class once its section is fully off
// screen, so the next visit plays it again. The cover's elements ship with the class, so the
// cover plays on load from CSS alone.
// Resets follow the section, not the element: a reveal starts fully clipped, and Chrome's
// IntersectionObserver counts an element's own clip-path, so watching the element itself would
// reset it the moment its reveal starts.
// The cover and About show the same photo, so the two take turns: one waits while the other is
// revealed and its section is still on screen.
const SECTIONS = ".intro, main > section, footer#contact";
const TWINS = [".intro__photo", ".about__photo"];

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
  const [a, b] = TWINS.map((sel) => document.querySelector(sel));
  const twinOf = new Map(a && b ? [[a, b], [b, a]] : []);
  // Section -> on screen or not. A section the observer hasn't reported on yet is in neither
  // state, so nothing resets or reveals there (the two observers may report in either order).
  const onScreen = new Map();
  const ready = new Set();   // elements at least 20% in view
  const stateOf = (el) => onScreen.get(sectionOf.get(el));

  function update() {
    for (const el of items) {
      if (stateOf(el) === false) el.classList.remove("is-revealed");
    }
    for (const el of items) {
      if (!ready.has(el) || stateOf(el) !== true) continue;
      const twin = twinOf.get(el);
      if (twin?.classList.contains("is-revealed") && stateOf(twin) !== false) continue;   // waits its turn
      reveal(el);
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
      if (entry.intersectionRatio >= 0.2) ready.add(entry.target);
      else ready.delete(entry.target);
    }
    update();
  }, { threshold: 0.2 });
  items.forEach((el) => elements.observe(el));
}
