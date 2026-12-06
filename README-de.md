# augsburger-allgemeine-mcp 📰

mcp-name: io.github.mohammad-abbasi-sh/augsburger-allgemeine-mcp

Inoffizieller **schreibgeschützter** MCP-Server für **[augsburger-allgemeine.de](https://www.augsburger-allgemeine.de)** (Augsburger Allgemeine) — eine der größten deutschen Regionalzeitungen (Augsburg, Bayerisch-Schwaben), gegründet 1945 — über den offiziellen RSS-Feed (kein Schlüssel, kein Login) und Artikelseiten, deren Volltext aus den serverseitig gerenderten `<p class="mb-6 ... font-serif ...">`-Absätzen stammt. Neueste Meldungen, Nachrichten nach Thema, das Themenverzeichnis mit Live-Zahlen, Stichwortsuche, Videos und Artikeltexte. Kein Schlüssel, kein Login.

> Gebaut von Mohammad Abbasi im Rahmen der „Germany MCP factory". Nicht mit augsburger-allgemeine.de verbunden.

## Für KI-Agenten

In die MCP-Client-Konfiguration eintragen (stdio):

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

Oder lokal starten: `python -m augsburger_allgemeine_mcp.server` (benötigt `mcp<2`, `httpx`).

## Tools

| Tool | Beschreibung |
|------|-------------|
| `aa_latest` | Neueste Meldungen von augsburger-allgemeine.de (der offizielle RSS-Feed, 72 Einträge), neueste zuerst — `limit` 1..72. Jeder Eintrag hat Titel, Link zum Artikel, Teaser, Thema (die `<category>` des Feeds: eine Stadt wie Augsburg/Dillingen/Nördlingen oder ein Thema wie Politik/Kultur/Panorama/Bayern), Rubrik (aus dem Linkpfad), Bild-URL (`<enclosure>`, images.mgpd.de) und Veröffentlichungszeit, dazu kind („article" oder „video"). Der Feed hat keinen Autor |
| `aa_by_topic` | Neueste Meldungen von augsburger-allgemeine.de zu einem Thema (der `<category>`-Wert des Feeds — eine Stadt wie „Augsburg", „Dillingen", „Nördlingen" oder ein Thema wie „Politik", „Kultur", „Panorama", „Bayern", „Gesundheit"; Groß-/Kleinschreibung egal, exakte Übereinstimmung — mit `aa_topics` auflisten); `limit` 1..72. Ein unbekanntes Thema liefert einen Fehler mit der Liste der verfügbaren Themen |
| `aa_topics` | Die Themen von augsburger-allgemeine.de mit Live-Eintragszahlen — die `<category>`-Werte des Feeds: Städte (Augsburg, Dillingen, Nördlingen, Friedberg, ...) und Themen (Politik, Kultur, Panorama, Bayern, Gesundheit, ...) |
| `aa_search_news` | Meldungen von augsburger-allgemeine.de nach Stichwort suchen (Titel + Teaser + Thema + Rubrik) im offiziellen RSS-Feed — `query` (z. B. „Augsburg" oder „DHL"), `limit` 1..72. Neueste zuerst, nach Link dedupliziert |
| `aa_videos` | Neueste Videos von augsburger-allgemeine.de (die Feed-Einträge, die auf /mediathek/.../video-\<id\>-Seiten verlinken) — `limit` 1..72. Mit `aa_get_article` auf einen Videolink gibt es Beschreibung und Dauer (Videoseiten haben keinen Text) |
| `aa_get_article` | Volltext einer Artikelseite von augsburger-allgemeine.de (die serverseitig gerenderten `<p class="mb-6 ... font-serif ...">`-Absätze) — `url`: eine Artikel-URL von augsburger-allgemeine.de (/bayern/region/\<slug\>-115813374 — ohne .html-Endung). Liefert Titel, Veröffentlichungszeit, Autor ("" bei Agenturmeldungen ohne Byline), Rubrik, Text und Wortzahl. Videoseiten (/mediathek/.../video-\<id\>) liefern `kind: "video"` mit Beschreibung + Dauer und ohne Text. Eine Paywall-Seite liefert, falls sie auftritt, `paywalled: true` mit nur dem Teaser. Feed-URLs, Startseite und externe Links werden abgelehnt |
| `aa_health` | Erreichbarkeitsprüfung (ok / blocked / error) — eine höfliche Anfrage |

Beispielausgabe (`aa_latest`, `limit` 1):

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

Hinweise:
- Der Server liest den offiziellen **RSS-Feed** — `https://www.augsburger-allgemeine.de/rss/` (72 Einträge, Kanal-Titel „Startseite", live geprüft am 2026-12-06). Der Feed selbst wiederholt 4 Links (72 Einträge, 68 nach Deduplizierung über den kanonischen Link).
- **Es gibt KEINE Rubriken-Feeds** — /politik/rss/, /rss/politik/ und /politik/rss.xml liefern alle 404 (Soft-404-HTML-Seiten), und /\<section\>/rss/ liefert die Rubriken-Startseite als HTML, keinen Feed. Themen kommen aus den `<category>`-Werten des Feeds (26 verschiedene: Städte wie Augsburg, Dillingen, Nördlingen plus Themen wie Politik, Kultur, Panorama, Bayern, Gesundheit).
- **Feed-Einträge haben Teaser und Bild, aber keinen Autor** — der Autor kommt nur aus dem JSON-LD der Artikelseite. 71 von 72 geprüften Einträgen haben ein `<enclosure>`-Bild (images.mgpd.de, 1200px). Alle 72 geprüften Feed-Links liegen auf augsburger-allgemeine.de — keine externen Links gesehen, die Prüfung bleibt trotzdem.
- **Artikeltext, ehrlich:** Die Seiten von augsburger-allgemeine.de haben **kein JSON-LD-articleBody** — der Text stammt aus den `<p class="mb-6 ... font-serif ...">`-Absätzen, die seitenweit liegen (das `<article>`-Element selbst ist fast leer: 1.916 Zeichen, 0 `<p>`-Tags im geprüften Interview). Der JSON-LD-NewsArticle-Block enthält dagegen Headline, Autor (eine Personenliste — `[]` bei Agenturmeldungen), datePublished, Beschreibung und isAccessibleForFree. Der Tracking-Script-Blob (IOMm-Konfiguration), der sich in einem `<p>` verstecken kann, wird herausgefiltert, ebenso Konto-Werbeabsätze („Sie haben noch kein Konto?"). Geprüft: ein DHL-Interview 25 Absätze / 916 Wörter, eine kurze Polizeimeldung 1 Absatz / 74 Wörter.
- **Das Datum kommt aus dem JSON-LD-datePublished** (ISO mit +01:00-Versatz); `<time datetime>` ist die Rückfalloption. Die pubDate des Feeds ist ISO („2026-12-06T10:16:08Z"), nicht RFC 822.
- **Videoseiten:** /mediathek/.../video-\<id\>-Seiten haben ein VideoObject mit Dauer (z. B. PT1M2S) und keine Textabsätze — sie liefern `kind: "video"` mit Beschreibung + Dauer, nie einen erfundenen Text. 3 Videoeinträge waren im geprüften Haupt-Feed.
- **Paywall (defensiv, ungeprüft):** Beide geprüften Artikel sind frei (isAccessibleForFree=true, je zweimal); der Feed hat kein Premium-Kennzeichen — kein Paywall-Artikel konnte geprüft werden. Der Paywall-Zweig (isAccessibleForFree=false + leerer Text → `paywalled: true` + Teaser) ist implementiert und mit einem synthetischen Fixture getestet; eine Seite ohne verwertbaren Text und ohne Marker wirft einen Fehler, nie eine erfundene Paywall-Behauptung. Das bloße Wort „Paywall" ist KEIN Marker (die fr.de-Falle: es steht im dataLayer-Schlüsselnamen auch auf freien Seiten — auf keiner geprüften aa-Seite wurde ein solcher Schlüssel gesehen, aber der Code prüft nie auf das bloße Wort).
- **Namenshinweis:** `augsburger-allgemeine-mcp` ist auf PyPI und npm frei, und die offizielle Registry listet keinen Augsburger-Allgemeine-Server (geprüft am 2026-12-06).
- Daten: der öffentliche RSS-Feed und die Artikelseiten von augsburger-allgemeine.de — kein Schlüssel, kein Login, schreibgeschützt.

## Entwicklung

```bash
python3 -m venv .venv && .venv/bin/pip install "mcp<2" httpx pytest
.venv/bin/pip install -e .
.venv/bin/python -m pytest tests/ -q
```

- `tests/test_domain.py` — offline, parst den echten aufgezeichneten Feed (72 Einträge) plus drei echte Artikelseiten (Interview, kurze Polizeimeldung, Video) und synthetische Paywall-Fixtures
- `tests/test_live.py` — vorsichtige Live-Anfragen an augsburger-allgemeine.de

Tests: 33/33 grün (24 offline + 9 live, 2026-12-06).

## Lizenz

[PolyForm Noncommercial 1.0.0](https://polyformproject.org/licenses/noncommercial/1.0.0/) — kostenlos für persönliche und nicht-kommerzielle Nutzung; kommerzielle Nutzung braucht eine separate Lizenz (siehe LICENSE).

---

Built by [Mohammad Abbasi](https://github.com/mohammad-abbasi-sh) — [Almanibama](https://almanibama.ir) · [mabbasi.ir](https://mabbasi.ir)
