"""Reads settings from environment variables (.env locally, GitHub Secrets in Actions)."""
import logging
import os
from dataclasses import dataclass

from dotenv import load_dotenv

log = logging.getLogger("weather_news")

DEFAULT_LOCATION = "Chennai"
DEFAULT_LAT = 13.0827
DEFAULT_LON = 80.2707


def _get(name, default=""):
    """Empty values (common for unset GitHub variables) fall back to the default."""
    value = os.getenv(name, "")
    return value.strip() if value and value.strip() else default


def _get_float(name, default, low, high):
    raw = _get(name, "")
    if not raw:
        return default
    try:
        value = float(raw)
        if low <= value <= high:
            return value
    except ValueError:
        pass
    log.warning("%s is not a valid number in range %s..%s; using default %s", name, low, high, default)
    return default


@dataclass(frozen=True)
class Config:
    gmail_address: str
    gmail_app_password: str
    receiver_email: str
    location: str
    latitude: float
    longitude: float
    news_api_key: str

    def missing_email_settings(self):
        missing = []
        if "@" not in self.gmail_address:
            missing.append("GMAIL_ADDRESS")
        if not self.gmail_app_password:
            missing.append("GMAIL_APP_PASSWORD")
        if "@" not in self.receiver_email:
            missing.append("RECEIVER_EMAIL")
        return missing


def load_config():
    # override=False: real environment variables (GitHub Secrets) always win over .env
    load_dotenv(override=False)
    gmail = _get("GMAIL_ADDRESS")
    return Config(
        gmail_address=gmail,
        gmail_app_password=_get("GMAIL_APP_PASSWORD").replace(" ", ""),
        receiver_email=_get("RECEIVER_EMAIL", gmail),
        location=_get("WEATHER_LOCATION", DEFAULT_LOCATION),
        latitude=_get_float("WEATHER_LATITUDE", DEFAULT_LAT, -90, 90),
        longitude=_get_float("WEATHER_LONGITUDE", DEFAULT_LON, -180, 180),
        news_api_key=_get("NEWS_API_KEY"),
    )


def describe(cfg):
    """Safe summary for the console: secrets are shown only as set / not set."""
    def flag(v):
        return "set" if v else "NOT SET"
    return [
        "Location        : %s (%.4f, %.4f)" % (cfg.location, cfg.latitude, cfg.longitude),
        "GMAIL_ADDRESS   : %s" % flag(cfg.gmail_address),
        "GMAIL_APP_PASSWORD: %s" % flag(cfg.gmail_app_password),
        "RECEIVER_EMAIL  : %s" % flag(cfg.receiver_email),
        "NEWS_API_KEY    : %s" % (flag(cfg.news_api_key) + ("" if cfg.news_api_key else " (RSS fallback will be used)")),
    ]
