"""Regenerate assets/tiago.webp (800 px wide, from tiago.jpg) and assets/og.png (1200x630).

Run from anywhere:  python scripts/make_assets.py
Uses the Playwright Chromium already installed in the project venv. Idempotent.

og.png needs the Google Fonts (Inter Tight, Inter). If they fail to load, the script
writes tiago.webp, leaves og.png untouched and exits 1; pass --allow-fallback-fonts to
render with system fonts anyway. Set OG_BLOCK_FONTS=1 to simulate offline (for testing).
"""
import base64
import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent

ENCODE_JS = """async ([b64, width, quality]) => {
  const img = new Image();
  img.src = 'data:image/jpeg;base64,' + b64;
  await img.decode();
  const c = document.createElement('canvas');
  c.width = width;
  c.height = Math.round(img.naturalHeight * width / img.naturalWidth);
  const ctx = c.getContext('2d');
  ctx.imageSmoothingQuality = 'high';
  ctx.drawImage(img, 0, 0, c.width, c.height);
  const blob = await new Promise(r => c.toBlob(r, 'image/webp', quality));
  const buf = new Uint8Array(await blob.arrayBuffer());
  let s = '';
  for (let i = 0; i < buf.length; i += 0x8000) s += String.fromCharCode(...buf.subarray(i, i + 0x8000));
  return [btoa(s), c.width, c.height];
}"""


def main():
    jpg = base64.b64encode((ROOT / "assets/tiago.jpg").read_bytes()).decode()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.set_content("<canvas></canvas>")
        b64, w, h = page.evaluate(ENCODE_JS, [jpg, 800, 0.82])
        (ROOT / "assets/tiago.webp").write_bytes(base64.b64decode(b64))
        print(f"tiago.webp {w}x{h}")

        page = browser.new_page(viewport={"width": 1200, "height": 630})
        if os.environ.get("OG_BLOCK_FONTS"):
            page.route("**/*", lambda r: r.abort() if r.request.url.startswith("http") else r.continue_())
        page.goto((ROOT / "scripts/og.html").as_uri())
        try:
            page.wait_for_load_state("networkidle", timeout=5000)
        except Exception:
            pass
        page.evaluate("document.fonts.ready")
        ok = page.evaluate("""() => document.fonts.load('800 100px "Inter Tight"')
            .then(f => f.length > 0 && document.fonts.check('800 100px "Inter Tight"'))""")
        if not ok and "--allow-fallback-fonts" not in sys.argv:
            browser.close()
            sys.exit("web fonts did not load: og.png NOT written (use --allow-fallback-fonts to override)")
        page.screenshot(path=str(ROOT / "assets/og.png"))
        print("og.png 1200x630" + ("" if ok else " (fallback fonts)"))
        browser.close()


if __name__ == "__main__":
    main()
