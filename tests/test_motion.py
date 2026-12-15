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


# On screen and not hidden. A photo mid-wipe counts: its opacity is already 1.
SHOWN = """sel => { const e = document.querySelector(sel), r = e.getBoundingClientRect();
    return r.bottom > 0 && r.top < innerHeight && parseFloat(getComputedStyle(e).opacity) > 0; }"""
STEP = """async y => { scrollTo({top: y, behavior: 'instant'});
    for (let i = 0; i < 2; i++) await new Promise(requestAnimationFrame);
    await new Promise(r => setTimeout(r)); }"""


@pytest.mark.parametrize("w,h", [(1280, 800), (1710, 960)])
def test_the_two_photos_take_turns(open_page, w, h):
    p = open_page(width=w, height=h); p.wait_for_timeout(500)
    # Stand still at every point of the glide a snap would make.
    p.add_style_tag(content="html { scroll-snap-type: none !important }")
    about = round(p.evaluate("document.getElementById('about').getBoundingClientRect().top + scrollY"))
    down = list(range(0, about, 24)) + [about]
    for y in down + down[::-1]:
        p.evaluate(STEP, y)
        cover, own = p.evaluate(SHOWN, ".intro__photo"), p.evaluate(SHOWN, ".about__photo")
        assert not (cover and own), y
        if y == about: assert own, "About's photo shows once the cover has gone"
    assert p.evaluate(SHOWN, ".intro__photo"), "back on the cover, its photo shows again"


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
