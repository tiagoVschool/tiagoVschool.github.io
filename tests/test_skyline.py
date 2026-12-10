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
