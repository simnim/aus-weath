import json
from datetime import datetime, timedelta

import pytest

from tests.routes import FIXTURES

METRICS = ["temp", "rain", "wind", "hum", "aqi"]
SPANS = ["day", "week", "month", "year"]
CELLS = [f"{m}-{s}" for m in METRICS for s in SPANS]
ENSO = ["enso-status", "enso-quote", "enso-history", "enso-outlook", "enso-local", "enso-effects", "enso-winters", "enso-caveat"]
HOURLY = ["air", "alerts", "forecast"]
DAILY = ["airHistory", "climate", "cpcOutlook", "cpcRain", "cpcSeason", "cpcTemp", "history", "nino", "normals", "station"]
SKY = ["sky-sun", "sky-moon"]
BLOCKS = ["place", "alerts", "ahead", *SKY, "sources", "fresh", *[f"now-{m}" for m in METRICS], *CELLS, *ENSO]

# Every visible text run: its size, and whether it is cut off by the window or a clipping ancestor.
TEXT_AUDIT = """() => {
  const out = [], walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walk.nextNode()) {
    const n = walk.currentNode, el = n.parentElement;
    if (!n.data.trim() || el.closest('script,style,dialog,#tip')) continue;
    const r = document.createRange(); r.selectNodeContents(n);
    const b = r.getBoundingClientRect(); let cut = b.left < -1 || b.top < -1 || b.right > innerWidth + 1 || b.bottom > innerHeight + 1;
    for (let p = el; p && p !== document.body; p = p.parentElement) {
      const s = getComputedStyle(p); if (s.overflowX === 'visible' && s.overflowY === 'visible') continue;
      const c = p.getBoundingClientRect();
      // Line boxes are taller than glyphs, so allow a few pixels vertically.
      if (b.left < c.left - 1 || b.right > c.right + 1 || b.top < c.top - 4 || b.bottom > c.bottom + 4) cut = true;
    }
    out.push({ text: n.data.trim(), px: parseFloat(getComputedStyle(el).fontSize), cut });
  }
  return out;
}"""

OVERLAPS = """() => {
  const bad = [];
  for (const svg of document.querySelectorAll('.plot svg')) {
    const t = [...svg.querySelectorAll('text')].map(e => [e.textContent, e.getBoundingClientRect()]);
    for (let i = 0; i < t.length; i++) for (let j = i + 1; j < t.length; j++) {
      const a = t[i][1], b = t[j][1], x = Math.min(a.right, b.right) - Math.max(a.left, b.left), y = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
      if (x > 1 && y > 4) bad.push([svg.parentElement.id || svg.closest('.cell').id, t[i][0], t[j][0]]);
    }
  }
  return bad;
}"""


def assert_separate(page):
    """No two content blocks may overlap."""
    blocks = ["place", *CELLS, *[f"now-{m}" for m in METRICS], *SKY, *ENSO, "enso-fx-title", "sources", "fresh"]
    boxes = {f"#{b}": page.locator(f"#{b}").bounding_box() for b in blocks}
    boxes.update({f"h3 {i}": h.bounding_box() for i, h in enumerate(page.locator("#enso h3").all())})
    items = list(boxes.items())
    for i, (a, p) in enumerate(items):
        for b, q in items[i + 1:]:
            x = min(p["x"] + p["width"], q["x"] + q["width"]) - max(p["x"], q["x"])
            y = min(p["y"] + p["height"], q["y"] + q["height"]) - max(p["y"], q["y"])
            assert x <= 1 or y <= 1, f"{a} overlaps {b}"


def assert_layout(dash, height):
    page = dash.page
    assert page.evaluate("[document.documentElement.scrollWidth, document.documentElement.scrollHeight]") == [1920, height]
    for block in BLOCKS:
        item = page.locator(f"#{block}")
        assert item.is_visible(), block
        b = item.bounding_box()
        assert b["x"] >= 0 and b["y"] >= 0 and b["x"] + b["width"] <= 1920 and b["y"] + b["height"] <= height, block
    assert page.locator("#place").bounding_box()["height"] < 40, "header wrapped"
    assert_separate(page)
    spills = page.eval_on_selector_all("#place, .tile, .cap, #sky, #sky > div", "els => els.filter(e => e.scrollHeight > e.clientHeight + 1 || e.scrollWidth > e.clientWidth + 1).map(e => e.innerText)")
    assert spills == []
    audit = page.evaluate(TEXT_AUDIT)
    assert len(audit) > 200
    assert [t for t in audit if t["px"] < 16] == []
    assert [t["text"] for t in audit if t["cut"]] == []
    assert page.evaluate(OVERLAPS) == []


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_everything_is_visible_on_a_1080p_screen(make_dashboard, artifacts, scheme):
    dash = make_dashboard(scheme=scheme).open()
    dash.page.screenshot(path=artifacts / f"dashboard-1080p-{scheme}.png")
    assert_layout(dash, 1080)


def test_fits_below_browser_toolbars(make_dashboard, artifacts):
    dash = make_dashboard(height=940).open()
    dash.page.screenshot(path=artifacts / "dashboard-940.png")
    assert_layout(dash, 940)


@pytest.mark.parametrize("width, height", [(1440, 900), (390, 844)])
def test_smaller_screens_scroll_down_but_not_sideways(make_dashboard, artifacts, width, height):
    dash = make_dashboard(width, height).open()
    dash.page.screenshot(path=artifacts / f"dashboard-{width}.png", full_page=True)
    assert dash.page.evaluate("document.documentElement.scrollWidth") == width
    for block in BLOCKS:
        assert dash.page.locator(f"#{block}").is_visible(), block
    # El Niño comes after the Pollution charts and before the footer.
    box = lambda sel: dash.page.locator(sel).bounding_box()
    enso = box("#enso")
    for span in SPANS:
        cell = box(f"#aqi-{span}")
        assert cell["y"] + cell["height"] <= enso["y"], span
    assert enso["y"] + enso["height"] <= box("#foot")["y"]
    assert_separate(dash.page)
    assert dash.page.evaluate(OVERLAPS) == []


def test_current_values(dashboard):
    dashboard.open()
    sizes = dashboard.page.eval_on_selector_all(".tile .val", "els => els.map(e => parseFloat(getComputedStyle(e).fontSize))")
    assert len(sizes) == 5 and min(sizes) >= 28
    for metric, expected in {"temp": "54°", "rain": "0.00 in today", "wind": "5 mph from S", "hum": "45 %", "aqi": "43 PM2.5 17"}.items():
        assert expected in dashboard.text(f"#now-{metric}")


def test_tile_extras(dashboard):
    dashboard.open()
    for metric, expected in {"temp": "H 66° · L 38°", "rain": "7 days: 0.14 in", "wind": "", "hum": "", "aqi": f"Ozone {load('air')['current']['ozone']:.0f}"}.items():
        assert dashboard.text(f"#now-{metric} .extra") == expected


def test_header_looks_ahead(dashboard):
    dashboard.open()
    assert dashboard.text("#ahead") == "Tomorrow 47–64°, 6% rain · Next rain Sun, 0.04 in"


def test_header_when_no_rain_is_forecast(dashboard):
    forecast = load("forecast")
    forecast["daily"]["precipitation_sum"] = [0.5, 0.004, 0, None, 0, 0, 0]  # today's rain is not "next"
    dashboard.overrides["forecast"] = json.dumps(forecast)
    assert dashboard.open().text("#ahead").endswith("No rain in 7-day forecast")
    assert_layout(dashboard, 1080)


def test_header_uses_dates_after_midnight(dashboard):
    """Data fetched on Saturday and still shown on Sunday must describe Monday as tomorrow."""
    dashboard.open()
    dashboard.overrides["forecast"] = 500
    dashboard.page.clock.fast_forward("04:00:00")
    dashboard.settle()
    daily = load("forecast")["daily"]
    assert dashboard.text("#season").startswith("Sun Dec 20")
    assert dashboard.text("#ahead").startswith(f"Tomorrow {daily['temperature_2m_min'][2]:.0f}–{daily['temperature_2m_max'][2]:.0f}°")
    assert dashboard.text("#now-temp .extra") == f"H {daily['temperature_2m_max'][1]:.0f}° · L {daily['temperature_2m_min'][1]:.0f}°"
    assert_layout(dashboard, 1080)


def test_sun_and_moon_strip(dashboard):
    sun = dashboard.open().text("#sky-sun")
    for part in ["First light 6:56 AM", "Sunrise 7:22 AM", "Sunset 5:34 PM", "Last light 6:01 PM", "Daylight 10h 12m"]:
        assert part in sun
    moon = dashboard.text("#sky-moon")
    assert "Waxing gibbous, 79% lit" in moon
    assert moon.index("Next full Dec 23") < moon.index("Next new Jan 7")
    assert moon.index("Sets 2:2") < moon.index("Rises 1:4")


# US Naval Observatory times for 30.21, -97.80, in Austin local time.
@pytest.mark.parametrize("date, dawn, rise, set_, dusk, moon", [
    ("2026-12-19", "06:56", "07:22", "17:34", "18:01", [("set", "02:29"), ("rise", "13:44")]),
    ("2026-06-21", "06:03", "06:30", "20:36", "21:04", [("set", "01:04"), ("rise", "13:27")]),
])
def test_sun_and_moon_times_match_usno(dashboard, date, dawn, rise, set_, dusk, moon):
    got = dashboard.open().page.evaluate("""d => {
      const local = t => new Date(t).toLocaleString('sv-SE', { timeZone: TZ }).slice(0, 16);
      return { sun: [...sunTimes(d, CIVIL), ...sunTimes(d, SUNRISE)].map(local), moon: moonEvents(d).map(e => [e.up ? 'rise' : 'set', local(e.t)]) };
    }""", date)

    def close(shown, expected):
        return abs(datetime.fromisoformat(shown) - datetime.fromisoformat(f"{date} {expected}")) <= timedelta(minutes=2)

    assert all(close(a, b) for a, b in zip(got["sun"], [dawn, dusk, rise, set_], strict=True)), got
    assert [k for k, _ in got["moon"]] == [k for k, _ in moon]
    assert all(close(a, b) for (_, a), (_, b) in zip(got["moon"], moon, strict=True)), got


def test_moon_phases_match_usno(dashboard):
    """Phase times are USNO, in UTC."""
    page = dashboard.open().page
    for angle, expected in {180: "2026-12-24T01:28Z", 270: "2026-12-30T18:59Z", 0: "2027-01-07T20:24Z", 90: "2027-01-15T20:34Z"}.items():
        assert page.evaluate("([a, t]) => Math.abs(nextPhase(Date.now(), a) - Date.parse(t)) / 60e3", [angle, expected]) < 20
    names = page.evaluate("['2026-12-22', '2026-12-23', '2026-12-24', '2026-12-30', '2027-01-02', '2027-01-07', '2027-01-10'].map(d => phaseName(d, dayStart(d) + 12 * HOUR))")
    assert names == ["Waxing gibbous", "Full moon", "Waning gibbous", "Last quarter", "Waning crescent", "New moon", "Waxing crescent"]


@pytest.mark.parametrize("date, text", [("2026-12-29", "No moonrise today"), ("2027-01-14", "No moonset today")])
def test_days_without_a_moonrise_or_moonset(dashboard, date, text):
    dashboard.open().page.evaluate("d => renderSky(d)", date)
    assert text in dashboard.text("#sky-moon")
    assert_layout(dashboard, 1080)


def test_strip_stays_one_line_tall_all_year(dashboard):
    heights, widths = dashboard.open().page.evaluate("""() => {
      const real = Date.now, sky = document.getElementById('sky'), h = new Set(), w = [];
      for (let i = 0, d = today(); i < 366; i++, d = addDays(d, 1)) {
        Date.now = () => dayStart(d) + 12 * HOUR; renderSky(d); h.add(sky.offsetHeight); w.push(sky.scrollWidth - sky.clientWidth);
      }
      Date.now = real; return [[...h], Math.max(...w)];
    }""")
    assert len(heights) == 1 and heights[0] <= 52 and widths <= 0


def test_daylight_saving_days(dashboard):
    hours = "d => (dayStart(addDays(d, 1)) - dayStart(d)) / HOUR"
    page = dashboard.open().page
    assert [page.evaluate(hours, d) for d in ["2027-03-14", "2026-11-01", "2026-12-19"]] == [23, 25, 24]


@pytest.mark.parametrize("date, hours", [("2026-12-19", 24), ("2027-03-14", 23), ("2026-11-01", 25)])
def test_sun_bar_marks_every_hour(dashboard, date, hours):
    ticks, noon = dashboard.open().page.evaluate("""d => {
      renderSky(d);
      const at = e => Math.round(dayStart(d) / 60e3 + parseFloat(e.style.left) / 100 * (dayStart(addDays(d, 1)) - dayStart(d)) / 60e3) * 60e3;
      return [[...document.querySelectorAll('#sky-bar b')].map(e => clock(at(e))), clock(at(document.querySelector('#sky-bar span.lit')))];
    }""", date)
    # Midnight is the bar's two ends, so it needs no tick.
    assert len(ticks) == hours - 1 and all(":00 " in t for t in ticks), ticks
    assert noon == "12:00 PM" and ticks.count(noon) == 1


@pytest.mark.parametrize("width, height", [(1920, 1080), (390, 844)])
def test_sun_bar_labels_do_not_overlap(make_dashboard, width, height):
    labels = make_dashboard(width, height).open().page.locator("#sky-bar span")
    assert labels.all_inner_texts() == ["12a", "12p", "12a"]
    a, b, c = [e.bounding_box() for e in labels.all()]
    assert a["x"] + a["width"] < b["x"] and b["x"] + b["width"] < c["x"]


@pytest.mark.parametrize("width, height", [(1920, 1080), (390, 844)])
def test_now_marker_never_covers_a_sun_bar_label(make_dashboard, width, height):
    covered = make_dashboard(width, height).open().page.evaluate("""() => {
      const real = Date.now, d = today(), bad = [], box = e => e.getBoundingClientRect();
      for (let m = 0; m < 1440; m += 5) {
        Date.now = () => dayStart(d) + m * 60e3; renderSky(d);
        const bar = box(document.getElementById('sky-bar')), i = box(document.querySelector('#sky-bar i'));
        for (const e of document.querySelectorAll('#sky-bar span')) { const b = box(e);
          if ((b.right > i.left && b.left < i.right) || b.left < bar.left || b.right > bar.right) bad.push([m, e.textContent]); }
      }
      Date.now = real; return bad;
    }""")
    assert covered == []


def test_sun_and_moon_need_no_api(dashboard):
    dashboard.overrides.update({name: 503 for name in [*HOURLY, *DAILY, "cpcMonth"]})
    dashboard.open()
    assert "Sunrise 7:22 AM" in dashboard.text("#sky-sun") and "Waxing gibbous" in dashboard.text("#sky-moon")


@pytest.mark.parametrize("cell", CELLS)
def test_every_chart_has_plotted_marks(dashboard, cell):
    if cell == "rain-day":  # the recorded day is dry, which must be stated rather than left blank
        assert "No rain expected" in dashboard.open().text("#rain-day")
        return
    dashboard.open()
    boxes = dashboard.page.eval_on_selector_all(f"#{cell} .mark", "els => els.map(e => { const b = e.getBoundingClientRect(); return b.width * b.height; })")
    assert boxes and max(boxes) > 20


@pytest.mark.parametrize("height", [1080, 940])
def test_y_axes_are_detailed(make_dashboard, height):
    axes = make_dashboard(height=height).open().page.evaluate("""() => Object.fromEntries([...document.querySelectorAll('.plot svg')]
      .filter(s => s.querySelector('.ylab')).map(s => [s.parentElement.id || s.closest('.cell').id,
        { labels: [...s.querySelectorAll('.ylab')].map(e => +e.textContent), ticks: s.querySelectorAll('.ytick').length }]))""")
    assert set(axes) == {*CELLS, "enso-history", "enso-outlook"}
    for name, axis in axes.items():
        labels = axis["labels"]
        steps = [b - a for a, b in zip(labels, labels[1:])]
        # On short screens, axes of 0 to 0.1 inch and 0 to 10 mph only have room for a label in the middle.
        assert len(labels) >= (3 if height == 940 and name in ("rain-day", "rain-week", "wind-day") else 4), (name, labels)
        if name.startswith(("temp", "hum")) or (name.startswith("wind") and labels[-1] > 10):
            assert all(v % 5 == 0 for v in labels), (name, labels)
        assert steps[0] > 0 and all(s == pytest.approx(steps[0]) for s in steps), (name, labels)
        assert axis["ticks"] == 2 * len(labels) - 1, name  # one per label and one halfway between
    assert axes["enso-history"]["labels"] == axes["enso-outlook"]["labels"]


def test_temperature_labels_are_multiples_of_five(dashboard):
    dashboard.open()
    bad = dashboard.page.evaluate("""() => { const bad = [];
      for (let lo = -5; lo < 110; lo++) for (let span = 0; span < 90; span++) for (const fit of [3, 4, 5, 7, 10]) {
        const y = rangeTicks([lo, lo + span])(fit);
        if (y.some(v => v % 5) || y.length < 3 || y.length > fit + 1 || y[0] > lo || y.at(-1) < lo + span) bad.push([lo, span, fit, y]);
      } return bad.slice(0, 5); }""")
    assert bad == []


def test_station_summary_matches_source_data(dashboard):
    """Hand-check against the raw fixture, independent of the page's own parsing."""
    rows = json.loads((FIXTURES / "station.json").read_text())["data"]
    rain = sum(0 if r[3] == "T" else float(r[3]) for r in rows if r[3] != "M")
    dashboard.open()
    assert f"Total {rain:.2f} in" in dashboard.text("#rain-month")
    months = json.loads((FIXTURES / "climate.json").read_text())["data"][-12:]
    total = sum(0 if r[3] == "T" else float(r[3]) for r in months if r[3] != "M")
    shown = float(dashboard.text("#rain-year").split()[1])
    assert shown == pytest.approx(total, abs=0.051)  # one decimal shown; exact ties may round either way


def test_tooltip_and_table(dashboard):
    page = dashboard.open().page
    page.locator("#temp-year .plot").hover()
    assert "Avg high" in dashboard.text("#tip")
    page.locator("#rain-year").click()
    assert page.locator("dialog tr").count() == 13
    page.keyboard.press("Escape")
    page.locator("#hum-week").press("Enter")
    assert page.locator("dialog tr").count() == 8


def test_chart_tooltips_say_click_for_details(dashboard):
    page = dashboard.open().page
    for cell in page.locator("#grid .cell").all():
        cell.locator(".plot").hover()
        assert dashboard.text("#tip").endswith("Click for more details")
    page.locator("#enso-history").hover()
    assert "Click" not in dashboard.text("#tip")  # this chart has no table


def test_year_temperature_shows_monthly_extremes(dashboard):
    page = dashboard.open().page
    page.locator("#temp-year .plot").hover()
    assert all(n in dashboard.text("#tip") for n in ["Highest: ", "Lowest: "])
    page.locator("#temp-year").click()
    rows = [r.locator("th,td").all_inner_texts() for r in page.locator("dialog tr").all()]
    high, low = rows[0].index("Highest"), rows[0].index("Lowest")
    months = json.loads((FIXTURES / "climate.json").read_text())["data"][-12:]
    assert [(r[high], r[low]) for r in rows[1:]] == [(f"{m[4]}°F", f"{m[5]}°F") for m in months]


def test_first_load_fetches_each_source_once(dashboard):
    assert sorted(dashboard.open().calls) == sorted(HOURLY + DAILY)


def test_reload_within_the_hour_uses_the_cache(dashboard):
    dashboard.open().calls.clear()
    dashboard.page.reload()
    dashboard.settle()
    assert dashboard.calls == []
    assert "54°" in dashboard.text("#now-temp")


def test_hourly_and_daily_refresh(dashboard):
    dashboard.open().calls.clear()
    dashboard.page.clock.fast_forward("55:00")
    dashboard.settle()
    assert dashboard.calls == []
    dashboard.page.clock.fast_forward("10:00")  # 65 min: past the hour plus up to 3 min of jitter
    dashboard.settle()
    assert sorted(dashboard.calls) == HOURLY
    dashboard.calls.clear()
    dashboard.page.clock.fast_forward("24:00:00")
    dashboard.settle()
    assert sorted(dashboard.calls) == sorted(HOURLY + DAILY)


def test_hidden_tab_waits(dashboard):
    dashboard.open().calls.clear()
    hide = "v => { Object.defineProperty(document, 'hidden', { value: v, configurable: true }); document.dispatchEvent(new Event('visibilitychange')); }"
    dashboard.page.evaluate(hide, True)
    dashboard.page.clock.fast_forward("03:00:00")
    dashboard.settle()
    assert dashboard.calls == []
    dashboard.page.evaluate(hide, False)
    dashboard.settle()
    assert sorted(dashboard.calls) == HOURLY


def test_enso_status_from_cpc(dashboard):
    dashboard.open()
    assert dashboard.text("#enso-status") == "Very strong El Niño"
    quote = dashboard.text("#enso-quote")
    assert "A very strong El Nino event continues" in quote and "NOAA CPC, Dec 17 2026" in quote
    assert "Unofficial" not in quote
    local = dashboard.text("#enso-local")
    assert "Jan–Mar 2027" in local and "Leans wetter" in local and "33–40% chance" in local and "Equal chances" in local
    caveat = dashboard.text("#enso-caveat")
    assert "7 strong El Niño winters" in caveat and "4.5 in (2016)" in caveat and "24.5 in (1992)" in caveat


@pytest.mark.parametrize("fixture, status, effect", [
    ("pmd90_nina.txt", "Weak La Niña", "drier winter"),
    ("pmd90_neutral.txt", "ENSO-neutral", "no steady push"),
])
def test_other_phases(dashboard, fixture, status, effect):
    dashboard.override_text("cpcSeason", fixture)
    dashboard.open()
    assert dashboard.text("#enso-status") == status
    assert effect in dashboard.text("#enso-effects")
    assert_layout(dashboard, 1080)


def test_unreadable_text_uses_cpc_monthly(dashboard):
    dashboard.override_text("cpcSeason", "pmd90_unreadable.txt")
    dashboard.open()
    assert dashboard.calls.count("cpcMonth") == 1
    assert "El Niño" in dashboard.text("#enso-status")
    assert "Unofficial" not in dashboard.text("#enso-quote")


@pytest.mark.parametrize("failure", ["unreadable", "down"])
def test_index_fallback_is_marked_unofficial(dashboard, failure):
    for name in ("cpcSeason", "cpcMonth"):
        if failure == "down":
            dashboard.overrides[name] = 503
        else:
            dashboard.override_text(name, "pmd90_unreadable.txt")
    dashboard.open()
    assert dashboard.text("#enso-status") == "Very strong El Niño"
    assert "Unofficial estimate" in dashboard.text("#enso-quote")


def test_status_never_blank_when_all_enso_sources_fail(dashboard):
    dashboard.overrides.update(cpcSeason=503, cpcMonth=503, nino=503)
    dashboard.open()
    assert dashboard.text("#enso-status") == "Status unavailable"
    assert dashboard.page.locator("#enso-quote a").count() == 1


def test_alerts(dashboard):
    dashboard.overrides["alerts"] = (FIXTURES / "alerts_active.json").read_text()
    dashboard.open()
    assert dashboard.text("#alerts") == "⚠ Flash Flood Warning +1"  # the fixture lists the milder alert first
    assert_layout(dashboard, 1080)


def load(name):
    return json.loads((FIXTURES / f"{name}.json").read_text())


@pytest.mark.parametrize("height", [1080, 940])
@pytest.mark.parametrize("aqi, label", [(140, "Unhealthy for some"), (260, "Very unhealthy")])
def test_extreme_weather_still_fits(make_dashboard, artifacts, height, aqi, label):
    """Longest realistic text in every slot: severe storms, record heat, bad air, many alerts."""
    forecast, air = load("forecast"), load("air")
    forecast["current"].update(temperature_2m=109.6, apparent_temperature=117.8, weather_code=95, wind_speed_10m=48.2,
                               wind_gusts_10m=81.4, wind_direction_10m=225, relative_humidity_2m=100, dew_point_2m=79.6)
    daily, hourly = forecast["daily"], forecast["hourly"]
    daily["temperature_2m_max"] = [108.4, 109.6, 110.2, 107.1, 106.3, 105.0, 104.2]
    daily["temperature_2m_min"] = [80.1] * 7
    daily["precipitation_sum"] = [10.25, 4.5, 0, 1.25, 0, 0, 12.5]
    daily["precipitation_probability_max"] = [100] * 7
    daily["wind_speed_10m_max"], daily["wind_gusts_10m_max"] = [48.2] * 7, [81.4] * 7
    hourly["temperature_2m"] = [80 + i % 24 for i in range(168)]
    hourly["dew_point_2m"], daily["dew_point_2m_mean"] = [79.6] * 168, [79.6] * 7
    hourly["precipitation"], hourly["precipitation_probability"] = [0.43] * 168, [100] * 168
    hourly["wind_gusts_10m"] = [81.4] * 168
    air["current"].update(us_aqi=aqi, pm2_5=188.4, ozone=210)
    air["hourly"]["us_aqi"] = [None if v is None else aqi for v in air["hourly"]["us_aqi"]]
    events = ["Severe Thunderstorm Warning", "Flash Flood Warning", "Flood Watch", "Extreme Heat Warning"]
    dash = make_dashboard(height=height)
    dash.overrides.update(forecast=json.dumps(forecast), air=json.dumps(air),
                          alerts=json.dumps({"features": [{"properties": {"event": e, "headline": e}} for e in events]}))
    dash.open()
    dash.page.screenshot(path=artifacts / f"extreme-{height}-aqi{aqi}.png")
    assert label in dash.text("#now-aqi") and "Thunderstorm" in dash.text("#now-temp")
    assert dash.text("#alerts").startswith("⚠ Severe Thunderstorm Warning")
    assert "Extreme Heat Warning" in dash.page.locator("#alerts").get_attribute("title")
    assert_layout(dash, height)


def freeze_forecast(lows, hours=None):
    """The recorded forecast (Sat Dec 19 to Fri Dec 25) with new daily lows and, optionally, today's 24 temperatures."""
    forecast = load("forecast")
    forecast["daily"]["temperature_2m_min"] = lows
    if hours:
        forecast["hourly"]["temperature_2m"][:24] = hours
    return json.dumps(forecast)


def week_blue(dash):
    """For each bar in the 7-day chart, whether it reaches the light blue part below 32."""
    return dash.page.evaluate("""() => {
      const svg = document.querySelector('#temp-week svg'), g = svg.querySelector('linearGradient'), n = (e, a) => +e.getAttribute(a);
      const [above, below] = g.querySelectorAll('stop'), top = n(g, 'y1') + n(above, 'offset') * (n(g, 'y2') - n(g, 'y1'));
      if (above.getAttribute('stop-color') !== 'var(--temp)' || below.getAttribute('stop-color') !== 'var(--cold)' || n(above, 'offset') !== n(below, 'offset')) return 'wrong colors';
      if (Math.abs(top - n(svg.querySelector('.cold'), 'y')) > .01) return 'wrong height';
      return [...svg.querySelectorAll('.mark')].map(e => e.getAttribute('fill') === `url(#${g.id})` && n(e, 'y') + n(e, 'height') > top + .01);
    }""")


@pytest.mark.parametrize("height", [1080, 940])
def test_freeze_days_are_marked(make_dashboard, artifacts, height):
    dash = make_dashboard(height=height)
    # 32.4 shows as 32° and counts; 32.6 shows as 33° and does not.
    dash.overrides["forecast"] = freeze_forecast([27.6, 32.6, 30.0, 32.4, 40.0, 25.0, 39.0], [27.6, 28, 29, 30] + [45] * 20)
    page = dash.open().page
    page.screenshot(path=artifacts / f"freeze-{height}.png")
    assert dash.text("#temp-week .cap") == "Freeze: today, Mon–Tue, Thu"
    assert week_blue(dash) == [True, False, True, False, False, True, False]
    assert dash.text("#temp-day .cap") == "High 45° · Low 28° · freeze"
    assert page.locator(".freeze").count() == page.locator("#temp-day .freeze").count() == 1
    assert_layout(dash, height)
    page.locator("#temp-week .mark").first.hover()
    assert "Freeze: Yes" in dash.text("#tip")
    page.locator("#temp-week").click()
    assert page.locator("dialog td:last-child").all_inner_texts() == ["Yes", "No", "Yes", "Yes", "No", "Yes", "No"]


def test_freeze_all_week(dashboard):
    dashboard.overrides["forecast"] = freeze_forecast([20.0] * 7, [20 + i % 8 for i in range(24)])
    dashboard.open()
    assert dashboard.text("#temp-week .cap") == "Freeze: today–Fri"
    line, plot = (dashboard.page.locator(f"#temp-day {s}").bounding_box() for s in (".freeze", ".plot"))
    assert plot["y"] <= line["y"] <= plot["y"] + plot["height"]
    assert_layout(dashboard, 1080)


@pytest.mark.parametrize("lows, fresh, stale", [
    ([30, 40, 30, 30, 40, 30, 30], "today, Mon–Tue, Thu–Fri", "5 days"),
    ([30, 40, 30, 40, 30, 40, 30], "today, Mon, Wed, Fri", "4 days"),
    ([30, 30, 40, 30, 30, 30, 40], "today–Sun, Tue–Thu", "today–Sun, Tue–Thu"),
])
def test_long_freeze_captions_fit(dashboard, lows, fresh, stale):
    dashboard.overrides["forecast"] = freeze_forecast(lows, [10] * 12 + [45] * 12)
    dashboard.open()
    assert dashboard.text("#temp-week .cap") == f"Freeze: {fresh}"
    assert_layout(dashboard, 1080)
    dashboard.overrides["forecast"] = 500
    dashboard.page.clock.fast_forward("02:00:00")
    dashboard.settle()
    caption = dashboard.text("#temp-week .cap")
    assert "stale" in caption and caption.endswith(f"Freeze: {stale}")
    assert_layout(dashboard, 1080)


def test_no_freeze_shown_without_one(dashboard):
    dashboard.overrides["forecast"] = freeze_forecast([37.8, None, 59.2, 59.6, 44.0, 37.2, 39.4])  # a missing low is not a freeze
    dashboard.open()
    assert dashboard.text("#temp-week .cap") == "Highs 59–74° · coldest 37°"
    assert dashboard.text("#temp-day .cap") == "High 66° · Low 38°"
    assert not any(week_blue(dashboard)) and len(week_blue(dashboard)) == 6
    assert dashboard.page.locator(".freeze").count() == 0


def test_below_freezing_is_tinted(dashboard):
    dashboard.open()
    page = dashboard.page
    for chart in ("day", "week", "month", "year"):
        assert page.locator(f"#temp-{chart} .cold").count() == 1
    assert page.locator(".cold").count() == 4


def test_freezing_tint_starts_at_32_and_stays_in_the_plot(dashboard):
    forecast = json.loads(freeze_forecast([20.0] * 7, [20 + i % 8 for i in range(24)]))
    forecast["daily"]["temperature_2m_max"] = [28.0] * 7  # the whole week's scale is below 32
    dashboard.overrides["forecast"] = json.dumps(forecast)
    page = dashboard.open().page
    assert page.locator("#temp-day .cold").get_attribute("y") == page.locator("#temp-day .freeze").get_attribute("y1")
    tint, plot = (page.locator(f"#temp-week {s}").bounding_box() for s in (".cold", ".plot"))
    assert tint["height"] > 0
    assert plot["y"] <= tint["y"] and tint["y"] + tint["height"] <= plot["y"] + plot["height"]


def test_no_freezing_tint_in_warm_weather(dashboard):
    forecast = json.loads(freeze_forecast([75.0] * 7, [75 + i % 20 for i in range(24)]))
    forecast["daily"]["temperature_2m_max"] = [95.0] * 7
    dashboard.overrides["forecast"] = json.dumps(forecast)
    dashboard.open()
    assert dashboard.page.locator("#temp-day .cold, #temp-week .cold").count() == 0
    assert dashboard.page.locator("#temp-day .mark").get_attribute("stroke") == "var(--temp)"


def test_history_asks_for_fahrenheit(dashboard):
    assert "temperature_unit=fahrenheit" in dashboard.open().page.evaluate("SRC.history.url()")


@pytest.mark.parametrize("cell", [f"hum-{s}" for s in SPANS])
def test_dew_point_in_tooltip_and_table(dashboard, cell):
    page = dashboard.open().page
    page.locator(f"#{cell} .plot").hover()
    assert all(n in dashboard.text("#tip").lower() for n in ["humidity: ", "dew point: "])
    page.locator(f"#{cell}").click()
    first = page.locator("dialog tr").nth(1).locator("td").all_inner_texts()
    assert len(first) == 3 and first[1].endswith("%") and first[2].endswith("°F")


def test_humidity_row_plots_humidity_and_dew_point(dashboard):
    page = dashboard.open().page
    for span in SPANS:
        strokes = page.eval_on_selector_all(f"#hum-{span} .mark", "els => els.map(e => e.getAttribute('stroke'))")
        assert strokes == ["var(--dew)", "var(--hum)"], span
    daily = load("history")["daily"]
    hum, dew = (sum(daily[k][-30:]) / 30 for k in ("relative_humidity_2m_mean", "dew_point_2m_mean"))
    assert dashboard.text("#hum-month .cap") == f"Average {hum:.0f}% · dew point {dew:.0f}°"


@pytest.mark.parametrize("height", [1080, 940])
def test_dew_point_has_its_own_labels_on_the_right(make_dashboard, height):
    page = make_dashboard(height=height).open().page
    for span in SPANS:
        left, right = (page.locator(f"#hum-{span} {c}") for c in (".ylab", ".yright"))
        assert right.all_text_contents() == [f"{t}°" for t in left.all_text_contents()], span
        plot, label = page.locator(f"#hum-{span} .plot").bounding_box(), right.last.bounding_box()
        assert plot["x"] + plot["width"] / 2 < label["x"] and label["x"] + label["width"] <= plot["x"] + plot["width"], span
    assert page.locator(".yright").count() == page.locator("[id^=hum-] .yright").count()


def test_dew_point_below_zero_stays_in_the_plot(dashboard):
    forecast = load("forecast")
    forecast["hourly"]["dew_point_2m"] = [-6.0] * 168
    dashboard.overrides["forecast"] = json.dumps(forecast)
    page = dashboard.open().page
    assert page.locator("#hum-day .ylab").first.text_content().startswith("-")
    assert_layout(dashboard, 1080)


@pytest.mark.parametrize("height", [1080, 940])
def test_row_headings_fit_their_rows(make_dashboard, height):
    page = make_dashboard(height=height).open().page
    for i, metric in enumerate(["temp", "rain", "hum", "wind", "aqi"]):
        head, cell = page.locator(".rowhead").nth(i).bounding_box(), page.locator(f"#{metric}-day").bounding_box()
        assert head["y"] >= cell["y"] - 1 and head["y"] + head["height"] <= cell["y"] + cell["height"] + 1, metric


def test_failed_alerts_do_not_claim_all_clear(dashboard):
    dashboard.overrides["alerts"] = 500
    assert "unavailable" in dashboard.open().text("#alerts")
    assert_layout(dashboard, 1080)


def test_one_failed_source_leaves_the_rest_working_and_backs_off(dashboard):
    dashboard.overrides["history"] = 429
    dashboard.open()
    for cell in CELLS:
        failed = cell in ("wind-month", "wind-year", "hum-month", "hum-year")
        assert ("Unavailable" in dashboard.text(f"#{cell}")) == failed, cell
    dashboard.page.clock.fast_forward("02:00")  # quick first retry, then a 5 minute wait
    dashboard.settle()
    assert dashboard.calls.count("history") == 2
    dashboard.page.clock.fast_forward("04:00")
    dashboard.settle()
    assert dashboard.calls.count("history") == 2
    del dashboard.overrides["history"]
    dashboard.page.clock.fast_forward("02:00")
    dashboard.settle()
    assert dashboard.calls.count("history") == 3
    assert "Windiest" in dashboard.text("#wind-month")


def test_old_data_is_kept_and_marked_stale(dashboard):
    dashboard.open()
    dashboard.overrides["forecast"] = 500
    dashboard.page.clock.fast_forward("02:00:00")
    dashboard.settle()
    assert "stale" in dashboard.text("#temp-day") and "High" in dashboard.text("#temp-day")
    assert "stale" in dashboard.text("#updated")
    assert "stale" not in dashboard.text("#temp-month")
    dashboard.overrides["air"] = 500
    dashboard.page.clock.fast_forward("02:00:00")
    dashboard.settle()
    assert_layout(dashboard, 1080)


def test_layout_holds_when_every_source_is_stale(dashboard):
    dashboard.open()
    dashboard.overrides.update({name: 500 for name in [*HOURLY, *DAILY, "cpcMonth"]})
    dashboard.page.clock.fast_forward("48:00:00")
    dashboard.settle()
    assert all("stale" in dashboard.text(f"#{cell}") for cell in CELLS)
    assert dashboard.text("#enso-status") == "Very strong El Niño"
    assert_layout(dashboard, 1080)


def test_text_from_apis_is_escaped(dashboard):
    dashboard.overrides["cpcRain"] = json.dumps({"features": [{"attributes": {"valid_seas": "<img src=x onerror=boom()>", "prob": 33, "cat": "Above"}}]})
    dashboard.open()
    assert dashboard.page.locator("#enso-local img").count() == 0
