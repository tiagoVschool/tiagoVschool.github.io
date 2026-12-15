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


@pytest.mark.parametrize("w,h,mobile", [(1280, 800, False), (1710, 960, False), (844, 390, True)])
def test_the_two_photos_take_turns(open_page, w, h, mobile):
    p = open_page(width=w, height=h, mobile=mobile); p.wait_for_timeout(500)
    about = round(p.evaluate("document.getElementById('about').getBoundingClientRect().top + scrollY"))
    down = list(range(0, about, 24)) + [about]
    for y in down + down[::-1]:
        p.evaluate(STEP, y)
        cover, own = p.evaluate(SHOWN, ".intro__photo"), p.evaluate(SHOWN, ".about__photo")
        assert not (cover and own), y
        if y == about: assert own, "About's photo shows once the cover has gone"
    p.wait_for_timeout(400)   # About's photo fades out (300 ms) before the cover's comes back
    assert p.evaluate(SHOWN, ".intro__photo"), "back on the cover, its photo shows again"


TOP = "sel => document.querySelector(sel).getBoundingClientRect().top + scrollY"
OPACITY = "sel => parseFloat(getComputedStyle(document.querySelector(sel)).opacity)"


def test_the_cover_photo_hands_over_early(open_page):
    # A fifth of a screen down, the cover photo fades out; About's photo then shows as soon
    # as enough of it is in view, well before the cover has scrolled away.
    p = open_page(width=1710, height=960); p.wait_for_timeout(500)
    p.evaluate("scrollTo({top: 240, behavior: 'instant'})"); p.wait_for_timeout(50)
    assert "is-revealed" not in p.get_attribute(".intro__photo", "class")
    assert animations(p, ".intro__photo") == 1   # fading, not blinking out
    p.wait_for_timeout(400)
    assert p.evaluate(OPACITY, ".intro__photo") == 0
    photo_top = p.evaluate(TOP, ".about__photo")
    photo_h = p.evaluate("document.querySelector('.about__photo').offsetHeight")
    y = round(photo_top - 960 + 0.5 * photo_h)   # half of About's photo in view
    assert y < p.evaluate("document.querySelector('.intro').offsetHeight") - 200   # the cover is still on screen
    p.evaluate("y => scrollTo({top: y, behavior: 'instant'})", y); p.wait_for_timeout(100)
    assert "is-revealed" in p.get_attribute(".about__photo", "class")
    p.evaluate("scrollTo({top: 0, behavior: 'instant'})"); p.wait_for_timeout(600)
    assert p.evaluate(OPACITY, ".intro__photo") == 1 and p.evaluate(OPACITY, ".about__photo") == 0


@pytest.mark.parametrize("w,h,mobile", [(1710, 960, False), (1280, 560, False), (844, 390, True)])
def test_the_cover_photo_keeps_its_turn_for_a_fifth_of_a_screen(open_page, w, h, mobile):
    # Measured in screens scrolled, so a cover taller than the screen (short windows, landscape
    # phones) still shows its photo at the top.
    p = open_page(width=w, height=h, mobile=mobile); p.wait_for_timeout(500)
    assert "is-revealed" in p.get_attribute(".intro__photo", "class")
    p.evaluate("y => scrollTo({top: y, behavior: 'instant'})", round(0.15 * h)); p.wait_for_timeout(100)
    assert "is-revealed" in p.get_attribute(".intro__photo", "class")
    p.evaluate("y => scrollTo({top: y, behavior: 'instant'})", round(0.25 * h)); p.wait_for_timeout(100)
    assert "is-revealed" not in p.get_attribute(".intro__photo", "class")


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
