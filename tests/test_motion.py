"""Task 5: mask reveals, the timeline line and the skyline."""
import re

from playwright.sync_api import expect

from helpers import is_readable

UNREVEALED = "[data-reveal]:not(.is-revealed)"
# Every drawn stroke is solid: no dash pattern left over from the draw.
STROKES_DRAWN = """() => [...document.querySelectorAll('[data-reveal="draw"] path')]
    .every(p => getComputedStyle(p).strokeDasharray === 'none')"""


def test_reduced_motion_shows_everything_now(open_page):   # Review Focus 2
    p = open_page(reduced_motion="reduce")
    n = p.locator('[data-reveal]:not([data-reveal="draw"])').count()
    assert n > 0
    for i in range(n):
        assert is_readable(p, f':nth-match([data-reveal]:not([data-reveal="draw"]), {i + 1})')
    assert p.evaluate(STROKES_DRAWN)
    assert p.evaluate("document.getAnimations().length") == 0


def test_reveal_plays_once(open_page):
    p = open_page()
    h2 = "#experience h2"
    assert not is_readable(p, h2)   # waits behind its mask until it scrolls into view
    p.locator(h2).scroll_into_view_if_needed(); p.wait_for_timeout(800)
    p.evaluate("window.scrollTo(0,0)"); p.wait_for_timeout(300)
    assert "is-revealed" in p.get_attribute(h2, "class")
    p.locator(h2).scroll_into_view_if_needed(); p.wait_for_timeout(100)
    assert p.eval_on_selector(h2, "e => e.getAnimations().length") == 0   # no replay
    assert is_readable(p, h2)


def test_intro_reveal_done_within_400ms(open_page):        # Doherty
    p = open_page()
    end = p.eval_on_selector(".intro h1",
        "e => Math.max(0, ...e.getAnimations({subtree: true}).map(a => a.effect.getComputedTiming().endTime))")
    assert end <= 400
    # It really plays on load (no scroll needed), with no delay.
    name, duration, delay = p.eval_on_selector(".intro h1", """e => {
        const s = getComputedStyle(e);
        return [s.animationName, parseFloat(s.animationDuration), parseFloat(s.animationDelay)];
    }""")
    assert name != "none" and 0 < duration <= 0.4 and delay == 0


def test_missing_observer_does_not_hide_content(open_page):  # Review Focus 1
    p = open_page(init_script="window.IntersectionObserver = undefined")
    assert is_readable(p, "#experience h2")
    expect(p.locator(UNREVEALED)).to_have_count(0)
    assert p.evaluate(STROKES_DRAWN)


def test_failed_script_does_not_hide_content(open_page):     # Review Focus 1
    p = open_page()
    p.route("**/js/main.js", lambda route: route.abort())
    p.reload()
    # The page falls back to its no-JS form, where nothing waits for a reveal.
    expect(p.locator("html")).to_have_class(re.compile(r"\bno-js\b"))
    assert is_readable(p, "#experience h2")
    assert p.evaluate(STROKES_DRAWN)
