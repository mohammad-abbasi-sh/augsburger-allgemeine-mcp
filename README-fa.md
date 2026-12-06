# augsburger-allgemeine-mcp 📰

mcp-name: io.github.mohammad-abbasi-sh/augsburger-allgemeine-mcp

سرور MCP **فقط‌خواندنی** و غیررسمی برای **[augsburger-allgemeine.de](https://www.augsburger-allgemeine.de)** (آگزبورگر آلگماینه) — یکی از بزرگ‌ترین روزنامه‌های منطقه‌ای آلمان (آگزبورگ، بایرن/شوابن)، تأسیس ۱۹۴۵ — از طریق فید رسمی RSS (بدون کلید، بدون ورود) و صفحات مقالات که متن کامل آن‌ها از پاراگراف‌های `<p class="mb-6 ... font-serif ...">` رندرشده در سرور می‌آید. تازه‌ترین خبرها، خبرها بر اساس موضوع، فهرست موضوع‌ها با شمار زنده، جست‌وجوی کلیدواژه، ویدیوها و متن کامل مقالات. بدون کلید، بدون ورود.

> ساختهٔ محمد عباسی، بخشی از «کارخانهٔ MCP آلمان». وابسته به augsburger-allgemeine.de نیست.

## برای ایجنت‌های هوش مصنوعی

به پیکربندی کلاینت MCP اضافه کنید (stdio):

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

یا به‌صورت محلی اجرا کنید: `python -m augsburger_allgemeine_mcp.server` (نیازمند `mcp<2` و `httpx`).

## ابزارها

| ابزار | توضیح |
|------|-------------|
| `aa_latest` | تازه‌ترین خبرهای augsburger-allgemeine.de (فید رسمی RSS، ۷۲ مورد)، جدیدترین اول — `limit` بین ۱ تا ۷۲. هر مورد عنوان، لینک مقاله، خلاصه، موضوع (مقدار `<category>` فید: شهری مثل Augsburg/Dillingen/Nördlingen یا موضوعی مثل Politik/Kultur/Panorama/Bayern)، بخش (از مسیر لینک)، آدرس تصویر (`<enclosure>`، images.mgpd.de) و زمان انتشار دارد، به‌علاوهٔ kind (مقاله یا ویدیو). فید نویسنده ندارد |
| `aa_by_topic` | تازه‌ترین خبرهای augsburger-allgemeine.de از یک موضوع (مقدار `<category>` فید — شهری مثل «Augsburg»، «Dillingen»، «Nördlingen» یا موضوعی مثل «Politik»، «Kultur»، «Panorama»، «Bayern»، «Gesundheit»؛ تطابق دقیق، بدون حساسیت به بزرگی و کوچکی حروف — با `aa_topics` فهرست کنید)؛ `limit` بین ۱ تا ۷۲. موضوع ناشناخته خطایی با فهرست موضوع‌های موجود برمی‌گرداند |
| `aa_topics` | موضوع‌های augsburger-allgemeine.de با شمار زندهٔ موارد — مقدارهای `<category>` فید: شهرها (Augsburg, Dillingen, Nördlingen, Friedberg, ...) و موضوع‌ها (Politik, Kultur, Panorama, Bayern, Gesundheit, ...) |
| `aa_search_news` | جست‌وجوی خبرهای augsburger-allgemeine.de با کلیدواژه (عنوان + خلاصه + موضوع + بخش) در فید رسمی RSS — `query` (مثلاً «Augsburg» یا «DHL»)، `limit` بین ۱ تا ۷۲. جدیدترین اول، بدون تکرار لینک |
| `aa_videos` | تازه‌ترین ویدیوهای augsburger-allgemeine.de (موارد فید که به صفحات ‎/mediathek/.../video-<id>‎ لینک می‌دهند) — `limit` بین ۱ تا ۷۲. با `aa_get_article` روی لینک ویدیو، توضیح و مدت آن را بگیرید (صفحات ویدیو متن ندارند) |
| `aa_get_article` | متن کامل یک صفحهٔ مقالهٔ augsburger-allgemeine.de (پاراگراف‌های `<p class="mb-6 ... font-serif ...">` رندرشده در سرور) — `url`: آدرس مقالهٔ augsburger-allgemeine.de (‎/bayern/region/<slug>-115813374‎ — بدون پسوند .html). عنوان، زمان انتشار، نویسنده (در خبرهای خبرگزاری بدون بایلاین خالی است)، بخش، متن و تعداد واژه‌ها را برمی‌گرداند. صفحات ویدیو (‎/mediathek/.../video-<id>‎) مقدار `kind: "video"` را با توضیح + مدت و بدون متن برمی‌گردانند. صفحهٔ پولی، در صورت وجود، فقط `paywalled: true` با خلاصه را برمی‌گرداند. آدرس‌های فید، صفحهٔ اصلی و لینک‌های خارجی رد می‌شوند |
| `aa_health` | بررسی دسترسی (ok / blocked / error) — یک درخواست مؤدبانه |

خروجی نمونه (`aa_latest` با `limit` برابر ۱):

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

نکته‌ها:
- سرور فید رسمی **RSS** را می‌خواند — `https://www.augsburger-allgemeine.de/rss/` (۷۲ مورد، عنوان کانال «Startseite»، بررسی زنده در ۶ دسامبر ۲۰۲۶). خود فید ۴ لینک را تکرار می‌کند (۷۲ مورد، پس از حذف تکرار بر اساس لینک یکتا ۶۸ مورد).
- **فید جداگانه برای هر بخش وجود ندارد** — ‎/politik/rss/‎، ‎/rss/politik/‎ و ‎/politik/rss.xml‎ همگی 404 می‌دهند (صفحات HTML با خطای نرم) و ‎/<section>/rss/‎ صفحهٔ اصلی بخش را به‌صورت HTML برمی‌گرداند، نه فید. موضوع‌ها از مقدارهای `<category>` فید می‌آیند (۲۶ مورد متفاوت: شهرهایی مثل Augsburg, Dillingen, Nördlingen به‌علاوهٔ موضوع‌هایی مثل Politik, Kultur, Panorama, Bayern, Gesundheit).
- **موارد فید خلاصه و تصویر دارند، ولی نویسنده ندارند** — نویسنده فقط از JSON-LD صفحهٔ مقاله می‌آید. ۷۱ مورد از ۷۲ مورد نمونه تصویر `<enclosure>` (images.mgpd.de، ۱۲۰۰ پیکسل) دارند. هر ۷۲ لینک نمونه‌برداری‌شدهٔ فید در augsburger-allgemeine.de هستند — لینک خارجی دیده نشد، ولی محافظ باقی می‌ماند.
- **متن مقاله، صادقانه:** صفحات augsburger-allgemeine.de **articleBody در JSON-LD ندارند** — متن از پاراگراف‌های `<p class="mb-6 ... font-serif ...">` خوانده می‌شود که در سراسر صفحه هستند (خود عنصر `<article>` تقریباً خالی است: ۱٬۹۱۶ کاراکتر، ۰ تگ `<p>` در مصاحبهٔ نمونه). بلوک JSON-LD از نوع NewsArticle عنوان، نویسنده (فهرست Person — در خبرهای خبرگزاری `[]`)، datePublished، توضیح و isAccessibleForFree را دارد. قطعهٔ اسکریپت ردیابی (پیکربندی IOMm) که ممکن است داخل یک `<p>` پنهان شود حذف می‌شود، همان‌طور که پاراگراف‌های تبلیغاتی حساب کاربری («Sie haben noch kein Konto?») حذف می‌شوند. نمونه‌ها: مصاحبهٔ DHL با ۲۵ پاراگراف / ۹۱۶ واژه، خبر کوتاه پلیس با ۱ پاراگراف / ۷۴ واژه.
- **تاریخ از datePublished در JSON-LD می‌آید** (ISO با اختلاف +01:00)؛ `<time datetime>` گزینهٔ جایگزین است. مقدار pubDate فید ISO است («2026-12-06T10:16:08Z»)، نه RFC 822.
- **صفحات ویدیو:** صفحات ‎/mediathek/.../video-<id>‎ یک VideoObject با مدت (مثلاً PT1M2S) دارند و هیچ پاراگراف متنی ندارند — مقدار `kind: "video"` را با توضیح + مدت برمی‌گردانند، هرگز متن ساختگی نمی‌سازند. ۳ مورد ویدیو در فید اصلی نمونه بود.
- **پی‌وال (دفاعی، تأییدنشده):** هر دو مقالهٔ نمونه رایگان هستند (isAccessibleForFree=true، هر کدام دو بار)؛ فید هم پرچم پولی ندارد — هیچ مقالهٔ پولی برای نمونه‌برداری یافت نشد. شاخهٔ پی‌وال (isAccessibleForFree=false + متن خالی ← `paywalled: true` + خلاصه) پیاده شده و با فیکسچر مصنوعی تست شده است؛ صفحه‌ای بدون متن قابل‌استفاده و بدون نشانگر خطا می‌دهد، هرگز ادعای پی‌وال ساختگی نمی‌سازد. کلمهٔ «Paywall» به‌تنهایی نشانگر نیست (تلهٔ fr.de: در نام کلید dataLayer حتی در صفحات رایگان هم دیده می‌شود — در هیچ صفحهٔ نمونهٔ aa چنین کلیدی دیده نشد، ولی کد هرگز روی کلمهٔ تنها تطابق نمی‌دهد).
- **یادداشت نام:** `augsburger-allgemeine-mcp` در PyPI و npm آزاد است و رجیستری رسمی هیچ سروری برای augsburger-allgemeine ندارد (بررسی‌شده در ۶ دسامبر ۲۰۲۶).
- داده‌ها: فید عمومی RSS و صفحات مقالات augsburger-allgemeine.de — بدون کلید، بدون ورود، فقط‌خواندنی.

## توسعه

```bash
python3 -m venv .venv && .venv/bin/pip install "mcp<2" httpx pytest
.venv/bin/pip install -e .
.venv/bin/python -m pytest tests/ -q
```

- `tests/test_domain.py` — آفلاین، فید واقعی ضبط‌شده (۷۲ مورد) به‌علاوهٔ سه صفحهٔ واقعی مقاله (مصاحبه، خبر کوتاه پلیس، ویدیو) و فیکسچرهای مصنوعی پی‌وال را تجزیه می‌کند
- `tests/test_live.py` — درخواست‌های زندهٔ محتاطانه به augsburger-allgemeine.de

تست‌ها: ۳۳ از ۳۳ سبز (۲۴ آفلاین + ۹ زنده، ۶ دسامبر ۲۰۲۶).

## مجوز

[PolyForm Noncommercial 1.0.0](https://polyformproject.org/licenses/noncommercial/1.0.0/) — رایگان برای استفادهٔ شخصی و غیرتجاری؛ استفادهٔ تجاری نیازمند مجوز جداگانه است (به LICENSE مراجعه کنید).

---

Built by [Mohammad Abbasi](https://github.com/mohammad-abbasi-sh) — [Almanibama](https://almanibama.ir) · [mabbasi.ir](https://mabbasi.ir)
