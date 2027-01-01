"""Tests of the evaluation, without model or network. Run with: python -m unittest"""

import json
import tempfile
import unittest
from pathlib import Path

from evaluate import KnownError, explain_missed, load_case, score_issues
from issues import Issue
from pages import MAX_PART_CHARS, DocReader

SHEET = """\
Le port par défaut est **81**, comme indiqué plus haut.

Un redémarrage efface les données. Le port 81 est donc ouvert.

L'image s'appelle `demo`.
"""


def known(id: str, *passages: str) -> KnownError:
    return KnownError(id=id, origin="planted", kind="wrong", passages=list(passages), problem="p", source_url="u", proof="p")


def issue(quote: str) -> Issue:
    return Issue(quote=quote, source_url="u", source_quote="a real sentence", problem="p", kind="wrong", suggestion="s")


PORT = known("port", "Le port par défaut est **81**", "Le port 81 est donc ouvert")
RESTART = known("restart", "Un redémarrage efface les données")


class ScoreTest(unittest.TestCase):
    def score(self, *quotes: str) -> tuple[list[str], list[str], int, list[str]]:
        score = score_issues([issue(quote) for quote in quotes], [PORT, RESTART], SHEET)
        return (
            [error.id for error, _ in score.found], [error.id for error, _ in score.duplicates],
            len(score.to_read), [error.id for error in score.missed],
        )

    def test_no_issue(self):
        self.assertEqual(self.score(), ([], [], 0, ["port", "restart"]))

    def test_found_when_shorter_longer_or_shifted(self):
        for quote in ("port par défaut", "Le port par défaut est 81, comme indiqué plus haut.", "est 81, comme indiqué"):
            with self.subTest(quote):
                self.assertEqual(self.score(quote), (["port"], [], 0, ["restart"]))

    def test_same_error_twice_is_a_duplicate(self):
        self.assertEqual(self.score("Le port par défaut est 81", "Le port 81 est donc ouvert"), (["port"], ["port"], 0, ["restart"]))

    def test_other_passage_is_to_read(self):
        self.assertEqual(self.score("L'image s'appelle demo", "comme indiqué plus haut"), ([], [], 2, ["port", "restart"]))

    def test_a_long_quote_finds_one_error_at_most(self):
        both = "Un redémarrage efface les données. Le port 81 est donc ouvert."
        self.assertEqual(self.score(both), (["port"], [], 0, ["restart"]))
        self.assertEqual(self.score("Le port par défaut est 81", both), (["port", "restart"], [], 0, []))


class ExplainMissedTest(unittest.TestCase):
    URL = "https://docs.example.com/port"
    PROOF = "The default port is `80`."
    LONG_PAGE = "x" * MAX_PART_CHARS + "\nThe default port is 80."  # The proof is in part 2.

    def explain(self, pages: dict[str, str], *read: tuple[str, int], report: dict | str | None = None, **changes) -> str:
        reader = DocReader([])
        reader.pages = {url: (text, []) for url, text in pages.items()}
        for url, part in read:
            reader.read_doc_page(url, part)
        events = [{"type": "model"}]
        if report is not None:
            arguments = report if isinstance(report, str) else json.dumps(report)
            events.append({"type": "tool", "name": "report_issue", "arguments": arguments, "result": "Error: issue not recorded."})
        error = PORT.model_copy(update={"source_url": self.URL, "proof": self.PROOF, **changes})
        return explain_missed(error, SHEET, reader, events)

    def test_page_not_opened(self):
        self.assertEqual(self.explain({}), "page not opened")

    def test_part_not_read(self):
        self.assertEqual(self.explain({self.URL: self.LONG_PAGE}, (self.URL, 1)), "part not read")

    def test_proof_read(self):
        self.assertEqual(self.explain({self.URL: self.LONG_PAGE}, (self.URL, 1), (self.URL, 2)), "proof read")

    def test_proof_read_on_another_page(self):
        other = "https://docs.example.com/other"
        self.assertEqual(self.explain({other: "The default port is 80."}, (other, 1)), "proof read")

    def test_proof_changed(self):
        self.assertEqual(self.explain({self.URL: "The default port is 90."}, (self.URL, 1)), "proof changed")

    def test_report_refused(self):
        good_quote = {"quote": "Le port par défaut est 81", "source_quote": "an invented proof"}
        good_proof = {"quote": "an invented passage", "source_quote": "The default port is 80."}
        for report in (good_quote, good_proof):
            with self.subTest(report):
                self.assertEqual(self.explain({}, report=report), "report refused")

    def test_refused_report_about_something_else(self):
        for report in ({"quote": "L'image s'appelle demo", "source_quote": ""}, {"quote": 3}, {}, "[]", "{oops"):
            with self.subTest(report):
                self.assertEqual(self.explain({}, report=report), "page not opened")

    def test_not_provable(self):
        self.assertEqual(self.explain({}, provable=False), "not provable")


class LoadCaseTest(unittest.TestCase):
    def load(self, toml: str):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "a.md"
            path.write_text(SHEET, encoding="utf-8")
            path.with_suffix(".toml").write_text(toml, encoding="utf-8")
            return load_case(path)

    def toml(self, passage: str) -> str:
        return f'[[errors]]\nid = "a"\norigin = "real"\nkind = "wrong"\npassages = ["{passage}"]\nproblem = "p"\nsource_url = "u"\nproof = "p"\n'

    def test_valid_cases(self):
        self.assertEqual(self.load("errors = []"), (SHEET, []))
        self.assertTrue(self.load(self.toml("Le port par défaut"))[1][0].provable)

    def test_passage_missing_from_the_sheet(self):
        with self.assertRaisesRegex(ValueError, "not in the sheet"):
            self.load(self.toml("Le port est 82"))

    def test_unknown_field(self):
        with self.assertRaises(ValueError):
            self.load(self.toml("Le port par défaut") + "provabel = false\n")


if __name__ == "__main__":
    unittest.main()
