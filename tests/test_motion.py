"""Task 5: mask reveals and the timeline line."""
import re

import pytest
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


def go(p, sel):
    p.evaluate("sel => document.querySelector(sel).scrollIntoView({block: 'start', behavior: 'instant'})", sel)


def animations(p, sel):
    return p.eval_on_selector(sel, "e => e.getAnimations().length")


def test_reveal_replays_on_each_visit(open_page):
    p = open_page()
    h2 = "#experience h2"
    assert not is_readable(p, h2)   # waits behind its mask until it scrolls into view
    go(p, "#experience"); p.wait_for_timeout(800)
    assert is_readable(p, h2)
    go(p, "#top"); p.wait_for_timeout(300)
    assert "is-revealed" not in p.get_attribute(h2, "class")   # reset while its section is away
    go(p, "#experience"); p.wait_for_timeout(100)
    assert animations(p, h2) == 1   # ...so the next visit plays it again


def test_cover_replays_when_you_come_back(open_page):
    p = open_page(); p.wait_for_timeout(500)
    go(p, "#projects"); p.wait_for_timeout(300)
    assert "is-revealed" not in p.get_attribute(".intro__title", "class")
    go(p, "#top"); p.wait_for_timeout(100)
    assert animations(p, ".intro__title") == 1


def test_landing_on_a_link_reveals_that_section(open_page):
    p = open_page("/#about"); p.wait_for_timeout(300)
    p.wait_for_function("document.getAnimations().every(a => a.playState !== 'running')")
    assert is_readable(p, "#about h2") and is_readable(p, ".about__photo")
    assert "is-revealed" not in p.get_attribute(".intro__title", "class")
    go(p, "#top"); p.wait_for_timeout(100)
    assert animations(p, ".intro__title") == 1


TOP = "sel => document.querySelector(sel).getBoundingClientRect().top + scrollY"


def test_the_photos_no_longer_take_turns(open_page):
    # Two different photos now: the cover's stays while the cover is on screen, and About's shows
    # as soon as it's in view, even with the cover still showing.
    p = open_page(width=1710, height=960); p.wait_for_timeout(500)
    p.evaluate("scrollTo({top: 480, behavior: 'instant'})"); p.wait_for_timeout(400)
    assert "is-revealed" in p.get_attribute(".intro__photo", "class")
    photo_top = p.evaluate(TOP, ".about__photo")
    photo_h = p.evaluate("document.querySelector('.about__photo').offsetHeight")
    y = round(photo_top - 960 + 0.5 * photo_h)   # half of About's photo in view
    p.evaluate("y => scrollTo({top: y, behavior: 'instant'})", y); p.wait_for_timeout(100)
    assert "is-revealed" in p.get_attribute(".about__photo", "class")
    cover_bottom = p.evaluate("document.querySelector('.intro__photo').getBoundingClientRect().bottom")
    if cover_bottom > 0:
        assert "is-revealed" in p.get_attribute(".intro__photo", "class")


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


# The experience path waits until nearly all of it is on screen, then draws slowly enough to see.
LINE = ".timeline__line"
# Scroll so the line's top sits `top` (a share of the screen) below the screen's top edge.
PUT_LINE_TOP_AT = """top => { const l = document.querySelector('.timeline__line');
  const y = l.getBoundingClientRect().top + scrollY - top * innerHeight;
  scrollTo({top: y, behavior: 'instant'}); }"""
# Scroll so `share` of the line is on screen, its top still in view.
PUT_LINE_IN_VIEW = """share => { const l = document.querySelector('.timeline__line');
  const r = l.getBoundingClientRect();
  scrollTo({top: r.top + scrollY + share * r.height - innerHeight, behavior: 'instant'}); }"""


def revealed(p, sel):
    return "is-revealed" in (p.get_attribute(sel, "class") or "")


@pytest.mark.parametrize("width,height", [(1280, 800), (390, 844)])
def test_path_waits_until_nearly_all_of_it_is_on_screen(open_page, width, height):
    p = open_page(width=width, height=height)
    p.evaluate(PUT_LINE_IN_VIEW, 0.5); p.wait_for_timeout(200)
    assert not revealed(p, LINE)   # half the path in view: not yet
    p.evaluate(PUT_LINE_IN_VIEW, 0.85); p.wait_for_timeout(200)
    assert not revealed(p, LINE)
    p.evaluate(PUT_LINE_IN_VIEW, 0.95); p.wait_for_timeout(200)
    assert revealed(p, LINE)


def test_path_taller_than_the_screen_waits_until_it_fills_most_of_it(open_page):
    p = open_page(width=375, height=667)   # here the path is taller than the screen
    assert p.evaluate("document.querySelector('.timeline__line').getBoundingClientRect().height") > 667
    p.evaluate(PUT_LINE_TOP_AT, 0.5); p.wait_for_timeout(200)
    assert not revealed(p, LINE)   # fills half the screen
    p.evaluate(PUT_LINE_TOP_AT, 0.05); p.wait_for_timeout(200)
    assert revealed(p, LINE)   # fills 95% of it


def test_path_draws_slowly_enough_to_notice(open_page):
    p = open_page()
    p.evaluate(PUT_LINE_IN_VIEW, 1); p.wait_for_timeout(200)
    assert revealed(p, LINE)
    durations = p.eval_on_selector(LINE, """e => e.getAnimations({subtree: true})
        .map(a => a.effect.getComputedTiming().duration)""")
    assert durations and all(1500 <= d <= 2500 for d in durations), durations
