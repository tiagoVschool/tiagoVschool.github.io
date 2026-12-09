from playwright.sync_api import expect

NO_TRANSITION = "!document.documentElement.matches(':active-view-transition')"


def test_open_dims_and_close_returns_focus(open_page):    # Review Focus 4
    p = open_page()
    folder = p.locator('[data-project="alltrack"] .project__folder')
    detail = p.locator("#alltrack-detail")
    expect(detail).to_be_hidden()
    folder.focus()
    p.keyboard.press("Enter")
    expect(detail).to_be_visible()
    expect(folder).to_have_attribute("aria-expanded", "true")
    expect(p.locator(".stage-dim")).to_be_visible()
    assert p.evaluate("document.getElementById('alltrack-detail').contains(document.activeElement)")
    p.keyboard.press("Escape")
    expect(detail).to_be_hidden()
    expect(folder).to_have_attribute("aria-expanded", "false")
    assert p.evaluate("document.activeElement.closest('.project')?.dataset.project") == "alltrack"


def test_opens_without_view_transitions(open_page):     # Review Focus 5
    p = open_page(init_script="delete Document.prototype.startViewTransition")
    p.click('[data-project="webpage-agent"] .project__folder')
    expect(p.locator("#webpage-agent-detail")).to_be_visible()


def test_click_dim_closes(open_page):
    p = open_page()
    p.click('[data-project="alltrack"] .project__folder')
    expect(p.locator("#alltrack-detail")).to_be_visible()
    # the morph's overlay swallows clicks until it ends (~280 ms)
    p.wait_for_function("!document.documentElement.matches(':active-view-transition')")
    p.mouse.click(5, 400)
    expect(p.locator("#alltrack-detail")).to_be_hidden()


def test_morph_names_the_visible_element(open_page):
    """Open morphs folder -> detail, close morphs detail -> folder."""
    p = open_page(init_script="""
        window.__vt = [];
        const orig = Document.prototype.startViewTransition;
        Document.prototype.startViewTransition = function (cb) {
            const named = [...document.querySelectorAll('[style*="view-transition-name"]')]
                .map(el => el.className.split(' ')[0]);
            window.__vt.push(named);
            return orig.call(this, cb);
        };
    """)
    p.click('[data-project="alltrack"] .project__folder')
    expect(p.locator("#alltrack-detail")).to_be_visible()
    p.wait_for_function("!document.documentElement.matches(':active-view-transition')")
    p.keyboard.press("Escape")
    expect(p.locator("#alltrack-detail")).to_be_hidden()
    assert p.evaluate("window.__vt") == [["project__folder"], ["project__detail"]]


def test_open_panel_is_a_modal_dialog(open_page):
    p = open_page()
    detail = p.locator("#alltrack-detail")
    p.click('[data-project="alltrack"] .project__folder')
    expect(detail).to_have_attribute("role", "dialog")
    expect(detail).to_have_attribute("aria-modal", "true")
    expect(detail).to_have_accessible_name("AllTrack")
    # The rest of the page is out of reach for screen readers and the keyboard...
    for sel in ("#nav", "header#top", "#about", "#projects h2", '[data-project="webpage-agent"]',
                '[data-project="alltrack"] .project__folder', "#experience", "footer#contact"):
        expect(p.locator(sel)).to_have_attribute("inert", "")
    assert p.get_attribute(".stage-dim", "inert") is None   # ...but a tap on the dim still closes
    p.wait_for_function(NO_TRANSITION)
    p.keyboard.press("Escape")
    expect(detail).to_be_hidden()
    expect(p.locator("[inert]")).to_have_count(0)
    assert detail.get_attribute("role") is None and detail.get_attribute("aria-modal") is None


# Counts view transitions and collects unhandled promise rejections.
WATCH = """
    window.__vtCount = 0;
    window.__rejections = [];
    addEventListener('unhandledrejection', (e) => window.__rejections.push(String(e.reason)));
    const orig = Document.prototype.startViewTransition;
    Document.prototype.startViewTransition = function (cb) {
        window.__vtCount++;
        return orig.call(this, cb);
    };
"""
# Two presses in one task, so the second always lands before the first transition runs.
DOUBLE_ESCAPE = """() => { for (let i = 0; i < 2; i++) document.activeElement.dispatchEvent(
    new KeyboardEvent('keydown', {key: 'Escape', bubbles: true})); }"""


def test_double_click_and_double_escape_are_clean(open_page):
    p = open_page(init_script=WATCH)
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    folder = p.locator('[data-project="alltrack"] .project__folder')
    detail = p.locator("#alltrack-detail")
    folder.evaluate("el => { el.click(); el.click(); }")   # a double click, in one task
    expect(detail).to_be_visible()
    p.wait_for_function(NO_TRANSITION)
    p.evaluate(DOUBLE_ESCAPE)
    expect(detail).to_be_hidden()
    p.wait_for_function(NO_TRANSITION)
    p.wait_for_timeout(100)
    assert errors == [] and p.evaluate("window.__rejections") == []
    assert p.evaluate("window.__vtCount") == 2   # one to open, one to close
    expect(folder).to_have_attribute("aria-expanded", "false")
    assert p.evaluate("document.activeElement.closest('.project')?.dataset.project") == "alltrack"


def test_alltrack_panel_repeats_the_badge(open_page):
    p = open_page()
    p.click('[data-project="alltrack"] .project__folder')
    badge = p.locator("#alltrack-detail .project__badge")
    expect(badge).to_be_visible()
    expect(badge).to_have_text("In development")
