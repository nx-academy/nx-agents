"""Collect recent articles from the feeds into a CSV file to label by hand. No model involved."""

import calendar
import csv
import logging
import sys
import tomllib
import urllib.request
from datetime import UTC, datetime
from html.parser import HTMLParser
from pathlib import Path

import feedparser
from pydantic import BaseModel, HttpUrl, ValidationError

APP_DIR = Path(__file__).parent
FEEDS_FILE = APP_DIR / "feeds.toml"
OUTPUT_FILE = APP_DIR / "data" / "to_label.csv"

ARTICLES_PER_FEED = 6
SUMMARY_MAX_CHARS = 600
TIMEOUT_SECONDS = 20
MAX_FEED_BYTES = 10_000_000
USER_AGENT = "Mozilla/5.0 (compatible; feed-collector/1.0)"

log = logging.getLogger("collect")


class Feed(BaseModel):
    name: str
    url: HttpUrl


class Article(BaseModel):
    """The single shape every article has, whatever the format of its feed."""

    source: str
    title: str
    link: HttpUrl
    published: datetime | None
    summary: str


class TextExtractor(HTMLParser):
    """Keep the text of an HTML fragment, drop the tags."""

    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self.parts.append(data)


def html_to_text(html: str) -> str:
    extractor = TextExtractor()
    extractor.feed(html)
    extractor.close()
    return " ".join("".join(extractor.parts).split())


def load_feeds(path: Path) -> list[Feed]:
    with path.open("rb") as file:
        return [Feed(**feed) for feed in tomllib.load(file)["feeds"]]


def download(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        content = response.read(MAX_FEED_BYTES + 1)
    if len(content) > MAX_FEED_BYTES:
        raise ValueError(f"feed is larger than {MAX_FEED_BYTES} bytes")
    return content


def to_article(entry: feedparser.FeedParserDict, source: str) -> Article:
    # feedparser gives dates in UTC. RSS mostly uses "published", Atom sometimes only has "updated".
    date = entry.get("published_parsed") or entry.get("updated_parsed")
    published = datetime.fromtimestamp(calendar.timegm(date), UTC) if date else None

    content = entry.get("content") or [{}]
    summary = html_to_text(entry.get("summary") or content[0].get("value", ""))
    if len(summary) > SUMMARY_MAX_CHARS:
        summary = summary[:SUMMARY_MAX_CHARS] + "…"

    return Article(
        source=source,
        title=html_to_text(entry.get("title", "")),
        link=entry.get("link", ""),
        published=published,
        summary=summary,
    )


def collect_feed(feed: Feed) -> list[Article]:
    """Return the most recent articles of one feed."""
    parsed = feedparser.parse(download(str(feed.url)))
    if not parsed.entries:
        raise ValueError("no article found, is it really a feed?")

    articles = []
    for entry in parsed.entries:
        try:
            articles.append(to_article(entry, feed.name))
        except ValidationError as error:
            log.warning("%s: article skipped: %s", feed.name, error)

    # Feeds are not always sorted. Articles without a date go last.
    oldest = datetime.min.replace(tzinfo=UTC)
    articles.sort(key=lambda article: article.published or oldest, reverse=True)
    return articles[:ARTICLES_PER_FEED]


def csv_safe(text: str) -> str:
    """Feeds are untrusted: stop a spreadsheet from running a cell as a formula."""
    return "'" + text if text.startswith(("=", "+", "-", "@")) else text


def write_csv(articles: list[Article], path: Path) -> None:
    # "x" refuses to overwrite: the file may already contain labels.
    # The BOM and the semicolon are what a French Excel expects.
    with path.open("x", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file, delimiter=";")
        writer.writerow(["label", "reason", "source", "title", "published", "summary", "link"])
        for article in articles:
            published = article.published.date().isoformat() if article.published else ""
            row = [article.source, article.title, published, article.summary, str(article.link)]
            writer.writerow(["", "", *(csv_safe(cell) for cell in row)])


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    if OUTPUT_FILE.exists():
        log.error("%s already exists. Rename or delete it first, it may contain your labels.", OUTPUT_FILE)
        return 1

    articles: list[Article] = []
    for feed in load_feeds(FEEDS_FILE):
        try:
            found = collect_feed(feed)
        except Exception as error:  # A broken feed must never stop the run.
            log.warning("%s: feed skipped: %s", feed.name, error)
            continue
        log.info("%s: %d articles", feed.name, len(found))
        articles.extend(found)

    if not articles:
        log.error("No article collected.")
        return 1

    write_csv(articles, OUTPUT_FILE)
    log.info("%d articles written to %s", len(articles), OUTPUT_FILE)
    return 0


if __name__ == "__main__":
    sys.exit(main())
