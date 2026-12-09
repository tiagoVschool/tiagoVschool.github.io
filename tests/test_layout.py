"""Task 2: layout, pill nav and responsive behavior."""
import pytest
from playwright.sync_api import expect

PHONE = {"width": 375, "height": 812}

# base.css sets scroll-behavior: smooth, so jump instantly to measure the end state.
SCROLL_TO_END = "window.scrollTo({top: document.body.scrollHeight, behavior: 'instant'})"

# Inline text links inside paragraphs carry data-inline and are exempt from 44 px.
TAP_TARGETS = "a:not([data-inline]):visible, button:visible"
TOO_SMALL = """els => els
    .map(e => [e, e.getBoundingClientRect()])
    .filter(([, r]) => r.width && (r.width < 44 || r.height < 44))
    .map(([e, r]) => `${e.outerHTML.slice(0, 60)} ${Math.round(r.width)}x${Math.round(r.height)}`)"""


def test_nav_top_on_desktop(open_page):
    box = open_page().locator("#nav").bounding_box()
    assert box["y"] < 40


def test_nav_stays_put_on_scroll(open_page):
    p = open_page()
    p.evaluate("window.scrollTo({top: 2000, behavior: 'instant'})")
    assert p.evaluate("window.scrollY") == 2000
    assert 0 <= p.locator("#nav").bounding_box()["y"] < 40


def test_nav_bottom_on_phone(open_page):
    p = open_page(**PHONE)
    box = p.locator("#nav").bounding_box()
    assert box["y"] + box["height"] > 812 - 40


def test_desktop_links_inline_and_menu_toggle_hidden(open_page):
    p = open_page()
    assert p.locator("#menu-toggle").is_hidden()
    nav = p.locator("#nav").bounding_box()
    for link in p.locator("#menu a").all():
        assert link.is_visible()
        box = link.bounding_box()
        assert nav["y"] <= box["y"] and box["y"] + box["height"] <= nav["y"] + nav["height"]


def test_phone_pill_collapsed_with_js(open_page):
    p = open_page(**PHONE)
    for sel in (".pill-nav__name", "#theme-toggle", "#menu-toggle"):
        assert p.locator(sel).is_visible(), sel
    for link in p.locator("#menu a").all():
        assert link.is_hidden()


def test_phone_no_js_links_wrap_inside_pill(open_page):
    p = open_page(js=False, **PHONE)
    assert p.locator("#menu-toggle").is_hidden()
    nav = p.locator("#nav").bounding_box()
    assert nav["x"] >= 0 and nav["x"] + nav["width"] <= 375
    for link in p.locator("#menu a").all():
        assert link.is_visible()
        box = link.bounding_box()
        assert nav["x"] <= box["x"] and box["x"] + box["width"] <= nav["x"] + nav["width"]
        assert nav["y"] <= box["y"] and box["y"] + box["height"] <= nav["y"] + nav["height"]


def test_tap_targets_44(open_page):
    for js in (True, False):
        for w in (1280, 375):
            p = open_page(width=w, height=812, js=js)
            assert p.eval_on_selector_all(TAP_TARGETS, TOO_SMALL) == [], (w, js)


def test_no_sideways_scroll_on_phone(open_page):   # Review Focus 3
    for js in (True, False):
        p = open_page(js=js, **PHONE)
        assert p.evaluate("document.documentElement.scrollWidth") <= 375, js


def test_footer_clear_of_bottom_nav(open_page):    # Review Focus 3
    for js in (True, False):
        p = open_page(js=js, **PHONE)
        p.evaluate(SCROLL_TO_END)
        last = p.locator("footer#contact .footer-legal").bounding_box()
        nav = p.locator("#nav").bounding_box()
        assert last["y"] + last["height"] <= nav["y"], js


def test_phone_project_row_swipes(open_page):
    p = open_page(**PHONE)
    row = p.locator("#projects .project-row")
    style = row.evaluate("""el => {
        const cs = getComputedStyle(el);
        return [cs.scrollSnapType, cs.overscrollBehaviorX,
                el.scrollWidth > el.clientWidth];
    }""")
    assert style == ["x mandatory", "contain", True]


def test_photos_are_grayscale(open_page):
    p = open_page()
    for sel in (".intro__photo", ".about__photo"):
        assert p.locator(sel).evaluate("el => getComputedStyle(el).filter") == "grayscale(1)", sel


def test_footer_band_spans_the_page(open_page):
    for size in ({"width": 1280, "height": 800}, PHONE):
        p = open_page(**size)
        box = p.locator(".footer-band").bounding_box()
        assert box["x"] == 0 and box["width"] == p.evaluate("document.documentElement.clientWidth")


# Where the timeline line passes each node: the one wave (or the phone rail) showing,
# its distance from each node's centre at that node's height, and where it ends.
TIMELINE_FIT = """() => {
  const items = [...document.querySelectorAll('.timeline__item')];
  const shown = [...document.querySelectorAll('.timeline__line > svg')].filter(s => {
    const cs = getComputedStyle(s);
    return cs.visibility === 'visible' && +cs.opacity > 0.5;
  });
  if (shown.length !== 1) return {entries: items.length, shown: shown.length};
  const path = shown[0].querySelector('path'), m = path.getScreenCTM(), len = path.getTotalLength();
  const pts = Array.from({length: 4001}, (_, i) => path.getPointAtLength(len * i / 4000).matrixTransform(m));
  const misses = items.map(e => {
    const r = e.getBoundingClientRect(), s = getComputedStyle(e, '::before');
    const x = r.left + e.clientLeft + parseFloat(s.left);
    const y = r.top + e.clientTop + parseFloat(s.top) + parseFloat(s.height) / 2;
    const at = pts.reduce((a, b) => Math.abs(b.y - y) < Math.abs(a.y - y) ? b : a);
    return Math.max(Math.abs(at.x - x), Math.abs(at.y - y));
  });
  return {entries: items.length, shown: 1, worst: Math.max(...misses),
          lineEnd: document.querySelector('.timeline__line').getBoundingClientRect().bottom,
          lastCardEnd: items.at(-1).getBoundingClientRect().bottom,
          timelineEnd: document.querySelector('.timeline').getBoundingClientRect().bottom};
}"""


# As shipped, one entry more (the next job) and one fewer: the line must still meet them all.
@pytest.mark.parametrize("width,change", [(1280, 0), (1280, 1), (1280, -1), (768, 1), (375, 1)])
def test_timeline_line_meets_every_node(open_page, width, change):
    p = open_page(width=width, height=800)
    n = p.locator(".timeline__item").count()
    if change > 0:
        p.evaluate("""() => { const ol = document.querySelector('.timeline');
                              ol.append(ol.firstElementChild.cloneNode(true)); }""")
    elif change < 0:
        p.evaluate("document.querySelector('.timeline__item:last-child').remove()")
    fit = p.evaluate(TIMELINE_FIT)
    assert fit["entries"] == n + change
    assert fit["shown"] == 1, (
        f"no timeline wave for {fit['entries']} entries: index.html carries one per count "
        "(2 to 8) and layout.css counts them; see the comment above .timeline__line")
    assert fit["worst"] <= 1, fit              # px from each node's centre
    assert fit["lineEnd"] <= fit["lastCardEnd"], fit
    assert fit["timelineEnd"] - fit["lastCardEnd"] <= 48, fit   # no tall empty gap below the last card


@pytest.mark.parametrize("width", [1280, 1024, 768])
def test_footer_columns_do_not_overflow(open_page, width):
    p = open_page(width=width)
    over = p.eval_on_selector_all(".footer-cols > *", """els => els
        .filter(e => e.scrollWidth > e.clientWidth + 1)
        .map(e => `${e.firstElementChild.textContent.trim()}: ${e.scrollWidth} > ${e.clientWidth}`)""")
    assert over == [], over


def test_skip_link_is_first_and_jumps_to_main(open_page):
    p = open_page()
    link = p.locator("a.skip-link")
    box = link.bounding_box()
    assert box["y"] + box["height"] <= 0, box   # off screen until focused
    p.keyboard.press("Tab")
    expect(link).to_be_focused()
    expect(link).to_have_text("Skip to content")
    box = link.bounding_box()
    assert box["y"] >= 0 and box["width"] >= 44 and box["height"] >= 44, box
    assert link.get_attribute("href") == "#main" and p.locator("main#main").count() == 1
    p.keyboard.press("Enter")
    p.keyboard.press("Tab")
    assert p.evaluate("document.querySelector('main').contains(document.activeElement)")
