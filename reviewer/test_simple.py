"""Tests of the simple call with a scripted model, without network. Run with: python -m unittest"""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch

import agent
import simple
from test_trials import CASE


def item(quote: str) -> dict:
    return {"quote": quote, "problem": "<b>", "kind": "wrong", "suggestion": "s"}


class SimpleTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        (self.folder / "a.md").write_text("Ici, le port par défaut est 81 et l'utilisateur est root. Une phrase correcte.", encoding="utf-8")
        (self.folder / "a.toml").write_text(CASE, encoding="utf-8")
        self.requests = []
        self.answer, self.finish_reasons = "", ["stop"]  # The last reason is repeated.
        client = Fake(chat=Fake(completions=Fake(create=self.create)))
        for name, value in {
            "SHEETS_DIR": self.folder, "RUNS_DIR": self.folder, "SHEETS": ["a.md"], "create_client": lambda model: client,
        }.items():
            patcher = patch.object(simple, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def create(self, **request):
        self.requests.append({**request, "messages": list(request["messages"])})
        reason = self.finish_reasons.pop(0) if len(self.finish_reasons) > 1 else self.finish_reasons[0]
        return Fake(
            choices=[Fake(message=Fake(content=self.answer), finish_reason=reason)],
            usage=Fake(prompt_tokens=90, completion_tokens=10),
        )

    def run_main(self) -> tuple[int, str]:
        output = io.StringIO()
        with patch("sys.argv", ["simple.py", "s1", "--sheets", "a.md", "--trials", "1"]), contextlib.redirect_stdout(output):
            code = simple.main()
        return code, output.getvalue()

    def test_scores_and_reading_file(self):
        quotes = ("le port par défaut est 81", "Une phrase correcte", "Une phrase inventée")
        self.answer = f"```json\n{json.dumps({'issues': [*map(item, quotes), {'quote': 'incomplete'}]})}\n```"
        code, output = self.run_main()
        self.assertEqual(code, 0)
        for line in (
            "finished reviews: 1 of 1", "errors found: 1 of 2", "to read: 1", "not in the sheet: 1, invalid issues: 1", "average: 100 tokens",
            "a.md, port: 1 of 1", "a.md, user: 0 of 1",
        ):
            self.assertIn(line, output)
        reading = (self.folder / "s1" / "a-relire.md").read_text(encoding="utf-8")
        self.assertIn("The port is 80.", reading)
        self.assertIn("\\<b\\>", reading)
        self.assertIn("Une phrase inventée", reading)

    def test_unusable_answers_are_not_finished_reviews(self):
        for answer, reason, calls in [("Tout va bien", "stop", 1), ("[]", "stop", 1), ('{"issues": []}', "length", 2)]:
            with self.subTest(answer):
                for saved in self.folder.glob("s1/*.jsonl"):
                    saved.unlink()
                self.requests.clear()
                self.answer, self.finish_reasons = answer, [reason]
                self.assertIn("finished reviews: 0 of 1", self.run_main()[1])
                self.assertEqual(len(self.requests), calls)

    def test_second_chance_after_a_cut_answer(self):
        self.answer, self.finish_reasons = json.dumps({"issues": [item("le port par défaut est 81")]}), ["length", "stop"]
        _, output = self.run_main()
        for line in ("finished reviews: 1 of 1", "errors found: 1 of 2", "cut answers: 1", "average: 200 tokens"):
            self.assertIn(line, output)
        self.assertEqual(self.requests[1]["messages"][-1]["content"], simple.CUT_ANSWER)

    def test_saved_trials_are_not_run_again(self):
        self.answer = '{"issues": []}'
        self.run_main()
        self.assertIn("finished reviews: 1 of 1", self.run_main()[1])
        self.assertEqual(len(self.requests), 1)

    def test_no_tools_and_no_expected_answers(self):
        self.answer = '{"issues": []}'
        self.run_main()
        self.assertNotIn("tools", self.requests[0])
        self.assertNotIn("The port is 80.", str(self.requests[0]["messages"]))

    def test_same_reporting_rules_as_the_agent(self):
        """The comparison is fair only if both are asked to report the same things."""
        for start in ("- An old version", "- Do not report style", "- The readers are beginners"):
            rule = next(line for line in agent.SYSTEM_PROMPT.splitlines() if line.startswith(start))
            self.assertIn(rule, simple.SYSTEM_PROMPT.splitlines())


if __name__ == "__main__":
    unittest.main()
