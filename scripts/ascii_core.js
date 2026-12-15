// Offline conversion logic for the footer's ASCII skyline. Run inside Chromium by scripts/make_ascii.py.
// Ported from the approved demo (spike/ascii/index.html), keeping its numbers.
//
//   window.convert(imgDataUrl, cols)             -> grid object (the schema in assets/ascii/*.json)
//   window.renderStill(grid, palette, w, h, q)   -> [base64 WebP, bytes] of the still scene, glow baked in
//
// Coordinates below marked "source" are pixels of the uncropped 2000 x 1125 illustration.
(() => {
  const SRC_W = 2000, SRC_H = 1125, CROP_Y = 130, CROP_H = 909;     // the band is source rows 130-1039 (2.2:1)
  // The footer's message, typed out at runtime by js/skyline/typing.js. Source pixels, Arial Black capitals,
  // centred where the name used to be, caps from y 165, each line 1.32 cap heights below the last. The font is
  // 71 px, but never so small that a capital spans under 3.2 grid rows, where the letters break up into stray
  // glyphs (on the phone's 160 grid that makes it about 97 px).
  const TEXT = { lines: ["THANKS FOR", "STOPPING BY..."], x: 1120, capTop: 165, size: 71, minCapRows: 3.2, lead: 1.32 };
  const SX = 4, SY = 6;                                  // samples per character cell for shape matching
  const CONTRAST = 60, GLOW = 55, CELL_H = 1.05;         // cell height = 1.05 x font size
  const BG = "#0b0b0b";
  const FONT = (px) => `${px}px ui-monospace, "Cascadia Mono", Consolas, monospace`;
  const GLYPHS = Array.from({ length: 95 }, (_, k) => String.fromCharCode(32 + k)).join("");
  const PART_NAMES = ["sky", "letters", "building", "window", "tree", "river", "bridge", "lamp", "boat"];

  const PAL = {                                          // [dim, bright] night colour for each part
    sky:      [[18, 24, 58],    [64, 80, 150]],
    letters:  [[150, 200, 235], [235, 248, 255]],
    building: [[40, 60, 92],    [150, 180, 220]],
    window:   [[255, 170, 70],  [255, 228, 150]],
    tree:     [[16, 60, 42],    [70, 150, 95]],
    river:    [[12, 70, 88],    [95, 225, 230]],
    bridge:   [[64, 70, 86],    [170, 176, 192]],
    lamp:     [[255, 186, 105], [255, 236, 185]],
    boat:     [[190, 190, 180], [250, 248, 238]],
  };

  // Where things are in the picture, traced by hand (source pixels).
  const MAP = {
    bridge: [[665, 850, 2000, 882], [1150, 790, 1185, 860], [1208, 790, 1242, 860], [1443, 790, 1477, 860],
             [1488, 790, 1522, 860], [665, 855, 760, 905], [920, 855, 958, 935], [1135, 880, 1200, 975],
             [1430, 880, 1500, 985], [1700, 880, 1745, 985], [1945, 880, 2000, 950]],   // deck, towers, abutment, piers
    spans: [[760, 882, 920, 935], [958, 882, 1135, 950], [1200, 882, 1430, 955], [1500, 882, 1700, 960], [1745, 882, 1945, 950]],
    trees: [[0, 760, 760, 962], [1000, 760, 2000, 818], [1000, 818, 1290, 852]],   // left-bank park, far bank
    upper: [[1290, 818, 2000, 852]],                                                 // the river behind the bridge
    rightTrees: [[1650, 1125], [1700, 1010], [1740, 960], [1800, 940], [1880, 885], [2000, 860], [2000, 1125]],
  };
  const inRects = (rs, X, Y) => rs.some(([a, b, c, d]) => X >= a && X < c && Y >= b && Y < d);
  const inPoly = (pts, X, Y) => {
    let inside = false;
    for (let a = 0, b = pts.length - 1; a < pts.length; b = a++) {
      const [xa, ya] = pts[a], [xb, yb] = pts[b];
      if ((ya > Y) !== (yb > Y) && X < ((xb - xa) * (Y - ya)) / (yb - ya) + xa) inside = !inside;
    }
    return inside;
  };
  function regionAt(X, Y) {                              // source pixels
    if (inRects(MAP.bridge, X, Y)) return "bridge";
    if (inRects(MAP.spans, X, Y)) return "span";
    if (inPoly(MAP.rightTrees, X, Y)) return "tree";
    if (inRects(MAP.trees, X, Y)) return "tree";
    if (inRects(MAP.upper, X, Y)) return "water";
    return Y < 850 ? "tree" : "water";                   // behind the bridge's left end: the Esplanade trees
  }

  // Cell shape of the monospace font, measured at a large size, as width / height with height = 1.05 x font size.
  function measureCell(fontPx) {
    const ctx = document.createElement("canvas").getContext("2d");
    ctx.font = FONT(200);
    const cellRatio = ctx.measureText("M").width / (200 * CELL_H);
    return { cellRatio, cellH: fontPx * CELL_H, cellW: fontPx * CELL_H * cellRatio };
  }

  // ink coverage of each glyph on the same SX x SY grid, for nearest-shape matching
  function glyphTemplates(set, fontPx, cellW, cellH) {
    const g = document.createElement("canvas"); g.width = Math.ceil(cellW * 4); g.height = Math.ceil(cellH * 4);
    const x = g.getContext("2d", { willReadFrequently: true });
    return [...set].map((ch) => {
      x.fillStyle = "#fff"; x.fillRect(0, 0, g.width, g.height);
      x.fillStyle = "#000"; x.font = FONT(fontPx * 4); x.textBaseline = "top"; x.fillText(ch, 0, 0);
      const d = x.getImageData(0, 0, g.width, g.height).data, v = new Float32Array(SX * SY);
      for (let py = 0; py < g.height; py++) for (let px = 0; px < g.width; px++) {
        const k = Math.min(SY - 1, Math.floor(py / g.height * SY)) * SX + Math.min(SX - 1, Math.floor(px / g.width * SX));
        v[k] += (255 - d[(py * g.width + px) * 4]) / 255;
      }
      const area = (g.width / SX) * (g.height / SY);
      for (let k = 0; k < v.length; k++) v[k] /= area;
      return [ch, v];
    });
  }

  const nearest = (v, templates) => {
    let best = Infinity, ch = " ";
    for (const [g, t] of templates) { let e = 0; for (let k = 0; k < v.length; k++) e += (v[k] - t[k]) ** 2; if (e < best) { best = e; ch = g; } }
    return ch;
  };

  const b64 = (bytes) => {
    let s = "";
    for (let i = 0; i < bytes.length; i += 0x8000) s += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
    return btoa(s);
  };
  const rgb565 = (rgb, n) => {                           // little-endian Uint16, base64
    const out = new Uint8Array(n * 2);
    for (let i = 0; i < n; i++) {
      const v = ((rgb[i * 3] >> 3) << 11) | ((rgb[i * 3 + 1] >> 2) << 5) | (rgb[i * 3 + 2] >> 3);
      out[i * 2] = v & 255; out[i * 2 + 1] = v >> 8;
    }
    return b64(out);
  };

  window.convert = async (imgDataUrl, cols) => {
    const img = new Image(); img.src = imgDataUrl; await img.decode();
    if (img.naturalWidth !== SRC_W || img.naturalHeight !== SRC_H) throw new Error("expected a 2000x1125 source");
    const fontPx = 6, { cellRatio, cellW, cellH } = measureCell(fontPx);
    const rows = Math.round(cols * cellRatio * CROP_H / SRC_W);
    const n = cols * rows, W = cols * SX, H = rows * SY;
    const waterRow = Math.floor((0.845 * SRC_H - CROP_Y) / CROP_H * rows);   // the demo's river sway start, in crop rows

    // the picture, cropped to the band and drawn at SX x SY samples per cell
    const off = document.createElement("canvas"); off.width = W; off.height = H;
    const o = off.getContext("2d", { willReadFrequently: true });
    o.drawImage(img, 0, CROP_Y, SRC_W, CROP_H, 0, 0, W, H);
    const px = o.getImageData(0, 0, W, H).data;

    // brightness, stretched to the 2nd-98th percentile of the WHOLE picture, as the demo does: it grids the
    // uncropped picture, so its percentiles include the dark sky above the band and the river below it
    const luma = (d, q) => (0.2126 * d[q * 4] + 0.7152 * d[q * 4 + 1] + 0.0722 * d[q * 4 + 2]) / 255;
    const L = new Float32Array(W * H);
    for (let k = 0; k < L.length; k++) L[k] = luma(px, k);
    const fullH = Math.round(cols * cellRatio * SRC_H / SRC_W) * SY;   // the demo's sample height for the whole picture
    const whole = document.createElement("canvas"); whole.width = W; whole.height = fullH;
    const wc = whole.getContext("2d", { willReadFrequently: true });
    wc.drawImage(img, 0, 0, W, fullH);
    const wp = wc.getImageData(0, 0, W, fullH).data;
    const s = Float32Array.from({ length: Math.ceil(W * fullH / 7) }, (_, j) => luma(wp, j * 7)).sort();
    const lo = s[Math.floor(s.length * 0.02)], hi = s[Math.floor(s.length * 0.98)];
    const gain = 0.6 + (CONTRAST / 100) * 2.4;

    // Full-ASCII matching: the printable character whose shape is closest to each cell
    const T = glyphTemplates(GLYPHS, fontPx, cellW, cellH);
    const C = new Array(n), M = new Float32Array(n), Lc = new Float32Array(n), Pc = new Uint8Array(n * 3);
    for (let cy = 0; cy < rows; cy++) for (let cx = 0; cx < cols; cx++) {
      const v = new Float32Array(SX * SY); let mean = 0, lsum = 0, r = 0, g = 0, b = 0;
      for (let sy = 0; sy < SY; sy++) for (let sx = 0; sx < SX; sx++) {
        const q = (cy * SY + sy) * W + cx * SX + sx;
        let l = (L[q] - lo) / ((hi - lo) || 1);
        l = 0.5 + (l - 0.5) * gain * 0.6;
        l = l < 0 ? 0 : l > 1 ? 1 : l;
        v[sy * SX + sx] = l; mean += l; lsum += l;
        r += px[q * 4]; g += px[q * 4 + 1]; b += px[q * 4 + 2];
      }
      const i = cy * cols + cx, k = SX * SY;
      mean /= k;
      Lc[i] = lsum / k;                                  // the scene's real brightness here (for colouring)
      M[i] = mean;                                       // how bright the drawn character reads
      Pc[i * 3] = r / k; Pc[i * 3 + 1] = g / k; Pc[i * 3 + 2] = b / k;   // the picture's own colour under the cell
      C[i] = nearest(v, T);
    }

    // the message, in the sky between the towers (TAG 2), drawn on the sample grid like the demo's drawName,
    // one line at a time so each letter cell knows its line. A sample is not square in source pixels (it is
    // 1.5 x cellRatio, about 0.84, as wide as it is tall), and the demo sizes text as a fraction of the sample
    // canvas HEIGHT, so the size and baselines take the vertical scale and only x takes the horizontal one.
    // For typing it also records where each character ends (stops, in columns: a letter cell belongs to the
    // first character of its line that ends to its right) and keeps the scene behind every letter cell.
    const TAG = new Uint8Array(n);
    const underC = C.slice(), underM = M.slice();       // the scene before the letters cover it
    const text = { lines: [], stops: [] };
    {
      const sx = W / SRC_W, sy = H / CROP_H;             // sample px per source px, across and down
      const rowPx = CROP_H / rows;                       // source px per grid row
      o.font = '800 100px "Arial Black", Arial, sans-serif';
      const capRatio = o.measureText("H").actualBoundingBoxAscent / 100;
      const size = Math.max(TEXT.size, TEXT.minCapRows * rowPx / capRatio), cap = capRatio * size;
      o.font = `800 ${Math.round(size * sy)}px "Arial Black", Arial, sans-serif`;
      o.textAlign = "left"; o.textBaseline = "alphabetic";
      TEXT.lines.forEach((line, k) => {
        const baseline = (TEXT.capTop + cap * (1 + k * TEXT.lead) - CROP_Y) * sy;
        const start = TEXT.x * sx - o.measureText(line).width / 2;   // centred
        o.fillStyle = "#fff"; o.fillRect(0, 0, W, H);
        o.fillStyle = "#000"; o.fillText(line, start, baseline);
        const np = o.getImageData(0, 0, W, H).data;
        let row0 = rows, row1 = -1, x0 = cols, inkEnd = 0;
        for (let cy = 0; cy < rows; cy++) for (let cx = 0; cx < cols; cx++) {
          const v = new Float32Array(SX * SY); let cov = 0;
          for (let sy = 0; sy < SY; sy++) for (let sx = 0; sx < SX; sx++) {
            const ink = 1 - np[((cy * SY + sy) * W + cx * SX + sx) * 4] / 255; v[sy * SX + sx] = ink; cov += ink;
          }
          cov /= SX * SY;
          if (cov < 0.12) continue;
          const i = cy * cols + cx;
          C[i] = nearest(v, T); M[i] = 0.55 + cov * 0.45; TAG[i] = 2;
          row0 = Math.min(row0, cy); row1 = Math.max(row1, cy); x0 = Math.min(x0, cx); inkEnd = Math.max(inkEnd, cx + 1);
        }
        text.lines.push({ text: line, x0, row0, row1 });
        for (let j = 1; j <= line.length; j++) {
          const end = Math.round((start + o.measureText(line.slice(0, j)).width) / SX);
          text.stops.push([k, j === line.length ? Math.max(end, inkEnd) : end]);   // the last one takes any overhang
        }
      });
      // the cursor: a block as tall as the capitals, 0.62 of a cap height wide, of the most fully inked glyph
      text.cursor = { w: Math.max(2, Math.round(0.62 * cap / (SRC_W / cols))), gap: 1,
                      ch: nearest(new Float32Array(SX * SY).fill(1), T), rgb: PAL.letters[1] };
    }

    // classify every cell into a part of the scene, then colour it
    const night = new Uint8Array(n * 3), sunset = new Uint8Array(n * 3), part = new Uint8Array(n);
    const underChars = [], underNight = [], underSunset = [];   // the scene behind each letter cell, in cell order
    const satAt = (i) => { const r = Pc[i * 3], g = Pc[i * 3 + 1], bl = Pc[i * 3 + 2], mx = Math.max(r, g, bl); return mx ? (mx - Math.min(r, g, bl)) / mx : 0; };
    for (let y = 0; y < rows; y++) for (let x = 0; x < cols; x++) {
      const i = y * cols + x, fx = x / cols, Y = CROP_Y + (y / rows) * CROP_H, fy = Y / SRC_H, l = Lc[i];
      let m = 0, sq = 0, k = 0;                          // 3x3 neighbourhood: mean and spread of brightness
      for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) {
        const yy = y + dy, xx = x + dx;
        if (yy < 0 || xx < 0 || yy >= rows || xx >= cols) continue;
        const v = Lc[yy * cols + xx]; m += v; sq += v * v; k++;
      }
      m /= k; const sd = Math.sqrt(Math.max(0, sq / k - m * m));
      let p;
      if (fy >= 0.695) {                            // river band, from the traced map; colour only for lamps and sails
        const r = regionAt(fx * SRC_W, Y), white = satAt(i) < 0.22 && l > 0.6;
        if (white && r !== "bridge") p = "boat";
        else if (l > 0.72 && l > m + 0.12 && r !== "water") p = "lamp";
        else if (r === "bridge" || (r === "span" && l < 0.3)) p = "bridge";
        else if (r === "tree") p = "tree";
        else p = "river";
      } else if (fy < 0.6 && sd < 0.07 && l > 0.22) p = "sky";
      else if (fy >= 0.6 && l < 0.33) p = "tree";
      else if (l > m + 0.16 && fy > 0.25) p = "window";
      else p = "building";
      if (TAG[i] === 2) {                                // a letter: keep what it covers, coloured as its own part
        const [ua, ub] = PAL[p], uf = Math.min(1, Math.max(0, underM[i]));
        underChars.push(underC[i]);
        for (let c = 0; c < 3; c++) {
          underNight.push(Math.round(ua[c] + (ub[c] - ua[c]) * uf));
          underSunset.push(Math.min(255, Math.round(Pc[i * 3 + c] * 1.35 + 12)));
        }
        p = "letters";
      }
      part[i] = PART_NAMES.indexOf(p);
      const [a, b] = PAL[p], f = Math.min(1, Math.max(0, M[i]));
      for (let c = 0; c < 3; c++) {
        night[i * 3 + c] = Math.round(a[c] + (b[c] - a[c]) * f);
        sunset[i * 3 + c] = p === "letters" ? night[i * 3 + c] : Math.min(255, Math.round(Pc[i * 3 + c] * 1.35 + 12));
      }
    }

    const u = underChars.length;
    text.under = { chars: underChars.join(""), night: rgb565(underNight, u), sunset: rgb565(underSunset, u) };
    return { v: 1, cols, rows, waterRow, cellRatio: +cellRatio.toFixed(4), chars: C.join(""),
             parts: b64(part), partNames: PART_NAMES, night: rgb565(night, n), sunset: rgb565(sunset, n), text };
  };

  // The still scene at w x h: each cell stretched to fill the band, glow baked in as the demo's compose does.
  window.renderStill = async (grid, palette, w, h, quality) => {
    const { cols, rows } = grid, n = cols * rows;
    const bytes = Uint8Array.from(atob(grid[palette]), (c) => c.charCodeAt(0));
    const cellW = w / cols, cellH = h / rows, fontPx = cellH / CELL_H;
    const stretch = cellW / (fontPx * CELL_H * grid.cellRatio);   // horizontal scale from the font's own cell width
    const base = document.createElement("canvas"); base.width = w; base.height = h;
    const g = base.getContext("2d");
    g.fillStyle = BG; g.fillRect(0, 0, w, h);
    g.font = FONT(fontPx); g.textBaseline = "top";
    g.scale(stretch, 1);
    for (let i = 0; i < n; i++) {
      const ch = grid.chars[i];
      if (ch === " ") continue;
      const v = bytes[i * 2] | bytes[i * 2 + 1] << 8;
      g.fillStyle = `rgb(${(v >> 11) << 3},${((v >> 5) & 63) << 2},${(v & 31) << 3})`;
      g.fillText(ch, (i % cols) * cellW / stretch, Math.floor(i / cols) * cellH);
    }
    const glow = document.createElement("canvas");
    glow.width = Math.round(w / 4); glow.height = Math.round(h / 4);
    const gx = glow.getContext("2d"); gx.filter = "blur(2px)"; gx.drawImage(base, 0, 0, glow.width, glow.height);
    const out = document.createElement("canvas"); out.width = w; out.height = h;
    const c = out.getContext("2d");
    c.drawImage(base, 0, 0);
    c.globalCompositeOperation = "lighter"; c.globalAlpha = GLOW / 100 * 0.9;
    c.drawImage(glow, 0, 0, w, h);
    const blob = await new Promise((r) => out.toBlob(r, "image/webp", quality));
    return b64(new Uint8Array(await blob.arrayBuffer()));
  };
})();
