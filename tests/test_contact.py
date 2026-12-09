import re

import pytest
from playwright.sync_api import expect

from helpers import ROOT, email_parts

ADDR = "{}@{}".format(*email_parts())

# How many line boxes the address's local part (everything before the "@") lands on.
LOCAL_PART_LINES = """el => {
  const at = el.textContent.indexOf('@'), tops = new Set();
  const walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
  let i = 0;
  for (let n; (n = walk.nextNode()); ) {
    for (let k = 0; k < n.length && i < at; k++, i++) {
      const r = document.createRange();
      r.setStart(n, k);
      r.setEnd(n, k + 1);
      tops.add(Math.round(r.getBoundingClientRect().top));
    }
  }
  return tops.size;
}"""
OPACITY = "s => +getComputedStyle(document.querySelector(s)).opacity"


def _grant(p):
    p.context.grant_permissions(["clipboard-read", "clipboard-write"])


def test_email_assembled_and_not_in_source(open_page):
    p = open_page()
    assert p.get_attribute("a.email-link", "href") == f"mailto:{ADDR}"
    assert p.inner_text("a.email-link") == ADDR
    raw = (ROOT / "index.html").read_text(encoding="utf-8")
    assert ADDR not in raw


def test_copy_email_pulses(open_page):
    p = open_page()
    _grant(p)
    p.click("button.copy-email")
    expect(p.locator("button.copy-email")).to_have_class(re.compile("is-success"))
    assert p.evaluate("navigator.clipboard.readText()") == ADDR
    expect(p.locator("[aria-live=polite]")).to_have_text("Email copied")
    expect(p.locator("button.copy-email")).not_to_have_class(re.compile("is-success"), timeout=2000)
    assert p.get_attribute("button.copy-email", "aria-label") == "Copy email address"


def test_second_click_restarts_timer(open_page):
    p = open_page()
    _grant(p)
    p.click("button.copy-email")
    p.wait_for_timeout(600)
    p.click("button.copy-email")
    p.wait_for_timeout(500)  # 1100 ms after first click, 500 after second
    assert "is-success" in p.get_attribute("button.copy-email", "class")
    p.wait_for_timeout(600)
    assert "is-success" not in p.get_attribute("button.copy-email", "class")


def test_clipboard_failure_selects_address(open_page):
    p = open_page(init_script="Object.defineProperty(navigator, 'clipboard', {value: {writeText: () => Promise.reject(new Error('no'))}})")
    p.click("button.copy-email")
    expect(p.locator("a.email-link")).to_be_visible()
    p.wait_for_function(f"window.getSelection().toString() === '{ADDR}'")
    assert "is-success" not in p.get_attribute("button.copy-email", "class")


def test_footer_resume_link_downloads_pdf(open_page):
    p = open_page()
    with p.expect_download() as d:
        p.click("footer a.resume-link")
    assert d.value.suggested_filename == "Tiago_Vieira_Resume.pdf"
    assert "is-success" in p.get_attribute("footer a.resume-link", "class")


def test_about_resume_button_downloads_pdf_and_succeeds(open_page):
    p = open_page()
    btn = p.locator("#about a.resume-link")
    assert btn.get_attribute("href") == "assets/Tiago_Vieira_Resume.pdf"
    assert btn.get_attribute("download") is not None
    with p.expect_download() as d:
        btn.click()
    assert d.value.suggested_filename == "Tiago_Vieira_Resume.pdf"
    expect(btn).to_have_class(re.compile("is-success"))
    # check-and-pulse: the arrow crossfades to a check, like the copy button (rule 1)
    p.wait_for_function(f"({OPACITY})('#about .resume-link .icon-check') > 0.9")
    assert p.evaluate(OPACITY, "#about .resume-link .icon-down") < 0.1
    expect(btn).to_have_accessible_name("Download resume")
    expect(btn).not_to_have_class(re.compile("is-success"), timeout=2000)


@pytest.mark.parametrize("width", [1280, 1024])
def test_email_on_one_line_on_desktop(open_page, width):
    link = open_page(width=width).locator("a.email-link")
    line = link.evaluate("e => parseFloat(getComputedStyle(e).lineHeight)")
    assert link.bounding_box()["height"] < 1.5 * line


@pytest.mark.parametrize("width", [768, 375, 320])
def test_email_breaks_only_at_the_at_sign(open_page, width):
    link = open_page(width=width, height=812).locator("a.email-link")
    assert link.inner_text() == ADDR
    assert link.evaluate(LOCAL_PART_LINES) == 1
