"""Footer social links: logo icons that roll open to show the name, opening in new tabs."""
from playwright.sync_api import expect

SOCIAL = 'ul.social li:not([hidden]) a'
LABEL_WIDTH = "e => e.querySelector('.social__label').getBoundingClientRect().width"


def _to_footer(p):
    p.evaluate("document.querySelector('ul.social').scrollIntoView({block: 'center', behavior: 'instant'})")


def test_each_social_link_has_a_logo_and_keeps_its_name(open_page):
    p = open_page()
    links = p.locator(SOCIAL)
    assert links.count() == 3
    for i, name in enumerate(["LinkedIn", "GitHub", "Instagram"]):
        link = links.nth(i)
        assert link.locator("svg.social__icon[aria-hidden='true']").count() == 1
        expect(link).to_have_accessible_name(f"{name} (opens in a new tab)")


def test_external_links_open_in_a_new_tab_safely(open_page):
    p = open_page()
    external = p.locator(f'{SOCIAL}, .project__detail a[href^="https://"]')
    assert external.count() == 7   # 3 social + 3 project repos + Leave By's live site
    for i in range(external.count()):
        a = external.nth(i)
        assert a.get_attribute("target") == "_blank"
        assert set(a.get_attribute("rel").split()) >= {"noopener", "noreferrer"}
        assert "opens in a new tab" in a.text_content()


def test_label_is_collapsed_until_hover_then_rolls_open(open_page):
    p = open_page(width=1280, height=800)
    _to_footer(p)
    link = p.locator(SOCIAL).first
    box = link.bounding_box()
    assert 44 <= box["width"] <= 48 and box["height"] >= 44   # icon-only pill
    assert link.evaluate(LABEL_WIDTH) < 2
    link.hover()
    p.wait_for_function(f"({LABEL_WIDTH})(document.querySelector('{SOCIAL}')) > 40")
    p.mouse.move(5, 5)
    p.wait_for_function(f"({LABEL_WIDTH})(document.querySelector('{SOCIAL}')) < 2")


def test_keyboard_focus_rolls_the_label_open(open_page):
    p = open_page(width=1280, height=800)
    _to_footer(p)
    p.locator(SOCIAL).nth(1).focus()
    p.keyboard.press("Shift+Tab")
    p.keyboard.press("Tab")   # keyboard-driven focus so :focus-visible applies
    p.wait_for_function(f"({LABEL_WIDTH})(document.querySelectorAll('{SOCIAL}')[1]) > 40")


def test_touch_screens_always_show_the_names(browser, site_url):
    ctx = browser.new_context(viewport={"width": 375, "height": 812}, is_mobile=True, has_touch=True)
    try:
        p = ctx.new_page()
        p.route("**/fonts.g*/**", lambda r: r.abort())
        p.goto(site_url, wait_until="load")
        assert p.evaluate("matchMedia('(hover: none)').matches")
        _to_footer(p)
        for i in range(3):
            assert p.locator(SOCIAL).nth(i).evaluate(LABEL_WIDTH) > 40
    finally:
        ctx.close()


def test_reduced_motion_rolls_open_instantly(open_page):
    p = open_page(width=1280, height=800, reduced_motion="reduce")
    _to_footer(p)
    label = p.locator(f"{SOCIAL} .social__label").first
    assert label.evaluate("e => getComputedStyle(e).transitionDuration.split(',').every(d => parseFloat(d) === 0)")
    p.locator(SOCIAL).first.hover()
    assert p.locator(SOCIAL).first.evaluate(LABEL_WIDTH) > 40
