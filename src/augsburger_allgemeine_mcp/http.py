"""HTTP layer for augsburger_allgemeine_mcp — plain httpx GETs
against augsburger-allgemeine.de.

Endpoints, all public, no key, no login:
- the official RSS feed: https://www.augsburger-allgemeine.de/rss/
  (72 items). There are NO per-section feeds (/politik/rss/,
  /rss/politik/ and /politik/rss.xml all 404; /<section>/rss/
  returns the section landing page as HTML).
- article pages: https://www.augsburger-allgemeine.de/<section>/
  <slug>-<id> (no .html suffix — e.g.
  /bayern/region/dhl-mann-gibt-tipp-...-115813374) — the full
  text is read from the server-rendered <p class="mb-6 ...
  font-serif ..."> paragraphs (see domain.parse_article).
  Video pages: /mediathek/<topic>/video-<id>. Articles carry
  a named author in the JSON-LD ("" on agency pieces).

Only augsburger-allgemeine.de is ever fetched. Feed items
that link off-site (none seen as of 2026-12-06) are never
fetched: fetch_article only accepts
www.augsburger-allgemeine.de article/video URLs.
"""
from __future__ import annotations

import os
import re
import ssl
import time
from urllib.parse import urlparse

import httpx

from . import domain as _dom

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
TIMEOUT = 25.0
ALLOWED_HOSTS = ("www.augsburger-allgemeine.de", "augsburger-allgemeine.de")
HEALTH_URL = "https://www.augsburger-allgemeine.de/rss/"
# Article URLs: /<segment>/<slug>-<digits> or
# /mediathek/<topic>/video-<digits> (no .html suffix).
_ARTICLE_RE = re.compile(r"^/[^/]+/.+-\d+$")
_VIDEO_RE = re.compile(r"^/mediathek/[^/]+/video-\d+$")


class AaError(RuntimeError):
    pass


def _verify():
    """TLS trust store: the OS bundle when present, else httpx/certifi.

    The OS bundle matters behind MITM egress proxies (their CA is in the
    system store, not in certifi) and is the right default on Linux
    anyway; on systems without it we fall back to certifi.
    """
    for path in (
        "/etc/ssl/certs/ca-certificates.crt",
        ssl.get_default_verify_paths().openssl_cafile,
    ):
        if path and os.path.exists(path):
            return ssl.create_default_context(cafile=path)
    return True


def _client(accept: str) -> httpx.Client:
    # NOTE: we read the proxy URL from the environment but never log it.
    # trust_env=False because httpx fails to parse bracketed IPv6 entries
    # (e.g. [::1]) that some environments put in no_proxy.
    proxy = os.environ.get("https_proxy") or os.environ.get("HTTPS_PROXY")
    return httpx.Client(
        headers={"User-Agent": UA, "Accept": accept},
        timeout=TIMEOUT,
        proxy=proxy or None,
        trust_env=False,
        verify=_verify(),
        follow_redirects=True,
    )


def _check_host(url: str) -> None:
    host = (urlparse(url).netloc or "").lower()
    if host not in ALLOWED_HOSTS:
        raise AaError(
            f"only {', '.join(ALLOWED_HOSTS)} pages are fetched "
            f"(got {host or url!r})"
        )


def _get(url: str, accept: str) -> str:
    """GET with one retry on 429/5xx and on transient network errors."""
    _check_host(url)
    last_exc: Exception | None = None
    r: httpx.Response | None = None
    for attempt in range(2):
        try:
            with _client(accept) as c:
                r = c.get(url)
        except httpx.HTTPError as e:
            last_exc = e
            if attempt == 0:
                time.sleep(1.0)
                continue
            raise AaError(f"network error fetching {url}: {e}") from e
        if r.status_code in (429, 500, 502, 503):
            if attempt == 0:
                time.sleep(1.0)
                continue
        break
    assert r is not None  # loop always assigns r or raises
    if r.status_code == 403:
        raise AaError(
            "augsburger-allgemeine.de returned HTTP 403 for "
            f"{url} (bot wall) — try again later"
        )
    if r.status_code == 429:
        raise AaError(
            "augsburger-allgemeine.de rate-limited the request "
            "(HTTP 429) — try again later"
        )
    if r.status_code != 200:
        raise AaError(
            "augsburger-allgemeine.de returned HTTP "
            f"{r.status_code} for {url}"
        )
    return r.text


def fetch_feed(url: str) -> str:
    """GET the official augsburger-allgemeine.de RSS feed;
    returns the raw XML text."""
    parsed = urlparse(url)
    host = (parsed.netloc or "").lower()
    ok = host in ALLOWED_HOSTS and parsed.path.rstrip("/") == "/rss"
    if not ok:
        raise AaError(
            "only the augsburger-allgemeine.de RSS feed URL is "
            f"fetched (got {url!r})"
        )
    return _get(url, "application/rss+xml, application/xml, text/xml, */*")


def fetch_article(url: str) -> str:
    """GET one augsburger-allgemeine.de article or video page;
    returns the raw HTML.

    Article URLs look like /bayern/region/<slug>-115813374 or
    /dillingen/<slug>-115834747 (no .html suffix); video pages
    like /mediathek/augsburg-videos/video-115783986. Feed URLs
    (/rss/), the home page and any other host are refused.
    """
    parsed = urlparse(url)
    if parsed.fragment:
        raise AaError(
            "URLs with a fragment are not articles (got {url!r})".format(url=url)
        )
    path = parsed.path
    if path.rstrip("/") in ("", "/"):
        raise AaError(
            "only augsburger-allgemeine.de article URLs are fetched "
            f"— the home page and feed URLs are not articles (got {url!r})"
        )
    if path.rstrip("/").endswith(("/rss", ".xml", ".rss", ".rdf")):
        raise AaError(
            "only augsburger-allgemeine.de article URLs are fetched "
            f"— feed URLs are not articles (got {url!r})"
        )
    if not (_ARTICLE_RE.match(path) or _VIDEO_RE.match(path)):
        raise AaError(
            "only augsburger-allgemeine.de article URLs "
            "( /<section>/<slug>-<id> or /mediathek/<topic>/video-<id> ) "
            f"are fetched (got {url!r})"
        )
    return _get(url, "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8")


def health_check() -> dict:
    """One polite probe of the source feed.

    Returns {"status": "ok"|"blocked"|"error", "http_status": int|None,
    "url": ..., "detail": ...}. Used by the `aa_health` tool
    and the daily smoke CI.
    """
    url = HEALTH_URL
    try:
        fetch_feed(url)
    except AaError as e:
        msg = str(e)
        if "403" in msg:
            return {"status": "blocked", "http_status": 403, "url": url, "detail": msg}
        if "429" in msg:
            return {"status": "blocked", "http_status": 429, "url": url, "detail": msg}
        return {"status": "error", "http_status": None, "url": url, "detail": msg}
    return {"status": "ok", "http_status": 200, "url": url}
