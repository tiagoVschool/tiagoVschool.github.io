// The footer's ASCII skyline. Markup starts as a still image; when the band nears the screen
// the drawing modules and a character grid are fetched and drawn on the canvas. Any failure leaves the still showing.
// Only this setup file loads with the page; the heavy modules are imported when the band first nears the screen.
const COLUMNS = [540, 360, 240, 160];
const MIN_CHAR_PX = 3.0;   // the widest grid that still gives each character this many CSS pixels (the demo's 6 px font is ~3.5)
const pickCols = (widthCss) => COLUMNS.find((cols) => widthCss / cols >= MIN_CHAR_PX) ?? 160;
let modules = null;
const loadModules = () => modules ??= Promise.all([
  import("./skyline/grid.js"), import("./skyline/scene.js"), import("./skyline/ripple.js"), import("./skyline/life.js"),
  import("./skyline/typing.js"),
]).catch((error) => { modules = null; throw error; });   // a failed import may be retried later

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
  let typing = null;                  // types the message on each visit; null under reduced motion
  let drawScene, createRipple, createLife, createTyping;         // set once the modules have loaded
  const scenes = {};                  // palette -> Scene for the current grid and size, so a repeat theme toggle is a swap
  let dirty = false, pending = false; // dirty: the palette changed since the last paint; pending: a deferred repaint is queued
  let paintedSize = "";               // the band's size at the last paint
  let last = null;                    // the pointer's last cell, in the current grid's coordinates
  let inView = false, tabVisible = document.visibilityState === "visible";
  const active = () => inView && tabVisible;
  window.__skylineLoops = 0;
  window.__skylineDraws = 0;          // test hook: scenes actually drawn (a cached swap does not count)
  window.__skylineLife = () => ({ stars: life ? life.stars : 0, flocksSeen: life ? life.flocksSeen : 0 });   // test hook
  window.__skylineTyping = () => (typing ? typing.state() : null);   // test hook

  const nightSrc = still.getAttribute("src");
  const syncStill = () => {
    const want = palette() === "sunset" ? still.dataset.sunset : nightSrc;
    if (still.getAttribute("src") !== want) still.setAttribute("src", want);
  };
  syncStill();

  // fresh: the grid or the band's size changed, so drop the cached scenes.
  const paint = (fresh) => {
    const pal = palette();
    if (fresh) for (const k in scenes) delete scenes[k];
    if (scenes[pal]) { scene = scenes[pal]; canvas.getContext("2d").drawImage(scene.composed, 0, 0); }
    else { window.__skylineDraws++; scene = scenes[pal] = drawScene(grid, pal, canvas, devicePixelRatio); }
    if (typing) typing.paint(canvas.getContext("2d"), scene, performance.now());   // no flash of letters not yet typed
    paintedSize = band.clientWidth + "x" + band.clientHeight;
    dirty = false;
  };
  const repaint = (fresh) => { paint(fresh); if (!reduced) life = createLife(grid, palette()); };
  const frame = (t) => {
    const ctx = canvas.getContext("2d");
    if (typing) typing.paint(ctx, scene, t); else ctx.drawImage(scene.composed, 0, 0);
    life.drawOver(ctx, scene, grid, t);
    ripple.step();
    ripple.drawOver(ctx, scene, grid);
    typing?.drawCursor(ctx, scene, t);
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
      if (band.dataset.state === "paused") {
        if (dirty) repaint(false);   // the theme changed while paused
        band.dataset.state = "running"; startLoop();
      }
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
      const [gridMod, sceneMod, rippleMod, lifeMod, typingMod] = await loadModules();
      ({ drawScene } = sceneMod); ({ createRipple } = rippleMod); ({ createLife } = lifeMod); ({ createTyping } = typingMod);
      if (!grids.has(cols)) grids.set(cols, await gridMod.loadGrid(cols));
      if (mine !== token) return;
      grid = grids.get(cols);
      ripple = createRipple(grid.cols, grid.rows);
      // a new grid mid-visit (a resize): a finished message stays finished; one still typing starts over
      typing = reduced ? null : createTyping(grid, typing?.finished ?? false);
      last = null;
      paint(true);
      if (!reduced) life = createLife(grid, palette());
      band.dataset.grid = String(cols);
      if (reduced) band.dataset.state = "ready";
      else if (active()) { band.dataset.state = "running"; startLoop(); }
      else band.dataset.state = "paused";
    } catch (error) {
      if (mine !== token) return;
      console.warn("Skyline: keeping the still image.", error);
      wanted = grid ? grid.cols : null;   // so a later resize at this width tries again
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
    new IntersectionObserver((entries) => {
      const was = inView;
      inView = entries[entries.length - 1].isIntersecting;
      if (inView && !was) typing?.restart();   // a new visit types the message again
      if (!inView && was && typing && scene?.bare) {
        // the paused canvas keeps its last frame: leave it on the empty sky, so a fast return doesn't
        // flash the message for a frame before typing starts over
        typing.restart();
        canvas.getContext("2d").drawImage(scene.bare, 0, 0);
      }
      syncPause();
    }).observe(band);
    document.addEventListener("visibilitychange", () => { tabVisible = document.visibilityState === "visible"; syncPause(); });
  }

  // The recolour never runs inside the click: it waits for the next frame and a task of its own,
  // or, while the loop is off, for the loop to resume. The exception is a theme wipe (js/theme.js),
  // which changes the theme a frame after the click and then captures the new page: the recolour
  // runs right then, so the circle uncovers the other scene from its first frame. Deferred, the
  // first switch (the one that has to draw the scene) left the art unchanged under the circle
  // until the draw finished, then jumped.
  new MutationObserver(() => {
    syncStill();
    if (!scene) return;
    dirty = true;
    const live = () => band.dataset.state === "running" || band.dataset.state === "ready";
    if (!live()) return;
    if (root.classList.contains("theme-wipe")) { repaint(false); return; }
    if (pending) return;
    pending = true;
    requestAnimationFrame(() => setTimeout(() => {
      pending = false;
      if (dirty && live()) repaint(false);
    }));
  }).observe(root, { attributes: true, attributeFilter: ["data-theme"] });

  let timer;
  addEventListener("resize", () => {
    clearTimeout(timer);
    timer = setTimeout(() => {
      if (!started) return;
      const cols = pickCols(band.clientWidth);
      if (cols !== wanted) show(cols, false);   // also while the first fetch is still in flight
      else if (scene && band.clientWidth + "x" + band.clientHeight !== paintedSize) repaint(true);
    }, 150);
  });
}
