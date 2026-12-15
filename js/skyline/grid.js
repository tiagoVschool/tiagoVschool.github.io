// Fetches and decodes a precomputed character grid (pickCols lives in skyline.js, which runs at page load).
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
  const n = d.cols * d.rows, parts = bytesOf(d.parts);
  return {
    cols: d.cols, rows: d.rows, waterRow: d.waterRow, cellRatio: d.cellRatio,
    chars: d.chars, parts, partNames: d.partNames,
    night: unpack(d.night, n), sunset: unpack(d.sunset, n),
    text: d.text ? readText(d.text, parts, d.partNames.indexOf("letters")) : null,
  };
}

// The footer message's typing data (see scripts/ascii_core.js). `cells` lists the letter cells in order;
// the under* arrays give, in the same order, the scene each one covers.
function readText(t, parts, letters) {
  const cells = [];
  for (let i = 0; i < parts.length; i++) if (parts[i] === letters) cells.push(i);
  return {
    lines: t.lines, stops: t.stops, cursor: t.cursor, cells: Uint32Array.from(cells),
    underChars: t.under.chars, underNight: unpack(t.under.night, cells.length), underSunset: unpack(t.under.sunset, cells.length),
  };
}
