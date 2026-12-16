// The edge blur (components.css) re-blurs whatever moves under it, every frame. Over the
// running skyline that is the costliest thing the page can ask for, and frames drop on a
// device without a GPU, so while the art is under the band its blur layers step aside and
// only the tint stays (.is-over-art).
export function initEdgeBlur() {
  const edge = document.querySelector(".edge-blur");
  const art = document.querySelector(".footer-band");
  if (!edge || !art || !window.IntersectionObserver) return;
  let observer = null;
  function watch() {
    observer?.disconnect();
    // Shrink the viewport to the band's strip: the top of the screen on desktop, the
    // bottom on phones (wherever the pill is).
    const box = edge.getBoundingClientRect();
    const rest = `${-Math.max(0, Math.round(innerHeight - box.height))}px`;
    const atTop = box.top < innerHeight / 2;
    observer = new IntersectionObserver(
      ([entry]) => edge.classList.toggle("is-over-art", entry.isIntersecting),
      { rootMargin: atTop ? `0px 0px ${rest} 0px` : `${rest} 0px 0px 0px` },
    );
    observer.observe(art);
  }
  watch();
  addEventListener("resize", watch);   // the band's height and side follow the layout
}
