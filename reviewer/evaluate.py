"""Measure Reviewer on the sheets whose errors are known. For now: compare the issues of one review with the known errors."""

import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from issues import Issue, normalise


class KnownError(BaseModel):
    """One expected error, from the TOML file of a case."""

    model_config = ConfigDict(extra="forbid")  # A typing mistake in "provable" must not be ignored.

    id: str
    origin: Literal["real", "planted"]
    kind: Literal["wrong", "outdated"]
    passages: list[str] = Field(min_length=1)
    problem: str
    source_url: str
    proof: str
    provable: bool = True


@dataclass
class Score:
    """The result of one review. "to_read" holds the false alarms, unless I confirm a real error that nobody knew."""

    found: list[tuple[KnownError, Issue]] = field(default_factory=list)
    duplicates: list[tuple[KnownError, Issue]] = field(default_factory=list)
    to_read: list[Issue] = field(default_factory=list)
    missed: list[KnownError] = field(default_factory=list)


def load_case(sheet_path: Path) -> tuple[str, list[KnownError]]:
    """Read a sheet and its known errors, in the TOML file with the same name."""
    sheet = sheet_path.read_text(encoding="utf-8-sig")
    with sheet_path.with_suffix(".toml").open("rb") as file:
        errors = [KnownError(**error) for error in tomllib.load(file)["errors"]]
    for error in errors:
        for passage in error.passages:
            if not find_spans(passage, sheet):  # It could never be found, and the agent would be blamed for it.
                raise ValueError(f"{sheet_path.name}: a passage of {error.id!r} is not in the sheet: {passage!r}")
    return sheet, errors


def find_spans(passage: str, sheet: str) -> list[tuple[int, int]]:
    """Every place where the passage appears in the sheet, as (start, end). Formatting is ignored, as in report_issue."""
    passage, sheet = normalise(passage), normalise(sheet)
    spans = []
    start = sheet.find(passage) if passage else -1
    while start != -1:
        spans.append((start, start + len(passage)))
        start = sheet.find(passage, start + 1)
    return spans


def overlaps(quote: str, error: KnownError, sheet: str) -> bool:
    """True if the quote and a passage of the error share at least one character of the sheet."""
    return any(
        quote_start < end and start < quote_end
        for quote_start, quote_end in find_spans(quote, sheet)
        for passage in error.passages
        for start, end in find_spans(passage, sheet)
    )


def score_issues(issues: list[Issue], errors: list[KnownError], sheet: str) -> Score:
    """Sort the issues of one review. It compares places in the sheet, not reasons: the reasons must be read by hand."""
    score = Score(missed=list(errors))
    for issue in issues:
        touched = [error for error in errors if overlaps(issue.quote, error, sheet)]
        new = [error for error in touched if error in score.missed]
        if new:  # One issue is one problem, so it finds one error at most, even with a long quote.
            score.found.append((new[0], issue))
            score.missed.remove(new[0])
        elif touched:
            score.duplicates.append((touched[0], issue))
        else:
            score.to_read.append(issue)
    return score
