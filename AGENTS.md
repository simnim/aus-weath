# Agent guide

One-page Austin 78745 weather dashboard. See `README.md` for sources and tradeoffs.

## Commands

- Run: `python3 serve.py --no-open`
- Test: `uv run pytest` (first time: `uv run playwright install chromium`)

## Layout

- `index.html`: the whole app. `SRC` defines each API's URL, cache lifetime and reducer.
- `serve.py`: local server, standard library only.
- `tests/routes.py`: maps API URLs to fixtures. Update it when adding a source.
- `.github/workflows/pages.yml`: runs the tests, then deploys only `index.html` to GitHub Pages.

## Rules

- No API keys, CDN assets, build step, or data files loaded by the page.
- Only use sources that allow cross-origin browser requests.
- Keep cache lifetimes at 1 hour or more, and keep the Open-Meteo attribution.
- Tests must never call live APIs. Run `tests/capture_fixtures.py` only when asked to refresh fixtures.
- Never present an estimated El Niño status as official.
- Escape API text with `esc()` or `textContent`.
- Everything must fit 1920×1080 without scrolling, with text at least 16px.
- After UI changes, run the tests and look at the PNGs in `artifacts/`.
