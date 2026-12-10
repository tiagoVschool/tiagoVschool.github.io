// Picks which precomputed character grid fits the band, then fetches and decodes it.
const COLUMNS = [540, 360, 240, 160];
const MIN_CHAR_PX = 3.0;   // the widest grid that still gives each character this many CSS pixels (the demo's 6 px font is ~3.5)

export function pickCols(widthCss) {
  return COLUMNS.find((cols) => widthCss / cols >= MIN_CHAR_PX) ?? 160;
}

const bytesOf = (b64) => Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));

// Little-endian RGB565, base64, to RGB bytes. Bits are replicated so full white is 255.
function unpack(b64, n) {
  const src = bytesOf(b64), rgb = new Uint8Array(n * 3);
  for (let i = 0; i < n; i++) {
    const v = src[i * 2] | (src[i * 2 + 1] << 8);
    const r = v >> 11, g = (v >> 5) & 63, b = v & 31;
    rgb[i * 3] = (r << 3) | (r >> 2);
    rgb[i * 3 + 1] = (g << 2) | (g >> 4);
    rgb[i * 3 + 2] = (b << 3) | (b >> 2);
  }
  return rgb;
}

export async function loadGrid(cols) {
  const res = await fetch(`assets/ascii/skyline-${cols}.json`);
  if (!res.ok) throw new Error(`skyline grid ${cols}: HTTP ${res.status}`);
  const d = await res.json();
  const n = d.cols * d.rows;
  return {
    cols: d.cols, rows: d.rows, waterRow: d.waterRow, cellRatio: d.cellRatio,
    chars: d.chars, parts: bytesOf(d.parts), partNames: d.partNames,
    night: unpack(d.night, n), sunset: unpack(d.sunset, n),
  };
}
