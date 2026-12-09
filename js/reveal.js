// One-time reveals: each [data-reveal] element gets .is-revealed once, and css/motion.css
// plays its reveal. The intro plays on load straight from CSS; the rest as they scroll in.
export function initReveal() {
  const items = [...document.querySelectorAll("[data-reveal]")];
  const reveal = (el) => el.classList.add("is-revealed");
  const later = items.filter((el) => !el.closest(".intro"));
  items.filter((el) => el.closest(".intro")).forEach(reveal);

  if (!window.IntersectionObserver) {
    // No observer: show everything now, at its end state, rather than leave it hidden.
    for (const el of later) {
      reveal(el);
      el.getAnimations?.({ subtree: true }).forEach((a) => a.finish());
    }
  } else {
    const observer = new IntersectionObserver((entries) => {
      for (const entry of entries) {
        if (!entry.isIntersecting) continue;
        reveal(entry.target);
        observer.unobserve(entry.target);   // once per visit
      }
    }, { threshold: 0.2 });
    later.forEach((el) => observer.observe(el));
  }
}
