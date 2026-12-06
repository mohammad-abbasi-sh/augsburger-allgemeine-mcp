# augsburger-allgemeine-mcp 📰

mcp-name: io.github.mohammad-abbasi-sh/augsburger-allgemeine-mcp

Unofficial **read-only** MCP server for **[augsburger-allgemeine.de](https://www.augsburger-allgemeine.de)** (Augsburger Allgemeine) — one of Germany's biggest regional newspapers (Augsburg, Bavaria/Swabia), founded 1945 — via its official RSS feed (no key, no login) and article pages, whose full text comes from the server-rendered `<p class="mb-6 ... font-serif ...">` paragraphs. Latest news, news by topic, the topics directory with live counts, keyword search, videos, and full article text. No key, no login.

> Built by Mohammad Abbasi as part of the "Germany MCP factory". Not affiliated with augsburger-allgemeine.de.

## For AI agents

Add to your MCP client config (stdio):

```json
{
  "mcpServers": {
    "augsburger-allgemeine": {
      "command": "uvx",
      "args": ["augsburger-allgemeine-mcp==0.1.0"]
    }
  }
}
```

Or run locally: `python -m augsburger_allgemeine_mcp.server` (needs `mcp<2`, `httpx`).

## Tools

| Tool | Description |
|------|-------------|
| `aa_latest` | Latest augsburger-allgemeine.de news (the official RSS feed, 72 items), newest first — `limit` 1..72. Every item carries a title, a per-article link, a teaser, the topic (the feed's `<category>`: a city like Augsburg/Dillingen/Nördlingen or a topic like Politik/Kultur/Panorama/Bayern), the section (from the link path), an image URL (`<enclosure>`, images.mgpd.de) and publish time, plus kind ("article" or "video"). The feed carries no author |
| `aa_by_topic` | Latest augsburger-allgemeine.de news from one topic (the feed's `<category>` value — a city like "Augsburg", "Dillingen", "Nördlingen" or a topic like "Politik", "Kultur", "Panorama", "Bayern", "Gesundheit"; case-insensitive exact match — use `aa_topics` to list them); `limit` 1..72. An unknown topic returns an error listing the available topics |
| `aa_topics` | The augsburger-allgemeine.de topics with live item counts — the feed's `<category>` values: cities (Augsburg, Dillingen, Nördlingen, Friedberg, ...) and topics (Politik, Kultur, Panorama, Bayern, Gesundheit, ...) |
| `aa_search_news` | Search augsburger-allgemeine.de news by keyword (title + teaser + topic + section) across the official RSS feed — `query` (e.g. "Augsburg" or "DHL"), `limit` 1..72. Newest first, de-duplicated by link |
| `aa_videos` | Latest augsburger-allgemeine.de videos (the feed items that link to /mediathek/.../video-\<id\> pages) — `limit` 1..72. Use `aa_get_article` on a video link to get its description and duration (video pages carry no body text) |
| `aa_get_article` | Full text of one augsburger-allgemeine.de article page (the server-rendered `<p class="mb-6 ... font-serif ...">` paragraphs) — `url`: an augsburger-allgemeine.de article URL (/bayern/region/\<slug\>-115813374 — no .html suffix). Returns title, publish time, author ("" on agency pieces without a byline), section, body text and word count. Video pages (/mediathek/.../video-\<id\>) return `kind: "video"` with the description + duration and no body. A paywalled page, if one appears, returns `paywalled: true` with the teaser only. Feed URLs, the home page and off-site links are refused |
| `aa_health` | Reachability probe (ok / blocked / error) — one polite request |

Example output (`aa_latest`, `limit` 1):

```json
{"feed_title": "Startseite", "total_results": 68, "count": 1,
 "items": [
  {"title": "E-Scooter zu schnell unterwegs – Mutter muss mit Ermittlungen rechnen",
   "link": "https://www.augsburger-allgemeine.de/noerdlingen/baldingen-mutter-muss-nach-e-scooter-fahrt-mit-ermittlungen-rechnen-115834771",
   "description": "Ein 13-Jähriger wird mit einem getunten E-Scooter gestoppt, das Fahrzeug überstieg die zulässige Geschwindigkeit.",
   "published": "2026-12-06T10:16:08+00:00",
   "topic": "Nördlingen", "section": "noerdlingen", "kind": "article",
   "image_url": "https://images.mgpd.de/img/115831513/crop/c20_9-w1200/1931542347/358173543/polizei-kontrolliert-e-scooter.jpg"},
  ...]}
```

Notes:
- The server reads the official **RSS feed** — `https://www.augsburger-allgemeine.de/rss/` (72 items, channel title "Startseite", verified live 2026-12-06). The feed itself repeats 4 links (72 items, 68 unique after de-duplication by canonical link).
- **There are NO per-section feeds** — /politik/rss/, /rss/politik/ and /politik/rss.xml all 404 (soft-404 HTML pages), and /\<section\>/rss/ returns the section landing page as HTML, not a feed. Topics come from the feed's `<category>` values (26 distinct: cities like Augsburg, Dillingen, Nördlingen plus topics like Politik, Kultur, Panorama, Bayern, Gesundheit).
- **Feed items carry a teaser and an image, but no author** — the author comes from the article page's JSON-LD only. 71 of 72 sampled items carry an `<enclosure>` image (images.mgpd.de, 1200px). All 72 sampled feed links are on augsburger-allgemeine.de — no off-site links were seen, but the guard stays.
- **Article text, honestly:** augsburger-allgemeine.de pages carry **no JSON-LD articleBody** — the body is read from the `<p class="mb-6 ... font-serif ...">` paragraphs, which live page-wide (the `<article>` element itself is nearly empty: 1,916 chars, 0 `<p>` tags on the sampled interview). The JSON-LD NewsArticle block DOES carry headline, author (a Person list — `[]` on agency pieces), datePublished, description and isAccessibleForFree. The tracking-script blob (IOMm config) that can hide inside a `<p>` is filtered out, as are account-promo paragraphs ("Sie haben noch kein Konto?"). Sampled: a DHL interview 25 paragraphs / 916 words, a short police flash 1 paragraph / 74 words.
- **The date comes from the JSON-LD datePublished** (ISO with +01:00 offset); `<time datetime>` is the fallback. The feed's pubDate is ISO ("2026-12-06T10:16:08Z"), not RFC 822.
- **Video pages:** /mediathek/.../video-\<id\> pages carry a VideoObject with a duration (e.g. PT1M2S) and no body paragraphs — they return `kind: "video"` with the description + duration, never a fabricated body. 3 video items were in the sampled main feed.
- **Paywall (defensive, unverified):** both sampled articles are free (isAccessibleForFree=true, twice each); the feed carries no premium flag — no paywalled article could be sampled. The paywall branch (isAccessibleForFree=false + empty body → `paywalled: true` + teaser) is implemented and unit-tested with a synthetic fixture; a page with no usable body and no marker raises an error, never a fabricated paywall claim. The bare word "Paywall" is NOT a marker (the fr.de trap: it appears in the dataLayer key name even on free pages — no such key was seen on any sampled aa page, but the code never matches on the bare word).
- **Name note:** `augsburger-allgemeine-mcp` is free on PyPI and npm, and the official registry lists no augsburger-allgemeine server (verified 2026-12-06).
- Data: augsburger-allgemeine.de's public RSS feed and article pages — no key, no login, read-only.

## Development

```bash
python3 -m venv .venv && .venv/bin/pip install "mcp<2" httpx pytest
.venv/bin/pip install -e .
.venv/bin/python -m pytest tests/ -q
```

- `tests/test_domain.py` — offline, parses the real captured feed (72 items) plus three real article pages (interview, short news flash, video) and synthetic paywall fixtures
- `tests/test_live.py` — cautious live requests against augsburger-allgemeine.de

Tests: 33/33 green (24 offline + 9 live, 2026-12-06).

## License

[PolyForm Noncommercial 1.0.0](https://polyformproject.org/licenses/noncommercial/1.0.0/) — free for personal and non-commercial use; commercial use needs a separate license (see LICENSE).

---

Built by [Mohammad Abbasi](https://github.com/mohammad-abbasi-sh) — [Almanibama](https://almanibama.ir) · [mabbasi.ir](https://mabbasi.ir)
