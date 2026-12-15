"""Regenerate the site's two derived images:

- assets/cover.webp: the cover photo, 800 px wide, from assets/cover.jpg
- assets/about.webp: the About photo, 800x1000 (the 4:5 the page shows), from assets/about.jpg (its first
  8 columns, a dark screenshot edge, are trimmed off)
- assets/og.jpg: the 1200x630 link-preview card, cropped from scripts/og-source.jpg

Run from anywhere:  python scripts/make_assets.py
Uses the Playwright Chromium already installed in the project venv. Idempotent.
To change the preview card, replace scripts/og-source.jpg and rerun.
"""
import base64
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent

# Draw a JPEG onto a canvas and export it, after trimming `left` source columns off. With a target
# height, the image is scaled to cover the box and cropped to its centre; without one, it keeps
# its aspect ratio.
ENCODE_JS = """async ([b64, width, height, mime, quality, left]) => {
  const img = new Image();
  img.src = 'data:image/jpeg;base64,' + b64;
  await img.decode();
  const sw = img.naturalWidth - left, sh = img.naturalHeight;
  const c = document.createElement('canvas');
  c.width = width;
  c.height = height || Math.round(sh * width / sw);
  const scale = Math.max(c.width / sw, c.height / sh);
  const w = sw * scale, h = sh * scale;
  const ctx = c.getContext('2d');
  ctx.imageSmoothingQuality = 'high';
  ctx.drawImage(img, left, 0, sw, sh, (c.width - w) / 2, (c.height - h) / 2, w, h);
  const blob = await new Promise(r => c.toBlob(r, mime, quality));
  const buf = new Uint8Array(await blob.arrayBuffer());
  let s = '';
  for (let i = 0; i < buf.length; i += 0x8000) s += String.fromCharCode(...buf.subarray(i, i + 0x8000));
  return [btoa(s), c.width, c.height];
}"""


def encode(page, src, out, width, height=0, mime="image/webp", quality=0.82, left=0):
    data = base64.b64encode((ROOT / src).read_bytes()).decode()
    b64, w, h = page.evaluate(ENCODE_JS, [data, width, height, mime, quality, left])
    (ROOT / out).write_bytes(base64.b64decode(b64))
    print(f"{out} {w}x{h}")


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.set_content("<canvas></canvas>")
        encode(page, "assets/cover.jpg", "assets/cover.webp", 800)
        encode(page, "assets/about.jpg", "assets/about.webp", 800, 1000, left=8)
        encode(page, "scripts/og-source.jpg", "assets/og.jpg", 1200, 630, "image/jpeg", 0.85)
        browser.close()


if __name__ == "__main__":
    main()
