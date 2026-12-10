import functools
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import ROOT  # noqa: E402


class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@pytest.fixture(scope="session")
def site_url():
    handler = functools.partial(_QuietHandler, directory=str(ROOT))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()


@pytest.fixture(scope="session")
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        yield b
        b.close()


@pytest.fixture
def open_page(browser, site_url):
    contexts = []

    def _open(path="/", width=1280, height=800, js=True,
              reduced_motion="no-preference", init_script=None, mobile=False):
        ctx = browser.new_context(
            viewport={"width": width, "height": height},
            java_script_enabled=js,
            reduced_motion=reduced_motion,
            is_mobile=mobile,
            has_touch=mobile,
        )
        contexts.append(ctx)
        if init_script:
            ctx.add_init_script(init_script)
        page = ctx.new_page()
        page.route(
            "**/*",
            lambda route: route.abort()
            if ("fonts.googleapis.com" in route.request.url
                or "fonts.gstatic.com" in route.request.url)
            else route.continue_(),
        )
        page.goto(site_url + path, wait_until="load")
        return page

    yield _open
    for c in contexts:
        c.close()
