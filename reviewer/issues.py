"""The report_issue tool: record a problem, only if its quotes are real. It does not judge whether the agent is right."""

import re
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError

from pages import DocReader

# A very short quote exists everywhere and proves nothing. A very long one does not say where the problem is.
Quote = Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=600)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]

SAME_CHARACTERS = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "`": None})


class Issue(BaseModel):
    """What the model must give. The descriptions are part of the tool definition it receives."""

    model_config = ConfigDict(extra="forbid")

    quote: Quote = Field(description="The exact passage of the sheet that has a problem, copied word for word.")
    source_url: str = Field(description="The address of the page that proves the problem. You must have read it with read_doc_page.")
    source_quote: Quote = Field(description="The exact passage of this page that proves the problem, copied word for word.")
    problem: Text = Field(description="What is wrong, in French.")
    kind: Literal["wrong", "outdated"] = Field(description="wrong: it was never true. outdated: it was true, but no longer is.")
    suggestion: Text = Field(description="A possible correction, in French.")


def normalise(text: str) -> str:
    """Ignore the formatting, keep the words: a model often copies a passage without its Markdown."""
    text = re.sub(r"(?m)^\s*>\s?", "", text)  # Quote marks at the start of a line.
    text = re.sub(r"\[([^\]]+)\]\([^)\s]*\)", r"\1", text)  # A link becomes its text.
    text = text.replace("**", "").translate(SAME_CHARACTERS)
    return " ".join(text.split())


class IssueLog:
    """The issues accepted during one run, for one sheet."""

    def __init__(self, sheet: str, reader: DocReader) -> None:
        self.sheet = normalise(sheet)
        self.reader = reader
        self.issues: list[Issue] = []

    def report_issue(self, arguments: dict) -> str:
        """The tool itself. Like read_doc_page, it returns its errors, all at once, so the model can correct them."""
        try:
            issue = Issue.model_validate(arguments)
        except ValidationError as error:
            problems = [f"{'.'.join(map(str, e['loc'])) or 'arguments'}: {e['msg']}" for e in error.errors()]
        else:
            problems = self.find_problems(issue)
        if problems:
            return "Error: issue not recorded.\n" + "\n".join(f"- {problem}" for problem in problems)

        self.issues.append(issue)
        return f"Issue {len(self.issues)} recorded."

    def find_problems(self, issue: Issue) -> list[str]:
        problems = []
        quote = normalise(issue.quote)
        if quote not in self.sheet:
            problems.append("quote: this passage is not in the sheet. Copy it word for word, without cutting the middle.")
        elif quote in (normalise(known.quote) for known in self.issues):
            problems.append("quote: this passage is already reported.")

        page = self.reader.text_of(issue.source_url)
        if page is None:
            problems.append("source_url: you have not read this page. Read it with read_doc_page first.")
        elif normalise(issue.source_quote) not in normalise(page):
            problems.append("source_quote: this passage is not in the page. Copy it word for word, without cutting the middle.")
        return problems
