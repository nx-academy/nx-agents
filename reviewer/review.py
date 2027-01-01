"""Review one sheet: run the agent, show what it does, and write a report in French."""

import argparse
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

from openai import OpenAI

from agent import Review, review_sheet
from openai_adapter import MODELS as OPENAI_MODELS, ResponsesAdapter
from pages import DocReader, load_sites

APP_DIR = Path(__file__).parent
SHEETS_DIR = APP_DIR / "sheets"
RUNS_DIR = APP_DIR / "runs"
BASE_URL = "https://api.scaleway.ai/v1"
MODEL = "deepseek-v4.1-flash-1214"
KINDS = {"wrong": "Faux", "outdated": "Périmé"}


def create_client(model: str) -> OpenAI | ResponsesAdapter:
    if model in OPENAI_MODELS:
        # A long timeout: a call given up too early is paid, then sent again.
        return ResponsesAdapter(OpenAI(api_key=os.environ["OPENAI_API_KEY"], timeout=600, max_retries=2))
    return OpenAI(base_url=BASE_URL, api_key=os.environ["SCW_SECRET_KEY"], timeout=120, max_retries=3)


def markdown_safe(text: str) -> str:
    """Model answers and pages are untrusted: stop them from adding links, images or HTML."""
    return re.sub(r"([\\`*_\[\]<>])", r"\\\1", " ".join(text.split()))


def render(review: Review, sheet: str, model: str) -> str:
    lines = [f"# Revue de {sheet}", "", f"{len(review.issues)} problème(s). {review.turns} tours, {review.tokens} tokens, {model}.", ""]
    if review.complete:
        lines += [f"**Résumé de l'agent** : {markdown_safe(review.end)}", ""]
    else:
        lines += [f"**Revue incomplète** : {markdown_safe(review.end)}", ""]
    for number, issue in enumerate(review.issues, 1):
        url = issue.source_url.replace("<", "%3C").replace(">", "%3E")
        lines += [
            f"## {number}. {KINDS[issue.kind]}", "",
            f"> {markdown_safe(issue.quote)}", "",
            f"**Problème** : {markdown_safe(issue.problem)}", "",
            f"**Preuve** : « {markdown_safe(issue.source_quote)} » ([source](<{url}>))", "",
            f"**Suggestion** : {markdown_safe(issue.suggestion)}", "",
        ]
    return "\n".join(lines)


def show(event: dict) -> None:
    if event["type"] == "model":
        print(f"Turn {event['turn']}: {event['input_tokens']} tokens in, {event['output_tokens']} out, {event['seconds']} s")
    else:
        print(f"  {event['name']} {event['arguments'][:200]}\n    -> {' '.join(event['result'].split())[:120]}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sheet", help="name of the file, in the mounted folder")
    parser.add_argument("--model", default=MODEL)
    args = parser.parse_args()

    sheet = (SHEETS_DIR / args.sheet).read_text(encoding="utf-8-sig")
    name = f"{datetime.now():%Y-%m-%d-%H%M%S}-{Path(args.sheet).stem}-{args.model}"
    with (RUNS_DIR / f"{name}.jsonl").open("x", encoding="utf-8") as log_file:

        def record(event: dict) -> None:
            log_file.write(json.dumps(event, ensure_ascii=False) + "\n")
            log_file.flush()  # Keep the log even if the run crashes.
            show(event)

        review = review_sheet(create_client(args.model), args.model, sheet, DocReader(load_sites()), record)

    (RUNS_DIR / f"{name}.md").write_text(render(review, args.sheet, args.model), encoding="utf-8")
    print(f"\n{len(review.issues)} issue(s), {review.tokens} tokens. Complete: {review.complete}. Report: runs/{name}.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
