// The band's background life, painted over the still scene each frame: the river's own characters
// sway (everything standing on the water holds still), and bird flocks cross the sky. At night only,
// stars twinkle and some windows go dark.
import { FONT } from "./scene.js";

const BG = "#0b0b0b";
const SWAY = 0.4 * 2.2;                  // river shimmer 40 %, in cells
const STAR_CHANCE = 0.018, WINDOW_SHARE = 0.35, WINDOW_TOGGLE = 0.0015;
const MAX_FLOCKS = 2, FLOCK_CHANCE = 0.004, WING_MS = 170;
const STAR_STYLES = Array.from({ length: 21 }, (_, n) => `rgba(220,230,255,${(0.25 + 0.75 * n / 20).toFixed(2)})`);
const WINDOW_OFF = "rgb(70,60,45)", BIRD = "rgba(232,238,248,0.95)";

export function createLife(grid, palette) {
  const { cols, rows, chars, parts, partNames } = grid;
  const night = palette === "night";
  const SKY = partNames.indexOf("sky"), WINDOW = partNames.indexOf("window"), RIVER = partNames.indexOf("river");
  const stars = [], windows = [];
  for (let i = 0; night && i < cols * rows; i++) {
    if (parts[i] === SKY && Math.random() < STAR_CHANCE) stars.push({ i, ph: Math.random() * 6.28, sp: 0.6 + Math.random() * 1.8 });
    if (parts[i] === WINDOW && Math.random() < WINDOW_SHARE) windows.push({ i, on: Math.random() < 0.8 });
  }
  const runs = new Map();   // row -> [x0, x1, ...]: the river's cells, as runs [x0, x1)
  for (let y = 0; y < rows; y++) for (let x = 0; x < cols; ) {
    if (parts[y * cols + x] !== RIVER) { x++; continue; }
    let e = x; while (e < cols && parts[y * cols + e] === RIVER) e++;
    if (!runs.has(y)) runs.set(y, []);
    runs.get(y).push(x, e); x = e;
  }
  let water = null;   // for one scene: { composed, copy (the scene with only the river left), clips (row -> Path2D) }
  const flocks = [];
  const life = { stars: stars.length, flocksSeen: 0, drawOver };

  function waterFor(composed, cw, ch) {
    const all = new Path2D(), clips = new Map();
    for (const [y, xs] of runs) {
      const row = new Path2D(), y0 = Math.round(y * ch), h = Math.round((y + 1) * ch) - y0;
      for (let n = 0; n < xs.length; n += 2) {
        const x0 = Math.round(xs[n] * cw), w = Math.round(xs[n + 1] * cw) - x0;
        row.rect(x0, y0, w, h); all.rect(x0, y0, w, h);
      }
      clips.set(y, row);
    }
    const copy = document.createElement("canvas");
    copy.width = composed.width; copy.height = composed.height;
    const g = copy.getContext("2d");
    g.clip(all); g.drawImage(composed, 0, 0);
    return { composed, copy, clips };
  }

  function drawOver(ctx, scene, _grid, t) {
    const canvas = ctx.canvas, k = canvas.width / (cols * scene.cellW);   // backing px per CSS px
    const cw = scene.cellW * k, ch = scene.cellH * k, W = canvas.width;
    ctx.save();
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    // the river's characters slide sideways like reflections, each row clipped to its own river cells
    if (!water || water.composed !== scene.composed) water = waterFor(scene.composed, cw, ch);
    const sway = SWAY * cw;
    for (const [y, clip] of water.clips) {
      const y0 = Math.round(y * ch), h = Math.round((y + 1) * ch) - y0;
      ctx.save(); ctx.clip(clip);
      ctx.fillStyle = BG; ctx.fillRect(0, y0, W, h);
      ctx.drawImage(water.copy, 0, y0, W, h, Math.sin(t * 0.0016 + y * 0.9) * sway, y0, W, h);
      ctx.restore();
    }
    ctx.font = FONT(scene.fontPx * k); ctx.textBaseline = "top";
    const cell = (i, c, style) => {
      const x = (i % cols) * cw, y = Math.floor(i / cols) * ch;
      ctx.fillStyle = BG; ctx.fillRect(x, y, cw + 0.5, ch + 0.5);
      if (c !== " ") { ctx.fillStyle = style; ctx.fillText(c, x, y); }
    };
    for (const s of stars) {
      const b = 0.5 + 0.5 * Math.sin(t * 0.001 * s.sp + s.ph);
      cell(s.i, b > 0.85 ? "+" : b > 0.5 ? "·" : ".", STAR_STYLES[Math.round(b * 20)]);
    }
    for (const w of windows) {
      if (Math.random() < WINDOW_TOGGLE) w.on = !w.on;
      if (!w.on) cell(w.i, chars[w.i], WINDOW_OFF);
    }
    // now and then a small flock crosses the sky above the rooftops
    if (flocks.length < MAX_FLOCKS && Math.random() < FLOCK_CHANCE) {
      const nb = 3 + Math.floor(Math.random() * 5);
      flocks.push({ t0: t, dir: Math.random() < 0.5 ? 1 : -1, y: Math.floor(rows * (0.06 + Math.random() * 0.22)), speed: 3 + Math.random() * 2.5,
        birds: Array.from({ length: nb }, (_, n) => ({ dx: -n * (4 + Math.floor(Math.random() * 3)), dy: Math.round((Math.random() - 0.5) * 4), ph: Math.random() * 6 })) });
      life.flocksSeen++;
    }
    for (let f = flocks.length - 1; f >= 0; f--) {
      const fl = flocks[f], run = fl.speed * (t - fl.t0) / 1000, head = fl.dir > 0 ? -2 + run : cols + 1 - run;
      let any = false;
      for (const b of fl.birds) {
        const x = Math.round(head + fl.dir * b.dx), y = fl.y + b.dy + Math.round(Math.sin((t - fl.t0) / 900 + b.ph) * 0.6);
        if (x < -12 || x > cols + 12) continue;
        any = true;
        if (y < 0 || y >= rows) continue;
        const wings = Math.floor(t / WING_MS + b.ph * 3) % 2 === 0 ? "\\v/" : "-v-";   // wings up, wings level
        for (let n = 0; n < 3; n++) {
          const xx = x - 1 + n;
          if (xx >= 0 && xx < cols) cell(y * cols + xx, wings[n], BIRD);
        }
      }
      if (!any && run >= 20) flocks.splice(f, 1);
    }
    ctx.restore();
  }
  return life;
}
