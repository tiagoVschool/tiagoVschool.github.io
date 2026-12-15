import re

import pytest
from playwright.sync_api import expect

from helpers import ROOT, email_parts, is_readable

SECTIONS = ["top", "about", "projects", "experience", "stack", "contact"]
USER, DOMAIN = email_parts()
FALLBACK = f"{USER} [at] {DOMAIN.replace('.', ' [dot] ')}"   # the no-JS address text
PHONE = re.compile(r"\(?\d{3}\)?[\s.-]?\d{3}[-.\s]\d{4}")


def test_sections_in_order(open_page):
    ids = open_page().eval_on_selector_all("[id]", "els => els.map(e => e.id)")
    assert [i for i in ids if i in SECTIONS] == SECTIONS


def test_hero_has_at_most_two_buttons(open_page):   # Hick's law
    assert open_page().locator("#top .btn, #about .btn").count() <= 2


def test_projects_order_and_links(open_page):
    p = open_page()
    assert p.eval_on_selector_all("article.project", "els => els.map(e => e.dataset.project)") == ["alltrack", "leave-by", "webpage-agent", "readiness-coach"]
    pitch = p.locator(".about__pitch").inner_text()
    assert "AllTrack, Leave By, Webpage Agent and" in pitch and "browser agent" not in pitch
    assert p.locator('[data-project="alltrack"] a[href="https://github.com/tiagoVschool/alltrack"]').count() == 1
    leave_by = p.locator('[data-project="leave-by"]')
    assert leave_by.locator('a[href="https://github.com/tiagoVschool/leave-by"]').count() == 1
    assert leave_by.locator('a[href="https://leave-by-seven.vercel.app"]').count() == 1
    assert "Live" in leave_by.locator(".project__folder").inner_text()
    assert p.locator('[data-project="webpage-agent"] a[href="https://github.com/tiagoVschool/webpage-agent"]').count() == 1
    assert "In development" in p.locator('[data-project="alltrack"]').inner_text()
    coach = p.locator('[data-project="readiness-coach"]')
    assert coach.locator("a").count() == 0   # the code is not public: no link, and no invented URL
    assert "Hackathon" in coach.inner_text()


def test_new_facts(open_page):
    p = open_page()
    assert "second-year" in p.locator("#about").inner_text()
    assert "first-year" not in p.locator("#about").inner_text()
    first = p.locator(".timeline__item").first.inner_text()
    for fact in ("April 2029", "3.7", "Khoury", "Relevant coursework", "Program Design and Implementation 1 and 2 (CS 2100, CS 3100)"):
        assert fact in first, fact
    assert "In progress" not in first   # one coursework list, as on the resume
    assert "498 automated tests" in p.locator("#webpage-agent-detail").inner_text()


def test_coop_is_fall_2027(open_page):
    p = open_page()
    assert p.locator(".intro__tag").inner_text() == "{{ SWE & ML · CO-OP FALL 2027 }}"
    assert "role for Fall 2027." in p.locator("#about").inner_text()
    assert "summer" not in p.content().lower()


def test_timeline_jobs_and_no_high_school(open_page):
    p = open_page()
    titles = p.locator(".timeline__item h3").all_inner_texts()
    assert len(titles) == 4 and titles[1] == "Cook, Topgolf Parsippany"
    assert not any("Montville" in t for t in titles)
    assert p.locator(".timeline__item--compact").count() == 3


def test_no_high_school_section(open_page):
    p = open_page()
    assert p.locator("#recognition, .recognition").count() == 0
    assert "High school" not in p.locator("main").inner_text()


def test_stack_columns(open_page):
    p = open_page()
    assert p.locator(".stack__cols h3").all_inner_texts() == [
        "Languages", "Frameworks & libraries", "Tools", "Math", "Spoken"]
    assert p.locator(".stack__cols > div").first.locator("li").all_inner_texts() == ["Python", "Java", "JavaScript", "TypeScript"]
    stack = p.locator("#stack").inner_text()
    for item in ("DuckDB", "Next.js", "Tailwind", "Prisma", "Recharts", "Vitest", "GitHub Actions", "Postgres"):
        assert item in stack, item


def test_no_phone_no_cns(open_page):
    html = open_page().content()
    assert not PHONE.search(html), PHONE.search(html)
    assert "tel:" not in html and "cns-coach" not in html.lower()


def test_nav_has_five_links(open_page):
    hrefs = open_page().eval_on_selector_all("#menu a", "els => els.map(e => e.getAttribute('href'))")
    assert hrefs == ["#about", "#projects", "#experience", "#stack", "#contact"]


def test_social_links(open_page):
    p = open_page()
    ig = p.locator('ul.social a[data-social="instagram"]')
    assert ig.is_visible()
    assert ig.get_attribute("href") == "https://www.instagram.com/tiagov_0/"
    assert p.locator('li[data-todo="instagram"]').count() == 0
    # X stays a hidden placeholder until the handle is provided
    assert p.locator('li[data-todo="x"]').is_hidden()


def test_alltrack_lists_planned_stack(open_page):
    text = open_page(js=False).locator("#alltrack-detail").inner_text()
    assert "Expo (React Native), Expo Router, TypeScript, Jest" in text
    assert "Planned:" in text and "Zustand" in text and "SQLite" in text


def test_no_js_everything_readable(open_page):   # Review Focus 1
    p = open_page(js=False)
    for sel in ["#about h2", "#alltrack-detail", "#readiness-coach-detail", "#webpage-agent-detail", ".timeline", "#stack", "footer#contact"]:
        assert is_readable(p, sel), sel


def test_email_never_plain_in_source():
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    assert f"{USER}@{DOMAIN}" not in html
    assert FALLBACK in html


# A module that throws as it loads (so js/main.js never runs), and one that throws in its init.
BROKEN = {
    "projects-at-import": ("**/js/projects.js", 'throw new Error("broken on purpose");'),
    "contact-at-init": ("**/js/contact.js",
                        'export function initContact() { throw new Error("broken on purpose"); }'),
}


@pytest.mark.parametrize("width", [1280, 375])
@pytest.mark.parametrize("broken", list(BROKEN))
def test_js_error_falls_back_to_the_no_js_page(open_page, broken, width):   # Review Focus 1
    pattern, body = BROKEN[broken]
    p = open_page(width=width, height=812)
    p.route(pattern, lambda route: route.fulfill(status=200, content_type="text/javascript", body=body))
    p.reload()
    expect(p.locator("html")).to_have_class(re.compile(r"\bno-js\b"))
    for sel in ("#alltrack-detail", "#readiness-coach-detail", "#webpage-agent-detail"):
        assert is_readable(p, sel), sel
    expect(p.get_by_text(FALLBACK, exact=True)).to_be_visible()
    expect(p.locator("a.email-link")).to_be_hidden()   # "Email me" only works with JS
    for link in p.locator("#menu a").all():
        expect(link).to_be_visible()
        box = link.bounding_box()
        assert box["x"] >= 0 and box["x"] + box["width"] <= width, box
        assert box["y"] >= 0 and box["y"] + box["height"] <= 812, box
    # A part that did start must not open a panel over the fallback page.
    p.click('[data-project="alltrack"] .project__folder')
    p.wait_for_timeout(400)
    expect(p.locator("html")).not_to_have_class(re.compile("has-open-project"))


def test_h1_names_him_and_skips_the_code_marks(open_page):
    p = open_page()
    h1 = p.locator("h1")
    expect(h1).to_have_accessible_name("Tiago Vieira, Software Engineer")
    marks = p.locator("h1 [aria-hidden='true']")
    assert marks.all_text_contents() == ["<", "/>"]
    h1_weight, mark_weights = h1.evaluate("""h => [+getComputedStyle(h).fontWeight,
        [...h.querySelectorAll('[aria-hidden]')].map(e => +getComputedStyle(e).fontWeight)]""")
    assert all(w < h1_weight for w in mark_weights), (h1_weight, mark_weights)
