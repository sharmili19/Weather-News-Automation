"""Top international headlines."""
from src.news_common import get_news

NEWSAPI_PARAMS = {
    "sources": "bbc-news,al-jazeera-english,associated-press,reuters,cnn",
    "pageSize": 20,
}
RSS_FEEDS = [
    ("BBC News", "https://feeds.bbci.co.uk/news/world/rss.xml"),
    ("Al Jazeera", "https://www.aljazeera.com/xml/rss/all.xml"),
    ("The New York Times", "https://rss.nytimes.com/services/xml/rss/nyt/World.xml"),
]


def get_international_news(api_key, seen, count=2):
    return get_news("International news", api_key, NEWSAPI_PARAMS, RSS_FEEDS, seen, count)
