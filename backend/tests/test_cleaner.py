"""Content cleaner tests (fallback path; trafilatura optional)."""
from app.services.cleaner.cleaner import clean_html

HTML = """
<html>
<head><title>  Mega Bonus Page  </title><style>.x{color:red}</style></head>
<body>
<nav><a href="/home">Home</a><a href="/about">About</a></nav>
<header>Site Header</header>
<div class="cookie-banner">We use cookies. Accept?</div>
<main>
  <h1>Deposit Bonus</h1>
  <p>Deposit $100 and earn a 50 USDT bonus. Offer expires July 31, 2026.</p>
  <p>Deposit $100 and earn a 50 USDT bonus. Offer expires July 31, 2026.</p>
  <a href="/promotions/other">Other promos</a>
  <a href="https://partner.example.com/bonus">Partner bonus</a>
</main>
<script>analytics.track("view")</script>
<footer>© 2026 Example Corp</footer>
</body>
</html>
"""


def test_title_extracted():
    cleaned = clean_html(HTML)
    assert cleaned.title == "Mega Bonus Page"


def test_content_preserved():
    cleaned = clean_html(HTML)
    assert "Deposit $100" in cleaned.text
    assert "50 USDT" in cleaned.text


def test_boilerplate_removed():
    cleaned = clean_html(HTML)
    assert "analytics.track" not in cleaned.text
    assert "color:red" not in cleaned.text


def test_duplicate_lines_removed():
    from app.services.cleaner.cleaner import _dedupe_lines

    text = ("Deposit $100 and earn a 50 USDT bonus today.\n" * 3) + "Unique closing line."
    deduped = _dedupe_lines(text)
    assert deduped.count("Deposit $100 and earn a 50 USDT bonus") == 1
    assert "Unique closing line." in deduped


def test_links_extracted():
    cleaned = clean_html(HTML)
    assert "/promotions/other" in cleaned.links
    assert "https://partner.example.com/bonus" in cleaned.links


def test_content_hash_stable():
    a = clean_html(HTML)
    b = clean_html(HTML)
    assert a.content_hash == b.content_hash


def test_content_hash_changes_with_content():
    a = clean_html(HTML)
    b = clean_html(HTML.replace("$100", "$200"))
    assert a.content_hash != b.content_hash
