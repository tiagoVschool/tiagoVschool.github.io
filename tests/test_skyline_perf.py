"""Frame-time guard for the ASCII footer: idle, a rippling sweep and an overlapping scribble.

A dropped frame shows up as an interval of about 33 ms. The limits sit just above one
60 Hz frame (16.7 ms) so timer jitter alone does not fail the test.
"""
import pytest

MEDIAN_MAX_MS = 17.0
P90_MAX_MS = 20.0

# 91 rAF timestamps give 90 same-clock intervals (the first one is a rAF timestamp too, not performance.now());
# rejects after 5 s so a stalled rAF fails instead of hanging.
PROBE = """() => new Promise((resolve, reject) => {
    const ts = [];
    const timer = setTimeout(() => reject(new Error('rAF stalled: ' + ts.length + ' frames in 5 s')), 5000);
    requestAnimationFrame(function f(t) { ts.push(t); if (ts.length < 91) requestAnimationFrame(f); else { clearTimeout(timer); resolve(ts); } });
})"""

# Fires pointermove on the canvas every 16 ms: a sweep along the band, or a wide scribble.
START_POINTER = """([x, y, w, scribble]) => {
    const c = document.querySelector('.footer-band__art');
    let k = 0;
    window.__mv = setInterval(() => {
        const cx = scribble ? x + w / 2 + Math.cos(k / 2.2) * (90 + (k % 40) * 4) : x + (k * 9) % w;
        const cy = scribble ? y + Math.sin(k / 2.2) * (70 + (k % 40) * 2) : y + Math.sin(k / 5) * 60;
        c.dispatchEvent(new PointerEvent('pointermove', {clientX: cx, clientY: cy, bubbles: true}));
        k++;
    }, 16);
}"""


def measure(page, box, moving, scribble=False):
    if moving:
        page.evaluate(START_POINTER, [box["x"] + 100, box["y"] + box["height"] * 0.45, box["width"] - 200, scribble])
        page.wait_for_timeout(500)
    ts = page.evaluate(PROBE)
    if moving:
        page.evaluate("clearInterval(window.__mv)")
        page.wait_for_timeout(1500)
    d = sorted(b - a for a, b in zip(ts, ts[1:]))
    return d[len(d) // 2], d[int(len(d) * 0.9)]


@pytest.fixture
def hidpi_page(browser, site_url):
    ctx = browser.new_context(viewport={"width": 1920, "height": 1000}, device_scale_factor=1.5)
    page = ctx.new_page()
    page.route(
        "**/*",
        lambda route: route.abort()
        if ("fonts.googleapis.com" in route.request.url
            or "fonts.gstatic.com" in route.request.url)
        else route.continue_(),
    )
    page.goto(site_url + "/", wait_until="load")
    yield page
    ctx.close()


@pytest.mark.parametrize("case", ["idle", "ripple", "overlap"])
def test_frame_time(hidpi_page, case):
    page = hidpi_page
    page.evaluate("document.querySelector('.footer-band').scrollIntoView({block: 'center', behavior: 'instant'})")
    page.wait_for_selector('.footer-band[data-state="running"]', timeout=15000)
    page.wait_for_timeout(1000)
    box = page.locator(".footer-band__art").bounding_box()
    median, p90 = measure(page, box, case != "idle", case == "overlap")
    # The band must have kept animating, else rAF ticks with no work and the numbers mean nothing.
    assert page.get_attribute(".footer-band", "data-state") == "running", f"{case}: band stopped running"
    assert page.evaluate("window.__skylineLoops") == 1, f"{case}: loop count is not 1"
    print(f"{case}: median {median:.1f} ms, p90 {p90:.1f} ms")
    assert median <= MEDIAN_MAX_MS, f"{case}: median {median:.1f} ms"
    assert p90 <= P90_MAX_MS, f"{case}: p90 {p90:.1f} ms"
