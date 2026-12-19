import base64
import json
from pathlib import Path
from playwright.sync_api import expect
BAND = ".footer-band"
def to_footer(p): p.evaluate("document.querySelector('.footer-band').scrollIntoView({block:'center', behavior:'instant'})")
def requests(p, part): return p.evaluate(f"performance.getEntriesByType('resource').filter(r => r.name.includes('{part}')).length")

def test_nothing_loads_until_the_footer_nears(open_page):
    p = open_page()
    assert requests(p, ".json") == 0            # no grid at page load (the still .webp is lazy and may load)
    assert requests(p, "js/skyline/") == 0      # nor the drawing modules: only js/skyline.js loads with the page
    to_footer(p); expect(p.locator(BAND)).to_have_attribute("data-state", "running")
    assert requests(p, "js/skyline/") == 5      # grid, scene, ripple, life, typing

def test_grid_choice_by_width(open_page):
    for w, cols in ((1920, "540"), (1280, "360"), (375, "160")):
        p = open_page(width=w, height=900); to_footer(p)
        expect(p.locator(BAND)).to_have_attribute("data-grid", cols)

def test_fast_scroll_past_footer_no_errors_no_shift(open_page):  # Review Focus 1
    p = open_page(); errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("console", lambda m: m.type == "error" and errors.append(m.text))
    h0 = p.locator(BAND).bounding_box()["height"]
    to_footer(p); p.evaluate("window.scrollTo({top: 0, behavior: 'instant'})"); to_footer(p)
    expect(p.locator(BAND)).to_have_attribute("data-state", "running")
    assert errors == []
    assert abs(p.locator(BAND).bounding_box()["height"] - h0) < 1
    assert abs(p.locator(BAND).bounding_box()["width"] / h0 - 2000 / 909) < 0.02

SUM = "() => { const c = document.querySelector('.footer-band__art'); let t = 0; for (const v of c.getContext('2d').getImageData(0, 0, c.width, c.height).data) t += v; return t; }"

def test_theme_switch_recolours_without_refetch(open_page):     # Review Focus 3
    p = open_page(); to_footer(p); expect(p.locator(BAND)).to_have_attribute("data-state", "running")
    n = requests(p, ".json"); night = p.evaluate(SUM); p.click("#theme-toggle")
    p.wait_for_function("window.__skylineDraws === 2")           # the sunset scene is drawn after the click, not inside it
    p.wait_for_timeout(200)
    assert requests(p, ".json") == n and p.evaluate("window.__skylineLoops") == 1
    assert abs(p.evaluate(SUM) - night) / night > 0.2            # the canvas really changed colour
    assert p.get_attribute(".footer-band__still", "src").endswith("skyline-sunset.webp")

def test_second_toggle_back_swaps_a_cached_scene(open_page):
    p = open_page(); to_footer(p); expect(p.locator(BAND)).to_have_attribute("data-state", "running")
    p.click("#theme-toggle"); p.wait_for_function("window.__skylineDraws === 2")
    p.click("#theme-toggle"); p.wait_for_timeout(500)
    assert p.evaluate("window.__skylineDraws") == 2              # night came from the cache
    assert p.evaluate("window.__skylineLoops") == 1

def test_theme_click_off_screen_causes_no_long_task_and_repaints_on_return(open_page):
    p = open_page(); to_footer(p); expect(p.locator(BAND)).to_have_attribute("data-state", "running")
    p.evaluate("window.scrollTo({top: 0, behavior: 'instant'})"); expect(p.locator(BAND)).to_have_attribute("data-state", "paused")
    p.evaluate("window.__lt = []; window.__obs = new PerformanceObserver((l) => window.__lt.push(...l.getEntries().map((e) => e.duration))); window.__obs.observe({type: 'longtask'})")
    p.click("#theme-toggle"); p.wait_for_timeout(600)
    p.evaluate("window.__lt.push(...window.__obs.takeRecords().map((e) => e.duration))")
    assert p.evaluate("window.__lt") == []
    assert p.evaluate("window.__skylineDraws") == 1              # nothing redrawn while paused
    to_footer(p); expect(p.locator(BAND)).to_have_attribute("data-state", "running")
    assert p.evaluate("window.__skylineDraws") == 2              # drawn on resume

def test_resize_across_boundary_switches_grid_once(open_page):  # Review Focus 2
    p = open_page(width=1920, height=900); to_footer(p); expect(p.locator(BAND)).to_have_attribute("data-grid", "540")
    p.set_viewport_size({"width": 1280, "height": 900}); expect(p.locator(BAND)).to_have_attribute("data-grid", "360")
    assert p.evaluate("window.__skylineLoops") == 1

def test_reduced_motion_draws_once(open_page):
    p = open_page(reduced_motion="reduce"); to_footer(p)
    expect(p.locator(BAND)).to_have_attribute("data-state", "ready")
    assert p.evaluate("window.__skylineLoops") == 0

def test_no_js_shows_the_still(open_page):
    p = open_page(js=False); to_footer(p)
    expect(p.locator(".footer-band__still")).to_be_visible()
    p.wait_for_function("document.querySelector('.footer-band__still').naturalWidth > 0")   # the image really loaded

def test_load_or_draw_failure_keeps_the_still(open_page):
    p = open_page(); p.route("**/assets/ascii/*.json", lambda r: r.abort())
    q = open_page(init_script="HTMLCanvasElement.prototype.getContext = () => { throw new Error('no canvas'); }")
    for page in (p, q):
        to_footer(page); page.wait_for_timeout(1000)
        expect(page.locator(".footer-band__still")).to_be_visible()
        expect(page.locator(BAND)).to_have_attribute("data-state", "still")

def test_failed_module_import_keeps_the_still_and_warns(open_page):
    p = open_page(); warnings = []
    p.on("console", lambda m: m.type == "warning" and warnings.append(m.text))
    p.route("**/js/skyline/*.js", lambda r: r.abort())
    to_footer(p); p.wait_for_timeout(1000)
    expect(p.locator(".footer-band__still")).to_be_visible()
    expect(p.locator(BAND)).to_have_attribute("data-state", "still")
    assert any("Skyline" in w for w in warnings)

def test_resize_at_the_same_width_retries_after_a_failed_fetch(open_page):
    p = open_page(width=1920, height=900); p.route("**/assets/ascii/*.json", lambda r: r.abort())
    to_footer(p); expect(p.locator(BAND)).to_have_attribute("data-state", "still")
    p.unroute("**/assets/ascii/*.json")
    p.set_viewport_size({"width": 1800, "height": 900})          # still the 540 grid
    expect(p.locator(BAND)).to_have_attribute("data-state", "running"); expect(p.locator(BAND)).to_have_attribute("data-grid", "540")

def test_resize_that_leaves_the_band_size_alone_does_not_redraw(open_page):
    p = open_page(width=1280, height=900); to_footer(p); expect(p.locator(BAND)).to_have_attribute("data-state", "running")
    p.set_viewport_size({"width": 1280, "height": 700}); p.wait_for_timeout(500)
    assert p.evaluate("window.__skylineDraws") == 1
    p.set_viewport_size({"width": 1200, "height": 700}); p.wait_for_function("window.__skylineDraws === 2")

def test_resize_while_the_grid_is_loading_is_honoured(open_page):
    p = open_page(width=1920, height=900)
    def slow(route): p.wait_for_timeout(800); route.continue_()
    p.route("**/assets/ascii/skyline-540.json", slow)
    to_footer(p); expect(p.locator(BAND)).to_have_attribute("data-state", "loading")
    p.set_viewport_size({"width": 1280, "height": 900})
    expect(p.locator(BAND)).to_have_attribute("data-grid", "360")
    expect(p.locator(BAND)).to_have_attribute("data-state", "running")
    assert p.evaluate("window.__skylineLoops") == 1
    p.unroute_all(behavior="ignoreErrors")   # the superseded 540 fetch is still held by `slow` when the test ends


CHANGE = """([x, y, w = 80, h = 60]) => { const c = document.querySelector('.footer-band__art'), r = c.getBoundingClientRect(), s = c.width / r.width;
  return Array.from(c.getContext('2d').getImageData(Math.round((x - r.left) * s - w / 2), Math.round((y - r.top) * s - h / 2), w, h).data); }"""
def avg_diff(a, b): return sum(abs(x - y) for x, y in zip(a, b)) / len(a)

def test_pointer_makes_a_visible_ripple_in_both_themes(open_page):
    for theme_clicks in (0, 1):
        p = open_page(width=1280, height=900); to_footer(p); expect(p.locator(BAND)).to_have_attribute("data-state", "running")
        for _ in range(theme_clicks): p.click("#theme-toggle"); p.wait_for_timeout(300)
        b = p.locator(".footer-band__art").bounding_box(); x, y = b["x"] + b["width"] / 2, b["y"] + b["height"] * 0.4
        before = p.evaluate(CHANGE, [x, y])
        peak = 0                                                           # the wave passes and fades, so take the peak while the pointer sweeps
        for k in range(25):
            p.mouse.move(x - 120 + k * 10, y); p.wait_for_timeout(16)
            peak = max(peak, avg_diff(before, p.evaluate(CHANGE, [x, y])))
        assert peak > 5

# Records every composite mode set on the visible band canvas.
BLEND_SPY = """(() => { const d = Object.getOwnPropertyDescriptor(CanvasRenderingContext2D.prototype, 'globalCompositeOperation');
  window.__ops = new Set();
  Object.defineProperty(CanvasRenderingContext2D.prototype, 'globalCompositeOperation', { configurable: true,
    get() { return d.get.call(this); },
    set(v) { if (this.canvas.classList && this.canvas.classList.contains('footer-band__art')) window.__ops.add(v); d.set.call(this, v); } }); })()"""

def test_ripple_frames_use_only_cheap_gpu_blends_in_both_themes(open_page):
    """Blend modes that read back what's on screen (color-dodge, multiply) made each ripple frame wait on the GPU:
    about 120 fps instead of 240 on a 240 Hz laptop, and 13 fps at worst. Frames may only use plain blends."""
    for theme_clicks in (0, 1):
        p = open_page(width=1280, height=900, init_script=BLEND_SPY); to_footer(p); expect(p.locator(BAND)).to_have_attribute("data-state", "running")
        for _ in range(theme_clicks): p.click("#theme-toggle"); p.wait_for_function("window.__skylineDraws === 2")
        b = p.locator(".footer-band__art").bounding_box(); x, y = b["x"] + b["width"] / 2, b["y"] + b["height"] * 0.4
        before = p.evaluate(CHANGE, [x, y]); peak = 0
        for k in range(25):
            p.mouse.move(x - 120 + k * 10, y); p.wait_for_timeout(16)
            peak = max(peak, avg_diff(before, p.evaluate(CHANGE, [x, y])))
        assert peak > 5                                                    # the ripple did draw
        ops = set(p.evaluate("[...window.__ops]"))
        assert ops <= {"source-over", "lighter", "copy"}, (theme_clicks, ops)

def band_centre(p):
    b = p.locator(".footer-band__art").bounding_box(); return [b["x"] + b["width"] / 2, b["y"] + b["height"] / 2]

def test_phone_swipe_scrolls_and_tap_ripples(open_page):            # Review Focus 4
    p = open_page(width=375, height=812, mobile=True); to_footer(p)
    expect(p.locator(BAND)).to_have_attribute("data-state", "running")
    x, y = band_centre(p); y0 = p.evaluate("scrollY")
    cdp = p.context.new_cdp_session(p)                                                   # a finger drags down over the band
    cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y}]})
    for k in range(1, 11): cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x, "y": y + k * 30}]})
    cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    p.wait_for_timeout(300)
    assert p.evaluate("scrollY") < y0 - 100                                              # ...and the page scrolls up
    assert p.evaluate("getComputedStyle(document.querySelector('.footer-band')).touchAction") == "pan-y pinch-zoom"
    to_footer(p); c = band_centre(p); before = p.evaluate(CHANGE, c)
    p.touchscreen.tap(*c); p.wait_for_timeout(200)
    assert avg_diff(before, p.evaluate(CHANGE, c)) > 5


def test_loop_pauses_off_screen_and_when_hidden(open_page):     # Review Focus 5
    p = open_page(); to_footer(p); expect(p.locator(BAND)).to_have_attribute("data-state", "running")
    p.evaluate("window.scrollTo({top: 0, behavior: 'instant'})"); expect(p.locator(BAND)).to_have_attribute("data-state", "paused")
    assert p.evaluate("window.__skylineLoops") == 0
    to_footer(p); expect(p.locator(BAND)).to_have_attribute("data-state", "running")
    assert p.evaluate("window.__skylineLoops") == 1
    hide = lambda v: p.evaluate("(v) => { Object.defineProperty(document, 'visibilityState', {configurable: true, get: () => v}); document.dispatchEvent(new Event('visibilitychange')); }", v)
    hide("hidden"); expect(p.locator(BAND)).to_have_attribute("data-state", "paused")
    assert p.evaluate("window.__skylineLoops") == 0
    hide("visible"); expect(p.locator(BAND)).to_have_attribute("data-state", "running")
    assert p.evaluate("window.__skylineLoops") == 1

def grid360(): return json.loads((Path(__file__).parent.parent / "assets/ascii/skyline-360.json").read_text())

def run_centre(d, part, y_from, y_to, varied=False):
    """(col, row) of the centre of the first run of `part` 3+ cells long in rows y_from..y_to-1, on a visible character.
    varied: the centre and its two neighbours are three different characters, so a sideways slide changes what's there
    (a slid run of `_______` looks the same)."""
    parts, want, cols, ch = base64.b64decode(d["parts"]), d["partNames"].index(part), d["cols"], d["chars"]
    for y in range(y_from, y_to):
        x = 0
        while x < cols:
            if parts[y * cols + x] != want: x += 1; continue
            e = x
            while e < cols and parts[y * cols + e] == want: e += 1
            i = y * cols + (x + e) // 2
            if e - x >= 3 and ch[i] != " " and (not varied or len({ch[i - 1], ch[i], ch[i + 1]}) == 3): return (x + e) // 2, y
            x = e
    return None

def edge_beside_river(d, y_from, y_to):
    """(col, row) of the first non-river cell, in rows y_from..y_to-1, whose left neighbour is a visible river character."""
    parts, river, cols, ch = base64.b64decode(d["parts"]), d["partNames"].index("river"), d["cols"], d["chars"]
    for y in range(y_from, y_to):
        for x in range(1, cols):
            i = y * cols + x
            if parts[i] != river and parts[i - 1] == river and ch[i - 1] != " ": return x, y
    return None

def test_only_river_characters_shimmer_in_both_themes(open_page):
    d = grid360(); wr, rows, cols = d["waterRow"], d["rows"], d["cols"]
    still = [run_centre(d, "boat", wr, rows), run_centre(d, "bridge", wr, rows) or run_centre(d, "tree", wr, rows)]   # standing on the water
    edge = edge_beside_river(d, wr, rows)                                                                             # where a sliding river glyph would land first
    moving = [run_centre(d, "river", 0, wr, varied=True), run_centre(d, "river", wr, rows, varied=True)]              # behind the bridge, and in front
    assert None not in still + moving + [edge]
    for theme_clicks in (0, 1):
        p = open_page(); to_footer(p); expect(p.locator(BAND)).to_have_attribute("data-state", "running")
        for _ in range(theme_clicks): p.click("#theme-toggle"); p.wait_for_function("window.__skylineDraws === 2")
        b = p.locator(".footer-band__art").bounding_box()
        box = lambda c, at=0.5, w=4: [b["x"] + (c[0] + at) / cols * b["width"], b["y"] + (c[1] + 0.5) / rows * b["height"], w, 4]
        samples = [box(c) for c in still] + [box(edge, 0.55, 2)]   # the edge box sits just inside the cell, on the river's side
        s0, m0, drift = [p.evaluate(CHANGE, s) for s in samples], [p.evaluate(CHANGE, box(c)) for c in moving], [0, 0]
        for _ in range(8):
            p.wait_for_timeout(500)
            for s, a in zip(samples, s0): assert avg_diff(a, p.evaluate(CHANGE, s)) < 0.5, (theme_clicks, s)
            drift = [max(dv, avg_diff(a, p.evaluate(CHANGE, box(c)))) for dv, c, a in zip(drift, moving, m0)]
        assert min(drift) > 2, (theme_clicks, drift)

def test_sunset_buildings_do_not_flicker(open_page):
    p = open_page(); p.click("#theme-toggle"); to_footer(p); expect(p.locator(BAND)).to_have_attribute("data-state", "running")
    b = p.locator(".footer-band__art").bounding_box()
    bld = [b["x"] + b["width"] * 0.5, b["y"] + b["height"] * 0.55]                  # mid-skyline buildings
    a = p.evaluate(CHANGE, bld)
    for _ in range(8): p.wait_for_timeout(500)
    assert avg_diff(a, p.evaluate(CHANGE, bld)) < 0.5

def test_night_has_stars_and_birds(open_page):
    p = open_page(init_script="Math.random = (() => { let s = 7; return () => (s = (s * 16807) % 2147483647) / 2147483647; })()")
    to_footer(p); expect(p.locator(BAND)).to_have_attribute("data-state", "running")
    p.wait_for_function("window.__skylineLife && window.__skylineLife().flocksSeen >= 1", timeout=20000)
    assert p.evaluate("window.__skylineLife().stars") > 0


# ---------- The typed message ----------

TYPING = "() => window.__skylineTyping ? window.__skylineTyping() : null"
TYPED_ALL = "() => { const s = window.__skylineTyping && window.__skylineTyping(); return !!s && s.typed === s.total; }"

def line_box(p, d, line, below=0):
    """[x, y, w, h] for CHANGE: the middle 80 % of a typed line's letters (or the same box `below` rows lower)."""
    t, cols, rows = d["text"], d["cols"], d["rows"]
    L, last = t["lines"][line], max(x for k, x in t["stops"] if k == line)
    b = p.locator(".footer-band__art").bounding_box()
    x = b["x"] + (L["x0"] + last) / 2 / cols * b["width"]
    y = b["y"] + ((L["row0"] + L["row1"] + 1) / 2 + below) / rows * b["height"]
    return [x, y, round((last - L["x0"]) / cols * b["width"] * 0.8), max(2, round((L["row1"] - L["row0"]) / rows * b["height"] * 0.6))]

def brightness(px): return sum(px[i] + px[i + 1] + px[i + 2] for i in range(0, len(px), 4)) / (len(px) / 4 * 3)

def test_message_types_out_with_a_cursor(open_page):
    d = grid360(); p = open_page(); to_footer(p); expect(p.locator(BAND)).to_have_attribute("data-state", "running")
    s = p.evaluate(TYPING); assert s["typed"] == 0 and s["total"] == 24
    box = line_box(p, d, 0); before = p.evaluate(CHANGE, box)
    p.wait_for_function(TYPED_ALL, timeout=5000)
    assert brightness(p.evaluate(CHANGE, box)) - brightness(before) > 20   # sky, then letters
    seen = set()
    for _ in range(16): p.wait_for_timeout(100); seen.add(p.evaluate(TYPING)["cursor"])
    assert seen == {True, False}                                            # the cursor blinks once it's done

def test_typing_replays_each_visit(open_page):
    p = open_page(); to_footer(p); expect(p.locator(BAND)).to_have_attribute("data-state", "running")
    p.wait_for_function(TYPED_ALL, timeout=5000)
    p.evaluate("window.scrollTo({top: 0, behavior: 'instant'})"); expect(p.locator(BAND)).to_have_attribute("data-state", "paused")
    to_footer(p); expect(p.locator(BAND)).to_have_attribute("data-state", "running"); p.wait_for_timeout(100)
    assert p.evaluate(TYPING)["typed"] < 24
    p.wait_for_function(TYPED_ALL, timeout=5000)

def test_theme_switch_mid_typing_keeps_typing(open_page):
    p = open_page(); errors = []; p.on("pageerror", lambda e: errors.append(str(e)))
    to_footer(p); expect(p.locator(BAND)).to_have_attribute("data-state", "running")
    p.wait_for_timeout(800); p.click("#theme-toggle")
    p.wait_for_function(TYPED_ALL, timeout=5000)
    assert not errors

def test_new_grid_after_typing_stays_typed(open_page):
    p = open_page(width=1280, height=1400)
    p.evaluate("window.scrollTo({top: document.body.scrollHeight, behavior: 'instant'})")
    expect(p.locator(BAND)).to_have_attribute("data-state", "running"); p.wait_for_function(TYPED_ALL, timeout=5000)
    p.set_viewport_size({"width": 1050, "height": 1400}); expect(p.locator(BAND)).to_have_attribute("data-grid", "240")
    assert p.get_attribute(BAND, "data-state") == "running"   # still on screen: the same visit
    p.wait_for_timeout(100)
    assert p.evaluate(TYPED_ALL)

def test_reduced_motion_shows_the_whole_message(open_page):
    d = grid360(); p = open_page(reduced_motion="reduce"); to_footer(p)
    expect(p.locator(BAND)).to_have_attribute("data-state", "ready")
    letters, sky = p.evaluate(CHANGE, line_box(p, d, 0)), p.evaluate(CHANGE, line_box(p, d, 1, below=6))
    assert brightness(letters) - brightness(sky) > 20
    assert p.evaluate(TYPING) is None

def test_leaving_the_footer_leaves_the_sky_empty_for_the_return(open_page):
    # The canvas keeps its last frame while the loop is paused; a fast return must not flash the old message.
    d = grid360(); p = open_page(); to_footer(p); expect(p.locator(BAND)).to_have_attribute("data-state", "running")
    p.wait_for_function(TYPED_ALL, timeout=5000)
    typed = p.evaluate(CHANGE, line_box(p, d, 0))
    p.evaluate("window.scrollTo({top: 0, behavior: 'instant'})"); expect(p.locator(BAND)).to_have_attribute("data-state", "paused")
    left = p.evaluate(CHANGE, line_box(p, d, 0))   # the box again: the canvas has moved with the scroll
    assert brightness(left) > 0 and brightness(typed) - brightness(left) > 20

# The theme wipe: the new page grows out of the toggle as a circle (js/theme.js).
WIPE_RUNNING = """() => document.documentElement.getAnimations({subtree: true}).some((a) =>
    a.effect?.pseudoElement === '::view-transition-new(root)' && a.effect.getKeyframes().some((k) => k.clipPath))"""

def test_skyline_wipes_with_the_page_from_the_first_switch(open_page):
    # The new page the circle uncovers already shows the other scene in its first frame, on the first
    # switch too (where that scene has to be drawn), so the art wipes over rather than jumping later.
    p = open_page(); to_footer(p); expect(p.locator(BAND)).to_have_attribute("data-state", "running")
    p.wait_for_timeout(300)
    for n in (1, 2):
        before = p.evaluate(SUM)
        p.click("#theme-toggle")
        first = p.wait_for_function(f"(() => ({WIPE_RUNNING})() && ({SUM})())()").json_value()
        p.wait_for_function("!document.documentElement.matches(':active-view-transition')")
        p.wait_for_timeout(100)
        after = p.evaluate(SUM)
        assert abs(first - after) < abs(first - before), (n, before, first, after)
