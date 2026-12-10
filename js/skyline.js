// The footer's ASCII skyline. Markup starts as a still image; when the band nears the screen
// a character grid is fetched and drawn on the canvas. Any failure leaves the still showing.
import { pickCols, loadGrid } from "./skyline/grid.js";
import { drawScene } from "./skyline/scene.js";

export function initSkyline() {
  const band = document.querySelector(".footer-band");
  const canvas = band?.querySelector(".footer-band__art");
  const still = band?.querySelector(".footer-band__still");
  if (!band || !canvas || !still) return;

  const root = document.documentElement;
  const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const palette = () => (root.dataset.theme === "light" ? "sunset" : "night");
  const grids = new Map();     // cols -> Grid, so crossing a boundary back and forth fetches once
  let grid = null, scene = null, loop = 0, token = 0, wanted = 0;   // wanted: the column count last asked for
  window.__skylineLoops = 0;

  const nightSrc = still.getAttribute("src");
  const syncStill = () => {
    const want = palette() === "sunset" ? still.dataset.sunset : nightSrc;
    if (still.getAttribute("src") !== want) still.setAttribute("src", want);
  };
  syncStill();

  const paint = () => { scene = drawScene(grid, palette(), canvas, devicePixelRatio); };
  const frame = () => {
    canvas.getContext("2d").drawImage(scene.composed, 0, 0);
    loop = requestAnimationFrame(frame);
  };
  const startLoop = () => {
    if (loop) return;
    window.__skylineLoops = 1;
    loop = requestAnimationFrame(frame);
  };

  async function show(cols, first) {
    const mine = ++token;
    wanted = cols;
    try {
      if (first) band.dataset.state = "loading";
      if (!grids.has(cols)) grids.set(cols, await loadGrid(cols));
      if (mine !== token) return;
      grid = grids.get(cols);
      paint();
      band.dataset.grid = String(cols);
      band.dataset.state = reduced ? "ready" : "running";
      if (!reduced) startLoop();
    } catch (error) {
      console.warn("Skyline: keeping the still image.", error);
      if (first || !scene) band.dataset.state = "still";
    }
  }

  let started = false;
  const start = () => { started = true; show(pickCols(band.clientWidth), true); };
  if (!window.IntersectionObserver) return;
  const near = new IntersectionObserver((entries) => {
    if (!entries.some((e) => e.isIntersecting)) return;
    near.disconnect();
    start();
  }, { rootMargin: "100% 0px" });
  near.observe(band);

  new MutationObserver(() => {
    syncStill();
    if (scene) paint();
  }).observe(root, { attributes: true, attributeFilter: ["data-theme"] });

  let timer;
  addEventListener("resize", () => {
    clearTimeout(timer);
    timer = setTimeout(() => {
      if (!started) return;
      const cols = pickCols(band.clientWidth);
      if (cols !== wanted) show(cols, false);   // also while the first fetch is still in flight
      else if (scene) paint();
    }, 150);
  });
}
