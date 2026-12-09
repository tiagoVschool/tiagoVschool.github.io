"""Generate the footer's line-art Boston skyline and write it into index.html.

Output: the whole <svg class="skyline" ...>...</svg> element inside .footer-band in
index.html is replaced in place. Nothing else in the file changes. The randomness is
seeded, so running it again without edits reproduces the same markup.

Run from anywhere (paths resolve from this file), with the project's venv python:
    <path-to-venv>/python scripts/gen_skyline.py

Art notes: viewBox 0 0 1200 300, ground line at y=280 (the "TIAGO." wordmark's baseline
is tuned to it). Stroke only, one stroke width; long lines bow slightly and walls
overshoot the baseline, for a hand-drawn look. Every path has pathLength="1" for the
draw reveal in css/motion.css. Chrome restarts dashes at each subpath, so strokes that
should draw like a pen (outlines, each Zakim cable, the ground) get their own path.
The timeline wave is not generated here; it is hand-written in index.html.
"""
import math
import random
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent   # the project root
G = 280          # ground line
OV = 1.6         # how far walls run past the ground line
W = 1200
rng = random.Random(11)


def n(v):
    s = f"{v:.1f}"
    s = s[:-2] if s.endswith(".0") else s
    return "0" if s == "-0" else s


def line(pts, closed=False, wob=1.0):
    """Polyline as M/Q/L commands; segments over 14 units bow by up to ~2 units."""
    if closed:
        pts = pts + [pts[0]]
    out = [f"M{n(pts[0][0])} {n(pts[0][1])}"]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        L = math.hypot(x1 - x0, y1 - y0)
        if L < 14 or wob == 0:
            out.append(f"L{n(x1)} {n(y1)}")
            continue
        w = rng.choice((-1, 1)) * rng.uniform(0.45, 1) * min(2.4, L * 0.015) * wob
        nx, ny = -(y1 - y0) / L, (x1 - x0) / L
        cx, cy = (x0 + x1) / 2 + nx * w, (y0 + y1) / 2 + ny * w
        out.append(f"Q{n(cx)} {n(cy)} {n(x1)} {n(y1)}")
    return "".join(out)


def outline(pts, wob=1.0):
    """A building outline from ground to ground; its walls overshoot the ground line."""
    pts = list(pts)
    if pts[0][1] == G:
        pts[0] = (pts[0][0], G + OV * rng.uniform(0.4, 1.3))
    if pts[-1][1] == G:
        pts[-1] = (pts[-1][0], G + OV * rng.uniform(0.4, 1.3))
    return line(pts, wob=wob)


def rect(x, y, w, h):
    return f"M{n(x)} {n(y)}h{n(w)}v{n(h)}h{n(-w)}z"


def segs(pairs, wob=0.0):
    return "".join(line([a, b], wob=wob) for a, b in pairs)


def canopy(cx, cy, r, bumps, seed):
    """A scalloped, slightly irregular round canopy."""
    rr = random.Random(seed)
    a0 = rr.uniform(0, math.pi)
    pts = []
    for i in range(bumps):
        a = a0 + 2 * math.pi * i / bumps
        k = r * rr.uniform(0.9, 1.05)
        pts.append((cx + k * math.cos(a), cy + k * 0.92 * math.sin(a)))
    d = f"M{n(pts[0][0])} {n(pts[0][1])}"
    for p in pts[1:] + [pts[0]]:
        br = r * rr.uniform(0.42, 0.52)
        d += f"A{n(br)} {n(br)} 0 0 1 {n(p[0])} {n(p[1])}"
    return d


def tree(x, r, trunk, seed):
    cy = G - trunk - r * 0.75
    fork = G - trunk - 2
    return [canopy(x, cy, r, bumps=6 + seed % 3, seed=seed),
            f"M{n(x)} {n(G + OV)}V{n(fork)}"
            f"M{n(x)} {n(fork + 6)}L{n(x - r * 0.35)} {n(cy + r * 0.15)}"
            f"M{n(x)} {n(fork + 2)}L{n(x + r * 0.3)} {n(cy + r * 0.05)}"]


groups = []   # (centre x for the draw delay, [path d strings])


def add(cx, paths):
    groups.append((cx, paths))


# ---------- Zakim Bridge: two inverted-Y towers, the deck on its piers, four cable fans ----------
DECK = 236
deck = [line([(-4, DECK), (378, DECK), (378, DECK + 6), (-4, DECK + 6)], wob=0.6),
        segs([((x, DECK + 6), (x, G + OV)) for x in (34, 42, 362, 370)])]
add(120, deck)
for xt in (150, 300):
    tower = [outline([(xt - 18, G), (xt - 5, 206), (xt - 3, 150), (xt, 134),
                      (xt + 3, 150), (xt + 5, 206), (xt + 18, G)], wob=0.5),
             f"M{xt - 10} {n(G + OV)}L{xt} 222L{xt + 10} {n(G + OV)}"]
    edge = lambda y, s: xt + s * (3 + 2 * (y - 150) / 56)
    cables = [f"M{n(edge(y, s))} {y}L{xt + s * off} {DECK}"
              for s in (-1, 1)
              for y, off in zip([154, 163, 172, 181, 190], [76, 61, 46, 32, 19])]
    add(xt, tower + cables)

# ---------- Custom House Tower (downtown): clock tower, pyramid roof, spire ----------
add(405, [outline([(393, G), (393, 158), (417, 158), (417, G)], wob=0.7),
          line([(390, 158), (390, 151), (420, 151), (420, 158)], wob=0),
          line([(392, 151), (405, 120), (418, 151)], wob=0.4) + "M405 120V102",
          "M400 172a5 5 0 1 0 10 0a5 5 0 1 0 -10 0M405 172V168.5M405 172L407.5 173.5",
          segs([((x, y), (x, y + 12)) for x in (399, 411) for y in (192, 214, 236)])])

# ---------- Back Bay brownstones: five row houses, bow fronts on every other one ----------
tops = [206, 199, 207, 201, 205]
x0s = [436 + 40 * i for i in range(5)]
roof = [(436, G), (436, tops[0])]
for i, x0 in enumerate(x0s):
    roof.append((x0 + 40, tops[i]))
    if i < 4:
        roof.append((x0 + 40, tops[i + 1]))
roof.append((636, G))
walls, trims, wins, doors, rails, chim = [], [], [], [], [], []
for i, (x0, t) in enumerate(zip(x0s, tops)):
    bay = i % 2 == 0
    if i:
        walls.append(((x0, max(t, tops[i - 1])), (x0, G + OV)))
    trims.append(((x0 + 1, t + 6), (x0 + 39, t + 6)))          # cornice
    trims.append(((x0 + 1, t + 60), (x0 + 39, t + 60)))        # parlour floor line
    cols, ww = ((x0 + 6, x0 + 14.25, x0 + 22.5), 5.5) if bay else ((x0 + 7, x0 + 19), 7)
    for y, h in ((t + 13, 10), (t + 28, 10), (t + 43, 13)):   # two upper floors, tall parlour windows
        wins.extend(rect(cx, y, ww, h) for cx in cols)
    if bay:   # the bow front's two edges
        walls.extend([((x0 + 3, t + 9), (x0 + 3, t + 60)), ((x0 + 31, t + 9), (x0 + 31, t + 60))])
    dx, dw = (x0 + 33, 5) if bay else (x0 + 30, 6)
    doors.append(f"M{n(dx)} {t + 59}V{t + 47}a{n(dw / 2)} {n(dw / 2)} 0 0 1 {n(dw)} 0V{t + 59}")
    rails.append(((dx - 1, t + 60), (dx - 10, G)))               # the stoop's railing
    wins.append(rect(x0 + 8, t + 65, 7, min(6, G - t - 69)))      # garden-level window
    if i in (1, 3):
        chim.append(rect(x0 + 6, t - 8, 7, 8))
add(536, [outline(roof, wob=0.8), segs(walls, wob=0.4), segs(trims), "".join(wins),
          "".join(doors), segs(rails), "".join(chim)])

# ---------- 200 Clarendon (Hancock): the slim glass slab with its notch ----------
add(630, [outline([(602, tops[4]), (602, 22), (658, 22), (658, G)], wob=1),
          segs([((619, 22), (619, tops[4])), ((622.5, 22), (622.5, tops[4]))], wob=0.3),
          segs([((634, 76), (652, 58)), ((637, 90), (653, 74)), ((634, 150), (652, 132))])])

# ---------- Prudential Tower: wide shaft, stepped crown, mast, podium ----------
add(747, [outline([(700, 248), (700, 58), (790, 58), (790, 248)], wob=1),
          line([(696, 58), (696, 46), (794, 46), (794, 58)], wob=0.3),
          line([(721, 46), (721, 36), (769, 36), (769, 46)], wob=0),
          "M745 36V4M739 14H751M741 24H749",
          segs([((x, 66), (x, 246)) for x in (718, 736, 754, 772)], wob=0.5) + "M700 66H790",
          outline([(676, G), (676, 248), (818, 248), (818, G)], wob=0.6),
          segs([((x, 258), (x, G + OV)) for x in (692, 708, 786, 802)])])

# ---------- Trees between the Pru and Kenmore ----------
add(845, tree(836, 15, 16, 3) + tree(864, 11, 12, 5))

# ---------- The Citgo sign on its Kenmore Square building ----------
letters, lx, ly = [], 900.5, 187
for c in "CITGO":
    x, y = lx, ly
    if c in "CG":
        d = (f"M{n(x + 7)} {n(y + 2)}C{n(x + 5.5)} {n(y - 0.6)} {n(x)} {n(y)} {n(x)} {n(y + 5)}"
             f"C{n(x)} {n(y + 10)} {n(x + 5.5)} {n(y + 10.6)} {n(x + 7)} {n(y + 8)}")
        letters.append(d + (f"V{n(y + 5.5)}H{n(x + 4)}" if c == "G" else ""))
    elif c == "I":
        letters.append(f"M{n(x + 3.5)} {n(y)}V{n(y + 10)}")
    elif c == "T":
        letters.append(f"M{n(x)} {n(y)}H{n(x + 7)}M{n(x + 3.5)} {n(y)}V{n(y + 10)}")
    elif c == "O":
        letters.append(f"M{n(x + 3.5)} {n(y)}C{n(x + 8)} {n(y)} {n(x + 8)} {n(y + 10)} {n(x + 3.5)} {n(y + 10)}"
                       f"C{n(x - 1)} {n(y + 10)} {n(x - 1)} {n(y)} {n(x + 3.5)} {n(y)}")
    lx += 10.5
add(925, [outline([(882, G), (882, 214), (968, 214), (968, G)], wob=0.6),
          "M880 219H970",
          "".join(rect(890 + 15 * c, 228 + 17 * r, 7, 10) for r in range(3) for c in range(5)),
          "M899 202V214M951 202V214M899 202L951 214M951 202L899 214",
          line([(887, 202), (887, 132), (963, 132), (963, 202)], closed=True, wob=0.4),
          "M925 141L951 182H899Z",
          "M925 156L941 178H909Z",
          "".join(letters)])

# ---------- The Esplanade: a sailboat on the Charles, then trees to the edge ----------
add(1027, ["M1004 280L1009 286H1043L1049 280",
           "M1027 279V230",
           "M1027 232L1046 274H1027",
           "M1025 238L1011 274H1025"])
add(1110, tree(1076, 17, 16, 11) + tree(1112, 23, 20, 13) + tree(1150, 14, 13, 17) + tree(1184, 20, 18, 19))

# ---------- Ground line and a few ripples on the river ----------
ground = line([(-4, G), (240, G), (520, G), (820, G), (1204, G)], wob=0.35)
ripples = "".join(f"M{x} {y}q{n(l / 4)} -2.2 {n(l / 2)} 0t{n(l / 2)} 0" for x, y, l in
                  [(40, 290, 24), (196, 294, 16), (330, 291, 28), (470, 293, 18), (590, 290, 26),
                   (735, 294, 16), (860, 291, 24), (965, 294, 14), (1066, 290, 22), (1160, 293, 18)])


def svg():
    out = ['<svg class="skyline" aria-hidden="true" data-reveal="draw" viewBox="0 0 1200 300" fill="none" '
           'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">']
    out.append(f'        <path class="skyline__ground" pathLength="1" d="{ground}"/>')
    out.append(f'        <path pathLength="1" d="{ripples}"/>')
    for cx, paths in groups:
        d = round(cx / W * 600 / 50) * 50
        out.append(f'        <g style="--d: {d}ms">')
        out.extend(f'          <path pathLength="1" d="{p}"/>' for p in paths)
        out.append('        </g>')
    out.append('      </svg>')
    return "\n".join(out)


if __name__ == "__main__":
    markup = svg()
    html_path = ROOT / "index.html"
    html = html_path.read_text(encoding="utf-8")
    new, count = re.subn(r'<svg class="skyline".*?</svg>', lambda m: markup, html, flags=re.S)
    assert count == 1, count
    html_path.write_text(new, encoding="utf-8")
    print("paths:", markup.count("<path"), "bytes:", len(markup))
