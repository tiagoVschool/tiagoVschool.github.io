// The water-wave ripple that follows the pointer: a height field stepped each frame, then painted
// over the still scene as shifted strips (displacement), light crests and shaded troughs.
import { FONT } from "./scene.js";

const HMAX = 1.5;          // wave cap, so crossing waves can't stack without limit
const DAMPING = 0.94;
const PUSH = 2;            // displacement cap, in cells
const LEVELS = [0.10, 0.2, 0.32, 0.46];
const BG = "#0b0b0b";
const LIGHT = "223,244,255";   // #dff4ff, colour-dodged over the crests
const SHADE = "rgb(28,34,70)"; // a deep blue multiplied into the troughs, so the wave shows on bright sunset colours too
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

  // The still scene fully colour-dodged (crests) and fully multiplied (troughs), made once per scene.
  // A blend at strength a over an opaque pixel is that pixel mixed with the fully blended one at a, so
  // drawing these copies with globalAlpha gives the same picture as blending each frame. Blending each
  // frame made the GPU read back the screen for every strip: about half the frame rate, 13 fps at worst.
  let tints = null;
  function tinted(src, mode, colour) {
    const c = document.createElement("canvas");
    c.width = src.width; c.height = src.height;
    const g = c.getContext("2d");
    g.drawImage(src, 0, 0);
    g.globalCompositeOperation = mode; g.fillStyle = colour; g.fillRect(0, 0, c.width, c.height);
    return c;
  }

  // Rows where the river sways (life.js): there the frame differs from the still scene.
  let swayRows = null;
  function rowsWithRiver(grid) {
    const river = grid.partNames.indexOf("river"), out = new Uint8Array(rows);
    for (let i = 0; i < cols * rows; i++) if (grid.parts[i] === river) out[Math.floor(i / cols)] = 1;
    return { grid, rows: out };
  }

  function drawOver(ctx, scene, grid) {
    if (!active) return;
    if (!tints || tints.composed !== scene.composed)
      tints = { composed: scene.composed, lit: tinted(scene.composed, "color-dodge", `rgb(${LIGHT})`), shade: tinted(scene.composed, "multiply", SHADE) };
    const canvas = ctx.canvas, k = canvas.width / (cols * scene.cellW);   // backing px per CSS px
    const cw = scene.cellW * k, ch = scene.cellH * k, maxX = canvas.width, maxY = canvas.height;
    if (swayRows?.grid !== grid) swayRows = rowsWithRiver(grid);
    const crests = [], copies = [], strips = [[], [], [], [], [], [], [], []];   // [sx, sy, w, dx, dy, ...]; strips per light
    ctx.save();
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    for (let y = 1; y < rows - 1; y++) {
      let run = -1, rdx = 0, rdy = 0, rb = 0;
      // neighbouring cells with the same shift and the same light are one strip. A strip needs the still
      // scene under it only where it shifts, or in a row where the river sways (elsewhere the frame
      // already shows the still scene there), so most strips cost one draw.
      const copy = (end) => {
        if (run < 0) return;
        const w = (end - run) * cw, s = [Math.max(0, Math.min(maxX - w, (run + rdx) * cw)), Math.max(0, Math.min(maxY - ch, (y + rdy) * ch)), w, run * cw, y * ch];
        if (rdx || rdy || swayRows.rows[y]) copies.push(...s);
        strips[rb].push(...s);
        run = -1;
      };
      for (let x = 1; x < cols - 1; x++) {
        const i = y * cols + x, h = H1[i];
        if (h < 0.05 && h > -0.05) { copy(x); continue; }
        const dx = Math.max(-PUSH, Math.min(PUSH, Math.round((H1[i - 1] - H1[i + 1]) * 2)));   // short pushes keep strips long
        const dy = Math.max(-PUSH, Math.min(PUSH, Math.round((H1[i - cols] - H1[i + cols]) * 2)));
        const b = Math.min(3, Math.floor(Math.min(1, Math.abs(h) * 1.4) * 4)) + (h < 0 ? 4 : 0);   // 0-3 crest, 4-7 trough
        if (run >= 0 && (dx !== rdx || dy !== rdy || b !== rb)) copy(x);
        if (run < 0) { run = x; rdx = dx; rdy = dy; rb = b; }
        if (h > 0.55 && grid.chars[i] === " ") crests.push(i, h);
      }
      copy(cols - 1);
    }
    // the still scene under the strips that need it, then each light's strips from the lit or shaded copy
    // at that light's strength: grouped by source and alpha so the GPU switches state 9 times, not per strip
    for (let n = 0; n < copies.length; n += 5) ctx.drawImage(scene.composed, copies[n], copies[n + 1], copies[n + 2], ch, copies[n + 3], copies[n + 4], copies[n + 2], ch);
    for (let b = 0; b < 8; b++) {
      const S = strips[b], src = b < 4 ? tints.lit : tints.shade;
      if (!S.length) continue;
      ctx.globalAlpha = b < 4 ? LEVELS[b] : LEVELS[b - 4] * 1.3;
      for (let n = 0; n < S.length; n += 5) ctx.drawImage(src, S[n], S[n + 1], S[n + 2], ch, S[n + 3], S[n + 4], S[n + 2], ch);
    }
    ctx.globalAlpha = 1;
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
