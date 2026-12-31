"""Choose the articles of a bulletin from their scores. Plain rules, no model."""

from dataclasses import dataclass
from datetime import UTC, datetime

from collect import Article
from score import Verdict

PICKS = 5
MIN_SCORE = 5
SMALL_DOSE_WINDOW = 10  # At most one "small dose" article in any 10 selected in a row.

OLDEST = datetime.min.replace(tzinfo=UTC)


@dataclass
class Scored:
    article: Article
    verdict: Verdict


def rank_key(item: Scored) -> tuple[int, datetime]:
    published = item.article.published or OLDEST
    return item.verdict.score, published.replace(tzinfo=published.tzinfo or UTC)


def choose(scored: list[Scored], previous_small_doses: list[bool]) -> list[Scored]:
    """Return up to PICKS articles, best first.

    previous_small_doses: for the articles selected in past bulletins, oldest first, whether each one was a small dose.
    """
    picks: list[Scored] = []
    small_doses = list(previous_small_doses)
    sources: set[str] = set()

    # Best score first. For equal scores, the most recent first.
    for item in sorted(scored, key=rank_key, reverse=True):
        if len(picks) == PICKS or item.verdict.score < MIN_SCORE:
            break
        if item.article.source in sources:
            continue
        if item.verdict.small_dose and any(small_doses[-(SMALL_DOSE_WINDOW - 1) :]):
            continue
        picks.append(item)
        sources.add(item.article.source)
        small_doses.append(item.verdict.small_dose)
    return picks
