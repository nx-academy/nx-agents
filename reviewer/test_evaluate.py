"""Tests of the scoring, without model or network. Run with: python -m unittest"""

import tempfile
import unittest
from pathlib import Path

from evaluate import KnownError, load_case, score_issues
from issues import Issue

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
