import json
import threading
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

from serve import make_server
from tests.routes import FIXTURES, source_of

CAPTURED_AT = (FIXTURES / "captured_at.txt").read_text().strip()
CORS = {"access-control-allow-origin": "*"}


@pytest.fixture(scope="session")
def base_url():
    server = make_server(0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}/"
    server.shutdown()
    server.server_close()


@pytest.fixture(scope="session")
def browser():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        yield browser
        browser.close()


class Dashboard:
    """The page with a frozen clock and every external request answered by a fixture."""

    def __init__(self, context, base_url):
        self.context, self.base_url = context, base_url
        self.calls, self.errors = [], []
        self.overrides = {}  # source name -> body text, or an int HTTP status
        self.page = context.new_page()
        self.page.on("pageerror", lambda e: self.errors.append(str(e)))
        self.page.clock.install(time=CAPTURED_AT)
        context.route("**/*", self._answer)

    def _answer(self, route):
        url = route.request.url
        if url.startswith(self.base_url):
            return route.continue_()
        try:
            name = source_of(url)
        except AssertionError as error:
            self.errors.append(str(error))
            return route.abort()
        self.calls.append(name)
        body = self.overrides.get(name)
        if isinstance(body, int):
            return route.fulfill(status=body, headers=CORS, body="error")
        if body is None:
            path = FIXTURES / f"{name}.{'txt' if name == 'nino' else 'json'}"
            body = path.read_text()
        route.fulfill(status=200, headers=CORS, content_type="application/json", body=body)

    def override_text(self, name, fixture):
        """Replace a CPC text product with tests/fixtures/<fixture>."""
        self.overrides[name] = json.dumps({"productText": (FIXTURES / fixture).read_text()})

    def open(self):
        self.page.goto(self.base_url)
        self.settle()
        return self

    def settle(self):
        self.page.wait_for_load_state("networkidle")
        self.page.wait_for_function("!Object.values(S).some(s => s.busy)")
        self.page.clock.run_for(100)

    def text(self, selector):
        return self.page.locator(selector).inner_text()


@pytest.fixture
def make_dashboard(browser, base_url):
    made = []

    def make(width=1920, height=1080, scheme="light"):
        context = browser.new_context(viewport={"width": width, "height": height}, color_scheme=scheme)
        made.append(Dashboard(context, base_url))
        return made[-1]

    yield make
    for dash in made:
        dash.context.close()
        assert dash.errors == []


@pytest.fixture
def dashboard(make_dashboard):
    return make_dashboard()


@pytest.fixture(scope="session")
def artifacts():
    path = Path(__file__).parent.parent / "artifacts"
    path.mkdir(exist_ok=True)
    return path
