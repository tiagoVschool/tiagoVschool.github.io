// The footer's ASCII skyline. Markup starts as a still image; when the band nears the screen
// a character grid is fetched and drawn on the canvas. Any failure leaves the still showing.
import { pickCols, loadGrid } from "./skyline/grid.js";
import { drawScene } from "./skyline/scene.js";
import { createRipple } from "./skyline/ripple.js";
import { createLife } from "./skyline/life.js";

export function initSkyline() {
  const band = document.querySelector(".footer-band");
  const canvas = band?.querySelector(".footer-band__art");
  const still = band?.querySelector(".footer-band__still");
  if (!band || !canvas || !still) return;

  const root = document.documentElement;
  const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const palette = () => (root.dataset.theme === "light" ? "sunset" : "night");
  const grids = new Map();     // cols -> Grid, so crossing a boundary back and forth fetches once
  let grid = null, scene = null, ripple = null, life = null, loop = 0, token = 0, wanted = 0;   // wanted: the column count last asked for
  let last = null;                    // the pointer's last cell, in the current grid's coordinates
  let inView = false, tabVisible = document.visibilityState === "visible";
  const active = () => inView && tabVisible;
  window.__skylineLoops = 0;
  window.__skylineLife = () => ({ stars: life ? life.stars : 0, flocksSeen: life ? life.flocksSeen : 0 });   // test hook

  const nightSrc = still.getAttribute("src");
  const syncStill = () => {
    const want = palette() === "sunset" ? still.dataset.sunset : nightSrc;
    if (still.getAttribute("src") !== want) still.setAttribute("src", want);
  };
  syncStill();

  const paint = () => { scene = drawScene(grid, palette(), canvas, devicePixelRatio); };
  const frame = (t) => {
    const ctx = canvas.getContext("2d");
    ctx.drawImage(scene.composed, 0, 0);
    life.drawOver(ctx, scene, grid, t);
    ripple.step();
    ripple.drawOver(ctx, scene, grid);
    loop = requestAnimationFrame(frame);
  };
  const startLoop = () => {
    if (loop) return;
    window.__skylineLoops = 1;
    loop = requestAnimationFrame(frame);
  };
  // Off screen or tab hidden: stop the loop (and with it all work); resume as the one loop again.
  const syncPause = () => {
    if (reduced || !scene) return;
    if (active()) {
      if (band.dataset.state === "paused") { band.dataset.state = "running"; startLoop(); }
    } else if (band.dataset.state === "running") {
      cancelAnimationFrame(loop); loop = 0; window.__skylineLoops = 0;
      band.dataset.state = "paused";
    }
  };

  async function show(cols, first) {
    const mine = ++token;
    wanted = cols;
    try {
      if (first) band.dataset.state = "loading";
      if (!grids.has(cols)) grids.set(cols, await loadGrid(cols));
      if (mine !== token) return;
      grid = grids.get(cols);
      ripple = createRipple(grid.cols, grid.rows);
      last = null;
      paint();
      if (!reduced) life = createLife(grid, palette());
      band.dataset.grid = String(cols);
      if (reduced) band.dataset.state = "ready";
      else if (active()) { band.dataset.state = "running"; startLoop(); }
      else band.dataset.state = "paused";
    } catch (error) {
      if (mine !== token) return;
      console.warn("Skyline: keeping the still image.", error);
      if (first || !scene) band.dataset.state = "still";
    }
  }

  // Pointer: a line of drops from the last cell to this one; a tap makes a bigger splash.
  // Nothing here calls preventDefault, so a swipe over the band still scrolls the page.
  const toCell = (e) => {
    const r = canvas.getBoundingClientRect();
    return [Math.floor((e.clientX - r.left) / r.width * grid.cols), Math.floor((e.clientY - r.top) / r.height * grid.rows)];
  };
  if (!reduced) {
    canvas.addEventListener("pointermove", (e) => {
      if (!ripple) return;
      const [x, y] = toCell(e), s = 0.45 * 1.6;
      if (last) {
        const d = Math.max(Math.abs(x - last[0]), Math.abs(y - last[1]));
        for (let k = 1; k <= d; k++) ripple.drop(Math.round(last[0] + (x - last[0]) * k / d), Math.round(last[1] + (y - last[1]) * k / d), s);
      }
      last = [x, y];
    });
    canvas.addEventListener("pointerdown", (e) => { if (ripple) { const [x, y] = toCell(e); ripple.drop(x, y, 5 * 0.45, 2); } });
    for (const type of ["pointerleave", "pointercancel"]) canvas.addEventListener(type, () => { last = null; });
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
  if (!reduced) {
    new IntersectionObserver((entries) => { inView = entries[entries.length - 1].isIntersecting; syncPause(); }).observe(band);
    document.addEventListener("visibilitychange", () => { tabVisible = document.visibilityState === "visible"; syncPause(); });
  }

  new MutationObserver(() => {
    syncStill();
    if (scene) { paint(); if (!reduced) life = createLife(grid, palette()); }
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
