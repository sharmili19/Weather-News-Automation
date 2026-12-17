"""Builds the HTML + plain-text email and sends it through Gmail SMTP."""
import html
import logging
import smtplib
import ssl
import time
from datetime import datetime
from email.message import EmailMessage

from src.news_common import IST, format_date

log = logging.getLogger("weather_news")

NAVY, TEXT, MUTED, BG, TILE, LINE, ACCENT = "#1f3a5f", "#1f2d3d", "#6b7785", "#f1f4f8", "#f4f7fb", "#e1e6ec", "#2b6cb0"

CSS = ("@media only screen and (max-width:480px){"
       ".container{width:100%!important}"
       ".stack{display:block!important;width:100%!important;box-sizing:border-box}"
       ".pad{padding:16px!important}"
       ".bigtemp{font-size:40px!important}}")


def _e(value):
    return html.escape(str(value), quote=True)


def _num(v, unit="", digits=0):
    return "n/a" if v is None else "%.*f%s" % (digits, v, unit)


def make_subject(weather):
    date = weather["date_short"] if weather.get("ok") else datetime.now(IST).strftime("%d %b %Y")
    return "Daily Weather & News Report - %s - %s" % (weather.get("location", ""), date)


def _weather_pairs(w):
    return [
        ("Humidity", _num(w["humidity"], " %")),
        ("Wind speed", _num(w["wind"], " km/h")),
        ("Rain probability", _num(w["rain_prob"], " %")),
        ("Air quality (US AQI)", "n/a" if w["aqi"] is None else "%d (%s)" % (w["aqi"], w["aqi_label"])),
        ("Today's low", _num(w["tmin"], " °C", 1)),
        ("Today's high", _num(w["tmax"], " °C", 1)),
        ("Sunrise", w["sunrise"]),
        ("Sunset", w["sunset"]),
    ]


def _tile(label, value):
    return ('<td class="stack" width="50%" valign="top" style="padding:5px;">'
            '<table width="100%" cellpadding="0" cellspacing="0" style="background:{t};border-radius:8px;">'
            '<tr><td style="padding:10px 12px 2px;font-size:11px;color:{m};text-transform:uppercase;letter-spacing:.5px;">{l}</td></tr>'
            '<tr><td style="padding:0 12px 10px;font-size:16px;font-weight:600;color:{x};">{v}</td></tr>'
            '</table></td>').format(t=TILE, m=MUTED, x=TEXT, l=_e(label), v=_e(value))


def _section_title(text):
    return ('<tr><td class="pad" style="padding:22px 24px 6px;font-size:13px;font-weight:700;color:{a};'
            'text-transform:uppercase;letter-spacing:1px;">{t}</td></tr>').format(a=ACCENT, t=_e(text))


def _weather_html(w):
    if not w.get("ok"):
        return _note("Weather data is temporarily unavailable for %s. It will be included in the next report." % w.get("location", ""))
    pairs = _weather_pairs(w)
    rows = ""
    for i in range(0, len(pairs), 2):
        rows += "<tr>%s%s</tr>" % (_tile(*pairs[i]), _tile(*pairs[i + 1]))
    return ('<tr><td class="pad" style="padding:6px 24px 4px;">'
            '<table width="100%" cellpadding="0" cellspacing="0"><tr><td style="padding:6px 5px 10px;">'
            '<div class="bigtemp" style="font-size:48px;font-weight:700;color:{x};line-height:1;">{t}</div>'
            '<div style="font-size:16px;color:{x};margin-top:6px;">{c}</div>'
            '<div style="font-size:13px;color:{m};margin-top:2px;">Feels like {f} &middot; {loc}</div>'
            '</td></tr></table>'
            '<table width="100%" cellpadding="0" cellspacing="0">{rows}</table></td></tr>').format(
        x=TEXT, m=MUTED, t=_e(_num(w["temp"], " °C", 1)), c=_e(w["condition"]),
        f=_e(_num(w["feels"], " °C", 1)), loc=_e(w["location"]), rows=rows)


def _note(message):
    return ('<tr><td class="pad" style="padding:6px 24px;font-size:14px;color:{m};">{t}</td></tr>'
            ).format(m=MUTED, t=_e(message))


def _article_html(a):
    desc = ('<div style="font-size:14px;line-height:1.5;color:{x};margin:6px 0 0;">{d}</div>'
            ).format(x=TEXT, d=_e(a.description)) if a.description else ""
    return ('<tr><td class="pad" style="padding:6px 24px;">'
            '<table width="100%" cellpadding="0" cellspacing="0" style="border:1px solid {line};border-radius:8px;">'
            '<tr><td style="padding:14px 16px;">'
            '<a href="{u}" style="font-size:16px;font-weight:700;color:{n};text-decoration:none;line-height:1.35;">{t}</a>'
            '{d}'
            '<div style="font-size:12px;color:{m};margin-top:8px;">{s} &middot; {dt}</div>'
            '<div style="margin-top:8px;"><a href="{u}" style="font-size:13px;color:{a};text-decoration:none;font-weight:600;">Read the original article &rarr;</a></div>'
            '</td></tr></table></td></tr>').format(
        line=LINE, n=NAVY, m=MUTED, a=ACCENT, u=_e(a.url), t=_e(a.title), d=desc,
        s=_e(a.source), dt=_e(format_date(a.published)))


def _news_html(articles):
    if not articles:
        return _note("News is temporarily unavailable from the configured sources.")
    return "".join(_article_html(a) for a in articles)


def build_html(weather, intl, india):
    date = weather["date_label"] if weather.get("ok") else datetime.now(IST).strftime("%A, %d %B %Y")
    return ('<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            '<title>Daily Weather &amp; News Report</title><style>{css}</style></head>'
            '<body style="margin:0;padding:0;background:{bg};font-family:Segoe UI,Arial,sans-serif;">'
            '<table width="100%" cellpadding="0" cellspacing="0" style="background:{bg};"><tr><td align="center" style="padding:20px 10px;">'
            '<table class="container" width="640" cellpadding="0" cellspacing="0" style="width:640px;max-width:100%;background:#ffffff;border-radius:10px;overflow:hidden;">'
            '<tr><td class="pad" style="background:{navy};padding:22px 24px;">'
            '<div style="font-size:20px;font-weight:700;color:#ffffff;">Daily Weather &amp; News Report</div>'
            '<div style="font-size:13px;color:#c9d6e8;margin-top:4px;">{date}</div></td></tr>'
            '{h1}{w}{h2}{n1}{h3}{n2}'
            '<tr><td class="pad" style="padding:22px 24px;font-size:11px;color:{m};border-top:1px solid {line};">'
            'Weather: Open-Meteo. News headlines link to their original publishers. This is an automated message.</td></tr>'
            '</table></td></tr></table></body></html>').format(
        css=CSS, bg=BG, navy=NAVY, m=MUTED, line=LINE, date=_e(date),
        h1=_section_title("Daily Weather Report"), w=_weather_html(weather),
        h2=_section_title("International News"), n1=_news_html(intl),
        h3=_section_title("Indian News"), n2=_news_html(india))


def build_text(weather, intl, india):
    lines = ["DAILY WEATHER & NEWS REPORT", ""]
    lines.append("== DAILY WEATHER REPORT ==")
    if weather.get("ok"):
        w = weather
        lines += [
            "%s - %s" % (w["location"], w["date_label"]),
            "Now: %s, %s (feels like %s)" % (_num(w["temp"], " C", 1), w["condition"], _num(w["feels"], " C", 1)),
        ]
        lines += ["%s: %s" % (k, v.replace("°", "")) for k, v in _weather_pairs(w)]
    else:
        lines.append("Weather data is temporarily unavailable.")
    for title, items in (("INTERNATIONAL NEWS", intl), ("INDIAN NEWS", india)):
        lines += ["", "== %s ==" % title]
        if not items:
            lines.append("News is temporarily unavailable from the configured sources.")
        for i, a in enumerate(items, 1):
            lines += ["%d. %s" % (i, a.title)]
            if a.description:
                lines.append("   " + a.description)
            lines += ["   Source: %s | %s" % (a.source, format_date(a.published)), "   Read: %s" % a.url]
    return "\n".join(lines)


def build_message(cfg, subject, text, html_body):
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = cfg.gmail_address
    msg["To"] = cfg.receiver_email
    msg.set_content(text)
    msg.add_alternative(html_body, subtype="html")
    return msg


def send_email(cfg, subject, text, html_body):
    """Log in (with retries), then send exactly ONE message. A send is never retried."""
    msg = build_message(cfg, subject, text, html_body)
    ctx = ssl.create_default_context()
    server, last = None, None
    for attempt in range(1, 4):
        try:
            server = smtplib.SMTP_SSL("smtp.gmail.com", 465, context=ctx, timeout=30)
            server.login(cfg.gmail_address, cfg.gmail_app_password)
            break
        except smtplib.SMTPAuthenticationError:
            raise                                    # wrong password: retrying will not help
        except (OSError, smtplib.SMTPException) as e:
            last, server = e, None
            log.warning("SMTP connection attempt %d failed (%s)", attempt, type(e).__name__)
            time.sleep(2 * attempt)
    if server is None:
        raise RuntimeError("Could not connect to Gmail SMTP: %s" % type(last).__name__)
    try:
        server.send_message(msg)
    finally:
        try:
            server.quit()
        except Exception:
            pass
