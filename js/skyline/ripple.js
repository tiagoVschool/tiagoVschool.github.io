// The water-wave ripple that follows the pointer: a height field stepped each frame, then painted
// over the still scene as shifted strips (displacement), light crests and shaded troughs.
import { FONT } from "./scene.js";

const HMAX = 1.5;          // wave cap, so crossing waves can't stack without limit
const DAMPING = 0.94;
const PUSH = 2;            // displacement cap, in cells
const LEVELS = [0.10, 0.2, 0.32, 0.46];
const BG = "#0b0b0b";
const LIGHT = "223,244,255";   // #dff4ff, colour-dodged over the crests
const CREST = "~^*";           // foam marks where a crest passes over empty sky

export function createRipple(cols, rows) {
  let H1 = new Float32Array(cols * rows), H2 = new Float32Array(cols * rows);
  let active = false;      // false while the field is flat, so idle frames cost nothing

  function drop(cx, cy, amount, radius = 1) {
    for (let y = cy - radius; y <= cy + radius; y++) for (let x = cx - radius; x <= cx + radius; x++)
      if (x > 0 && y > 0 && x < cols - 1 && y < rows - 1) {
        const i = y * cols + x;
        H1[i] = Math.max(-HMAX, Math.min(HMAX, H1[i] + amount));
        active = true;
      }
  }

  function step() {
    if (!active) return;
    let peak = 0;
    for (let y = 1; y < rows - 1; y++) for (let x = 1; x < cols - 1; x++) {
      const i = y * cols + x;
      const v = ((H1[i - 1] + H1[i + 1] + H1[i - cols] + H1[i + cols]) / 2 - H2[i]) * DAMPING;
      const h = v > HMAX ? HMAX : v < -HMAX ? -HMAX : v;
      H2[i] = h;
      if (h > peak) peak = h; else if (-h > peak) peak = -h;
    }
    const t = H1; H1 = H2; H2 = t;
    if (peak < 0.05) { H1.fill(0); H2.fill(0); active = false; }   // settled: below the draw threshold
  }

  function drawOver(ctx, scene, grid) {
    if (!active) return;
    const canvas = ctx.canvas, k = canvas.width / (cols * scene.cellW);   // backing px per CSS px
    const cw = scene.cellW * k, ch = scene.cellH * k, maxX = canvas.width, maxY = canvas.height;
    const lit = [[], [], [], []], shade = [[], [], [], []], crests = [];
    ctx.save();
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    for (let y = 1; y < rows - 1; y++) {
      let run = -1, rdx = 0, rdy = 0, ts = -1, tb = -1;
      // neighbouring cells that shift by the same amount are copied as one strip from the still scene
      const copy = (end) => {
        if (run >= 0 && (rdx || rdy)) {
          const w = (end - run) * cw, dx0 = run * cw, dy0 = y * ch;
          const sx0 = Math.max(0, Math.min(maxX - w, (run + rdx) * cw)), sy0 = Math.max(0, Math.min(maxY - ch, (y + rdy) * ch));
          ctx.fillStyle = BG; ctx.fillRect(dx0, dy0, w, ch);
          ctx.drawImage(scene.composed, sx0, sy0, w, ch, dx0, dy0, w, ch);
        }
        run = -1;
      };
      const tint = (end) => { if (ts >= 0 && tb >= 0) (tb < 4 ? lit[tb] : shade[tb - 4]).push(ts, y, end - ts); ts = -1; tb = -1; };
      for (let x = 1; x < cols - 1; x++) {
        const i = y * cols + x, h = H1[i];
        if (h < 0.05 && h > -0.05) { copy(x); tint(x); continue; }
        const dx = Math.max(-PUSH, Math.min(PUSH, Math.round((H1[i - 1] - H1[i + 1]) * 2)));   // short pushes keep strips long
        const dy = Math.max(-PUSH, Math.min(PUSH, Math.round((H1[i - cols] - H1[i + cols]) * 2)));
        if (run < 0) { run = x; rdx = dx; rdy = dy; }
        else if (dx !== rdx || dy !== rdy) { copy(x); run = x; rdx = dx; rdy = dy; }
        const b = Math.min(3, Math.floor(Math.min(1, Math.abs(h) * 1.4) * 4)) + (h < 0 ? 4 : 0);
        if (b !== tb) { tint(x); ts = x; tb = b; }
        if (h > 0.55 && grid.chars[i] === " ") crests.push(i, h);
      }
      copy(cols - 1); tint(cols - 1);
    }
    ctx.globalCompositeOperation = "color-dodge";
    for (let b = 0; b < 4; b++) {
      const L = lit[b]; if (!L.length) continue;
      ctx.fillStyle = `rgba(${LIGHT},${LEVELS[b]})`;
      for (let n = 0; n < L.length; n += 3) ctx.fillRect(L[n] * cw, L[n + 1] * ch, L[n + 2] * cw, ch);
    }
    ctx.globalCompositeOperation = "multiply";   // troughs: a deep blue, so the wave shows on bright sunset colours too
    for (let b = 0; b < 4; b++) {
      const L = shade[b]; if (!L.length) continue;
      ctx.fillStyle = `rgba(28,34,70,${LEVELS[b] * 1.3})`;
      for (let n = 0; n < L.length; n += 3) ctx.fillRect(L[n] * cw, L[n + 1] * ch, L[n + 2] * cw, ch);
    }
    ctx.globalCompositeOperation = "source-over";
    ctx.font = FONT(scene.fontPx * k); ctx.textBaseline = "top";
    for (let n = 0; n < crests.length; n += 2) {
      const i = crests[n], x = (i % cols) * cw, y = Math.floor(i / cols) * ch;
      ctx.fillStyle = BG; ctx.fillRect(x, y, cw + 0.5, ch + 0.5);
      ctx.fillStyle = `rgb(${LIGHT})`;
      ctx.fillText(CREST[Math.min(2, Math.floor((crests[n + 1] - 0.55) * 3))], x, y);
    }
    ctx.restore();
  }

  return { drop, step, drawOver };
}
