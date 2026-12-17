"""Tiny HTTP helper (standard library only) with retries. Error text never contains URLs with keys."""
import json
import time
import urllib.error
import urllib.parse
import urllib.request

UA = "Mozilla/5.0 (compatible; WeatherNewsBot/1.0)"


class HttpError(Exception):
    pass


def _host(url):
    return urllib.parse.urlparse(url).netloc


def fetch_bytes(url, params=None, headers=None, timeout=20, retries=3):
    if params:
        url = url + ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    hdrs = {"User-Agent": UA}
    if headers:
        hdrs.update(headers)
    last = HttpError("request failed")
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers=hdrs)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except urllib.error.HTTPError as e:
            last = HttpError("HTTP %s from %s" % (e.code, _host(url)))
            if e.code < 500 and e.code != 429:
                break
        except Exception as e:
            last = HttpError("%s while contacting %s" % (type(e).__name__, _host(url)))
        if attempt < retries:
            time.sleep(1.5 * attempt)
    raise last


def fetch_json(url, params=None, headers=None, timeout=20, retries=3):
    return json.loads(fetch_bytes(url, params, headers, timeout, retries).decode("utf-8"))
