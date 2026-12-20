"""Record one live page load as test fixtures and save artifacts/live-1080p.png.

Run by hand only: uv run python tests/capture_fixtures.py
It makes a single request per source. Tests never call live APIs.
"""
import json
import sys
import threading
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from serve import make_server  # noqa: E402
from tests.routes import FIXTURES, source_of  # noqa: E402


def main() -> None:
    server = make_server(0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    responses = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1920, "height": 1080})
        page.on("console", lambda m: print("console:", m.text))
        page.on("pageerror", lambda e: print("page error:", e))
        page.on("response", lambda r: responses.append(r))
        page.goto(f"http://127.0.0.1:{server.server_address[1]}/")
        page.wait_for_load_state("networkidle", timeout=90_000)
        (ROOT / "artifacts").mkdir(exist_ok=True)
        page.screenshot(path=ROOT / "artifacts/live-1080p.png")
        for response in responses:
            if "127.0.0.1" in response.url or response.url.startswith("data:"):
                continue
            name = source_of(response.url)
            body = response.text()
            print(response.status, name, len(body))
            if not response.ok:
                continue
            if name == "nino":
                body = "\n".join(line for line in body.splitlines() if int(line.split()[0]) >= 1949) + "\n"
                (FIXTURES / "nino.txt").write_text(body)
            else:
                (FIXTURES / f"{name}.json").write_text(json.dumps(json.loads(body), separators=(",", ":"), ensure_ascii=False) + "\n")
        (FIXTURES / "captured_at.txt").write_text(time.strftime("%Y-%m-%dT%H:%M:%SZ\n", time.gmtime()))
        browser.close()
    server.shutdown()


if __name__ == "__main__":
    main()
