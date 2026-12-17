"""Top Indian headlines."""
from src.news_common import get_news

NEWSAPI_PARAMS = {"country": "in", "pageSize": 20}
RSS_FEEDS = [
    ("The Hindu", "https://www.thehindu.com/news/national/feeder/default.rss"),
    ("Times of India", "https://timesofindia.indiatimes.com/rssfeedstopstories.cms"),
    ("NDTV", "https://feeds.feedburner.com/ndtvnews-top-stories"),
    ("Indian Express", "https://indianexpress.com/section/india/feed/"),
]


def get_indian_news(api_key, seen, count=2):
    return get_news("Indian news", api_key, NEWSAPI_PARAMS, RSS_FEEDS, seen, count)
