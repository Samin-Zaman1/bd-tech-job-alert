"""HTTP: one shared opener (cookies kept for the run), retries with back-off, robots.txt."""

import logging
import socket
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser

log = logging.getLogger(__name__)

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/130.0 Safari/537.36")


def _ssl_context():
    """Windows' certificate store plus certifi's bundle when installed: Windows fetches some roots
    only on demand (e.g. Sectigo R46 for mpower-social.com), and Python never triggers that."""
    ctx = ssl.create_default_context()
    try:
        import certifi
        ctx.load_verify_locations(certifi.where())
    except ImportError:
        pass
    return ctx


# Cookies are kept for the run: firewalls like Sucuri (pridesys.com) sometimes answer with a
# redirect that only succeeds once the cookie it sets is sent back.
_opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=_ssl_context()),
                                      urllib.request.HTTPCookieProcessor())


def _permanent(exc):
    """A failure that trying again won't fix: a 4xx other than 429 (not found, forbidden…) or a host
    name that doesn't exist."""
    code = getattr(exc, "code", None) or 0
    if 400 <= code < 500 and code != 429:
        return True
    return isinstance(exc, urllib.error.URLError) and isinstance(exc.reason, socket.gaierror)


def http_get(url, params=None, headers=None, retries=3, timeout=30):
    if params:
        url = f"{url}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
    for attempt in range(1, retries + 1):
        try:
            with _opener.open(req, timeout=timeout) as resp:
                return resp.read().decode("utf-8", errors="replace")
        except Exception as exc:  # network hiccups, 429s, etc.
            if 300 <= (getattr(exc, "code", None) or 0) < 400:  # an unfollowable redirect: say where it pointed
                exc.msg = f"{exc.msg} to {(exc.headers or {}).get('Location') or 'no Location header'}"
            if attempt == retries or _permanent(exc):
                raise
            wait = 10 * attempt
            if getattr(exc, "code", None) == 429:  # rate-limited: back off properly
                retry_after = (exc.headers or {}).get("Retry-After", "")
                wait = max(int(retry_after) if retry_after.isdigit() else 0, 60 * attempt)
            log.warning("GET %s failed (%s), retrying in %ds", url, exc, wait)
            time.sleep(wait)


_robots = {}


def robots_ok(url):
    root = "{0.scheme}://{0.netloc}".format(urllib.parse.urlsplit(url))
    if root not in _robots:
        rp = urllib.robotparser.RobotFileParser()
        try:
            rp.parse(http_get(f"{root}/robots.txt", retries=1).splitlines())
        except Exception:
            rp = None  # no robots.txt (or unreachable): allowed
        _robots[root] = rp
    return _robots[root] is None or _robots[root].can_fetch(UA, url)
