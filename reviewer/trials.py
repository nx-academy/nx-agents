"""Run Reviewer several times on the sheets used to improve it, then compare the results with the known errors.

Each trial is saved in one file, and a trial already saved is not run again. So the same command can finish an interrupted series, or score it
again for free. After a change in the agent, use a new name: a series must measure only one version.
"""

import argparse
import json
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from openai import OpenAI

from agent import Review, review_sheet
from evaluate import KnownError, Score, explain_missed, load_case, refused_reports, score_issues
from issues import Issue
from pages import DocReader, load_sites
from review import APP_DIR, MODEL, RUNS_DIR, SHEETS_DIR, create_client, markdown_safe

# The sheets kept aside are not in this list, on purpose: only --exam uses them.
SHEETS = [
    "bien-gerer-secrets-docker.md",
    "bien-utiliser-volumes-docker.md",
    "declencher-workflow-github-actions.md",
    "les-retours-de-fonction-en-javascript.md",
]
KEPT_ASIDE_DIR = APP_DIR / "kept_aside"  # Mounted only for the exam.
KEPT_ASIDE = ["bien-gerer-reseaux-docker.md", "gerer-secrets-github-actions.md"]
MODELS = ["deepseek-v4.1-flash-1214", "glm-5.3"]
TRIALS = 3
PARALLEL_TRIALS = 4
MAX_SERIES_TOKENS = 5_000_000  # No new trial starts after this. The trials already started can still go over it.


@dataclass
class Trial:
    """One saved trial, with its score."""

    sheet: str
    model: str
    review: Review
    score: Score
    causes: dict[str, str]  # Why each missed error was missed, by id.
    refused: int
    repeated: int
    cut: int


def sheet_path(sheet: str) -> Path:
    """One sheet kept aside is in its own folder, the other is with the cases."""
    kept_aside = KEPT_ASIDE_DIR / sheet
    return kept_aside if kept_aside.exists() else SHEETS_DIR / sheet


def trial_path(folder: Path, sheet: str, model: str, number: int) -> Path:
    return folder / f"{Path(sheet).stem}--{model}--{number}.jsonl"


def read_events(path: Path) -> list[dict]:
    """The events of a finished trial. Empty if it never ran, or was interrupted: the result is always the last line."""
    if not path.exists():
        return []
    try:
        events = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    except json.JSONDecodeError:  # Interrupted in the middle of a line.
        return []
    return events if events and events[-1]["type"] == "result" else []


def run_trial(client: OpenAI, path: Path, sheet: str, model: str) -> Review:
    """Run the agent once. Save every event, then the result with the pages it read, which are needed to explain the missed errors."""
    text, _ = load_case(sheet_path(sheet))
    reader = DocReader(load_sites())  # A new one each time: nothing passes from one trial to the next.
    with path.open("w", encoding="utf-8") as file:

        def record(event: dict) -> None:
            file.write(json.dumps(event, ensure_ascii=False) + "\n")
            file.flush()

        review = review_sheet(client, model, text, reader, record)
        record({
            "type": "result", "sheet": sheet, "model": model, "complete": review.complete, "end": review.end, "turns": review.turns,
            "input_tokens": review.input_tokens, "output_tokens": review.output_tokens,
            "issues": [issue.model_dump() for issue in review.issues],
            "pages": {url: page for url, (page, _) in reader.pages.items()}, "given": sorted(reader.given),
        })
    return review


def score_trial(events: list[dict]) -> Trial:
    """Score a saved trial. It calls no model, so a correction of the known errors costs nothing."""
    result = events[-1]
    sheet, errors = load_case(sheet_path(result["sheet"]))
    review = Review(
        issues=[Issue(**issue) for issue in result["issues"]],
        **{key: result[key] for key in ("complete", "end", "turns", "input_tokens", "output_tokens")},
    )
    reader = DocReader([])
    reader.pages = {url: (page, []) for url, page in result["pages"].items()}
    reader.given = {(url, part) for url, part in result["given"]}
    score = score_issues(review.issues, errors, sheet)
    return Trial(
        sheet=result["sheet"], model=result["model"], review=review, score=score,
        causes={error.id: explain_missed(error, sheet, reader, events) for error in score.missed},
        refused=len(refused_reports(events)),
        repeated=sum(event["type"] == "tool" and event["result"].startswith("Error: you already received") for event in events),
        cut=sum(event.get("finish_reason") == "length" for event in events),
    )


def summarise(trials: list[Trial], details: bool = True) -> str:
    """The results of one model. Without details, only the totals: nothing that says what the errors are."""
    found = [error for trial in trials for error, _ in trial.score.found]
    missed = [error for trial in trials for error in trial.score.missed]
    provable = sum(error.provable for error in found + missed)
    count = len(trials)
    lines = [
        f"  finished reviews: {sum(trial.review.complete for trial in trials)} of {count}",
        f"  errors found: {sum(error.provable for error in found)} of {provable}",
        f"  false alarms, to read: {sum(len(trial.score.to_read) for trial in trials)}",
        f"  duplicates: {sum(len(trial.score.duplicates) for trial in trials)}",
        f"  average: {sum(trial.review.turns for trial in trials) / count:.1f} turns, "
        f"{sum(trial.review.tokens for trial in trials) / count:,.0f} tokens",
        f"  refused issues: {sum(trial.refused for trial in trials)}, parts asked twice: {sum(trial.repeated for trial in trials)}, "
        f"cut answers: {sum(trial.cut for trial in trials)}",
    ]
    if not details:
        return "\n".join(lines)
    for sheet in sorted({trial.sheet for trial in trials}):
        of_sheet = [trial for trial in trials if trial.sheet == sheet]
        alarms = sum(len(trial.score.to_read) for trial in of_sheet)
        lines.append(f"  {sheet}: {len(of_sheet)} trial(s), {alarms} to read")
        for error in load_case(sheet_path(sheet))[1]:
            causes = Counter(trial.causes[error.id] for trial in of_sheet if error.id in trial.causes)
            why = ", ".join(f"{cause} x{times}" for cause, times in causes.most_common())
            lines.append(f"    {error.id}: {len(of_sheet) - causes.total()} of {len(of_sheet)}" + (f" ({why})" if why else ""))
    return "\n".join(lines)


def render_issue(issue: Issue, known: KnownError | None) -> list[str]:
    url = issue.source_url.replace("<", "%3C").replace(">", "%3E")
    return [
        f"- [ ] > {markdown_safe(issue.quote)}", "",
        *([f"  **Erreur connue** ({known.id}) : {markdown_safe(known.problem)}", ""] if known else []),
        f"  **Agent** : {markdown_safe(issue.problem)}", "",
        f"  **Preuve** : « {markdown_safe(issue.source_quote)} » ([source](<{url}>))", "",
    ]


def render_reading(trials: list[Trial]) -> str:
    """What the code cannot judge: the reasons of the errors found, and the other issues."""
    lines = ["# À relire", "", "Cocher quand la raison donnée par l'agent est bonne.", ""]
    for trial in trials:
        if not trial.review.issues:
            continue
        lines += [f"## {trial.sheet}, {trial.model}", ""]
        for title, pairs in (
            ("Erreurs trouvées", trial.score.found), ("Doublons", trial.score.duplicates),
            ("Autres signalements", [(None, issue) for issue in trial.score.to_read]),
        ):
            if pairs:
                lines += [f"### {title}", "", *(line for known, issue in pairs for line in render_issue(issue, known))]
    return "\n".join(lines)


def save_reading(folder: Path, text: str) -> Path:
    """Never overwrite a file where I have already ticked boxes."""
    path, number = folder / "a-relire.md", 1
    while path.exists() and "- [x]" in path.read_text(encoding="utf-8-sig").lower():
        number += 1
        path = folder / f"a-relire-{number}.md"
    path.write_text(text, encoding="utf-8")
    return path


def exam_problem(folder: Path) -> str:
    """Why the exam cannot start, or an empty text. It never repeats the message of an error: it could contain a passage of a known error."""
    for sheet in KEPT_ASIDE:
        if any(path.parent != folder for path in RUNS_DIR.glob(f"*/{Path(sheet).stem}--*.jsonl")):
            return f"{sheet} was already used in another series. An exam is taken once: new sheets are needed."
        try:
            load_case(sheet_path(sheet))
        except Exception as error:
            return f"the case of {sheet} cannot be read ({type(error).__name__}). Is the folder kept_aside mounted?"
    return ""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("name", help="name of the series, for example v1")
    parser.add_argument("--models", nargs="+", default=MODELS)
    parser.add_argument("--sheets", nargs="+", default=SHEETS, choices=SHEETS)
    parser.add_argument("--trials", type=int, default=TRIALS)
    parser.add_argument("--exam", action="store_true", help="use the sheets kept aside, once, with the chosen model, and show only the totals")
    args = parser.parse_args()

    folder = RUNS_DIR / args.name
    if args.exam:
        args.sheets, args.models = KEPT_ASIDE, [MODEL]
        if problem := exam_problem(folder):
            parser.error(problem)
    folder.mkdir(exist_ok=True)
    wanted = [
        (trial_path(folder, sheet, model, number), sheet, model)
        for number in range(1, args.trials + 1) for sheet in args.sheets for model in args.models
    ]
    todo = [item for item in wanted if not read_events(item[0])]
    print(f"{len(wanted) - len(todo)} trial(s) already saved, {len(todo)} to run.")

    spent = 0

    def run(item: tuple[Path, str, str]) -> None:
        nonlocal spent
        path, sheet, model = item
        if spent >= MAX_SERIES_TOKENS:
            print(f"{path.stem}: not started, the limit of the series is reached")
            return
        try:
            review = run_trial(clients[model], path, sheet, model)
        except Exception as error:  # One failed trial must not lose the others. It has no result, so it will run again next time.
            print(f"{path.stem}: failed, {type(error).__name__}" + ("" if args.exam else f": {str(error)[:200]}"))
            return
        spent += review.tokens
        if args.exam:
            print(f"{path.stem}: done")
            return
        print(f"{path.stem}: {len(review.issues)} issue(s), {review.turns} turns, {review.tokens:,} tokens, complete: {review.complete}")

    if todo:
        clients = {model: create_client(model) for model in {item[2] for item in todo}}
        with ThreadPoolExecutor(PARALLEL_TRIALS) as pool:
            list(pool.map(run, todo))

    trials = [score_trial(events) for path, _, _ in wanted if (events := read_events(path))]
    if len(trials) < len(wanted):
        print(f"\nWARNING: {len(wanted) - len(trials)} trial(s) missing, the results below are partial.")
    for model in args.models:
        of_model = [trial for trial in trials if trial.model == model]
        if of_model:
            print(f"\n{model}\n{summarise(of_model, details=not args.exam)}")
    if not args.exam:
        reading = save_reading(folder, render_reading(trials))
        print(f"\nTo read by hand: runs/{args.name}/{reading.name}")
    return 0 if len(trials) == len(wanted) else 1


if __name__ == "__main__":
    sys.exit(main())
