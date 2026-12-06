"""MCP server: unofficial read-only access to
augsburger-allgemeine.de, the Augsburger Allgemeine — one of
Germany's biggest regional newspapers (Augsburg, Bavaria/
Swabia), founded 1945 — via its official RSS feed (no key,
no login) and article pages (full text from the
server-rendered <p class="mb-6 ... font-serif ...">
paragraphs)."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone

from mcp.server.fastmcp import FastMCP

from . import domain as _dom
from . import http as _http

INSTRUCTIONS = """\
Unofficial read-only MCP server for augsburger-allgemeine.de,
the Augsburger Allgemeine — one of Germany's biggest regional
newspapers (Augsburg, Bavaria/Swabia), founded 1945 — via its
official RSS feed (no key, no login) and article pages. The
latest news (the main feed, 72 items, newest first), news by
topic (the feed's <category> values — 26 distinct: cities
like Augsburg, Dillingen, Nördlingen plus topics like
Politik, Kultur, Panorama, Bayern, Gesundheit), the topics
directory with live counts, keyword search across the feed
(title + teaser + topic + section), videos
(/mediathek/.../video-<id> pages), and full article text (the
server-rendered <p class="mb-6 ... font-serif ...">
paragraphs — a DHL interview sampled 25 paragraphs / ~900
words, a short police flash 1 paragraph / 74 words — with
the headline, author, publish time and teaser from the
JSON-LD NewsArticle block). Feed items carry a teaser and an
image (<enclosure>, images.mgpd.de, on all items); they carry
no author, so there is no by-author tool (the author comes
from the article page's JSON-LD only). There are NO
per-section feeds (/politik/rss/, /rss/politik/ and
/politik/rss.xml all 404) — topics come from the feed's
<category> values. Video pages carry a VideoObject with a
duration and no body text — they return kind="video" with the
description + duration, never a fabricated body. No JSON-LD
articleBody exists on augsburger-allgemeine.de pages; the
date comes from the JSON-LD datePublished. No paywalled
article could be sampled (isAccessibleForFree=true on both
sampled articles) — a paywalled page, if one appears, returns
paywalled=true with the teaser only, never fabricated text.
Built by Mohammad Abbasi \
(mohammad-abbasi-sh) — https://almanibama.ir · https://mabbasi.ir \
— Germany MCP factory.\
"""


_SOURCE = "augsburger-allgemeine.de"
_DISCLAIMER = "Unofficial read-only data from augsburger-allgemeine.de's public RSS feed and article pages; verify on the site before acting on it."


def _envelope() -> dict:
    return {
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "source": _SOURCE,
        "disclaimer": _DISCLAIMER,
    }


def _ok(payload: dict) -> str:
    return json.dumps({**_envelope(), **payload}, ensure_ascii=False)


def _err(e: Exception) -> str:
    return _ok({"error": str(e)})


mcp = FastMCP("augsburger-allgemeine-mcp", instructions=INSTRUCTIONS)


def _feed_items() -> dict:
    parsed = _dom.parse_rss(_http.fetch_feed(_dom.MAIN_FEED))
    merged = _dom.dedupe_sort(parsed["items"])
    return {
        "feed_title": parsed["feed_title"],
        "total_results": len(merged),
        "items": merged,
    }


def _feed_page(limit: int) -> dict:
    data = _feed_items()
    return {
        "feed_title": data["feed_title"],
        "total_results": data["total_results"],
        "count": min(limit, data["total_results"]),
        "items": data["items"][:limit],
    }


@mcp.tool()
def aa_latest(limit: int = 10) -> str:
    """Top augsburger-allgemeine.de news (the official RSS feed,
    72 items), newest first. limit: 1..72 (default 10). Every
    item carries a title, a per-article link for
    aa_get_article, a teaser, the topic (the feed's <category>:
    a city like Augsburg/Dillingen/Nördlingen or a topic like
    Politik/Kultur/Panorama/Bayern), the section (from the link
    path), an image URL (<enclosure>, images.mgpd.de) and
    publish time, plus kind ("article" or "video"). The feed
    carries no author."""
    try:
        lim = _dom.validate_limit(limit)
        out = _feed_page(lim)
    except (_http.AaError, ValueError) as e:
        return _err(e)
    return _ok(out)


@mcp.tool()
def aa_by_topic(topic: str, limit: int = 10) -> str:
    """Latest augsburger-allgemeine.de news from one topic (the
    feed's <category> value — a city like "Augsburg",
    "Dillingen", "Nördlingen" or a topic like "Politik",
    "Kultur", "Panorama", "Bayern", "Gesundheit"; case-
    insensitive exact match — use aa_topics to list them).
    limit: 1..72 (default 10). Same item shape as aa_latest."""
    try:
        if not (topic or "").strip():
            return _ok({"error": "topic must not be empty"})
        lim = _dom.validate_limit(limit)
        data = _feed_items()
        found = _dom.filter_by_topic(data["items"], topic.strip())
        if not found:
            available = [t["topic"] for t in _dom.topics_directory(data["items"])]
            return _ok({
                "error": f"unknown topic: {topic!r}",
                "available_topics": available,
            })
        out = {
            "topic": topic.strip(),
            "feed_title": data["feed_title"],
            "total_results": len(found),
            "count": min(lim, len(found)),
            "items": found[:lim],
        }
    except (_http.AaError, ValueError) as e:
        return _err(e)
    return _ok(out)


@mcp.tool()
def aa_topics() -> str:
    """The augsburger-allgemeine.de topics with live item counts
    — the feed's <category> values: cities (Augsburg,
    Dillingen, Nördlingen, Friedberg, ...) and topics (Politik,
    Kultur, Panorama, Bayern, Gesundheit, ...). Use
    aa_by_topic to read one topic's stories. (Live directory:
    derived from the current feed, newest first by count.)"""
    try:
        data = _feed_items()
        directory = _dom.topics_directory(data["items"])
    except (_http.AaError, ValueError) as e:
        return _err(e)
    out = {
        "total_results": len(directory),
        "count": len(directory),
        "topics": directory,
    }
    return _ok(out)


@mcp.tool()
def aa_search_news(query: str, limit: int = 10) -> str:
    """Search augsburger-allgemeine.de news by keyword (title +
    teaser + topic + section) across the official RSS feed.
    query: free text, e.g. "Augsburg" or "DHL". limit: 1..72
    (default 10). Newest first, de-duplicated by link."""
    try:
        if not (query or "").strip():
            return _ok({"error": "query must not be empty"})
        lim = _dom.validate_limit(limit)
        data = _feed_items()
        found = _dom.search_items(data["items"], query.strip())
        out = {
            "query": query.strip(),
            "total_results": len(found),
            "count": min(lim, len(found)),
            "items": found[:lim],
        }
    except (_http.AaError, ValueError) as e:
        return _err(e)
    return _ok(out)


@mcp.tool()
def aa_videos(limit: int = 10) -> str:
    """Latest augsburger-allgemeine.de videos (the feed items
    that link to /mediathek/.../video-<id> pages). limit: 1..72
    (default 10). Same item shape as aa_latest, kind="video".
    Use aa_get_article on a video link to get its description
    and duration (video pages carry no body text)."""
    try:
        lim = _dom.validate_limit(limit)
        data = _feed_items()
        found = _dom.filter_videos(data["items"])
        out = {
            "feed_title": data["feed_title"],
            "total_results": len(found),
            "count": min(lim, len(found)),
            "items": found[:lim],
        }
    except (_http.AaError, ValueError) as e:
        return _err(e)
    return _ok(out)


@mcp.tool()
def aa_get_article(url: str) -> str:
    """Full text of one augsburger-allgemeine.de article page (the
    server-rendered <p class="mb-6 ... font-serif ...">
    paragraphs — the <article> element itself carries none).
    url: an augsburger-allgemeine.de article URL, e.g. from
    aa_latest (/bayern/region/<slug>-115813374 — no .html
    suffix). Returns title, publish time, author ("" on agency
    pieces without a byline), section, topic, body text and its
    word count. Video pages (/mediathek/.../video-<id>) return
    kind="video" with the description + duration and no body.
    augsburger-allgemeine.de pages carry no JSON-LD articleBody.
    A paywalled page, if one appears, returns paywalled=true
    with the teaser only — never fabricated text. Feed URLs,
    the home page and off-site links are refused. Nothing is
    ever fabricated."""
    try:
        if not (url or "").strip():
            return _ok({"error": "url must not be empty"})
        url = url.strip()
        article = _dom.parse_article(_http.fetch_article(url), url)
        note = ""
        if article["paywalled"]:
            note = (
                "This article is paywalled: only the teaser is "
                "available, the full text is not."
            )
        elif article["kind"] == "video":
            note = (
                "This is a video page: it carries a description "
                "and a duration, no body text."
            )
        out = {
            "url": url,
            "title": article["title"],
            "author": article["author"],
            "published": article["published"],
            "section": article["section"],
            "kind": article["kind"],
            "duration": article["duration"],
            "teaser_only": article["teaser_only"],
            "paywalled": article["paywalled"],
            "word_count": article["word_count"],
            "body": article["body"],
            "description": article["description"],
            "note": note,
        }
    except (_http.AaError, ValueError) as e:
        return _err(e)
    return _ok(out)


@mcp.tool()
def aa_health() -> str:
    """Check whether the augsburger-allgemeine.de RSS feed is
    reachable right now.

    Returns status ok (HTTP 200), blocked (HTTP 403/429 — bot wall
    or rate limit) or error, plus the HTTP status and the probed
    URL. One polite request; it does not fetch any listings."""
    return _ok(_http.health_check())


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    sys.exit(main())
