"""Offline tests — parse the recorded
augsburger-allgemeine.de fixtures only, no network.

Run:  pytest tests/test_domain.py -v
"""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

from augsburger_allgemeine_mcp import domain as dom

FIX = pathlib.Path(__file__).resolve().parent / "fixtures"


def _read(name: str) -> str:
    return (FIX / name).read_text(encoding="utf-8")


class TestParseRss(unittest.TestCase):
    def setUp(self):
        self.feed = dom.parse_rss(_read("feed.xml"))
        self.items = self.feed["items"]

    def test_feed_shape(self):
        # 72 items in the XML; the channel <link> is not an item.
        self.assertEqual(self.feed["count"], 72)
        self.assertEqual(len(self.items), 72)
        self.assertEqual(self.feed["feed_title"], "Startseite")

    def test_first_item_fields(self):
        first = self.items[0]
        self.assertEqual(
            first["title"],
            "E-Scooter zu schnell unterwegs – Mutter muss mit "
            "Ermittlungen rechnen",
        )
        self.assertEqual(
            first["link"],
            "https://www.augsburger-allgemeine.de/noerdlingen/"
            "baldingen-mutter-muss-nach-e-scooter-fahrt-mit-"
            "ermittlungen-rechnen-115834771",
        )
        self.assertEqual(
            first["description"],
            "Ein 13-Jähriger wird mit einem getunten E-Scooter "
            "gestoppt, das Fahrzeug überstieg die zulässige "
            "Geschwindigkeit.",
        )
        self.assertEqual(first["published"], "2026-12-06T10:16:08+00:00")
        self.assertEqual(first["topic"], "Nördlingen")
        self.assertEqual(first["section"], "noerdlingen")
        self.assertEqual(first["kind"], "article")
        self.assertEqual(
            first["image_url"],
            "https://images.mgpd.de/img/115831513/crop/c20_9-w1200/"
            "1931542347/358173543/polizei-kontrolliert-e-scooter.jpg",
        )

    def test_images_and_descriptions(self):
        # 71 of 72 items carry an <enclosure> image; every item
        # carries a plain-text teaser.
        self.assertEqual(
            sum(1 for i in self.items if i["image_url"]), 71
        )
        self.assertTrue(all(i["description"] for i in self.items))

    def test_topics_present(self):
        # 26 distinct <category> values: cities + topics.
        topics = dom.topics_directory(self.items)
        self.assertEqual(len(topics), 26)
        by_name = {t["topic"]: t["count"] for t in topics}
        self.assertEqual(by_name["Bayern"], 9)
        self.assertEqual(by_name["Gesellschaft"], 6)
        self.assertEqual(by_name["Politik"], 6)
        self.assertEqual(by_name["Nördlingen"], 3)
        # Directory is sorted by count desc, then name.
        counts = [t["count"] for t in topics]
        self.assertEqual(counts, sorted(counts, reverse=True))

    def test_videos_in_feed(self):
        videos = dom.filter_videos(self.items)
        self.assertEqual(len(videos), 3)
        self.assertTrue(all(
            "/video-" in i["link"] for i in videos
        ))
        self.assertTrue(all(i["kind"] == "video" for i in videos))

    def test_no_offsite_links(self):
        self.assertTrue(all(
            i["link"].startswith(
                "https://www.augsburger-allgemeine.de/")
            for i in self.items
        ))

    def test_no_query_params_in_links(self):
        self.assertTrue(all("?" not in i["link"] for i in self.items))

    def test_dedupe_sort_newest_first(self):
        # The live feed itself repeats 4 links (72 items, 68
        # unique) — dedupe collapses them.
        merged = dom.dedupe_sort(self.items)
        self.assertEqual(len(merged), 68)
        pubs = [i["published"] for i in merged]
        self.assertEqual(pubs, sorted(pubs, reverse=True))
        doubled = dom.dedupe_sort(self.items * 2)
        self.assertEqual(len(doubled), 68)

    def test_invalid_xml(self):
        with self.assertRaises(ValueError):
            dom.parse_rss("<not xml")


class TestValidation(unittest.TestCase):
    def test_validate_limit(self):
        self.assertEqual(dom.validate_limit(10), 10)
        self.assertEqual(dom.validate_limit(72), 72)
        with self.assertRaises(ValueError):
            dom.validate_limit(0)
        with self.assertRaises(ValueError):
            dom.validate_limit(73)


class TestFilterByTopic(unittest.TestCase):
    def setUp(self):
        self.items = dom.parse_rss(_read("feed.xml"))["items"]

    def test_by_topic(self):
        found = dom.filter_by_topic(self.items, "Bayern")
        self.assertEqual(len(found), 9)
        self.assertTrue(all(
            i["topic"] == "Bayern" for i in found
        ))

    def test_by_topic_case_insensitive(self):
        self.assertEqual(
            len(dom.filter_by_topic(self.items, "bayern")), 9
        )
        self.assertEqual(
            len(dom.filter_by_topic(self.items, "NÖRDLINGEN")), 3
        )

    def test_by_topic_no_match(self):
        self.assertEqual(
            dom.filter_by_topic(self.items, "Hamburg"), []
        )

    def test_by_topic_empty(self):
        with self.assertRaises(ValueError):
            dom.filter_by_topic(self.items, "  ")


class TestSearch(unittest.TestCase):
    def setUp(self):
        self.items = dom.parse_rss(_read("feed.xml"))["items"]

    def test_search_title(self):
        found = dom.search_items(self.items, "DHL")
        self.assertEqual(len(found), 1)
        self.assertIn("DHL", found[0]["title"])

    def test_search_topic(self):
        # 6 items carry topic "Politik"; 3 more mention it in
        # the title/description (search matches title +
        # description + topic + section).
        found = dom.search_items(self.items, "Politik")
        self.assertEqual(len(found), 9)

    def test_search_city(self):
        found = dom.search_items(self.items, "Augsburg")
        self.assertEqual(len(found), 14)

    def test_search_empty_query(self):
        with self.assertRaises(ValueError):
            dom.search_items(self.items, "  ")


class TestParseArticle(unittest.TestCase):
    def test_interview_long_piece(self):
        # A long interview: 25 body paragraphs / 916 words.
        # The body comes from the <p class="mb-6 ...
        # font-serif ..."> paragraphs (the <article> element
        # itself carries none); the headline, author, date and
        # teaser come from the JSON-LD NewsArticle block.
        art = dom.parse_article(
            _read("article-interview.html"),
            "https://www.augsburger-allgemeine.de/bayern/region/"
            "dhl-mann-gibt-tipp-so-kommen-pakete-rechtzeitig-"
            "bis-heiligabend-an-115813374",
        )
        self.assertEqual(
            art["title"],
            "DHL-Mann gibt Tipp: So kommen Pakete rechtzeitig "
            "bis Heiligabend an",
        )
        self.assertEqual(art["word_count"], 916)
        self.assertEqual(art["body"].count("\n\n") + 1, 25)
        self.assertTrue(art["body"].startswith(
            "Herr Hitschfeld, Weihnachten steht vor der Tür. "
            "Wie heiß wird es für Ihre Kollegen"
        ))
        self.assertNotIn("IOMm(", art["body"])
        self.assertNotIn("Sie haben noch kein Konto", art["body"])
        self.assertIn("HITSCHFELD:", art["body"])
        self.assertTrue(art["description"].startswith(
            "Weihnachtszeit bedeutet für Paketzusteller "
            "Ausnahmezustand."
        ))
        self.assertEqual(art["author"], "Michael Kerler")
        self.assertEqual(art["kind"], "article")
        self.assertFalse(art["teaser_only"])
        self.assertFalse(art["paywalled"])
        self.assertEqual(art["published"], "2026-12-06T06:30:00+00:00")
        self.assertEqual(art["section"], "bayern")
        self.assertEqual(art["duration"], "")

    def test_news_short_flash_agency(self):
        # A short police flash: 1 body paragraph / 74 words,
        # and NO author (the JSON-LD author list is empty —
        # an agency piece).
        art = dom.parse_article(
            _read("article-news.html"),
            "https://www.augsburger-allgemeine.de/noerdlingen/"
            "baldingen-mutter-muss-nach-e-scooter-fahrt-mit-"
            "ermittlungen-rechnen-115834771",
        )
        self.assertEqual(
            art["title"],
            "Baldingen: Mutter muss nach E-Scooter-Fahrt mit "
            "Ermittlungen rechnen",
        )
        self.assertEqual(art["word_count"], 74)
        self.assertEqual(art["body"].count("\n\n") + 1, 1)
        self.assertTrue(art["body"].startswith(
            "Polizeibeamte haben am Freitagabend einen "
            "13-jährigen E-Scooterfahrer"
        ))
        self.assertEqual(art["author"], "")
        self.assertEqual(art["kind"], "article")
        self.assertFalse(art["teaser_only"])
        self.assertFalse(art["paywalled"])
        self.assertEqual(art["published"], "2026-12-06T10:16:08+00:00")
        self.assertEqual(art["section"], "noerdlingen")

    def test_video_page(self):
        # Video pages carry a VideoObject with a duration and
        # NO body paragraphs — kind="video", description +
        # duration, never a fabricated body.
        art = dom.parse_article(
            _read("article-video.html"),
            "https://www.augsburger-allgemeine.de/mediathek/"
            "augsburg-videos/video-115783986",
        )
        self.assertEqual(
            art["title"],
            "Video: Vegan auf dem Christkindlesmarkt: Geht das?",
        )
        self.assertEqual(art["kind"], "video")
        self.assertTrue(art["teaser_only"])
        self.assertFalse(art["paywalled"])
        self.assertEqual(art["body"], "")
        self.assertEqual(art["word_count"], 0)
        self.assertEqual(art["duration"], "PT1M2S")
        self.assertEqual(art["author"], "Luisa Sako")
        self.assertEqual(art["published"], "2026-11-27T14:42:45+00:00")
        self.assertEqual(art["section"], "mediathek")
        self.assertTrue(art["description"].startswith(
            "Wie weit kommt man eigentlich auf dem Augsburger "
            "Christkindlesmarkt"
        ))

    def test_paywalled_synthetic(self):
        # Defensive branch: isAccessibleForFree=false + empty
        # body -> paywalled, teaser from the JSON-LD
        # description, never fabricated text. The bare word
        # "Paywall" in the dataLayer key name alone must NOT
        # trigger the branch (it appears on free pages too).
        html = (
            "<html><head><title>Test | Augsburger Allgemeine</title>"
            "</head><body>"
            '<script type="application/ld+json">'
            '{"@type":"NewsArticle","headline":"Bezahlter Artikel",'
            '"description":"Teaser text here.",'
            '"datePublished":"2026-12-06T10:00:00+0100",'
            '"isAccessibleForFree":false,'
            '"hasPart":{"@type":"WebPageElement",'
            '"isAccessibleForFree":false}}'
            "</script>"
            "<script>dataLayer.push("
            '[{"de.ippen-digital.story.isPaywallContent":true}]);'
            "</script>"
            "</body></html>"
        )
        art = dom.parse_article(
            html,
            "https://www.augsburger-allgemeine.de/welt/x-123",
        )
        self.assertTrue(art["paywalled"])
        self.assertTrue(art["teaser_only"])
        self.assertEqual(art["body"], "")
        self.assertEqual(art["description"], "Teaser text here.")
        self.assertEqual(art["word_count"], 0)

    def test_paywall_word_alone_not_a_marker(self):
        # The bare word "Paywall" in the dataLayer key name
        # must NOT trigger the paywall branch: a free page
        # (isAccessibleForFree=true) with no body paragraphs
        # raises, it is not labelled paywalled.
        html = (
            "<html><head><title>Test | Augsburger Allgemeine</title>"
            "</head><body>"
            '<script type="application/ld+json">'
            '{"@type":"NewsArticle","headline":"Freier Artikel",'
            '"description":"Teaser text here.",'
            '"datePublished":"2026-12-06T10:00:00+0100",'
            '"isAccessibleForFree":true,'
            '"hasPart":{"@type":"WebPageElement",'
            '"isAccessibleForFree":true}}'
            "</script>"
            "<script>dataLayer.push("
            '[{"de.ippen-digital.story.isPaywallContent":false}]);'
            "</script>"
            "</body></html>"
        )
        with self.assertRaises(ValueError):
            dom.parse_article(
                html,
                "https://www.augsburger-allgemeine.de/welt/x-123",
            )

    def test_no_body_no_marker_raises(self):
        with self.assertRaises(ValueError):
            dom.parse_article("<html><body>nothing here</body></html>")


if __name__ == "__main__":
    unittest.main()
