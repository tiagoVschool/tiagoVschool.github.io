import base64, gzip, json
from helpers import ROOT
A = ROOT / "assets/ascii"

def load(c): return json.loads((A / f"skyline-{c}.json").read_text(encoding="utf-8"))

def at(g, fx, fy):   # part name at a point given as fractions of the CROPPED picture
    return g["partNames"][base64.b64decode(g["parts"])[int(fy * g["rows"]) * g["cols"] + int(fx * g["cols"])]]

def crop_y(y): return (y - 130) / 909    # source pixel row -> fraction of the crop

def test_three_grids_have_the_right_shape():
    for c in (160, 240, 320):
        g = load(c)
        assert g["v"] == 1 and g["cols"] == c and len(g["chars"]) == c * g["rows"]
        assert abs(c / g["rows"] * g["cellRatio"] - 2000 / 909) < 0.05   # the grid has the band's 2.2:1 shape
        assert all(32 <= ord(ch) <= 126 for ch in g["chars"])
        assert len(base64.b64decode(g["night"])) == len(base64.b64decode(g["sunset"])) == 2 * c * g["rows"]

def test_traced_map_parts_land_where_the_picture_has_them():
    g = load(320)
    assert at(g, 1160 / 2000, crop_y(842)) == "bridge"     # a bridge tower
    assert at(g, 1900 / 2000, crop_y(1000)) == "tree"      # bottom-right trees
    assert at(g, 120 / 2000, crop_y(830)) == "tree"        # left-bank park
    assert at(g, 900 / 2000, crop_y(1030)) == "river"      # open water
    assert at(g, 505 / 2000, crop_y(900)) == "boat"        # the big sail

def test_name_sits_between_the_towers():
    g = load(320); parts = base64.b64decode(g["parts"]); L = g["partNames"].index("letters")
    xs = [i % g["cols"] for i, p in enumerate(parts) if p == L]
    assert xs and abs((min(xs) + max(xs)) / 2 / g["cols"] - 0.56) < 0.02

def test_no_teal_outside_the_water():                   # anti-goal: teal on trees, bridge or boats
    g = load(320); parts = base64.b64decode(g["parts"]); night = base64.b64decode(g["night"])
    bad = {g["partNames"].index(n) for n in ("tree", "bridge", "boat")}
    for i, p in enumerate(parts):
        if p in bad:
            v = night[2 * i] | night[2 * i + 1] << 8
            r, gr, b = (v >> 11) << 3, ((v >> 5) & 63) << 2, (v & 31) << 3
            assert not (b - r > 40 and gr - r > 30), (i, g["partNames"][p], (r, gr, b))

def test_sizes_within_budget():
    for c in (160, 240, 320):
        assert len(gzip.compress((A / f"skyline-{c}.json").read_bytes())) <= 120_000
    for name in ("night", "sunset"):
        assert (A / f"skyline-{name}.webp").stat().st_size <= 120_000
