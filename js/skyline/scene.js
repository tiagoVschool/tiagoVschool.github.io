// Draws the still scene: every character in its colour on the band's ground, with a soft glow baked in.
const BG = "#0b0b0b";
const GLOW = 55;   // percent
export const FONT = (px) => `${px}px ui-monospace, "Cascadia Mono", Consolas, monospace`;

// Sizes `canvas` to its box (dpr capped at 2), paints the scene onto it, and returns the pieces
// later layers paint over: { composed, bare, cellW, cellH, fontPx } (cell sizes in CSS px). bare is the
// same scene with the sky in place of the message's letters (null when the grid has no message).
export function drawScene(grid, palette, canvas, dpr) {
  dpr = Math.min(dpr || 1, 2);
  const { cols, rows, chars } = grid, rgb = grid[palette];
  const width = canvas.clientWidth, height = canvas.clientHeight;
  const cellW = width / cols, cellH = height / rows;
  canvas.width = Math.max(1, Math.round(width * dpr));
  canvas.height = Math.max(1, Math.round(height * dpr));

  const base = document.createElement("canvas");
  base.width = canvas.width; base.height = canvas.height;
  const g = base.getContext("2d");
  g.setTransform(dpr, 0, 0, dpr, 0, 0);
  g.fillStyle = BG; g.fillRect(0, 0, width, height);
  g.font = FONT(100); g.textBaseline = "top";
  const fontPx = 100 * cellW / g.measureText("M").width;   // so one character is one cell wide
  g.font = FONT(fontPx);
  // Every cell but the message's letters; then a copy of that gets the sky they cover (bare), and the
  // scene gets the letters. Drawing the letters last changes nothing: glyphs only add ink.
  const text = grid.text, isLetter = new Uint8Array(chars.length);
  if (text) for (const i of text.cells) isLetter[i] = 1;
  const draw = (ctx, i, ch, colours, k) => {
    if (ch === " ") return;
    ctx.fillStyle = `rgb(${colours[k * 3]},${colours[k * 3 + 1]},${colours[k * 3 + 2]})`;
    ctx.fillText(ch, (i % cols) * cellW, Math.floor(i / cols) * cellH);
  };
  let prev = -1;   // set fillStyle only when the colour changes
  for (let i = 0; i < chars.length; i++) {
    if (chars[i] === " " || isLetter[i]) continue;
    const key = (rgb[i * 3] << 16) | (rgb[i * 3 + 1] << 8) | rgb[i * 3 + 2];
    if (key !== prev) { g.fillStyle = `rgb(${rgb[i * 3]},${rgb[i * 3 + 1]},${rgb[i * 3 + 2]})`; prev = key; }
    g.fillText(chars[i], (i % cols) * cellW, Math.floor(i / cols) * cellH);
  }
  let bare = null;
  if (text) {
    const plain = document.createElement("canvas");
    plain.width = base.width; plain.height = base.height;
    const p = plain.getContext("2d");
    p.drawImage(base, 0, 0);
    p.setTransform(dpr, 0, 0, dpr, 0, 0); p.font = g.font; p.textBaseline = "top";
    const under = palette === "sunset" ? text.underSunset : text.underNight;
    text.cells.forEach((i, k) => { draw(p, i, text.underChars[k], under, k); draw(g, i, chars[i], rgb, i); });
    bare = withGlow(plain);
  }
  const composed = withGlow(base);

  canvas.getContext("2d").drawImage(composed, 0, 0);
  return { composed, bare, cellW, cellH, fontPx };
}

// Glow: a blurred quarter-size copy laid over the scene, added once rather than per frame.
function withGlow(base) {
  const glow = document.createElement("canvas");
  glow.width = Math.max(1, Math.round(base.width / 4)); glow.height = Math.max(1, Math.round(base.height / 4));
  const gx = glow.getContext("2d");
  gx.filter = "blur(2px)"; gx.drawImage(base, 0, 0, glow.width, glow.height);
  const out = document.createElement("canvas");
  out.width = base.width; out.height = base.height;
  const c = out.getContext("2d");
  c.drawImage(base, 0, 0);
  c.globalCompositeOperation = "lighter"; c.globalAlpha = GLOW / 100 * 0.9;
  c.drawImage(glow, 0, 0, out.width, out.height);
  return out;
}
