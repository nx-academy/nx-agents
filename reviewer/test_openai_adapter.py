"""Tests of the adapter with scripted responses, without network. Run with: python -m unittest"""

import json
import unittest
from types import SimpleNamespace as Fake

from openai import APIError

from agent import TOOLS, review_sheet
from openai_adapter import ResponsesAdapter
from pages import DocReader

URL = "https://docs.example.com/a"


def thinking(text: str) -> Fake:
    return Fake(type="reasoning", summary=[Fake(text=text)], encrypted_content="secret")


def call(id: str, name: str, **arguments) -> Fake:
    return Fake(type="function_call", call_id=id, name=name, arguments=json.dumps(arguments))


def response(*output, text: str = "", status: str = "completed", reason: str | None = None) -> Fake:
    return Fake(
        output=list(output), output_text=text, status=status, error=None, incomplete_details=Fake(reason=reason) if reason else None,
        usage=Fake(input_tokens=100, output_tokens=10),
    )


class FakeOpenAI:
    def __init__(self, *responses):
        self.waiting = list(responses)
        self.requests = []
        self.responses = self

    def create(self, **request):
        self.requests.append(request)
        return self.waiting.pop(0)


class AdapterTest(unittest.TestCase):
    def review(self, *responses):
        self.client, self.events = FakeOpenAI(*responses), []
        reader = DocReader([])
        reader.pages[URL] = ("The default port is 80.", [])
        return review_sheet(ResponsesAdapter(self.client), "m", "Le port par défaut est 81.", reader, self.events.append)

    def test_a_whole_review(self):
        read = [thinking("Je vérifie le port"), call("c1", "read_doc_page", url=URL), call("c2", "delete_all")]
        report = call(
            "c3", "report_issue", quote="Le port par défaut est 81", source_url=URL, source_quote="The default port is 80.", problem="p",
            kind="wrong", suggestion="s",
        )
        review = self.review(response(*read), response(report), response(text="Terminé."))
        self.assertTrue(review.complete)
        self.assertEqual((len(review.issues), review.turns, review.input_tokens, review.output_tokens), (1, 3, 300, 30))
        self.assertEqual(self.events[0]["thinking"], "Je vérifie le port")

        # The next request contains the original output, with the encrypted thinking, then one result for each call.
        second = self.client.requests[1]["input"]
        self.assertEqual([item["role"] for item in second[:2]], ["system", "user"])
        self.assertEqual(second[2:5], read)
        self.assertEqual([(item["type"], item["call_id"]) for item in second[5:]], [("function_call_output", "c1"), ("function_call_output", "c2")])
        self.assertIn("The default port is 80.", second[5]["output"])

    def test_the_request(self):
        self.review(response(text="Terminé."))
        request = self.client.requests[0]
        self.assertIs(request["store"], False)
        self.assertNotIn("temperature", request)
        self.assertEqual([tool["name"] for tool in request["tools"]], [tool["function"]["name"] for tool in TOOLS])
        self.assertEqual(request["tools"][1]["parameters"], TOOLS[1]["function"]["parameters"])

    def test_cut_answer(self):
        cut = response(status="incomplete", reason="max_output_tokens")
        review = self.review(cut, cut)
        self.assertFalse(review.complete)
        self.assertEqual(review.end, "réponse du modèle coupée deux fois")

    def test_other_failures_are_not_a_finished_review(self):
        for bad in (response(status="failed"), response(status="incomplete", reason="content_filter")):
            with self.subTest(bad.status):
                review = self.review(response(call("c1", "read_doc_page", url=URL)), bad)
                self.assertFalse(review.complete)
                self.assertIn(bad.status, review.end)
                with self.assertRaises(APIError):
                    self.review(bad)


if __name__ == "__main__":
    unittest.main()
