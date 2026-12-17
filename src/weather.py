"""Weather from Open-Meteo (free, no API key). Never raises: returns {'ok': False, ...} on failure."""
import logging
from datetime import datetime

from src.http_util import fetch_json

log = logging.getLogger("weather_news")

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
AIR_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"

WMO = {
    0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
    45: "Fog", 48: "Rime fog", 51: "Light drizzle", 53: "Drizzle",
    55: "Heavy drizzle", 56: "Freezing drizzle", 57: "Heavy freezing drizzle",
    61: "Light rain", 63: "Rain", 65: "Heavy rain", 66: "Freezing rain",
    67: "Heavy freezing rain", 71: "Light snow", 73: "Snow", 75: "Heavy snow",
    77: "Snow grains", 80: "Light showers", 81: "Showers", 82: "Violent showers",
    85: "Snow showers", 86: "Heavy snow showers", 95: "Thunderstorm",
    96: "Thunderstorm with hail", 99: "Severe thunderstorm with hail",
}


def aqi_label(aqi):
    if aqi is None:
        return "n/a"
    for limit, name in ((50, "Good"), (100, "Moderate"), (150, "Unhealthy for sensitive groups"),
                        (200, "Unhealthy"), (300, "Very unhealthy")):
        if aqi <= limit:
            return name
    return "Hazardous"


def _clock(iso):
    try:
        return datetime.fromisoformat(iso).strftime("%I:%M %p").lstrip("0")
    except (TypeError, ValueError):
        return "n/a"


def _fetch_air_quality(lat, lon):
    """Optional extra; any failure just means 'not available'."""
    try:
        data = fetch_json(AIR_URL, {"latitude": lat, "longitude": lon,
                                    "current": "us_aqi", "timezone": "auto"}, retries=2)
        return (data.get("current") or {}).get("us_aqi")
    except Exception as e:
        log.warning("Air quality unavailable: %s", e)
        return None


def get_weather(location, lat, lon):
    try:
        data = fetch_json(FORECAST_URL, {
            "latitude": lat, "longitude": lon,
            "current": "temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m",
            "daily": "temperature_2m_max,temperature_2m_min,sunrise,sunset,precipitation_probability_max",
            "timezone": "auto", "forecast_days": 1, "wind_speed_unit": "kmh",
        })
        cur, day = data["current"], data["daily"]
        now = datetime.fromisoformat(cur["time"])
        aqi = _fetch_air_quality(lat, lon)
        return {
            "ok": True,
            "location": location,
            "date_label": now.strftime("%A, %d %B %Y"),
            "date_short": now.strftime("%d %b %Y"),
            "condition": WMO.get(cur.get("weather_code"), "n/a"),
            "temp": cur.get("temperature_2m"),
            "feels": cur.get("apparent_temperature"),
            "humidity": cur.get("relative_humidity_2m"),
            "wind": cur.get("wind_speed_10m"),
            "rain_prob": day["precipitation_probability_max"][0],
            "tmax": day["temperature_2m_max"][0],
            "tmin": day["temperature_2m_min"][0],
            "sunrise": _clock(day["sunrise"][0]),
            "sunset": _clock(day["sunset"][0]),
            "aqi": aqi,
            "aqi_label": aqi_label(aqi),
        }
    except Exception as e:
        log.error("Weather fetch failed: %s", e)
        return {"ok": False, "location": location, "error": str(e)}
