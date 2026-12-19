import re

import pytest
from playwright.sync_api import expect

from helpers import is_readable


def test_default_dark_and_toggle_persists(open_page):
    p = open_page()
    assert p.get_attribute("html", "data-theme") == "dark"
    p.click("#theme-toggle")
    expect(p.locator("html")).to_have_attribute("data-theme", "light")
    p.reload()
    assert p.get_attribute("html", "data-theme") == "light"


def test_toggle_survives_blocked_storage(open_page):
    p = open_page(init_script="Object.defineProperty(window,'localStorage',{get(){throw new Error('blocked')}})")
    p.click("#theme-toggle")
    expect(p.locator("html")).to_have_attribute("data-theme", "light")


def test_theme_label_and_icon_crossfade(open_page):
    p = open_page()
    expect(p.locator("#theme-toggle")).to_have_attribute("aria-label", "Switch to light theme")
    op = "(s) => +getComputedStyle(document.querySelector(s)).opacity"
    assert p.evaluate(op, "#theme-toggle .icon-moon") > 0.9
    assert p.evaluate(op, "#theme-toggle .icon-sun") < 0.1
    p.click("#theme-toggle")
    expect(p.locator("#theme-toggle")).to_have_attribute("aria-label", "Switch to dark theme")
    p.wait_for_timeout(250)
    assert p.evaluate(op, "#theme-toggle .icon-sun") > 0.9
    assert p.evaluate(op, "#theme-toggle .icon-moon") < 0.1


def test_reduced_motion_is_instant(open_page):
    p = open_page(width=375, height=812, reduced_motion="reduce")
    d = p.evaluate("getComputedStyle(document.querySelector('#theme-toggle .icon-sun')).transitionDuration")
    assert d in ("0s", "0.001s")
    d = p.evaluate("getComputedStyle(document.querySelector('#nav')).transitionDuration")
    assert d in ("0s", "0.001s")


def test_menu_open_escape_closes(open_page):
    p = open_page(width=375, height=812)
    p.click("#menu-toggle")
    expect(p.locator("#menu-toggle")).to_have_attribute("aria-expanded", "true")
    p.keyboard.press("Escape")
    expect(p.locator("#menu-toggle")).to_have_attribute("aria-expanded", "false")
    assert p.evaluate("document.activeElement.id") == "menu-toggle"


def test_menu_opens_upward_and_link_closes(open_page):
    p = open_page(width=375, height=812)
    assert not is_readable(p, "#menu a[href='#about']")
    before = p.locator("#nav").bounding_box()
    p.click("#menu-toggle")
    p.wait_for_timeout(250)
    after = p.locator("#nav").bounding_box()
    assert after["height"] > before["height"] + 100
    assert abs((after["y"] + after["height"]) - (before["y"] + before["height"])) < 2
    assert is_readable(p, "#menu a[href='#about']")
    p.click("#menu a[href='#stack']")
    expect(p.locator("#menu-toggle")).to_have_attribute("aria-expanded", "false")


# Early in the pill growing (or shrinking), where the links are, against the pill.
MENU_MIDWAY = """() => {
  const pill = document.querySelector('.pill-nav');
  const grow = pill.getAnimations().find((a) => a.transitionProperty === 'grid-template-rows');
  if (!grow) return null;
  grow.pause(); grow.currentTime = 25;   // of 150 ms: the row is about half open
  const box = (sel) => document.querySelector(sel).getBoundingClientRect();
  const at = {pillTop: box('.pill-nav').top, menuTop: box('#menu').top, menuBottom: box('#menu').bottom,
              nameTop: box('.pill-nav__name').top};
  grow.finish();
  return at;
}"""


@pytest.mark.parametrize("width,height", [(390, 844), (700, 900)])   # a phone, and a narrow window
def test_menu_links_stay_inside_the_pill_while_it_opens_and_closes(open_page, width, height):
    p = open_page(width=width, height=height)
    for _ in ("open", "close"):
        p.click("#menu-toggle")
        at = p.evaluate(MENU_MIDWAY)
        assert at, "no grow transition on the pill"
        # The links' box (which clips them) stays within the pill, above the name row.
        assert at["menuTop"] >= at["pillTop"] - 0.5, at
        assert at["menuBottom"] <= at["nameTop"] + 0.5, at


@pytest.mark.parametrize("width,height", [(390, 844), (700, 900)])
def test_menu_bottom_row_holds_still_while_the_pill_opens_and_closes(open_page, width, height):
    # The name, theme toggle and menu button stay put; only the pill's top edge moves.
    p = open_page(width=width, height=height)
    rest = p.evaluate("document.querySelector('.pill-nav__name').getBoundingClientRect().top")
    for _ in ("open", "close"):
        p.click("#menu-toggle")
        at = p.evaluate(MENU_MIDWAY)
        assert at, "no grow transition on the pill"
        assert abs(at["nameTop"] - rest) <= 0.5, (rest, at)


def test_escape_while_closed_does_not_steal_focus(open_page):
    p = open_page(width=375, height=812)
    p.focus("#theme-toggle")
    p.keyboard.press("Escape")
    assert p.evaluate("document.activeElement.id") == "theme-toggle"


def test_desktop_has_inline_links_and_no_menu_toggle(open_page):
    p = open_page()
    assert not p.is_visible("#menu-toggle")
    assert is_readable(p, "#menu a[href='#about']")


def test_color_scheme_follows_the_theme(open_page):   # native scrollbars and controls match
    p = open_page()
    scheme = "getComputedStyle(document.documentElement).colorScheme"
    assert p.evaluate(scheme) == "dark"
    p.click("#theme-toggle")
    expect(p.locator("html")).to_have_attribute("data-theme", "light")
    assert p.evaluate(scheme) == "light"


# The lowest contrast of the pill's text over the pill, with pure black or pure white
# showing through the pill's translucent background (e.g. the photo, the footer band).
NAV_CONTRAST = """() => {
  const g = Object.assign(document.createElement('canvas'), {width: 1, height: 1})
    .getContext('2d', {willReadFrequently: true});
  const paint = (...fills) => {
    g.clearRect(0, 0, 1, 1);
    for (const f of fills) { g.fillStyle = f; g.fillRect(0, 0, 1, 1); }
    return [...g.getImageData(0, 0, 1, 1).data].slice(0, 3);
  };
  const lum = (rgb) => rgb.map((v) => (v /= 255) <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)
    .reduce((sum, v, i) => sum + v * [0.2126, 0.7152, 0.0722][i], 0);
  const pill = getComputedStyle(document.getElementById('nav')).backgroundColor;
  const ratios = [];
  for (const backdrop of ['#000', '#fff']) {
    const bg = lum(paint(backdrop, pill));
    for (const sel of ['#menu a', '.pill-nav__name']) {
      const fg = lum(paint(backdrop, pill, getComputedStyle(document.querySelector(sel)).color));
      ratios.push((Math.max(bg, fg) + 0.05) / (Math.min(bg, fg) + 0.05));
    }
  }
  return Math.min(...ratios);
}"""


def test_nav_text_contrast_over_anything(open_page):
    for width in (1280, 375):
        # Phone: the no-JS links are the muted ones. Reduced motion: colours switch instantly.
        p = open_page(width=width, height=812, js=width == 1280, reduced_motion="reduce")
        for theme in ("dark", "light"):
            p.evaluate("t => document.documentElement.dataset.theme = t", theme)
            assert p.evaluate(NAV_CONTRAST) >= 4.5, (width, theme)


def test_menu_gives_way_to_projects(open_page):
    p = open_page(width=375, height=812)
    toggle = p.locator("#menu-toggle")
    folder = p.locator('[data-project="alltrack"] .project__folder')
    detail = p.locator("#alltrack-detail")
    p.evaluate("document.getElementById('projects').scrollIntoView({block: 'start', behavior: 'instant'})")
    # An outside tap closes the menu.
    p.click("#menu-toggle")
    expect(toggle).to_have_attribute("aria-expanded", "true")
    p.mouse.click(187, 40)
    expect(toggle).to_have_attribute("aria-expanded", "false")
    # Opening a project closes it too.
    p.click("#menu-toggle")
    expect(toggle).to_have_attribute("aria-expanded", "true")
    folder.click()
    expect(detail).to_be_visible()
    expect(toggle).to_have_attribute("aria-expanded", "false")
    # Escape with a project open closes only the project. The nav is inert behind the
    # panel, so the menu can't be opened there now: set its state directly.
    p.wait_for_function("!document.documentElement.matches(':active-view-transition')")
    p.evaluate("document.getElementById('menu-toggle').setAttribute('aria-expanded', 'true')")
    p.keyboard.press("Escape")
    expect(detail).to_be_hidden()
    expect(toggle).to_have_attribute("aria-expanded", "true")
    expect(folder).to_be_focused()


# Theme switch wipe (Skiper UI's "skiper26"): the new theme grows out of the toggle as a circle.
# The running circle: an animation on the new page's snapshot that moves its clip-path.
CIRCLE = """() => document.documentElement.getAnimations({subtree: true}).find((a) =>
  a.effect?.pseudoElement === '::view-transition-new(root)' && a.playState === 'running'
  && a.effect.getKeyframes().some((k) => k.clipPath))"""
# Its clip as drawn at the first and last moment, read by seeking it there and back.
WIPE = f"""() => {{
  const a = ({CIRCLE})();
  if (!a) return null;
  const duration = a.effect.getComputedTiming().duration;
  const now = a.currentTime;
  const nums = (s) => (s.match(/-?[\\d.]+/g) || []).map(Number);
  const clipAt = (t) => {{ a.currentTime = t; return nums(getComputedStyle(
    document.documentElement, '::view-transition-new(root)').clipPath); }};
  const wipe = {{from: clipAt(0), to: clipAt(duration - 0.01), duration}};
  a.currentTime = now;
  return wipe;
}}"""
MID_WIPE = f"(() => {{ const a = ({CIRCLE})(); return !!a && a.currentTime >= 150; }})()"
IN_TRANSITION = "document.documentElement.matches(':active-view-transition')"


def test_theme_switch_wipes_out_from_the_toggle(open_page):
    for width, height in ((1280, 800), (375, 812)):   # the toggle sits top right, or in the bottom pill
        p = open_page(width=width, height=height)
        box = p.locator("#theme-toggle").bounding_box()
        cx, cy = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
        p.click("#theme-toggle")
        p.wait_for_function(f"({WIPE})() !== null", timeout=5000)
        wipe = p.evaluate(WIPE)
        r0, x0, y0 = wipe["from"]
        r1, x1, y1 = wipe["to"]
        assert r0 == 0 and abs(x0 - cx) <= 1 and abs(y0 - cy) <= 1, (wipe, cx, cy)
        assert (x1, y1) == (x0, y0), wipe
        farthest = max(((cx - x) ** 2 + (cy - y) ** 2) ** 0.5 for x in (0, width) for y in (0, height))
        assert r1 >= farthest - 1, (wipe, farthest)   # ends covering every corner
        assert 400 <= wipe["duration"] <= 800, wipe
        p.wait_for_function(f"!{IN_TRANSITION}")
        assert p.get_attribute("html", "data-theme") == "light"
        assert "theme-wipe" not in (p.get_attribute("html", "class") or "")


def test_theme_switch_is_instant_with_reduced_motion(open_page):
    p = open_page(reduced_motion="reduce")
    p.click("#theme-toggle")
    assert p.evaluate(f"[document.documentElement.dataset.theme, {IN_TRANSITION}]") == ["light", False]


def test_theme_switch_without_view_transitions(open_page):
    p = open_page(init_script="delete Document.prototype.startViewTransition")
    p.click("#theme-toggle")
    assert p.evaluate("document.documentElement.dataset.theme") == "light"


def test_quick_double_switch_lands_back_where_it_started(open_page):
    p = open_page()
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.focus("#theme-toggle")
    p.keyboard.press("Enter"); p.keyboard.press("Enter")   # the second lands before the first's circle starts
    p.wait_for_function(f"!{IN_TRANSITION}")
    p.wait_for_timeout(100)
    assert p.get_attribute("html", "data-theme") == "dark"
    expect(p.locator("#theme-toggle")).to_have_attribute("aria-label", "Switch to light theme")
    assert "theme-wipe" not in (p.get_attribute("html", "class") or "")
    assert errors == []


def test_second_switch_mid_wipe_keeps_the_page_alive(open_page):
    # Space or Enter reaches the toggle while its circle grows (a mouse click there hits the
    # transition's overlay instead). Chrome 159 used to crash the tab here: STATUS_BREAKPOINT.
    p = open_page()
    crashed, errors = [], []
    p.on("crash", lambda _: crashed.append(True))
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.focus("#theme-toggle")
    p.keyboard.press("Enter")
    p.wait_for_function(MID_WIPE)
    p.keyboard.press("Space")
    p.wait_for_timeout(1000)
    assert not crashed, "the tab crashed"
    p.wait_for_function(f"!{IN_TRANSITION}")
    assert p.get_attribute("html", "data-theme") == "dark"
    expect(p.locator("#theme-toggle")).to_have_attribute("aria-label", "Switch to light theme")
    assert "theme-wipe" not in (p.get_attribute("html", "class") or "")
    assert errors == []


def test_project_opened_mid_wipe_opens_without_the_circle(open_page):
    # The theme's circle used to carry over onto the project's open animation.
    p = open_page()
    crashed = []
    p.on("crash", lambda _: crashed.append(True))
    p.focus("#theme-toggle")
    p.keyboard.press("Enter")
    p.wait_for_function(MID_WIPE)
    p.focus(".project[data-project=alltrack] .project__folder")
    p.keyboard.press("Enter")
    p.wait_for_function("""document.documentElement.getAnimations({subtree: true}).some((a) =>
      a.effect?.pseudoElement === '::view-transition-group(project-alltrack)')""")
    assert p.evaluate(f"!!({CIRCLE})()") is False
    p.wait_for_function(f"!{IN_TRANSITION}")
    assert not crashed, "the tab crashed"
    expect(p.locator(".project[data-project=alltrack]")).to_have_class(re.compile(r"\bis-open\b"))
    assert p.get_attribute("html", "data-theme") == "light"
