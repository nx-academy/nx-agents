"""Tests of the parts that do not call a model. Run with: python -m unittest"""

import unittest
from datetime import UTC, datetime

from bulletin import markdown_safe
from choose import Scored, choose
from collect import Article
from history import History
from score import Verdict


def item(name: str, score: int, source: str | None = None, small_dose: bool = False, day: int = 1) -> Scored:
    article = Article(
        source=source or name, title=name, link=f"https://example.com/{name}",
        published=datetime(2026, 1, day, tzinfo=UTC), summary="",
    )
    return Scored(article, Verdict(reason="", score=score, small_dose=small_dose))


def titles(items: list[Scored]) -> list[str]:
    return [i.article.title for i in items]


class ChooseTest(unittest.TestCase):
    def test_best_scores_first_then_most_recent(self):
        self.assertEqual(titles(choose([item("a", 7, day=1), item("b", 7, day=2), item("c", 9)], [])), ["c", "b", "a"])

    def test_one_article_per_source(self):
        self.assertEqual(titles(choose([item("a", 9, "x"), item("b", 8, "x"), item("c", 7, "y")], [])), ["a", "c"])

    def test_low_scores_do_not_fill_the_bulletin(self):
        self.assertEqual(titles(choose([item("a", 5), item("b", 4)], [])), ["a"])

    def test_at_most_five(self):
        self.assertEqual(len(choose([item(str(i), 8) for i in range(9)], [])), 5)

    def test_one_small_dose_in_a_bulletin(self):
        scored = [item("a", 9, small_dose=True), item("b", 8, small_dose=True), item("c", 7)]
        self.assertEqual(titles(choose(scored, [])), ["a", "c"])

    def test_small_dose_waits_for_nine_other_articles(self):
        scored = [item("a", 9, small_dose=True)]
        self.assertEqual(choose(scored, [True] + [False] * 8), [])
        self.assertEqual(titles(choose(scored, [True] + [False] * 9)), ["a"])


class HistoryTest(unittest.TestCase):
    def test_remembers_seen_and_selected_articles(self):
        history = History(":memory:")
        a, b, c = item("a", 9, small_dose=True), item("b", 8), item("c", 2, small_dose=True)
        history.record([c, b, a], [a, b])
        self.assertEqual(len(history.seen_links()), 3)
        self.assertEqual(history.selected_small_doses(), [True, False])


class MarkdownTest(unittest.TestCase):
    def test_untrusted_text_cannot_add_a_link(self):
        self.assertEqual(markdown_safe("[x](http://bad)\n<b>"), r"\[x\](http://bad) \<b\>")


if __name__ == "__main__":
    unittest.main()
