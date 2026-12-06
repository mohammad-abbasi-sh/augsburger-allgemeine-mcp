"""Domain logic: shape augsburger-allgemeine.de's official RSS feed
and article pages into compact dicts (stdlib only).

Data source: the official RSS feed (no key, no login) —
https://www.augsburger-allgemeine.de/rss/ (72 items, newest
first, channel title "Startseite") — plus article pages, whose
full text comes from the server-rendered body paragraphs
(verified live 2026-12-06: a DHL interview yields 25 body
paragraphs / ~900 words, a short police flash 1 paragraph /
74 words).

Honest limitations (verified live 2026-12-06):
- There are NO per-section feeds: /politik/rss/, /rss/politik/
  and /politik/rss.xml all 404 (soft-404 HTML pages), and
  /<section>/rss/ returns the section landing page as HTML,
  not a feed. The single main feed is the only feed; topics
  come from its <category> values (26 distinct: cities like
  Augsburg, Dillingen, Nördlingen plus topics like Politik,
  Kultur, Panorama, Bayern, Gesundheit).
- The feed carries NO author (no dc:creator) — the author
  comes from the article page's JSON-LD only ("" on agency
  pieces). There is no by-author tool.
- The feed DOES carry an image on every item (<enclosure>,
  images.mgpd.de, 1200px) and a plain-text teaser.
- Article pages carry NO JSON-LD articleBody — the body is
  read from the <p class="mb-6 ... font-serif ...">
  paragraphs, which live page-wide (the <article> element
  itself is nearly empty: 1,916 chars, 0 <p> tags on the
  sampled interview). The JSON-LD NewsArticle block DOES
  carry headline, author (Person list — [] on agency pieces),
  datePublished, description and isAccessibleForFree.
- Video pages (/mediathek/.../video-<id>) carry a VideoObject
  (duration, e.g. PT1M2S) and NO body paragraphs — they return
  kind="video" with the description + duration, never a
  fabricated body. 3 video items were in the sampled main feed.
- Paywall (defensive, unverified): both sampled articles are
  free (isAccessibleForFree=true, twice each); the feed carries
  no premium flag — no paywalled article could be sampled. The
  paywall branch (isAccessibleForFree=false + empty body ->
  paywalled=true + teaser) is implemented + unit-tested with a
  synthetic fixture; a page with no usable body and no paywall
  marker raises ValueError, never a fabricated paywall claim.
  The bare word "Paywall" is NOT a marker (the fr.de trap:
  it appears in the dataLayer key name even on free pages —
  no such key was seen on any sampled aa page, but the code
  never matches on the bare word).
- The date comes from the JSON-LD datePublished (ISO with
  +01:00 offset); <time datetime> is the fallback.
- The feed's pubDate is ISO ("2026-12-06T10:16:08Z"), not
  RFC 822 — parsed as ISO first, RFC 822 as fallback.
"""
from __future__ import annotations

import html
import json
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

BASE = "https://www.augsburger-allgemeine.de"
MAIN_FEED = f"{BASE}/rss/"
BERLIN_TZ = ZoneInfo("Europe/Berlin")
MAX_ITEMS = 72


def validate_limit(limit: int) -> int:
    """Clamp/validate the page size (the feed carries 72 items)."""
    if not 1 <= limit <= MAX_ITEMS:
        raise ValueError(
            f"limit out of range: {limit} (expected 1..{MAX_ITEMS})"
        )
    return limit


_TAG_RE = re.compile(r"<[^>]+>")


def _strip_tags(raw: str) -> str:
    text = _TAG_RE.sub("", raw)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def _parse_date(date_text: str) -> str | None:
    """ISO ("2026-12-06T10:16:08Z", "2026-12-06T07:30:00+0100")
    or RFC 822 pubDate -> UTC ISO string."""
    if not date_text:
        return None
    text = date_text.strip()
    if "T" in text:
        try:
            dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            dt = None
        if dt is not None:
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=BERLIN_TZ)
            return dt.astimezone(timezone.utc).isoformat()
    try:
        dt = parsedate_to_datetime(text)
        if dt is None:
            return None
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat()
    except (ValueError, TypeError):
        return None


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def canonical_link(link: str) -> str:
    """Strip tracking query params from a feed link."""
    parsed = urlparse(link)
    return f"{parsed.scheme}://{parsed.netloc}{parsed.path}"


def _section_from_link(link: str) -> str:
    """First path segment of an augsburger-allgemeine.de article
    URL, e.g. 'bayern' for /bayern/region/..., 'dillingen' for
    /dillingen/..., 'mediathek' for /mediathek/... — '' when
    there is no segment."""
    parts = [p for p in urlparse(link).path.split("/") if p]
    if not parts:
        return ""
    return parts[0].casefold()


def _kind_from_link(link: str, topic: str) -> str:
    """'video' for /mediathek/.../video-<id> links (or a
    Video-topic category), else 'article'."""
    path = urlparse(link).path
    if "/video-" in path or "video" in (topic or "").casefold():
        return "video"
    return "article"


def compact_item(item: ET.Element) -> dict | None:
    """One RSS <item>: title, canonical link, teaser (the plain-
    text description), publish time, topic (the feed's
    <category> — a city or a topic), section (from the link
    path), image_url (<enclosure>, "" when absent) and kind
    ("video" for /mediathek/.../video-<id> links, else
    "article").

    Returns None for off-site links (none seen in the feed as
    of 2026-12-06 — all 72 sampled links are
    augsburger-allgemeine.de) and for the channel's own
    home-page link.
    """
    link = ""
    for child in item:
        if _local(child.tag) == "link" and (child.text or "").strip():
            link = canonical_link(child.text.strip())
            break
    if not link.startswith("https://www.augsburger-allgemeine.de/"):
        return None
    if urlparse(link).path.rstrip("/") in ("", "/"):
        return None
    title = ""
    description = ""
    published = None
    topic = ""
    image_url = ""
    for child in item:
        name = _local(child.tag)
        if name == "title":
            title = html.unescape((child.text or "").strip())
        elif name == "description":
            description = _strip_tags(child.text or "")
        elif name == "pubDate":
            published = _parse_date(child.text or "")
        elif name == "category":
            topic = html.unescape((child.text or "").strip())
        elif name == "enclosure":
            image_url = (child.get("url") or "").strip()
    if not title:
        title = description
    return {
        "title": title,
        "link": link,
        "description": description,
        "published": published,
        "topic": topic,
        "section": _section_from_link(link),
        "image_url": image_url,
        "kind": _kind_from_link(link, topic),
    }


def parse_rss(xml_text: str) -> dict:
    """Parse the augsburger-allgemeine.de RSS feed into
    {feed_title, count, items}. Raises ValueError on malformed
    XML or a non-RSS document."""
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as e:
        raise ValueError(f"invalid RSS XML: {e}") from e
    if _local(root.tag) != "rss":
        raise ValueError("unexpected feed shape: no <rss> element")
    channel = root.find("channel")
    if channel is None:
        raise ValueError("unexpected feed shape: no <channel> element")
    title_elem = channel.find("title")
    feed_title = (
        html.unescape((title_elem.text or "").strip())
        if title_elem is not None
        else ""
    )
    items = []
    for item in channel.findall("item"):
        compacted = compact_item(item)
        if compacted is not None:
            items.append(compacted)
    return {
        "feed_title": feed_title,
        "count": len(items),
        "items": items,
    }


def topics_directory(items: list) -> list:
    """The feed's <category> values with live item counts —
    cities (Augsburg, Dillingen, Nördlingen, ...) and topics
    (Politik, Kultur, Panorama, Bayern, Gesundheit, ...)."""
    counts: dict[str, int] = {}
    for it in items:
        topic = it.get("topic") or ""
        if topic:
            counts[topic] = counts.get(topic, 0) + 1
    return [
        {"topic": topic, "count": counts[topic]}
        for topic in sorted(counts, key=lambda t: (-counts[t], t.casefold()))
    ]


def filter_by_topic(items: list, topic: str) -> list:
    """Case-insensitive exact match over the feed <category>."""
    q = (topic or "").strip().casefold()
    if not q:
        raise ValueError("topic must not be empty")
    return [it for it in items if (it.get("topic") or "").casefold() == q]


def filter_videos(items: list) -> list:
    """Items that are videos (/mediathek/.../video-<id>)."""
    return [it for it in items if it.get("kind") == "video"]


_H1_RE = re.compile(r"<h1[^>]*>(.*?)</h1>", re.S | re.I)
_TIME_RE = re.compile(r'<time[^>]*datetime="([^"]+)"', re.I)
_LD_RE = re.compile(
    r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>',
    re.S | re.I,
)
_META_DESC_RE = re.compile(
    r'<meta[^>]*name="description"[^>]*content="([^"]*)"',
    re.S | re.I,
)
_META_DESC_RE2 = re.compile(
    r'<meta[^>]*content="([^"]*)"[^>]*name="description"',
    re.S | re.I,
)
# Body paragraphs: <p class="mb-6 ... font-serif ..."> — the class
# is "mb-6 text-xs-varying md:text-m lg:text-l font-serif
# group-[.font-sans]:font-sans". Match on both markers; the
# <article> element itself carries no <p> tags on this site.
_BODY_P_RE = re.compile(
    r'<p[^>]*class="[^"]*mb-6[^"]*font-serif[^"]*"[^>]*>(.*?)</p>',
    re.S | re.I,
)
# A tracking-script blob can hide inside a <p> (IOMm config);
# it is code, not article text.
_JS_BLOB_MARKERS = ("IOMm(", "function(a,b)", "function (")
# Promo / chrome paragraphs that share the body class.
_PROMO_PREFIXES = (
    "Sie haben noch kein Konto?",
    "Sie haben bereits ein Konto?",
)


def _iter_json_ld(html_text: str):
    """Yield every parsed JSON-LD block (dicts, lists, @graph)."""
    for m in _LD_RE.finditer(html_text):
        raw = m.group(1).strip()
        if not raw:
            continue
        try:
            yield json.loads(raw)
        except (ValueError, TypeError):
            continue


def _find_typed(node, wanted: str):
    """First dict with @type == wanted, searching dicts, lists
    and @graph arrays."""
    if isinstance(node, dict):
        if node.get("@type") == wanted:
            return node
        for value in node.values():
            found = _find_typed(value, wanted)
            if found is not None:
                return found
    elif isinstance(node, list):
        for value in node:
            found = _find_typed(value, wanted)
            if found is not None:
                return found
    return None


def _news_article(html_text: str) -> dict | None:
    for block in _iter_json_ld(html_text):
        found = _find_typed(block, "NewsArticle")
        if found is not None:
            return found
    return None


def _author_names(article: dict) -> str:
    """JSON-LD author: a Person dict, a list of Person dicts,
    or [] on agency pieces -> ""."""
    author = article.get("author")
    names: list[str] = []
    if isinstance(author, dict):
        if author.get("name"):
            names.append(str(author["name"]).strip())
    elif isinstance(author, list):
        for entry in author:
            if isinstance(entry, dict) and entry.get("name"):
                names.append(str(entry["name"]).strip())
            elif isinstance(entry, str) and entry.strip():
                names.append(entry.strip())
    elif isinstance(author, str) and author.strip():
        names.append(author.strip())
    return ", ".join(names)


def _meta_description(html_text: str) -> str:
    for rx in (_META_DESC_RE, _META_DESC_RE2):
        m = rx.search(html_text)
        if m:
            return html.unescape(m.group(1)).strip()
    return ""


def _ssr_body(html_text: str) -> str:
    """Body text from the <p class="mb-6 ... font-serif ...">
    paragraphs, in document order. Drops the tracking-script
    blob (IOMm config) and promo paragraphs; de-duplicates
    identical paragraphs. Raises ValueError when no usable
    body paragraphs are found."""
    paras: list[str] = []
    seen: set[str] = set()
    for pm in _BODY_P_RE.finditer(html_text):
        text = _strip_tags(pm.group(1))
        if not text:
            continue
        if any(marker in text for marker in _JS_BLOB_MARKERS):
            continue  # tracking-script blob, not article text
        if any(text.startswith(p) for p in _PROMO_PREFIXES):
            continue  # account promo, not article text
        if text in seen:
            continue
        seen.add(text)
        paras.append(text)
    body = "\n\n".join(paras).strip()
    if not body:
        raise ValueError(
            "no article text found on this page (no usable "
            "mb-6 font-serif body paragraphs)"
        )
    return body


def parse_article(html_text: str, url: str = "") -> dict:
    """Extract the article from an augsburger-allgemeine.de page.

    The body comes from the <p class="mb-6 ... font-serif ...">
    paragraphs (the <article> element carries none); the
    headline, author, publish time and teaser come from the
    JSON-LD NewsArticle block (author "" on agency pieces,
    whose author list is empty). Video pages
    (/mediathek/.../video-<id>) carry a VideoObject and no
    body paragraphs — they return kind="video" with the
    description + duration, never a fabricated body. Returns
    {title, description, body, author, published, section,
    word_count, teaser_only, kind, paywalled, duration}.
    Raises ValueError when no usable text is found and the page
    shows no paywall marker. A paywalled page
    (isAccessibleForFree=false + empty body) returns
    paywalled=true with the teaser only, never fabricated text.
    """
    article = _news_article(html_text) or {}
    title = ""
    h1 = _H1_RE.search(html_text)
    if h1:
        title = _strip_tags(h1.group(1))
    if not title:
        title = str(article.get("headline") or "").strip()
    if not title:
        title_match = re.search(
            r"<title[^>]*>(.*?)</title>", html_text, re.S | re.I
        )
        if title_match:
            title = _strip_tags(title_match.group(1))
            title = re.sub(
                r"\s*\|\s*Augsburger Allgemeine.*$", "", title
            ).strip()
    author = _author_names(article)
    published = _parse_date(str(article.get("datePublished") or ""))
    if not published:
        time_m = _TIME_RE.search(html_text)
        if time_m:
            published = _parse_date(time_m.group(1))
    description = str(article.get("description") or "").strip()
    if not description:
        description = _meta_description(html_text)
    # Paywall signal: JSON-LD isAccessibleForFree (top-level and
    # hasPart). The bare word "Paywall" is NOT a marker — it
    # appears in the dataLayer key name even on free pages.
    free_flags = []
    if "isAccessibleForFree" in article:
        free_flags.append(article.get("isAccessibleForFree"))
    has_part = article.get("hasPart")
    if isinstance(has_part, dict) and "isAccessibleForFree" in has_part:
        free_flags.append(has_part.get("isAccessibleForFree"))
    paywalled_marker = any(flag is False for flag in free_flags)
    # Video pages: VideoObject in the NewsArticle "video" field
    # (or a standalone VideoObject block), no body paragraphs.
    video = article.get("video") if isinstance(article, dict) else None
    if not isinstance(video, dict):
        for block in _iter_json_ld(html_text):
            found = _find_typed(block, "VideoObject")
            if found is not None:
                video = found
                break
    duration = ""
    if isinstance(video, dict):
        duration = str(video.get("duration") or "").strip()
    is_video = bool(video) or "/video-" in urlparse(url).path
    if is_video:
        return {
            "title": title,
            "description": description,
            "body": "",
            "author": author,
            "published": published,
            "section": _section_from_link(url),
            "word_count": 0,
            "teaser_only": True,
            "kind": "video",
            "paywalled": False,
            "duration": duration,
        }
    try:
        body = _ssr_body(html_text)
    except ValueError:
        if paywalled_marker:
            return {
                "title": title,
                "description": description,
                "body": "",
                "author": author,
                "published": published,
                "section": _section_from_link(url),
                "word_count": 0,
                "teaser_only": True,
                "kind": "article",
                "paywalled": True,
                "duration": "",
            }
        raise
    if not description:
        description = body.split("\n\n", 1)[0] if body else ""
    return {
        "title": title,
        "description": description,
        "body": body,
        "author": author,
        "published": published,
        "section": _section_from_link(url),
        "word_count": len(body.split()),
        "teaser_only": False,
        "kind": "article",
        "paywalled": False,
        "duration": "",
    }


def search_items(items: list, query: str) -> list:
    """Case-insensitive substring match over title + description
    + topic + section."""
    q = (query or "").strip().casefold()
    if not q:
        raise ValueError("query must not be empty")
    return [
        it for it in items
        if q in (it.get("title") or "").casefold()
        or q in (it.get("description") or "").casefold()
        or q in (it.get("topic") or "").casefold()
        or q in (it.get("section") or "").casefold()
    ]


def dedupe_sort(items: list) -> list:
    """De-duplicate by canonical link, newest first (empty publish
    time sorts last)."""
    seen: dict[str, dict] = {}
    order: list[dict] = []
    for it in items:
        if it["link"] not in seen:
            seen[it["link"]] = it
            order.append(it)
    order.sort(key=lambda it: it.get("published") or "", reverse=True)
    return order
