"""Regenerate the site's two derived images:

- assets/tiago.webp: the about/intro photo, 800 px wide, from assets/tiago.jpg
- assets/og.jpg: the 1200x630 link-preview card, cropped from scripts/og-source.jpg

Run from anywhere:  python scripts/make_assets.py
Uses the Playwright Chromium already installed in the project venv. Idempotent.
To change the preview card, replace scripts/og-source.jpg and rerun.
"""
import base64
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent

# Draw a JPEG onto a canvas and export it. With a target height, the image is scaled to
# cover the box and cropped to its centre; without one, it keeps its aspect ratio.
ENCODE_JS = """async ([b64, width, height, mime, quality]) => {
  const img = new Image();
  img.src = 'data:image/jpeg;base64,' + b64;
  await img.decode();
  const c = document.createElement('canvas');
  c.width = width;
  c.height = height || Math.round(img.naturalHeight * width / img.naturalWidth);
  const scale = Math.max(c.width / img.naturalWidth, c.height / img.naturalHeight);
  const w = img.naturalWidth * scale, h = img.naturalHeight * scale;
  const ctx = c.getContext('2d');
  ctx.imageSmoothingQuality = 'high';
  ctx.drawImage(img, (c.width - w) / 2, (c.height - h) / 2, w, h);
  const blob = await new Promise(r => c.toBlob(r, mime, quality));
  const buf = new Uint8Array(await blob.arrayBuffer());
  let s = '';
  for (let i = 0; i < buf.length; i += 0x8000) s += String.fromCharCode(...buf.subarray(i, i + 0x8000));
  return [btoa(s), c.width, c.height];
}"""


def encode(page, src, out, width, height=0, mime="image/webp", quality=0.82):
    data = base64.b64encode((ROOT / src).read_bytes()).decode()
    b64, w, h = page.evaluate(ENCODE_JS, [data, width, height, mime, quality])
    (ROOT / out).write_bytes(base64.b64decode(b64))
    print(f"{out} {w}x{h}")


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.set_content("<canvas></canvas>")
        encode(page, "assets/tiago.jpg", "assets/tiago.webp", 800)
        encode(page, "scripts/og-source.jpg", "assets/og.jpg", 1200, 630, "image/jpeg", 0.85)
        browser.close()


if __name__ == "__main__":
    main()
