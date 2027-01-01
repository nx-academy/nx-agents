"""Measure Reviewer on the sheets whose errors are known. For now: score one review, and explain each missed error."""

import json
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from issues import Issue, normalise
from pages import DocReader, split_text

MIN_QUOTE_CHARS = 10  # As in report_issue: a shorter quote exists everywhere.

# Why an error was missed, and where to look first.
Cause = Literal[
    "not provable",  # No official page is known to prove it: nothing to explain.
    "report refused",  # The agent saw it, but report_issue refused: look at the checks and their messages.
    "proof read",  # The proof was in the conversation: look at the prompt or the model.
    "part not read",  # The page was opened, but not the right part: look at the outline of long pages.
    "proof changed",  # The page was opened, but no longer contains the proof: correct the test case.
    "page not opened",  # Look at the choice of the claims, the start pages and the links.
]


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


def refused_reports(events: list[dict]) -> list[dict]:
    """The arguments of the report_issue calls that were refused, from the log of the run."""
    refused = []
    for event in events:
        if event["type"] == "tool" and event["name"] == "report_issue" and event["result"].startswith("Error"):
            try:
                arguments = json.loads(event["arguments"])
            except json.JSONDecodeError:
                continue
            if isinstance(arguments, dict):
                refused.append(arguments)
    return refused


def is_about(report: dict, error: KnownError, sheet: str) -> bool:
    """True if a refused report shows the passage of the error, or its proof. One of its two quotes is probably not exact."""
    quote, source_quote = (normalise(str(report.get(key, ""))) for key in ("quote", "source_quote"))
    proof = normalise(error.proof)
    if len(quote) >= MIN_QUOTE_CHARS and overlaps(quote, error, sheet):
        return True
    return len(source_quote) >= MIN_QUOTE_CHARS and (source_quote in proof or proof in source_quote)


def text_given(reader: DocReader, url: str) -> str:
    """Only the parts of a page that the agent received. The reader remembers the whole page."""
    parts = split_text(reader.pages[url][0])
    return "".join(part for number, part in enumerate(parts, 1) if (url, number) in reader.given)


def explain_missed(error: KnownError, sheet: str, reader: DocReader, events: list[dict]) -> Cause:
    """Find where the agent stopped on the way to this error. "reader" and "events" come from the same run."""
    if not error.provable:
        return "not provable"
    if any(is_about(report, error, sheet) for report in refused_reports(events)):
        return "report refused"
    # Look in every page, not only in source_url: another page can contain the same proof.
    proof = normalise(error.proof)
    if any(proof in normalise(text_given(reader, url)) for url in reader.pages):
        return "proof read"
    if any(proof in normalise(text) for text, _ in reader.pages.values()):
        return "part not read"
    if reader.text_of(error.source_url) is not None:
        return "proof changed"
    return "page not opened"
