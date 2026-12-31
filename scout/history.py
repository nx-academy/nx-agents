"""Remember the articles already scored, and the ones selected, in a SQLite file."""

import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from choose import Scored

SCHEMA = """
CREATE TABLE IF NOT EXISTS articles (
    id INTEGER PRIMARY KEY,
    link TEXT NOT NULL UNIQUE,
    source TEXT NOT NULL,
    title TEXT NOT NULL,
    score INTEGER NOT NULL,
    small_dose INTEGER NOT NULL,
    reason TEXT NOT NULL,
    seen_at TEXT NOT NULL,
    position INTEGER  -- Place in the bulletin, empty if the article was not selected.
)
"""


class History:
    def __init__(self, path: Path | str) -> None:
        self.db = sqlite3.connect(path)
        self.db.execute(SCHEMA)

    def seen_links(self) -> set[str]:
        return {link for (link,) in self.db.execute("SELECT link FROM articles")}

    def selected_small_doses(self) -> list[bool]:
        rows = self.db.execute("SELECT small_dose FROM articles WHERE position IS NOT NULL ORDER BY seen_at, position")
        return [bool(value) for (value,) in rows]

    def record(self, scored: list[Scored], picks: list[Scored]) -> None:
        now = datetime.now(UTC).isoformat(timespec="seconds")
        positions = {str(pick.article.link): place for place, pick in enumerate(picks, 1)}
        with self.db:  # All or nothing.
            for item in scored:
                article, verdict = item.article, item.verdict
                link = str(article.link)
                self.db.execute(
                    "INSERT INTO articles (link, source, title, score, small_dose, reason, seen_at, position)"
                    " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (link, article.source, article.title, verdict.score, verdict.small_dose, verdict.reason, now,
                     positions.get(link)),
                )
