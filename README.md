# Austin 78745 weather, climate and season dashboard

https://simnim.github.io/aus-weath/

One web page showing temperature, rain, wind, humidity and pollution for Austin, TX 78745 by day, week, month and year. It always shows the current El Niño / La Niña status and what it tends to mean here. Data refreshes hourly.

## Run it

```sh
python3 serve.py             # opens http://127.0.0.1:8745/
python3 serve.py --no-open   # do not open a browser
python3 serve.py --port 0    # pick a free port
```

`serve.py` needs Python 3.10+ and nothing else. Stop it with Ctrl+C.

**Outputs:** the terminal prints the dashboard address and one log line per page request. The result is the web page; no files are written. The browser keeps recent API data in `localStorage` (keys starting `atx78745:v3:`). Clear site data to force a full reload.

### Reading the page

| Column | Covers |
|---|---|
| Today | Midnight to midnight, recorded and forecast hours together |
| Next 7 days | Forecast, starting today |
| Last 30 days | Daily values up to yesterday |
| Last 12 months | The last 12 complete months |

- Dashed lines are 1991–2020 normals (temperature and rain only).
- The Humidity charts show relative humidity (purple, %) and dew point (teal, °F) on one scale, labeled in % on the left and °F on the right. Dew point shows better how muggy or dry the air feels.
- In every Temperature chart, the part of a line or bar below 32°F is light blue instead of orange.
- Predicted freeze days are named in the 7-day Temperature chart's caption (or counted, if the list is too long to fit beside a "⚠ stale" badge): the low, rounded, is 32°F or below, so a low of 32.4° counts but has no blue part. Today counts from midnight to midnight, so a freeze earlier this morning is included. When today has one, its hourly chart shows a blue line at 32°. In every Temperature chart whose scale goes below 32°F, that part has a light blue tint, whether or not a freeze is expected.
- The strip under the top tiles shows today's sun and moon. First and last light are civil twilight, when the sun is 6° below the horizon. The bar runs midnight to midnight: navy is night, orange twilight, yellow day. It has a tick every hour and labels at midnight (12a) and noon (12p). The white marker is now.
- Hover over a chart for values. Click it, or press Enter, for a table.
- With several alerts, the most severe is shown with a count, such as "+2". Hover for the full list.
- The top line ends with tomorrow's forecast and the next day with at least 0.01 in of rain. The rain part is hidden while an alert is active, alerts are unavailable or the forecast is stale, to leave room.
- The tiles also show today's high and low, the 7-day rain total and ozone. Hover over the Pollution tile for units.
- "⚠ stale" means the source is failing and older data is shown.
- The layout targets a 1920×1080 screen without scrolling. Narrower windows stack and scroll.
- Light or dark follows the system setting.

## How it works

`index.html` holds all the HTML, CSS and JavaScript, with no libraries, build step or keys. The browser requests data straight from the public APIs, so the page is the only thing loaded from this repo. `serve.py` serves that one file and returns 404 for anything else.

| Data | Source | Refetched after |
|---|---|---|
| Current, today, 7-day forecast | [Open-Meteo](https://open-meteo.com/en/docs) forecast | 1 hour |
| Air quality now and forecast | [Open-Meteo air quality](https://open-meteo.com/en/docs/air-quality-api) (CAMS model) | 1 hour |
| Alerts | [NWS API](https://www.weather.gov/documentation/services-web-api) | 1 hour |
| Temperature and rain history, normals, winters since 1950 | [NOAA ACIS](https://www.rcc-acis.org/), Austin-Bergstrom (KAUS) | 24 hours |
| Wind and humidity history | Open-Meteo archive | 24 hours |
| Air quality history | Open-Meteo air quality | 24 hours |
| El Niño status and outlook | NOAA Climate Prediction Center (CPC) bulletins through the NWS API | 24 hours |
| Rain and temperature odds at 78745 | CPC seasonal outlook through NOAA's map service | 24 hours |
| Niño 3.4 history | [NCEI ERSSTv5](https://www.ncei.noaa.gov/pub/data/cmb/ersst/v5/index/) | 24 hours |
| Sunrise, sunset, twilight, moon | Calculated in the page; no request | Every minute |

### El Niño status

1. The status is read from CPC's seasonal discussion and quoted with its date.
2. If that fails or is unclear, CPC's monthly discussion is used.
3. If both fail, the status is estimated from the Niño 3.4 index and labeled "Unofficial estimate".

The index is not the first choice because it differs from NOAA's official figure. For Sep–Nov 2026 it gives +3.14 °C (rebased to 1991–2020) against CPC's +2.73 °C.

The "typical effects" bullets are fixed text in `index.html`. The odds and the rain-by-phase chart are live. Winters are grouped by average Dec–Feb Niño 3.4: strong El Niño is +1.5 °C or more, El Niño +0.5 or more, La Niña −0.5 or less.

## API limits and usage policy

- **Open-Meteo:** free for [non-commercial use](https://open-meteo.com/en/terms) under 600 calls a minute, 5,000 an hour and 10,000 a day. Requests over two weeks count as several calls. One open browser uses roughly 150–300 a day. Attribution (CC BY 4.0) is in the page footer and must stay. Ads or subscriptions would make the use commercial.
- **NWS:** open data with an unpublished rate limit described as generous for typical use.
- **ACIS, NCEI and the NOAA map service:** I found no published request limit. The page makes at most six requests a day to these in total, apart from retries.

Responses are cached, so reloading does not refetch. Hourly refreshes are offset by up to 3 minutes between visitors. Hidden tabs wait. Failed sources retry after 1, 5, 10, 20, 40, then 60 minutes.

The NOAA map service is the least reliable source. In testing it sometimes returned a 504 error or left out the header browsers need. The rain or temperature odds then show "Unavailable" until a retry succeeds.

## Tradeoffs

| Choice | Gain | Cost |
|---|---|---|
| Browser calls the APIs directly | No server, keys or stored data; works on static hosting | Every visitor makes their own requests, and only sources that allow cross-site calls can be used |
| Hand-drawn SVG charts | No dependencies; repeatable tests | More chart code to maintain |
| Modeled air quality | Free, no key | Not a monitor reading, so it can differ from AirNow, whose key could not be hidden on a public page |
| Airport station for temperature and rain | Real measurements and official normals | About 7 miles from 78745, so local storms can be missed |
| Gridded model data for wind and humidity | One consistent source | No normals, and not directly comparable with the station |
| ACIS for long history | One small request | Long history covers only temperature and rain |
| Reading CPC prose | Official wording | A change in wording can break it, hence the fallbacks |
| 24-hour cache for history | Few requests | Yesterday's value can appear up to a day late |

Do not use this page for safety decisions. Use [weather.gov](https://www.weather.gov/ewx/).

## Tests

Requires [uv](https://docs.astral.sh/uv/).

```sh
uv run playwright install chromium   # once
uv run pytest
```

Tests never call live APIs. Every external request gets a recorded response from `tests/fixtures/`, an unknown request fails the test, and the clock is frozen at the recording time. They check that:

- every expected element is visible, uncut and not overlapping at 1920×1080 and 1920×940, with text at least 16px;
- every chart has plotted data;
- sun, twilight and moon times are within 2 minutes of US Naval Observatory values, and moon phases within 20 minutes;
- caching, hourly refresh, retries and failures behave as described above;
- predicted freeze days, including today, are marked, and days at 33°F or above are not;
- the layout still holds with severe weather, bad air, several alerts or every source stale;
- El Niño, La Niña, neutral and unreadable bulletins show the right status.

**Outputs:** `artifacts/dashboard-1080p-light.png`, `dashboard-1080p-dark.png`, and PNGs of the 940px-high, 1440px-wide, 390px-wide simulated extreme-weather (`extreme-*.png`) and simulated freeze (`freeze-*.png`) layouts. The folder is not committed.

`uv run python tests/capture_fixtures.py` re-records the main fixtures from the live APIs and saves `artifacts/live-1080p.png`. Tests that check specific values then need updating.

## Publishing on GitHub Pages

`.github/workflows/pages.yml` runs on every push to `main` (or by hand from the Actions tab). It runs the tests, then publishes only `index.html`. A failing test stops the deploy, and tests, fixtures and `serve.py` are never served. Screenshots from the CI run are attached to it as the `screenshots` artifact.

One-time setup:

1. Push the repo to GitHub. Pages is free for public repos on the Free plan.
2. **Settings → Pages → Build and deployment → Source: GitHub Actions.**
3. Push to `main`. The page appears at `https://<user>.github.io/<repo>/`.

Open-Meteo's non-commercial terms still apply to the public page, and its attribution must stay.
