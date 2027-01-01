"""Tests of the report_issue tool, without network or model. Run with: python -m unittest"""

import unittest

from issues import IssueLog
from pages import DocReader

URL = "https://docs.example.com/secrets"
SHEET = """\
Avec Compose, le secret **vit en mémoire** et n’apparaît
nulle part. Utilisez [`docker secret`](https://example.com/x).

> Bon à savoir : les secrets
> sont chiffrés.
"""
PAGE = "Compose mounts a `file` from the host.\nIt is not kept in memory."

GOOD = {
    "quote": "le secret vit en mémoire et n'apparaît nulle part",
    "source_url": URL,
    "source_quote": "Compose mounts a file from the host.",
    "problem": "Le secret est un fichier.",
    "kind": "wrong",
    "suggestion": "Avec Compose, le secret est un fichier monté.",
}


class ReportIssueTest(unittest.TestCase):
    def setUp(self):
        reader = DocReader([])
        reader.pages[URL] = (PAGE, [])  # As if the agent had read it.
        self.log = IssueLog(SHEET, reader)

    def report(self, **changes):
        return self.log.report_issue(GOOD | changes)

    def assert_refused(self, answer, *fields):
        self.assertIn("not recorded", answer)
        for field in fields:
            self.assertIn(f"- {field}: ", answer)
        self.assertEqual(self.log.issues, [])

    def test_real_quotes_are_recorded(self):
        self.assertEqual(self.report(), "Issue 1 recorded.")
        self.assertEqual(self.log.issues[0].kind, "wrong")

    def test_formatting_is_ignored(self):
        for quote in ["le secret **vit en mémoire**", "Utilisez docker secret.", "les secrets sont chiffrés"]:
            self.assertIn("recorded.", self.report(quote=quote), quote)
        self.assertEqual(len(self.log.issues), 3)

    def test_changed_words_are_refused(self):
        self.assert_refused(self.report(quote="le secret vit sur le disque"), "quote")
        self.assert_refused(self.report(source_quote="Compose keeps the file in memory."), "source_quote")
        self.assert_refused(self.report(source_quote="Compose mounts a file [...] kept in memory."), "source_quote")

    def test_page_must_have_been_read(self):
        self.assert_refused(self.report(source_url="https://docs.example.com/other"), "source_url")

    def test_wrong_arguments(self):
        self.assert_refused(self.report(kind="typo"), "kind")
        self.assert_refused(self.report(quote="secret"), "quote")
        self.assert_refused(self.report(severity="high"), "severity")
        self.assert_refused(self.log.report_issue({}), "quote", "source_url", "suggestion")
        self.assert_refused(self.log.report_issue(["not", "an", "object"]), "arguments")

    def test_all_problems_are_returned_at_once(self):
        self.assert_refused(self.report(quote="absent de la fiche", source_quote="absent from the page"), "quote", "source_quote")

    def test_same_passage_is_refused_twice(self):
        self.report()
        self.assertIn("already reported", self.report(quote="le secret **vit en mémoire** et n’apparaît nulle part"))
        self.assertEqual(len(self.log.issues), 1)


if __name__ == "__main__":
    unittest.main()
