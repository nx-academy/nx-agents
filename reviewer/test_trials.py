"""Tests of the trials with a scripted agent, without model or network. Run with: python -m unittest"""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import trials
from agent import Review
from issues import Issue

URL = "https://docs.example.com/a"
CASE = """\
[[errors]]
id = "port"
origin = "planted"
kind = "wrong"
passages = ["le port par défaut est 81"]
problem = "The port is 80."
source_url = "https://docs.example.com/a"
proof = "The default port is 80."

[[errors]]
id = "user"
origin = "planted"
kind = "wrong"
passages = ["l'utilisateur est root"]
problem = "The user is app."
source_url = "https://docs.example.com/a"
proof = "The default user is app."
"""


def issue(quote: str) -> Issue:
    return Issue(quote=quote, source_url=URL, source_quote="The default port is 80.", problem="<b>", kind="wrong", suggestion="s")


def fake_agent(client, model, sheet, reader, record) -> Review:
    """Reads the page, finds the port, raises one false alarm, and misses the user."""
    client.append(model)
    reader.pages[URL] = ("The default port is 80. The default user is app.", [])
    reader.read_doc_page(URL)
    record({"type": "tool", "turn": 1, "name": "read_doc_page", "arguments": "{}", "result": reader.read_doc_page(URL)})
    return Review(issues=[issue("le port par défaut est 81"), issue("Une phrase correcte")], complete=True, turns=2, input_tokens=90, output_tokens=10)


class TrialsTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        (self.folder / "a.md").write_text("Ici, le port par défaut est 81 et l'utilisateur est root. Une phrase correcte.", encoding="utf-8")
        (self.folder / "a.toml").write_text(CASE, encoding="utf-8")
        self.calls = []  # Also plays the client: the fake agent writes the models called in it.
        for name, value in {
            "SHEETS_DIR": self.folder, "RUNS_DIR": self.folder, "SHEETS": ["a.md"], "create_client": lambda model: self.calls,
            "review_sheet": fake_agent, "KEPT_ASIDE_DIR": self.folder / "kept_aside", "KEPT_ASIDE": ["b.md"],
        }.items():
            patcher = patch.object(trials, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def run_main(self, *arguments: str) -> tuple[int, str]:
        output = io.StringIO()
        with patch("sys.argv", ["trials.py", "v1", "--sheets", "a.md", *arguments]), contextlib.redirect_stdout(output):
            code = trials.main()
        return code, output.getvalue()

    def test_scores_and_reading_file(self):
        code, output = self.run_main("--models", "m", "--trials", "2")
        self.assertEqual(code, 0)
        for line in ("errors found: 2 of 4", "to read: 2", "parts asked twice: 2", "port: 2 of 2", "user: 0 of 2 (proof read x2)", "2.0 turns, 100 tokens"):
            self.assertIn(line, output)
        reading = (self.folder / "v1" / "a-relire.md").read_text(encoding="utf-8")
        self.assertIn("The port is 80.", reading)
        self.assertIn("\\<b\\>", reading)

    def test_saved_trials_are_not_run_again(self):
        self.run_main("--models", "m", "--trials", "1")
        self.run_main("--models", "m", "n", "--trials", "1")
        self.assertEqual(self.calls, ["m", "n"])

    def test_interrupted_trial_runs_again(self):
        self.run_main("--models", "m", "--trials", "1")
        path = trials.trial_path(self.folder / "v1", "a.md", "m", 1)
        for content in ('{"type": "model"}\n', '{"type": "mod', ""):
            with self.subTest(content):
                path.write_text(content, encoding="utf-8")
                self.assertEqual(self.run_main("--models", "m", "--trials", "1")[0], 0)
        self.assertEqual(len(self.calls), 4)

    def test_a_failed_trial_is_announced(self):
        def broken(client, model, *_):
            if model == "bad":
                raise RuntimeError("no such model")
            return fake_agent(client, model, *_)

        with patch.object(trials, "review_sheet", broken):
            code, output = self.run_main("--models", "bad", "m", "--trials", "1")
        self.assertEqual(code, 1)
        self.assertIn("1 trial(s) missing", output)
        self.assertIn("errors found: 1 of 2", output)

    def test_ticked_boxes_are_kept(self):
        self.run_main("--models", "m", "--trials", "1")
        path = self.folder / "v1" / "a-relire.md"
        ticked = path.read_text(encoding="utf-8").replace("- [ ]", "- [x]", 1)
        path.write_text(ticked, encoding="utf-8")
        _, output = self.run_main("--models", "m", "--trials", "1")
        self.assertEqual(path.read_text(encoding="utf-8"), ticked)
        self.assertIn("a-relire-2.md", output)

    def test_series_limit(self):
        with patch.object(trials, "MAX_SERIES_TOKENS", 100), patch.object(trials, "PARALLEL_TRIALS", 1):
            code, _ = self.run_main("--models", "m", "--trials", "3")
        self.assertEqual((code, len(self.calls)), (1, 1))

    def prepare_exam(self, case: str = CASE) -> None:
        folder = self.folder / "kept_aside"
        folder.mkdir()
        (folder / "b.md").write_text((self.folder / "a.md").read_text(encoding="utf-8"), encoding="utf-8")
        (folder / "b.toml").write_text(case, encoding="utf-8")

    def test_exam_shows_only_the_totals(self):
        self.prepare_exam()
        code, output = self.run_main("--exam", "--trials", "2")
        self.assertEqual((code, self.calls), (0, [trials.MODEL] * 2))
        for line in ("errors found: 2 of 4", "to read: 2", "b--"):
            self.assertIn(line, output)
        for secret in ("port", "user", "proof read", "Une phrase", "a-relire"):
            self.assertNotIn(secret, output)
        self.assertFalse(list(self.folder.glob("v1/*.md")))

    def test_exam_is_taken_once(self):
        self.prepare_exam()
        self.run_main("--exam", "--trials", "1")
        self.assertEqual(self.run_main("--exam", "--trials", "1")[0], 0)  # The same series: nothing runs again.
        (self.folder / "v1").rename(self.folder / "v0")
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()) as errors:
            self.run_main("--exam", "--trials", "1")
        self.assertIn("already used", errors.getvalue())
        self.assertEqual(len(self.calls), 1)

    def test_exam_hides_the_content_of_a_broken_case(self):
        self.prepare_exam(CASE.replace("le port par défaut est 81", "un passage secret"))
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()) as errors:
            self.run_main("--exam")
        self.assertIn("cannot be read", errors.getvalue())
        self.assertNotIn("secret", errors.getvalue())
        self.assertEqual(self.calls, [])

    def test_exam_hides_the_message_of_a_failed_trial(self):
        self.prepare_exam()

        def broken(*_):
            raise RuntimeError("a passage of the sheet")

        with patch.object(trials, "review_sheet", broken):
            code, output = self.run_main("--exam", "--trials", "1")
        self.assertEqual(code, 1)
        self.assertIn("failed, RuntimeError", output)
        self.assertNotIn("passage", output)


if __name__ == "__main__":
    unittest.main()
