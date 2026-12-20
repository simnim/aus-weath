"""Map each external URL the page may request to a fixture name."""
import json
from pathlib import Path
from urllib.parse import parse_qs, urlparse

FIXTURES = Path(__file__).parent / "fixtures"


def source_of(url: str) -> str:
    """Return the fixture name for a URL. Unknown URLs raise, which fails the test."""
    u, q = urlparse(url), parse_qs(urlparse(url).query)
    if u.hostname == "api.open-meteo.com":
        return "forecast"
    if u.hostname == "archive-api.open-meteo.com":
        return "history"
    if u.hostname == "air-quality-api.open-meteo.com":
        return "airHistory" if "start_date" in q else "air"
    if u.hostname == "data.rcc-acis.org":
        elems = json.loads(q["params"][0])["elems"]
        if "interval" not in elems[0]:
            return "station"
        return "normals" if "normal" in elems[0] else "climate"
    if u.hostname == "mapservices.weather.noaa.gov":
        return "cpcRain" if "cpc_sea_precip" in u.path else "cpcTemp"
    if u.hostname == "www.ncei.noaa.gov" and u.path.endswith("el_nino.dat"):
        return "nino"
    if u.hostname == "api.weather.gov":
        if u.path == "/alerts/active":
            return "alerts"
        names = {"90D": "cpcSeason", "30D": "cpcMonth", "SST": "cpcOutlook"}
        parts = u.path.split("/")
        if parts[-1] == "latest" and parts[-2] in names:
            return names[parts[-2]]
    raise AssertionError(f"unexpected external request: {url}")
