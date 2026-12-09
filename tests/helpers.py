import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def is_readable(page, selector: str) -> bool:
    """Visible, opacity > 0.5 and not clipped away (clip-path none or inset(0px))."""
    loc = page.locator(selector).first
    if not loc.is_visible():
        return False
    return loc.evaluate(
        """el => {
            const cs = getComputedStyle(el);
            return parseFloat(cs.opacity) > 0.5 &&
                   (cs.clipPath === 'none' || cs.clipPath === 'inset(0px)');
        }"""
    )


def email_parts() -> tuple[str, str]:
    """(user, domain) from index.html's a.email-link[data-user][data-domain], the parts
    the page builds the address from. Tests build it the same way, so the address
    itself is written nowhere else in the repo."""
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    tag = re.search(r'<a\b[^>]*\bclass="email-link"[^>]*>', html).group(0)
    return (re.search(r'data-user="([^"]+)"', tag).group(1),
            re.search(r'data-domain="([^"]+)"', tag).group(1))
