// Draws the still scene: every character in its colour on the band's ground, with a soft glow baked in.
const BG = "#0b0b0b";
const GLOW = 55;   // percent
export const FONT = (px) => `${px}px ui-monospace, "Cascadia Mono", Consolas, monospace`;

// Sizes `canvas` to its box (dpr capped at 2), paints the scene onto it, and returns the pieces
// later layers paint over: { composed, cellW, cellH, fontPx } (cell sizes in CSS px).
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
  let prev = -1;   // set fillStyle only when the colour changes
  for (let i = 0; i < chars.length; i++) {
    if (chars[i] === " ") continue;
    const key = (rgb[i * 3] << 16) | (rgb[i * 3 + 1] << 8) | rgb[i * 3 + 2];
    if (key !== prev) { g.fillStyle = `rgb(${rgb[i * 3]},${rgb[i * 3 + 1]},${rgb[i * 3 + 2]})`; prev = key; }
    g.fillText(chars[i], (i % cols) * cellW, Math.floor(i / cols) * cellH);
  }

  // Glow: a blurred quarter-size copy laid over the scene, added once rather than per frame.
  const glow = document.createElement("canvas");
  glow.width = Math.max(1, Math.round(base.width / 4)); glow.height = Math.max(1, Math.round(base.height / 4));
  const gx = glow.getContext("2d");
  gx.filter = "blur(2px)"; gx.drawImage(base, 0, 0, glow.width, glow.height);
  const composed = document.createElement("canvas");
  composed.width = base.width; composed.height = base.height;
  const c = composed.getContext("2d");
  c.drawImage(base, 0, 0);
  c.globalCompositeOperation = "lighter"; c.globalAlpha = GLOW / 100 * 0.9;
  c.drawImage(glow, 0, 0, composed.width, composed.height);
  c.globalCompositeOperation = "source-over"; c.globalAlpha = 1;

  canvas.getContext("2d").drawImage(composed, 0, 0);
  return { composed, cellW, cellH, fontPx };
}
