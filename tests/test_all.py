import unittest
from datetime import datetime, timezone
from unittest import mock

from src import config as config_mod
from src import email_service, news_common, weather
from src.config import Config
from src.news_common import Article, Dedup

RSS = b"""<?xml version="1.0"?><rss><channel>
<item><title>Story One - BBC</title><link>https://ex.com/1</link><description>&lt;p&gt;Desc &amp;amp; one&lt;/p&gt;</description><pubDate>Wed, 16 Dec 2026 10:00:00 GMT</pubDate></item>
<item><title>Story One!</title><link>https://ex.com/1-dup?x=1</link><description>dup</description></item>
<item><title>Completely different story</title><link>https://ex.com/2</link><description>Two</description></item>
<item><title>No link item</title></item>
</channel></rss>"""

OM = {"current": {"time": "2026-12-17T08:00", "temperature_2m": 27.4, "apparent_temperature": 31.0,
                  "relative_humidity_2m": 78, "weather_code": 3, "wind_speed_10m": 12.5},
      "daily": {"temperature_2m_max": [31.0], "temperature_2m_min": [24.0], "sunrise": ["2026-12-17T06:15"],
                "sunset": ["2026-12-17T17:45"], "precipitation_probability_max": [60]}}

CFG = Config("me@gmail.com", "abcdabcdabcdabcd", "to@example.com", "Chennai", 13.08, 80.27, "")


def arts():
    d = datetime(2026, 12, 17, 3, 0, tzinfo=timezone.utc)
    return [Article("Headline <b>A</b>", "Short desc", "BBC", d, "https://ex.com/a?x=1&y=2"),
            Article("Headline B", "", "The Hindu", None, "https://ex.com/b")]


class Weather(unittest.TestCase):
    def test_ok(self):
        with mock.patch("src.weather.fetch_json", side_effect=[OM, {"current": {"us_aqi": 82}}]):
            w = weather.get_weather("Chennai", 13.0, 80.0)
        self.assertTrue(w["ok"])
        self.assertEqual((w["condition"], w["rain_prob"], w["sunrise"], w["aqi_label"]),
                         ("Overcast", 60, "6:15 AM", "Moderate"))

    def test_air_quality_failure_is_not_fatal(self):
        with mock.patch("src.weather.fetch_json", side_effect=[OM, RuntimeError("x")]):
            w = weather.get_weather("Chennai", 13.0, 80.0)
        self.assertTrue(w["ok"]); self.assertIsNone(w["aqi"])

    def test_api_failure(self):
        with mock.patch("src.weather.fetch_json", side_effect=RuntimeError("down")):
            self.assertFalse(weather.get_weather("Chennai", 1, 1)["ok"])


class News(unittest.TestCase):
    def test_rss_parse_and_dedupe(self):
        items = news_common.parse_rss(RSS, "BBC")
        self.assertEqual(len(items), 3)
        self.assertEqual(items[0].title, "Story One")
        self.assertEqual(items[0].description, "Desc & one")
        seen = Dedup()
        self.assertEqual([seen.add(a) for a in items], [True, False, True])

    def test_newsapi_then_rss_fallback(self):
        api = {"status": "ok", "articles": [
            {"title": "T1 - BBC", "description": "d", "url": "https://ex.com/t1", "publishedAt": "2026-12-17T03:00:00Z",
             "source": {"name": "BBC"}},
            {"title": "[Removed]", "url": "https://removed.com", "source": {"name": "x"}}]}
        with mock.patch("src.news_common.fetch_json", return_value=api), \
             mock.patch("src.news_common.fetch_bytes", return_value=RSS):
            got = news_common.get_news("t", "KEY", {}, [("BBC", "https://feed")], Dedup(), 2)
        self.assertEqual([a.title for a in got], ["T1", "Story One"])

    def test_all_sources_down_returns_empty(self):
        with mock.patch("src.news_common.fetch_json", side_effect=RuntimeError("x")), \
             mock.patch("src.news_common.fetch_bytes", side_effect=RuntimeError("x")):
            self.assertEqual(news_common.get_news("t", "KEY", {}, [("F", "https://f")], Dedup(), 2), [])

    def test_missing_key_uses_rss(self):
        with mock.patch("src.news_common.fetch_bytes", return_value=RSS):
            self.assertEqual(len(news_common.get_news("t", "", {}, [("F", "https://f")], Dedup(), 2)), 2)


class Email(unittest.TestCase):
    def setUp(self):
        with mock.patch("src.weather.fetch_json", side_effect=[OM, {"current": {"us_aqi": 40}}]):
            self.w = weather.get_weather("Chennai", 13, 80)

    def test_html_content(self):
        h = email_service.build_html(self.w, arts(), arts())
        for s in ("Daily Weather Report", "International News", "Indian News", "viewport", "@media",
                  'href="https://ex.com/a?x=1&amp;y=2"', "Headline &lt;b&gt;A&lt;/b&gt;", "27.4"):
            self.assertIn(s, h)
        for banned in ("umbrella", "travel", "vehicle", "clothing"):
            self.assertNotIn(banned, h.lower())

    def test_degraded_email_still_builds(self):
        h = email_service.build_html({"ok": False, "location": "Chennai"}, [], [])
        self.assertIn("temporarily unavailable", h)
        self.assertIn("Chennai", email_service.make_subject({"ok": False, "location": "Chennai"}))

    def test_subject_and_text(self):
        self.assertIn("17 Dec 2026", email_service.make_subject(self.w))
        t = email_service.build_text(self.w, arts(), arts())
        self.assertIn("https://ex.com/b", t)

    def test_send_once_without_leaking_secrets(self):
        with mock.patch("smtplib.SMTP_SSL") as smtp:
            email_service.send_email(CFG, "Subj", "text", "<p>html</p>")
        srv = smtp.return_value
        srv.login.assert_called_once_with("me@gmail.com", "abcdabcdabcdabcd")
        self.assertEqual(srv.send_message.call_count, 1)
        msg = srv.send_message.call_args[0][0]
        self.assertTrue(msg.is_multipart())
        self.assertNotIn("abcdabcdabcdabcd", msg.as_string())


class Cfg(unittest.TestCase):
    def test_defaults_and_validation(self):
        env = {"GMAIL_ADDRESS": "a@b.com", "GMAIL_APP_PASSWORD": "abcd efgh", "WEATHER_LATITUDE": "999",
               "WEATHER_LOCATION": ""}
        with mock.patch("src.config.load_dotenv"), mock.patch.dict("os.environ", env, clear=True):
            c = config_mod.load_config()
        self.assertEqual((c.location, c.latitude, c.receiver_email, c.gmail_app_password),
                         ("Chennai", 13.0827, "a@b.com", "abcdefgh"))
        self.assertEqual(c.missing_email_settings(), [])
        self.assertEqual(Config("", "", "", "x", 0, 0, "").missing_email_settings(),
                         ["GMAIL_ADDRESS", "GMAIL_APP_PASSWORD", "RECEIVER_EMAIL"])


if __name__ == "__main__":
    unittest.main()
