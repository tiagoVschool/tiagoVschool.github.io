"""Regenerate the footer's ASCII skyline assets from scripts/boston-clean.jpg:

- assets/ascii/skyline-{160,240,320}.json: precomputed character grids (characters, parts, night and sunset colours)
- assets/ascii/skyline-night.webp, skyline-sunset.webp: 1600x727 still fallbacks, drawn from the 320 grid

Run from anywhere:  python scripts/make_ascii.py
The conversion itself is scripts/ascii_core.js, run inside the project venv's Playwright Chromium. Idempotent.
A WebP over the 120 KB budget is re-encoded at a lower quality until it fits.
"""
import base64
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets/ascii"
COLS = (160, 240, 320)
STILL_W, STILL_H = 1600, 727
WEBP_BUDGET = 120_000


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    src = "data:image/jpeg;base64," + base64.b64encode((ROOT / "scripts/boston-clean.jpg").read_bytes()).decode()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.set_content("<canvas></canvas>")
        page.add_script_tag(content=(ROOT / "scripts/ascii_core.js").read_text(encoding="utf-8"))
        grids = {}
        for cols in COLS:
            grids[cols] = page.evaluate("([src, cols]) => convert(src, cols)", [src, cols])
            path = OUT / f"skyline-{cols}.json"
            path.write_text(json.dumps(grids[cols], separators=(",", ":")), encoding="utf-8")
            g = grids[cols]
            print(f"{path.relative_to(ROOT)} {g['cols']}x{g['rows']} cellRatio {g['cellRatio']}")
        for palette in ("night", "sunset"):
            def encode(q):
                return base64.b64decode(page.evaluate(
                    "([g, pal, w, h, q]) => renderStill(g, pal, w, h, q)", [grids[320], palette, STILL_W, STILL_H, q]))

            quality, data = 0.8, encode(0.8)
            if len(data) > WEBP_BUDGET:                # highest quality (to 0.01) that fits the budget
                lo, hi = 0, 80                          # in hundredths; lo always fits
                while hi - lo > 1:
                    mid = (lo + hi) // 2
                    if len(encode(mid / 100)) <= WEBP_BUDGET:
                        lo = mid
                    else:
                        hi = mid
                quality = lo / 100
                data = encode(quality)
            (OUT / f"skyline-{palette}.webp").write_bytes(data)
            print(f"assets/ascii/skyline-{palette}.webp {STILL_W}x{STILL_H} q{quality} {len(data)} bytes")
        browser.close()


if __name__ == "__main__":
    main()
