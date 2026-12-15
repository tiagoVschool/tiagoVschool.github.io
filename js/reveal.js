// Reveals replay on every visit. Each [data-reveal] element gets .is-revealed once 20% of it is
// in view, and css/motion.css plays its reveal; it loses the class once its section is fully off
// screen, so the next visit plays it again. The cover's elements ship with the class, so the
// cover plays on load from CSS alone.
// Resets follow the section, not the element: a reveal starts fully clipped, and Chrome's
// IntersectionObserver counts an element's own clip-path, so watching the element itself would
// reset it the moment its reveal starts.
// The cover and About show the same photo, so the two take turns. The cover's photo has its turn
// until the page has scrolled HANDOFF of a screen past the cover's top (in screens, not in cover
// heights: a cover taller than a short screen still shows its photo at the top); then it fades out
// (css/motion.css), and About's photo may show once it has gone. Back up, the reverse.
const SECTIONS = ".intro, main > section, footer#contact";
const TWINS = [".intro__photo", ".about__photo"];
const HANDOFF = 0.2;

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
  const [first, second] = TWINS.map((sel) => document.querySelector(sel));
  const twinOf = new Map(first && second ? [[first, second], [second, first]] : []);
  // Section -> on screen or not. A section the observer hasn't reported on yet is in neither
  // state, so nothing resets or reveals there (the two observers may report in either order).
  const onScreen = new Map();
  const ready = new Set();   // elements at least 20% in view
  const stateOf = (el) => onScreen.get(sectionOf.get(el));
  const turnNow = () => !first || sectionOf.get(first).getBoundingClientRect().top > -HANDOFF * innerHeight;
  let firstsTurn = turnNow();
  const outOfTurn = (el) => (el === first && !firstsTurn) || (el === second && firstsTurn);
  // Still on screen in any way: revealed, or fading out (its only animation then).
  const visible = (el) => el.classList.contains("is-revealed") || el.getAnimations().length > 0;

  function update() {
    for (const el of items) {
      if (stateOf(el) === false || outOfTurn(el)) el.classList.remove("is-revealed");
    }
    for (const el of items) {
      if (!ready.has(el) || stateOf(el) !== true || outOfTurn(el)) continue;
      const twin = twinOf.get(el);
      if (twin && visible(twin)) continue;   // waits until the other has gone
      reveal(el);
    }
  }
  twinOf.forEach((_, photo) => photo.addEventListener("transitionend", update));
  if (twinOf.size) {
    const checkTurn = () => { const now = turnNow(); if (now !== firstsTurn) { firstsTurn = now; update(); } };
    addEventListener("scroll", checkTurn, { passive: true });
    addEventListener("resize", checkTurn);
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
