"""Builds the daily report and e-mails it.

  python main.py                 build the report and send it
  python main.py --preview       build it, save preview.html, do NOT send
  python main.py --check-config  show which settings are present (no secrets printed)
"""
import argparse
import logging
import os
import smtplib
import sys

from src import config as config_mod
from src.email_service import build_html, build_text, make_subject, send_email
from src.indian_news import get_indian_news
from src.international_news import get_international_news
from src.news_common import Dedup
from src.weather import get_weather

log = logging.getLogger("weather_news")


def build_report(cfg):
    weather = get_weather(cfg.location, cfg.latitude, cfg.longitude)
    seen = Dedup()        # shared, so a story never appears in both news sections
    intl = get_international_news(cfg.news_api_key, seen, 2)
    india = get_indian_news(cfg.news_api_key, seen, 2)
    return make_subject(weather), build_text(weather, intl, india), build_html(weather, intl, india)


def run(argv=None):
    parser = argparse.ArgumentParser(description="Daily weather + news e-mail")
    parser.add_argument("--preview", action="store_true", help="save preview.html, do not send")
    parser.add_argument("--check-config", action="store_true", help="show settings status and exit")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    cfg = config_mod.load_config()

    if args.check_config:
        print("\n".join(config_mod.describe(cfg)))
        missing = cfg.missing_email_settings()
        print("E-mail settings : %s" % ("OK" if not missing else "missing " + ", ".join(missing)))
        return 0 if not missing else 1

    if not args.preview:
        missing = cfg.missing_email_settings()
        if missing:
            log.error("Missing required settings: %s. Fill .env locally or add GitHub Secrets.", ", ".join(missing))
            return 1

    subject, text, html_body = build_report(cfg)

    if args.preview:
        path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "preview.html")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(html_body)
        log.info("Preview saved to %s (nothing was sent)", path)
        return 0

    try:
        send_email(cfg, subject, text, html_body)
    except smtplib.SMTPAuthenticationError:
        log.error("Gmail rejected the login. Use a 16-character Google App Password (2-Step Verification must be on).")
        return 1
    except Exception as e:
        log.error("E-mail could not be sent: %s", e)
        return 1
    log.info("Report e-mailed successfully: %s", subject)
    return 0


if __name__ == "__main__":
    sys.exit(run())
