"""Compare the scores of a model with the labels written by hand."""

import argparse
import csv
import logging
import sys
from concurrent.futures import ThreadPoolExecutor

from choose import PICKS, Scored, choose
from collect import DATA_DIR, Article, csv_safe
from llm import create_client
from score import load_editorial_line, score_article

LABEL_FILES = ["to_label.csv", "to_label_business.csv"]
LABELS = {"must", "keep", "drop"}
MAX_ARTICLES = 100  # Safety limit: one article is one model call.
PARALLEL_CALLS = 6

log = logging.getLogger("evaluate")


def load_labelled() -> list[tuple[str, Article]]:
    labelled = []
    for name in LABEL_FILES:
        if not (DATA_DIR / name).exists():
            continue
        with (DATA_DIR / name).open(encoding="utf-8-sig", newline="") as file:
            for row in csv.DictReader(file, delimiter=";"):
                label = row["label"].strip().lower()
                if label not in LABELS:
                    raise ValueError(f"{name}: unknown label {label!r} for {row['title']!r}")
                row["published"] = row["published"] or None
                fields = {key: row[key] for key in ("source", "title", "link", "published", "summary")}
                labelled.append((label, Article(**fields)))
    return labelled


def expected_in_top(results: list[tuple[str, int]], wanted: set[str], size: int) -> float:
    """Count the wanted labels in the top. When equal scores compete for the last places, count the average."""
    total, places = 0.0, size
    for score in sorted({score for _, score in results}, reverse=True):
        group = [label for label, s in results if s == score]
        hits = sum(label in wanted for label in group)
        if len(group) >= places:
            return total + hits * places / len(group)
        total += hits
        places -= len(group)
    return total


def ranking_quality(results: list[tuple[str, int]]) -> float:
    """Take one article I keep and one I drop: how often does the first score higher? 0.5 is chance, 1 is perfect."""
    good = [score for label, score in results if label != "drop"]
    bad = [score for label, score in results if label == "drop"]
    wins = sum((g > b) + 0.5 * (g == b) for g in good for b in bad)
    return wins / (len(good) * len(bad))


def main() -> int:
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model")
    args = parser.parse_args()

    labelled = load_labelled()
    if len(labelled) > MAX_ARTICLES:
        log.error("%d articles, the limit is %d", len(labelled), MAX_ARTICLES)
        return 1

    client, editorial_line = create_client(), load_editorial_line()

    def judge(item):
        try:
            return score_article(client, args.model, editorial_line, item[1])
        except Exception as error:  # One failed call must not stop the evaluation.
            log.warning("%s: %s", item[1].title[:50], str(error)[:200])
            return None

    with ThreadPoolExecutor(PARALLEL_CALLS) as pool:
        verdicts = list(pool.map(judge, labelled))

    scored = [(label, article, v) for (label, article), v in zip(labelled, verdicts) if v]
    if not scored:
        log.error("No article was scored.")
        return 1
    scored.sort(key=lambda item: item[2].score, reverse=True)

    with (DATA_DIR / f"scores_{args.model}.csv").open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file, delimiter=";")
        writer.writerow(["score", "label", "small_dose", "source", "title", "reason"])
        for label, article, v in scored:
            writer.writerow([v.score, label, v.small_dose, *map(csv_safe, (article.source, article.title, v.reason))])

    results = [(label, v.score) for label, _, v in scored]
    musts = sum(label == "must" for label, _ in results)
    kept = sum(label != "drop" for label, _ in results)
    print(f"{args.model}: {len(scored)}/{len(labelled)} scored")
    print(f"  worth reading in top {PICKS}: {expected_in_top(results, {'must', 'keep'}, PICKS):.1f}"
          f" (chance: {PICKS * kept / len(results):.1f})")
    print(f"  must found in top 10: {expected_in_top(results, {'must'}, 10):.1f} of {musts}"
          f" (chance: {10 * musts / len(results):.1f})")
    print(f"  ranking quality: {ranking_quality(results):.2f} (chance: 0.50)")

    labels = {article.link: label for label, article, _ in scored}
    picks = choose([Scored(article, v) for _, article, v in scored], [])
    print("  with the rules of the bulletin:")
    for pick in picks:
        print(f"    {pick.verdict.score} {labels[pick.article.link]} {pick.article.source}: {pick.article.title[:70]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
