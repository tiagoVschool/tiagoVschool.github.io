import base64, gzip, json
from helpers import ROOT
A = ROOT / "assets/ascii"
GRIDS = (160, 240, 360, 540)

def load(c): return json.loads((A / f"skyline-{c}.json").read_text(encoding="utf-8"))

def at(g, fx, fy):   # part name at a point given as fractions of the CROPPED picture
    return g["partNames"][base64.b64decode(g["parts"])[int(fy * g["rows"]) * g["cols"] + int(fx * g["cols"])]]

def crop_y(y): return (y - 130) / 909    # source pixel row -> fraction of the crop

def test_four_grids_have_the_right_shape():
    for c in GRIDS:
        g = load(c)
        assert g["v"] == 1 and g["cols"] == c and len(g["chars"]) == c * g["rows"]
        assert abs(c / g["rows"] * g["cellRatio"] - 2000 / 909) < 0.05   # the grid has the band's 2.2:1 shape
        assert all(32 <= ord(ch) <= 126 for ch in g["chars"])
        assert len(base64.b64decode(g["night"])) == len(base64.b64decode(g["sunset"])) == 2 * c * g["rows"]

def test_traced_map_parts_land_where_the_picture_has_them():
    g = load(540)
    assert at(g, 1160 / 2000, crop_y(842)) == "bridge"     # a bridge tower
    assert at(g, 1900 / 2000, crop_y(1000)) == "tree"      # bottom-right trees
    assert at(g, 120 / 2000, crop_y(830)) == "tree"        # left-bank park
    assert at(g, 900 / 2000, crop_y(1030)) == "river"      # open water
    assert at(g, 505 / 2000, crop_y(900)) == "boat"        # the big sail

def test_name_sits_between_the_towers():
    g = load(540); parts = base64.b64decode(g["parts"]); L = g["partNames"].index("letters")
    xs = [i % g["cols"] for i, p in enumerate(parts) if p == L]
    assert xs and abs((min(xs) + max(xs)) / 2 / g["cols"] - 0.56) < 0.02

def test_no_teal_outside_the_water():                   # anti-goal: teal on trees, bridge or boats
    g = load(540); parts = base64.b64decode(g["parts"]); night = base64.b64decode(g["night"])
    bad = {g["partNames"].index(n) for n in ("tree", "bridge", "boat")}
    for i, p in enumerate(parts):
        if p in bad:
            v = night[2 * i] | night[2 * i + 1] << 8
            r, gr, b = (v >> 11) << 3, ((v >> 5) & 63) << 2, (v & 31) << 3
            assert not (b - r > 40 and gr - r > 30), (i, g["partNames"][p], (r, gr, b))

def test_sizes_within_budget():
    for c in (160, 240, 360):
        assert len(gzip.compress((A / f"skyline-{c}.json").read_bytes())) <= 120_000
    assert len(gzip.compress((A / "skyline-540.json").read_bytes())) <= 220_000
    for name in ("night", "sunset"):
        assert (A / f"skyline-{name}.webp").stat().st_size <= 120_000


# The demo's reference values below were measured from the demo itself (spike/ascii/index.html) at its
# default settings (clean source, Full ASCII, character size 6, contrast 60, name size 19 / baseline 27 /
# x 56, night colours) in a 1900 px wide viewport, where it grids the uncropped picture at 540 x 170
# cells, like the 540 grid. Its closure state (cols, rows, scene.part, scene.rgb) was read through a copy
# of the page patched only to expose it; demo cells map to source px as x * 2000 / cols, y * 1125 / rows.

# Bounding box of the demo's `letters` cells, in source px (centre x 1116.7). Its own drawName on its
# offscreen sample canvas inks 675.9 x 157.7 source px, centre x 1116.7, from y 147.8 to 305.5.
DEMO_LETTERS_W, DEMO_LETTERS_H = 677.8, 165.4

def test_name_has_the_demos_scale():
    g = load(540); parts = base64.b64decode(g["parts"]); L = g["partNames"].index("letters")
    cells = [i for i, p in enumerate(parts) if p == L]
    xs, ys = [i % g["cols"] for i in cells], [i // g["cols"] for i in cells]
    x0, x1 = min(xs) * 2000 / g["cols"], (max(xs) + 1) * 2000 / g["cols"]
    y0, y1 = min(ys) * 909 / g["rows"] + 130, (max(ys) + 1) * 909 / g["rows"] + 130
    assert abs((x1 - x0) / DEMO_LETTERS_W - 1) <= 0.06, x1 - x0
    assert abs((y1 - y0) / DEMO_LETTERS_H - 1) <= 0.06, y1 - y0
    assert abs((x0 + x1) / 2 / 1120 - 1) <= 0.01, (x0 + x1) / 2

# Mean luminance (0.2126 R + 0.7152 G + 0.0722 B) of the demo's night colours over its `building` and
# `window` cells whose centres fall inside each tower's source rectangle (x0, y0, x1, y1).
TOWERS = {"Hancock": ((525, 325, 720, 600), 107.5), "Pru": ((1545, 390, 1660, 620), 106.0)}

def test_night_towers_are_lit_like_the_demo():
    g = load(540); cols, rows = g["cols"], g["rows"]
    parts = base64.b64decode(g["parts"]); night = base64.b64decode(g["night"])
    lit = {g["partNames"].index(n) for n in ("building", "window")}
    for name, ((x0, y0, x1, y1), demo) in TOWERS.items():
        ls = []
        for i, p in enumerate(parts):
            X, Y = (i % cols + 0.5) * 2000 / cols, (i // cols + 0.5) * 909 / rows + 130
            if p in lit and x0 <= X < x1 and y0 <= Y < y1:
                v = night[2 * i] | night[2 * i + 1] << 8
                r, gr, b = v >> 11, (v >> 5) & 63, v & 31                       # RGB565 with bit replication, as js/skyline/grid.js
                ls.append(0.2126 * (r << 3 | r >> 2) + 0.7152 * (gr << 2 | gr >> 4) + 0.0722 * (b << 3 | b >> 2))
        assert ls and abs(sum(ls) / len(ls) / demo - 1) <= 0.15, (name, sum(ls) / len(ls) if ls else None)
