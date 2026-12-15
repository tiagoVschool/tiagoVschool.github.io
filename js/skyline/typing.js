// Types the footer's message into the sky, a character at a time, with a block cursor, on each visit
// (js/skyline.js calls restart() when the band comes back on screen). paint() lays the base layer: the
// scene without the letters (scene.bare), with the typed part of each line copied in from the finished
// scene; drawCursor() goes on top of everything else.
import { FONT } from "./scene.js";

const START_MS = 500;                        // an empty sky and a blinking cursor first
const CHAR_MS = 70, JITTER_MS = 30;          // a character every 70 ms, give or take
const SPACE_MS = 110, DOT_MS = 170, BREAK_MS = 380;   // a beat longer for spaces, dots and the line break
const BLINK_MS = 530;                        // the cursor blinks while it waits, and stays solid while typing
const GLOW = 55;                             // percent, as the scene's own glow

export function createTyping(grid, finished = false) {
  const { text, cols } = grid;
  if (!text) return null;
  const { lines, stops, cursor } = text;
  const total = stops.length;
  const chars = lines.flatMap((line) => [...line.text]);
  let t0 = null;          // when this visit's typing started (a rAF timestamp), once the first paint sees it
  let times = [];         // after t0, when each character appears
  let done = finished;    // typed out for this visit
  let typed = done ? total : 0, shown = false;   // what the last frame drew, for state()
  let blocks = null;      // the cursor pre-drawn for one scene: { composed, byHeight: Map }

  function plan() {
    let at = START_MS;
    times = chars.map((ch, k) => {
      if (k > 0) {
        at += ch === " " ? SPACE_MS : ch === "." ? DOT_MS : CHAR_MS + (Math.random() * 2 - 1) * JITTER_MS;
        if (stops[k][0] !== stops[k - 1][0]) at += BREAK_MS;
      }
      return at;
    });
  }

  function start(t) {
    if (t0 !== null) return;
    t0 = t;
    if (!done) plan();
  }

  function count(t) {
    if (done) return total;
    let k = 0;
    while (k < total && times[k] <= t - t0) k++;
    if (k === total) done = true;
    return k;
  }

  // sizes in the canvas's own pixels: the scene's cells are in CSS px
  const metrics = (ctx, scene) => {
    const k = ctx.canvas.width / (cols * scene.cellW);
    return { k, cw: scene.cellW * k, ch: scene.cellH * k };
  };

  function paint(ctx, scene, t) {
    start(t);
    typed = count(t);
    if (done || !scene.bare) { ctx.drawImage(scene.composed, 0, 0); return; }
    ctx.drawImage(scene.bare, 0, 0);
    const { cw, ch } = metrics(ctx, scene), ends = lines.map(() => null);
    for (let k = 0; k < typed; k++) ends[stops[k][0]] = stops[k][1];
    lines.forEach((line, n) => {
      if (ends[n] === null) return;
      // one row of margin for the glow, where it doesn't reach into the other line's letters
      const top = Math.max(line.row0 - 1, n > 0 ? lines[n - 1].row1 + 1 : 0);
      const bottom = Math.min(line.row1 + 1, n < lines.length - 1 ? lines[n + 1].row0 - 1 : Infinity);
      const x = Math.max(0, Math.floor((line.x0 - 1) * cw)), y = Math.max(0, Math.floor(top * ch));
      const w = Math.round(ends[n] * cw) - x, h = Math.min(ctx.canvas.height, Math.ceil((bottom + 1) * ch)) - y;
      if (w > 0 && h > 0) ctx.drawImage(scene.composed, x, y, w, h, x, y, w, h);
    });
  }

  function blockFor(scene, k, cw, ch, rows) {
    if (blocks?.composed !== scene.composed) blocks = { composed: scene.composed, byHeight: new Map() };
    if (blocks.byHeight.has(rows)) return blocks.byHeight.get(rows);
    const pad = Math.ceil(2 * cw);   // room for the glow around the block
    const c = document.createElement("canvas");
    c.width = Math.ceil(cursor.w * cw) + 2 * pad; c.height = Math.ceil(rows * ch) + 2 * pad;
    const g = c.getContext("2d");
    g.font = FONT(scene.fontPx * k); g.textBaseline = "top"; g.fillStyle = `rgb(${cursor.rgb.join(",")})`;
    for (let r = 0; r < rows; r++) for (let x = 0; x < cursor.w; x++) g.fillText(cursor.ch, pad + x * cw, pad + r * ch);
    const glow = document.createElement("canvas");
    glow.width = Math.max(1, Math.round(c.width / 4)); glow.height = Math.max(1, Math.round(c.height / 4));
    const gx = glow.getContext("2d"); gx.filter = "blur(2px)"; gx.drawImage(c, 0, 0, glow.width, glow.height);
    g.globalCompositeOperation = "lighter"; g.globalAlpha = GLOW / 100 * 0.9; g.drawImage(glow, 0, 0, c.width, c.height);
    const block = { canvas: c, pad };
    blocks.byHeight.set(rows, block);
    return block;
  }

  function drawCursor(ctx, scene, t) {
    if (t0 === null) { shown = false; return; }
    const elapsed = t - t0, typing = !done && elapsed >= times[0];
    shown = typing || Math.floor(elapsed / BLINK_MS) % 2 === 0;
    if (!shown) return;
    // after the last character typed; at the start of the next line once Enter is "pressed", half
    // way through the line break
    let n = 0, x = lines[0].x0;
    if (typed > 0) {
      [n, x] = stops[typed - 1]; x += cursor.gap;
      const next = stops[typed];
      if (!done && next && next[0] !== n && elapsed >= times[typed - 1] + BREAK_MS / 2) { n = next[0]; x = lines[n].x0; }
    }
    const line = lines[n], rows = line.row1 - line.row0 + 1;
    const { k, cw, ch } = metrics(ctx, scene), block = blockFor(scene, k, cw, ch, rows);
    ctx.drawImage(block.canvas, Math.round(x * cw) - block.pad, Math.round(line.row0 * ch) - block.pad);
  }

  return {
    paint, drawCursor,
    restart() { t0 = null; done = false; typed = 0; },
    get finished() { return done; },
    state: () => ({ typed, total, cursor: shown }),
  };
}
