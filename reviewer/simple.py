"""The comparison for Reviewer: one call with the same sheet and the same question, without tools or documentation.

If the agent does not do better, it is not worth its complexity. Like trials.py, a trial already saved is not run again.
"""

import argparse
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from typing import Literal

from openai import OpenAI
from pydantic import BaseModel, ValidationError

from agent import MAX_ANSWER_TOKENS
from evaluate import find_spans, load_case, score_issues
from issues import Quote, Text
from review import MODEL, RUNS_DIR, SHEETS_DIR, create_client, markdown_safe
from trials import PARALLEL_TRIALS, SHEETS, TRIALS, read_events, save_reading, trial_path

# The same question as the agent. The rules about what to report are copied word for word, and a test checks it. Only the rules about pages and
# tools are gone, and "a page contradicts it" becomes "you are sure".
SYSTEM_PROMPT = """\
You review a technical sheet of NX Academy, a French website for developers. Your goal: find the claims that are wrong or outdated, from what
you know of the official documentation.

Check the claims worth checking: versions, commands, options, default values, licences, and explanations of how a tool behaves. Check the code
examples too.

# Rules

- Report only what you are sure is wrong or outdated. If you have a doubt, do not report it. A sheet can be entirely correct.
- An old version is not a problem if it is still supported and works.
- Do not report style, spelling, missing details or broken links.
- The readers are beginners. Report a simplification only if a beginner who believes it could make a mistake because of it.

# Answer

Answer only with a JSON object, without any other text: {"issues": [...]}. The list can be empty. Each issue contains:

- "quote": the exact passage of the sheet that has a problem, copied word for word, 10 to 600 characters.
- "problem": what is wrong, in French.
- "kind": "wrong" if it was never true, "outdated" if it was true, but no longer is.
- "suggestion": a possible correction, in French.
"""


# The agent also gets a second chance after a cut answer, with almost the same words.
CUT_ANSWER = "Your last answer was cut because it was too long, and it is lost. Think briefly, then answer with the JSON object."


class SimpleIssue(BaseModel):
    """An issue without a source: the model has read nothing, so it could only invent one."""

    quote: Quote
    problem: Text
    kind: Literal["wrong", "outdated"]
    suggestion: Text


def parse_answer(answer: str) -> tuple[list[SimpleIssue], int]:
    """The valid issues, and the number of invalid ones. Raises ValueError if the answer is not the expected JSON."""
    answer = re.sub(r"^```(?:json)?\s*|\s*```$", "", answer.strip())  # Models often add a code block.
    data = json.loads(answer)  # JSONDecodeError is a ValueError.
    if not isinstance(data, dict) or not isinstance(data.get("issues"), list):
        raise ValueError('the answer has no list named "issues"')
    issues, invalid = [], 0
    for item in data["issues"]:
        try:
            issues.append(SimpleIssue.model_validate(item))
        except ValidationError:
            invalid += 1
    return issues, invalid


def run_trial(client: OpenAI, path: Path, sheet: str, model: str) -> dict:
    """Ask once, or twice if the first answer is cut, and save the result.

    An unusable answer is a result too: it is counted as a review that did not finish.
    """
    text, _ = load_case(SHEETS_DIR / sheet)
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"Today is {date.today():%d %B %Y}.\n\nThe sheet to review:\n\n<sheet>\n{text}\n</sheet>"},
    ]
    cut = input_tokens = output_tokens = 0
    while True:
        response = client.chat.completions.create(model=model, temperature=0, max_tokens=MAX_ANSWER_TOKENS, messages=messages)
        input_tokens += response.usage.prompt_tokens
        output_tokens += response.usage.completion_tokens
        choice = response.choices[0]
        if choice.finish_reason != "length":
            break
        cut += 1
        if cut == 2:
            break
        messages.append({"role": "user", "content": CUT_ANSWER})  # The cut answer itself is dropped, as in the agent.
    answer = choice.message.content or ""
    issues, invalid, error = [], 0, ""
    if choice.finish_reason == "length":
        error = "answer cut twice"
    else:
        try:
            issues, invalid = parse_answer(answer)
        except ValueError as problem:
            error = f"invalid answer: {problem}"
    result = {
        "type": "result", "sheet": sheet, "model": model, "error": error, "invalid": invalid, "cut": cut,
        "input_tokens": input_tokens, "output_tokens": output_tokens,
        "issues": [issue.model_dump() for issue in issues],
        "thinking": getattr(choice.message, "reasoning_content", None), "answer": answer,
    }
    path.write_text(json.dumps(result, ensure_ascii=False) + "\n", encoding="utf-8")
    return result


def report(results: list[dict]) -> tuple[str, str]:
    """The totals, and the file to read by hand."""
    found_count = total = alarms = duplicates = not_in_sheet = 0
    by_error: dict[tuple[str, str], list[bool]] = {}
    reading = ["# À relire : un simple appel, sans documentation", "", "Cocher quand la raison donnée est bonne.", ""]
    for result in results:
        sheet, errors = load_case(SHEETS_DIR / result["sheet"])
        issues = [SimpleIssue(**issue) for issue in result["issues"]]
        # report_issue refuses these quotes for the agent. Here nothing does, so they are counted separately.
        located = [issue for issue in issues if find_spans(issue.quote, sheet)]
        score = score_issues(located, errors, sheet)
        found_count += len(score.found)
        total += len(errors)
        alarms += len(score.to_read)
        duplicates += len(score.duplicates)
        not_in_sheet += len(issues) - len(located)
        for error in errors:
            by_error.setdefault((result["sheet"], error.id), []).append(error not in score.missed)

        reading += [f"## {result['sheet']}, {result['model']}", ""]
        for title, pairs in (
            ("Erreurs trouvées", score.found), ("Doublons", score.duplicates),
            ("Autres signalements", [(None, issue) for issue in score.to_read]),
            ("Citations absentes de la fiche", [(None, issue) for issue in issues if issue not in located]),
        ):
            if pairs:
                reading += [f"### {title}", ""]
            for known, issue in pairs:
                reading += [f"- [ ] > {markdown_safe(issue.quote)}", ""]
                if known:
                    reading += [f"  **Erreur connue** ({known.id}) : {markdown_safe(known.problem)}", ""]
                reading += [f"  **Modèle** : {markdown_safe(issue.problem)}", ""]

    tokens = sum(result["input_tokens"] + result["output_tokens"] for result in results)
    lines = [
        f"  finished reviews: {sum(not result['error'] for result in results)} of {len(results)}",
        f"  errors found: {found_count} of {total}",
        f"  false alarms, to read: {alarms}",
        f"  duplicates: {duplicates}",
        f"  quotes not in the sheet: {not_in_sheet}, invalid issues: {sum(result['invalid'] for result in results)}",
        f"  cut answers: {sum(result.get("cut", bool(result["error"])) for result in results)}",  # The series simple-v1 did not save "cut".
        f"  average: {tokens / len(results):,.0f} tokens",
        *(f"    {sheet}, {error}: {sum(seen)} of {len(seen)}" for (sheet, error), seen in by_error.items()),
    ]
    return "\n".join(lines), "\n".join(reading)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("name", help="name of the series, for example simple-v1")
    parser.add_argument("--model", default=MODEL)
    parser.add_argument("--sheets", nargs="+", default=SHEETS, choices=SHEETS)
    parser.add_argument("--trials", type=int, default=TRIALS)
    args = parser.parse_args()

    folder = RUNS_DIR / args.name
    folder.mkdir(exist_ok=True)
    wanted = [(trial_path(folder, sheet, args.model, number), sheet) for number in range(1, args.trials + 1) for sheet in args.sheets]
    todo = [item for item in wanted if not read_events(item[0])]
    print(f"{len(wanted) - len(todo)} trial(s) already saved, {len(todo)} to run.")

    def run(item: tuple[Path, str]) -> None:
        path, sheet = item
        try:
            result = run_trial(client, path, sheet, args.model)
        except Exception as error:  # One failed trial must not lose the others. It is not saved, so it will run again next time.
            print(f"{path.stem}: failed, {type(error).__name__}: {str(error)[:200]}")
            return
        print(f"{path.stem}: {result['error'] or str(len(result['issues'])) + ' issue(s)'}")

    if todo:
        client = create_client(args.model)
        with ThreadPoolExecutor(PARALLEL_TRIALS) as pool:
            list(pool.map(run, todo))

    results = [events[-1] for path, _ in wanted if (events := read_events(path))]
    if len(results) < len(wanted):
        print(f"\nWARNING: {len(wanted) - len(results)} trial(s) missing, the results below are partial.")
    if results:
        totals, reading = report(results)
        print(f"\n{args.model}, one call without tools\n{totals}")
        print(f"\nTo read by hand: runs/{args.name}/{save_reading(folder, reading).name}")
    return 0 if len(results) == len(wanted) else 1


if __name__ == "__main__":
    sys.exit(main())
