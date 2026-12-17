"""Shared news logic: NewsAPI + RSS fallback, cleaning and duplicate removal."""
import difflib
import html
import logging
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from typing import Optional

from src.http_util import HttpError, fetch_bytes, fetch_json

log = logging.getLogger("weather_news")

IST = timezone(timedelta(hours=5, minutes=30))
NEWSAPI_URL = "https://newsapi.org/v2/top-headlines"


@dataclass
class Article:
    title: str
    description: str
    source: str
    published: Optional[datetime]
    url: str


def clean_text(value):
    if not value:
        return ""
    text = re.sub(r"<[^>]+>", " ", str(value))
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def truncate(text, limit=220):
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0].rstrip(" ,;:.") + "..."


def valid_url(url):
    return isinstance(url, str) and url.startswith(("http://", "https://"))


def clean_title(title, source=""):
    title = clean_text(title)
    suffix = " - " + source
    if source and title.lower().endswith(suffix.lower()):
        title = title[: -len(suffix)].strip()
    return title


def parse_date(value):
    if not value:
        return None
    try:
        dt = parsedate_to_datetime(value)          # RSS style (RFC 822)
    except (TypeError, ValueError):
        try:
            dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))   # ISO style
        except ValueError:
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def format_date(dt):
    return dt.astimezone(IST).strftime("%d %b %Y, %I:%M %p IST") if dt else "Date not available"


def _norm(title):
    return re.sub(r"[^a-z0-9 ]", "", title.lower()).strip()


class Dedup:
    """Remembers titles/URLs so the same story is never picked twice (also across sections)."""

    def __init__(self):
        self.titles, self.urls = [], set()

    def add(self, article):
        t = _norm(article.title)
        u = article.url.split("?")[0].rstrip("/")
        if not t or u in self.urls:
            return False
        for old in self.titles:
            if old == t or difflib.SequenceMatcher(None, old, t).ratio() > 0.8:
                return False
        self.titles.append(t)
        self.urls.add(u)
        return True


def fetch_newsapi(params, api_key):
    data = fetch_json(NEWSAPI_URL, params=params, headers={"X-Api-Key": api_key}, retries=2)
    if data.get("status") != "ok":
        raise HttpError("NewsAPI error: %s" % data.get("code", "unknown"))
    out = []
    for a in data.get("articles", []):
        source = (a.get("source") or {}).get("name") or "Unknown source"
        title = clean_title(a.get("title"), source)
        if not title or title == "[Removed]" or not valid_url(a.get("url")):
            continue
        out.append(Article(title, truncate(clean_text(a.get("description"))), source,
                           parse_date(a.get("publishedAt")), a["url"]))
    return out


def _local(tag):
    return tag.rsplit("}", 1)[-1]


def _child_text(node, *names):
    for child in node:
        if _local(child.tag) in names and (child.text or "").strip():
            return child.text.strip()
    return ""


def parse_rss(xml_bytes, source_name):
    root = ET.fromstring(xml_bytes)
    out = []
    for node in root.iter():
        kind = _local(node.tag)
        if kind not in ("item", "entry"):
            continue
        title = clean_title(_child_text(node, "title"), source_name)
        link = _child_text(node, "link")
        if not link:                                  # Atom feeds keep the URL in href
            for child in node:
                if _local(child.tag) == "link" and child.get("href"):
                    link = child.get("href")
                    break
        if not title or not valid_url(link):
            continue
        desc = truncate(clean_text(_child_text(node, "description", "summary")))
        date = parse_date(_child_text(node, "pubDate", "published", "updated"))
        out.append(Article(title, desc, source_name, date, link))
    return out


def fetch_rss(url, source_name):
    return parse_rss(fetch_bytes(url, retries=2), source_name)


def get_news(label, api_key, newsapi_params, feeds, seen, count=2):
    """Return up to `count` unique articles. NewsAPI first, RSS feeds as backup. Never raises."""
    chosen = []
    if api_key:
        try:
            for art in fetch_newsapi(newsapi_params, api_key):
                if len(chosen) < count and seen.add(art):
                    chosen.append(art)
        except Exception as e:
            log.warning("%s: NewsAPI failed (%s); trying RSS feeds", label, e)
    else:
        log.warning("%s: NEWS_API_KEY not set; using RSS feeds", label)

    if len(chosen) < count:
        per_feed = []
        for name, url in feeds:
            try:
                per_feed.append(fetch_rss(url, name))
            except Exception as e:
                log.warning("%s: RSS feed '%s' unavailable (%s)", label, name, e)
        # Take one story from each feed in turn so the two headlines come from different sources
        for i in range(max((len(f) for f in per_feed), default=0)):
            for items in per_feed:
                if i < len(items) and len(chosen) < count and seen.add(items[i]):
                    chosen.append(items[i])
    if not chosen:
        log.error("%s: no articles could be retrieved", label)
    return chosen
