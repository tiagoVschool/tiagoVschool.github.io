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

LINES = ("THANKS FOR", "STOPPING BY...")

def letter_cells(g):
    parts = base64.b64decode(g["parts"]); L = g["partNames"].index("letters")
    return [i for i, p in enumerate(parts) if p == L]

def test_message_is_two_lines_at_the_set_size():
    for c in GRIDS:
        g = load(c); cols, rows, t = g["cols"], g["rows"], g["text"]
        row_px = 909 / rows
        l0, l1 = t["lines"]
        cap = (l0["row1"] - l0["row0"] + 1) * row_px          # "THANKS FOR" has no descenders
        if c == 160:   # never under 3.2 rows: the phone grid keeps the first mockup's size
            assert l0["row1"] - l0["row0"] + 1 >= 3.2 and abs(cap - 70) <= row_px, cap
        else:
            assert abs(cap - 51) <= row_px + 3, (c, cap)
        assert l1["row0"] > l0["row1"], (c, t["lines"])
        for k, line in enumerate(t["lines"]):
            xs = [i % cols for i in letter_cells(g) if line["row0"] <= i // cols <= line["row1"]]
            assert abs((min(xs) + max(xs) + 1) / 2 * 2000 / cols / 1120 - 1) <= 0.01, (c, k)

def test_text_block_matches_the_letters():
    for c in GRIDS:
        g = load(c); cols, t = g["cols"], g["text"]
        assert len(t["stops"]) == sum(len(line) for line in LINES)
        for k in range(2):
            xs = [x for line, x in t["stops"] if line == k]
            assert t["lines"][k]["text"] == LINES[k] and len(xs) == len(LINES[k]) and xs == sorted(xs), (c, k, xs)
        cells = letter_cells(g)
        for i in cells:
            x, y = i % cols, i // cols
            home = [k for k, line in enumerate(t["lines"]) if line["row0"] <= y <= line["row1"]]
            assert len(home) == 1, (c, x, y)
            last = max(xx for line, xx in t["stops"] if line == home[0])
            assert t["lines"][home[0]]["x0"] <= x < last, (c, x, y)
        u = t["under"]
        assert len(u["chars"]) == len(cells) and all(32 <= ord(ch) <= 126 for ch in u["chars"])
        assert len(base64.b64decode(u["night"])) == len(base64.b64decode(u["sunset"])) == 2 * len(cells)
        assert t["cursor"]["w"] >= 2 and 33 <= ord(t["cursor"]["ch"]) <= 126 and len(t["cursor"]["rgb"]) == 3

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
