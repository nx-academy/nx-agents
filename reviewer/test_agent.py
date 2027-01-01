"""Tests of the loop with a scripted model, without network. Run with: python -m unittest"""

import json
import unittest
from types import SimpleNamespace as Fake
from unittest.mock import patch

import agent
from agent import review_sheet
from pages import DocReader
from review import render

URL = "https://docs.example.com/a"
READ = ("read_doc_page", json.dumps({"url": URL}))
REPORT = ("report_issue", json.dumps({
    "quote": "le port par défaut est 81", "source_url": URL, "source_quote": "The default port is 80.",
    "problem": "Mauvais port", "kind": "wrong", "suggestion": "80 <b>",
}))


class FakeModel:
    """Plays the given turns in order: a text, a list of tool calls, or None for a cut answer. Repeats the last one."""

    def __init__(self, *turns):
        self.turns = list(turns)
        self.requests = []
        self.chat = Fake(completions=self)

    def create(self, messages, **_):
        self.requests.append(list(messages))
        turn = self.turns.pop(0) if len(self.turns) > 1 else self.turns[0]
        calls = None if turn is None or isinstance(turn, str) else [
            Fake(id=f"call-{i}", function=Fake(name=name, arguments=arguments)) for i, (name, arguments) in enumerate(turn)
        ]
        message = Fake(content=turn if isinstance(turn, str) else None, tool_calls=calls)
        finish_reason = "length" if turn is None else "stop"
        return Fake(choices=[Fake(message=message, finish_reason=finish_reason)], usage=Fake(prompt_tokens=100, completion_tokens=10))


class LoopTest(unittest.TestCase):
    def run_agent(self, *turns):
        self.model = FakeModel(*turns)
        reader = DocReader([])
        reader.pages[URL] = ("The default port is 80.", [])
        return review_sheet(self.model, "fake", "Ici, le port par défaut est 81.", reader, lambda event: None)

    def test_reads_reports_then_stops(self):
        review = self.run_agent([READ], [REPORT], "Terminé.")
        self.assertTrue(review.complete)
        self.assertEqual((review.turns, len(review.issues), review.tokens), (3, 1, 330))
        self.assertIn("80 \\<b\\>", render(review, "a.md", "fake"))

    def test_the_model_receives_the_results(self):
        self.run_agent([READ, REPORT], "Terminé.")
        request, first, second = self.model.requests[1][-3:]
        self.assertEqual([call["id"] for call in request["tool_calls"]], [first["tool_call_id"], second["tool_call_id"]])
        self.assertIn("The default port is 80.", first["content"])

    def test_turn_limit_keeps_the_issues(self):
        review = self.run_agent([REPORT], [READ])
        self.assertFalse(review.complete)
        self.assertEqual((review.turns, len(review.issues)), (agent.MAX_TURNS, 1))
        self.assertIn("Revue incomplète", render(review, "a.md", "fake"))

    def test_token_limit(self):
        with patch.object(agent, "MAX_TOKENS", 200):
            review = self.run_agent([READ])
        self.assertFalse(review.complete)
        self.assertEqual(review.turns, 2)

    def test_read_budget(self):
        with patch.object(agent, "MAX_READS", 2):
            review = self.run_agent([READ], [READ, READ], [REPORT], "Terminé.")
        self.assertTrue(review.complete)
        self.assertEqual(len(review.issues), 1)
        results = [message["content"] for message in self.model.requests[-1] if message["role"] == "tool"]
        self.assertTrue(results[0].endswith("Reads left: 1."))
        self.assertTrue(results[1].endswith(agent.NO_READS_LEFT))
        self.assertTrue(results[2].startswith("Error: page not opened."))

    def test_one_cut_answer_gets_a_second_chance(self):
        review = self.run_agent([READ], None, [REPORT], "Terminé.")
        self.assertTrue(review.complete)
        self.assertEqual((review.turns, len(review.issues)), (4, 1))
        self.assertEqual(self.model.requests[2][-1], {"role": "user", "content": agent.CUT_ANSWER})

    def test_two_cut_answers_stop_the_review(self):
        review = self.run_agent([READ], None, [REPORT], None)
        self.assertFalse(review.complete)
        self.assertEqual((review.turns, len(review.issues)), (4, 1))

    def test_bad_calls_do_not_stop_the_loop(self):
        bad = [("delete_all", "{}"), ("read_doc_page", "{oops"), ("read_doc_page", "[]"), ("report_issue", "3")]
        review = self.run_agent(bad, "Terminé.")
        self.assertTrue(review.complete)
        self.assertTrue(all(message["content"].startswith("Error") for message in self.model.requests[1][-4:]))


if __name__ == "__main__":
    unittest.main()
