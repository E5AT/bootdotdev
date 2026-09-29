"""Open-Meteo geocoding and forecast access."""

import json
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen
from typing import Any, Dict, List, Tuple

GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
NETWORK_TIMEOUT = 10


class WeatherError(Exception):
    """A user-displayable geocoding or forecast error."""


@dataclass(frozen=True)
class Location:
    latitude: float
    longitude: float
    name: str
    admin: str
    country: str
    timezone: str

    @property
    def display_name(self) -> str:
        return ", ".join(part for part in (self.name, self.admin, self.country) if part)


def _get_json(url: str, params: Dict[str, Any]) -> Dict[str, Any]:
    """Fetch and decode a JSON object from an API endpoint."""
    try:
        with urlopen(url + "?" + urlencode(params), timeout=NETWORK_TIMEOUT) as response:
            data = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        raise WeatherError("Weather service returned an HTTP error.") from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise WeatherError("Could not reach the weather service. Check your network connection.") from exc
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise WeatherError("Weather service returned malformed JSON.") from exc
    if not isinstance(data, dict):
        raise WeatherError("Weather service returned an invalid response.")
    return data


def geocode(city: str) -> Location:
    """Resolve a city and optional country hint to a location."""
    parts = [part.strip() for part in city.split(",", 1)]
    name, country_hint = parts[0], parts[1] if len(parts) > 1 else ""
    data = _get_json(GEOCODE_URL, {"name": name, "count": 10 if country_hint else 1, "language": "en", "format": "json"})
    results = data.get("results") or []
    if country_hint:
        hint = country_hint.casefold()
        results = [r for r in results if hint in (str(r.get("country_code", "")).casefold(), str(r.get("country", "")).casefold())]
    if not results:
        raise WeatherError("City not found. Check the name and country hint.")
    result = results[0]
    return Location(
        latitude=float(result["latitude"]), longitude=float(result["longitude"]),
        name=str(result.get("name", name)), admin=str(result.get("admin1", "")),
        country=str(result.get("country", "")), timezone=str(result.get("timezone", "auto")),
    )


def fetch(location: Location, hours: int) -> Tuple[List[float], List[float], List[str], int, int]:
    """Fetch hourly forecast, replacing null data with zero and counting gaps."""
    data = _get_json(FORECAST_URL, {
        "latitude": location.latitude, "longitude": location.longitude,
        "hourly": "precipitation_probability,precipitation", "forecast_hours": hours,
        "timezone": "auto",
    })
    hourly = data.get("hourly") or {}
    times = hourly.get("time") or []
    probabilities = hourly.get("precipitation_probability") or []
    volumes = hourly.get("precipitation") or []
    count = min(hours, len(times), len(probabilities), len(volumes))
    if count == 0:
        raise WeatherError("No hourly forecast data was returned.")
    gaps = sum(probabilities[i] is None or volumes[i] is None for i in range(count))
    return ([float(probabilities[i] or 0) for i in range(count)],
            [float(volumes[i] or 0) for i in range(count)], list(times[:count]), gaps, hours - count)
