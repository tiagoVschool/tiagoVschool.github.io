from playwright.sync_api import expect
BAND = ".footer-band"
def to_footer(p): p.evaluate("document.querySelector('.footer-band').scrollIntoView({block:'center', behavior:'instant'})")
def requests(p, part): return p.evaluate(f"performance.getEntriesByType('resource').filter(r => r.name.includes('{part}')).length")

def test_nothing_loads_until_the_footer_nears(open_page):
    p = open_page()
    assert requests(p, ".json") == 0            # no grid at page load (the still .webp is lazy and may load)
    to_footer(p); expect(p.locator(BAND)).to_have_attribute("data-state", "running")

def test_grid_choice_by_width(open_page):
    for w, cols in ((1920, "320"), (1280, "240"), (375, "160")):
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

def test_theme_switch_recolours_without_refetch(open_page):     # Review Focus 3
    p = open_page(); to_footer(p); expect(p.locator(BAND)).to_have_attribute("data-state", "running")
    n = requests(p, ".json"); p.click("#theme-toggle"); p.wait_for_timeout(300)
    assert requests(p, ".json") == n and p.evaluate("window.__skylineLoops") == 1

def test_resize_across_boundary_switches_grid_once(open_page):  # Review Focus 2
    p = open_page(width=1920, height=900); to_footer(p); expect(p.locator(BAND)).to_have_attribute("data-grid", "320")
    p.set_viewport_size({"width": 1280, "height": 900}); expect(p.locator(BAND)).to_have_attribute("data-grid", "240")
    assert p.evaluate("window.__skylineLoops") == 1

def test_reduced_motion_draws_once(open_page):
    p = open_page(reduced_motion="reduce"); to_footer(p)
    expect(p.locator(BAND)).to_have_attribute("data-state", "ready")
    assert p.evaluate("window.__skylineLoops") == 0

def test_no_js_shows_the_still(open_page):
    p = open_page(js=False); to_footer(p)
    expect(p.locator(".footer-band__still")).to_be_visible()

def test_load_or_draw_failure_keeps_the_still(open_page):
    p = open_page(); p.route("**/assets/ascii/*.json", lambda r: r.abort())
    q = open_page(init_script="HTMLCanvasElement.prototype.getContext = () => { throw new Error('no canvas'); }")
    for page in (p, q):
        to_footer(page); page.wait_for_timeout(1000)
        expect(page.locator(".footer-band__still")).to_be_visible()
        expect(page.locator(BAND)).to_have_attribute("data-state", "still")

def test_resize_while_the_grid_is_loading_is_honoured(open_page):
    p = open_page(width=1920, height=900)
    def slow(route): p.wait_for_timeout(800); route.continue_()
    p.route("**/assets/ascii/skyline-320.json", slow)
    to_footer(p); expect(p.locator(BAND)).to_have_attribute("data-state", "loading")
    p.set_viewport_size({"width": 1280, "height": 900})
    expect(p.locator(BAND)).to_have_attribute("data-grid", "240")
    expect(p.locator(BAND)).to_have_attribute("data-state", "running")
    assert p.evaluate("window.__skylineLoops") == 1
    p.unroute_all(behavior="ignoreErrors")   # the superseded 320 fetch is still held by `slow` when the test ends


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
    to_footer(p); c = band_centre(p); before = p.evaluate(CHANGE, c)
    p.touchscreen.tap(*c); p.wait_for_timeout(200)
    assert avg_diff(before, p.evaluate(CHANGE, c)) > 5


def test_loop_pauses_off_screen_and_when_hidden(open_page):     # Review Focus 5
    p = open_page(); to_footer(p); expect(p.locator(BAND)).to_have_attribute("data-state", "running")
    p.evaluate("window.scrollTo({top: 0, behavior: 'instant'})"); expect(p.locator(BAND)).to_have_attribute("data-state", "paused")
    assert p.evaluate("window.__skylineLoops") == 0
    to_footer(p); expect(p.locator(BAND)).to_have_attribute("data-state", "running")
    assert p.evaluate("window.__skylineLoops") == 1

def test_sunset_buildings_do_not_flicker_and_boats_hold_still(open_page):
    p = open_page(); p.click("#theme-toggle"); to_footer(p); expect(p.locator(BAND)).to_have_attribute("data-state", "running")
    b = p.locator(".footer-band__art").bounding_box()
    bld = [b["x"] + b["width"] * 0.5, b["y"] + b["height"] * 0.55]                  # mid-skyline buildings
    sail = [b["x"] + b["width"] * 505 / 2000, b["y"] + b["height"] * (900 - 130) / 909, 2, 2]   # inside the big sail (Task 1 test)
    a, s0 = p.evaluate(CHANGE, bld), p.evaluate(CHANGE, sail); p.wait_for_timeout(4000)
    assert avg_diff(a, p.evaluate(CHANGE, bld)) < 0.5
    assert avg_diff(s0, p.evaluate(CHANGE, sail)) < 0.5

def test_night_has_stars_and_birds(open_page):
    p = open_page(init_script="Math.random = (() => { let s = 7; return () => (s = (s * 16807) % 2147483647) / 2147483647; })()")
    to_footer(p); expect(p.locator(BAND)).to_have_attribute("data-state", "running")
    p.wait_for_timeout(15000)
    assert p.evaluate("window.__skylineLife && window.__skylineLife().flocksSeen") >= 1
    assert p.evaluate("window.__skylineLife().stars") > 0
