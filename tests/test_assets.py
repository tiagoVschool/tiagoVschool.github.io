import re

from helpers import ROOT


def test_photo_webp_small():
    for name in ("cover.webp", "about.webp"):
        f = ROOT / "assets" / name
        assert f.exists() and f.stat().st_size <= 120_000, name


def test_preview_card_is_a_1200x630_jpeg(open_page):
    f = ROOT / "assets/og.jpg"
    assert f.exists() and f.stat().st_size <= 300_000
    assert f.read_bytes()[:3] == b"\xff\xd8\xff"   # JPEG signature
    assert not (ROOT / "assets/og.png").exists()
    p = open_page()
    size = p.evaluate("""() => new Promise(res => { const i = new Image();
        i.onload = () => res([i.naturalWidth, i.naturalHeight]); i.src = 'assets/og.jpg'; })""")
    assert size == [1200, 630]


def test_meta_tags(open_page):
    p = open_page()
    for sel in ['meta[name="description"]', 'meta[property="og:title"]',
                'meta[property="og:image"]', 'meta[name="twitter:card"]']:
        assert p.locator(sel).count() == 1, sel
    assert p.title() == "Tiago Vieira — Software Engineering & ML"


def test_page_weight_under_400kb(open_page):
    p = open_page()
    total = p.evaluate(
        "performance.getEntriesByType('resource').reduce((s, r) => s + r.transferSize, 0)"
        " + performance.getEntriesByType('navigation')[0].transferSize")
    assert total < 400_000


def test_jpg_never_loaded(open_page):
    p = open_page()
    assert not p.evaluate(
        "performance.getEntriesByType('resource').some(r => /(cover|about|tiago)\\.jpg$/.test(r.name))")


def test_cover_and_about_show_different_photos(open_page):
    p = open_page()
    assert p.get_attribute(".intro__photo", "src") == "assets/cover.webp"
    assert p.get_attribute(".about__photo", "src") == "assets/about.webp"
    # the headshot (wider than tall) on the cover; the street photo (4:5 portrait) in About
    assert int(p.get_attribute(".intro__photo", "width")) > int(p.get_attribute(".intro__photo", "height"))
    assert int(p.get_attribute(".about__photo", "width")) / int(p.get_attribute(".about__photo", "height")) == 0.8


def test_photo_dimensions_match_file(open_page):
    p = open_page()
    p.locator(".about__photo").scroll_into_view_if_needed()   # it loads lazily
    for sel in (".intro__photo", ".about__photo"):
        p.wait_for_function("s => document.querySelector(s).complete", arg=sel)
        w, h = p.evaluate("s => { const i = document.querySelector(s); return [i.naturalWidth, i.naturalHeight]; }", sel)
        assert p.get_attribute(sel, "width") == str(w), sel
        assert p.get_attribute(sel, "height") == str(h), sel
    assert p.get_attribute(".intro__photo", "fetchpriority") == "high"
    assert p.get_attribute(".about__photo", "fetchpriority") is None
    assert p.get_attribute(".about__photo", "loading") == "lazy"


def test_link_preview_values(open_page):
    p = open_page()
    base = "https://tiagovschool.github.io/"
    desc = ("Tiago Vieira is a Computer Science student at Northeastern University looking "
            "for a software engineering or machine learning co-op for Fall 2027.")
    title = "Tiago Vieira — Software Engineering & ML"

    def meta(sel):
        return p.get_attribute(sel, "content")

    assert meta('meta[name="description"]') == desc
    assert meta('meta[property="og:description"]') == desc
    assert meta('meta[property="og:title"]') == title
    assert meta('meta[property="og:type"]') == "website"
    assert meta('meta[property="og:url"]') == base
    assert meta('meta[property="og:image"]') == base + "assets/og.jpg"
    assert meta('meta[property="og:image:type"]') == "image/jpeg"
    assert meta('meta[property="og:image:width"]') == "1200"
    assert meta('meta[property="og:image:height"]') == "630"
    assert meta('meta[property="og:image:alt"]')
    assert meta('meta[name="twitter:card"]') == "summary_large_image"
    assert p.locator('link[rel="canonical"]').count() == 1
    assert p.get_attribute('link[rel="canonical"]', "href") == base


def test_favicon_is_svg_data_uri(open_page):
    p = open_page()
    assert p.locator('link[rel="icon"]').count() == 1
    assert p.get_attribute('link[rel="icon"]', "href").startswith("data:image/svg+xml,")


def test_jekyll_keeps_dev_files_off_the_site():
    """GitHub Pages builds with Jekyll and publishes every tracked file unless excluded."""
    text = (ROOT / "_config.yml").read_text(encoding="utf-8")
    block = re.search(r"^exclude:[ \t]*\n((?:[ \t]+-[^\n]*\n?)+)", text, re.M)
    assert block, "_config.yml needs an exclude: list"
    listed = {line.strip().lstrip("-").strip().strip("'\"").rstrip("/")
              for line in block.group(1).splitlines() if line.strip()}
    assert {"tests", "scripts", "docs", "README.md", ".gitignore"} <= listed, listed


# Every element that draws text (and every ::before/::after with text), as
# [first font family, computed weight, a short label].
USED_WEIGHTS = r"""() => {
  const out = [];
  const fam = (cs) => cs.fontFamily.split(',')[0].trim().replace(/^["']|["']$/g, '');
  const label = (el, pseudo) => el.tagName.toLowerCase() + (el.className && typeof el.className === 'string'
    ? '.' + el.className.trim().split(/ +/).join('.') : '') + (pseudo || '');
  for (const el of document.querySelectorAll('body *')) {
    if (el.closest('svg, script, noscript')) continue;
    if ([...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim())) {
      const cs = getComputedStyle(el);
      out.push([fam(cs), cs.fontWeight, label(el)]);
    }
    for (const pseudo of ['::before', '::after']) {
      const cs = getComputedStyle(el, pseudo);
      if (/^(none|normal|""|"" \/ "")$/.test(cs.content)) continue;
      out.push([fam(cs), cs.fontWeight, label(el, pseudo)]);
    }
  }
  return out;
}"""


def test_font_weights_are_ones_the_page_loads(open_page):   # no synthetic bold
    p = open_page()
    href = p.get_attribute('link[href*="fonts.googleapis.com/css2"]', "href")
    loaded = {fam.replace("+", " "): set(weights.split(";"))
              for fam, weights in re.findall(r"family=([^:&]+):wght@([\d;]+)", href)}
    assert set(loaded) == {"Inter Tight", "Inter"}, loaded
    bad =sorted({(f, w, where) for f, w, where in p.evaluate(USED_WEIGHTS)
                  if f in loaded and w not in loaded[f]})
    assert bad == [], bad
