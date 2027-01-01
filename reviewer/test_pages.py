"""Tests of the read_doc_page tool, without network or model. Run with: python -m unittest"""

import io
import unittest
from email.message import Message
from unittest.mock import patch
from urllib.response import addinfourl

import pages
from pages import DocReader, Site, html_to_text, is_allowed, load_sites

SITES = [Site(name="Docs", allowed=["https://docs.example.com/", "https://code.example.com/project/main/"], start_pages=[])]


def fake_web(answers: dict[str, tuple[int, str, str]]):
    """Replace the network. Each address gives a status, then a content type and a body, or a redirect target."""

    def https_open(_handler, request):
        status, kind, body = answers[request.full_url]  # An address missing from the test fails loudly.
        headers = Message()
        headers["Location" if status == 302 else "Content-Type"] = kind
        response = addinfourl(io.BytesIO(body.encode()), headers, request.full_url, status)
        response.msg = ""
        return response

    return patch("urllib.request.HTTPSHandler.https_open", https_open)


class AllowedTest(unittest.TestCase):
    def test_allowed(self):
        for url in ["https://docs.example.com", "https://DOCS.example.com/a?b=c", "https://code.example.com/project/main/README"]:
            self.assertTrue(is_allowed(url, SITES), url)

    def test_refused(self):
        for url in [
            "http://docs.example.com/",
            "https://docs.example.com.evil.com/",
            "https://docs.example.com@evil.com/",
            "https://docs.example.com:8080/",
            "https://code.example.com/stranger/main/",
            "https://code.example.com/project/main/../../stranger",
            "https://code.example.com/project/main/%2e%2e/%2e%2e/stranger",
            "https://192.168.1.1/",
            "file:///etc/passwd",
            "https://[broken",
            "",
        ]:
            self.assertFalse(is_allowed(url, SITES), url)

    def test_sites_file(self):
        sites = load_sites()
        for site in sites:
            for allowed in site.allowed:
                self.assertRegex(allowed, r"^https://.+/$")
            for page in site.start_pages:
                self.assertTrue(is_allowed(page, [site]), page)


class ReadTest(unittest.TestCase):
    def read(self, answers, url="https://docs.example.com/a", part=1):
        with fake_web(answers):
            return DocReader(SITES).read_doc_page(url, part)

    def test_forbidden_page_is_never_opened(self):
        self.assertIn("not on an allowed site", self.read({}, "https://evil.com/"))

    def test_redirect_inside_allowed_sites(self):
        answers = {
            "https://docs.example.com/a": (302, "/b", ""),
            "https://docs.example.com/b": (200, "text/plain", "hello"),
        }
        self.assertIn("hello", self.read(answers))

    def test_redirect_to_a_forbidden_site_is_not_followed(self):
        self.assertIn("redirects to", self.read({"https://docs.example.com/a": (302, "http://192.168.1.1/", "")}))

    def test_errors_are_returned_to_the_model(self):
        self.assertIn("404", self.read({"https://docs.example.com/a": (404, "text/html", "")}))
        self.assertIn("not a text page", self.read({"https://docs.example.com/a": (200, "application/pdf", "x")}))

    def test_page_too_large(self):
        with patch.object(pages, "MAX_PAGE_BYTES", 10):
            self.assertIn("too large", self.read({"https://docs.example.com/a": (200, "text/plain", "x" * 11)}))

    def test_long_page_is_split_without_losing_text(self):
        text = "one\ntwo\nthree\nfour"
        with patch.object(pages, "MAX_PART_CHARS", 9):
            self.assertEqual("".join(pages.split_text(text)), text)
            answers = {"https://docs.example.com/a": (200, "text/plain", text)}
            self.assertIn("Part 2 of 3\n\nthree", self.read(answers, part=2))
            self.assertIn("part 9 does not exist", self.read(answers, part=9))


    def test_first_part_announces_the_sections_of_the_others(self):
        with patch.object(pages, "MAX_PART_CHARS", 12):
            answer = self.read({"https://docs.example.com/a": (200, "text/plain", "## One\naaa\n## Two\nbbb")})
        self.assertIn("- Part 2: Two", answer)

    def test_same_part_is_not_sent_twice(self):
        with fake_web({"https://docs.example.com/a": (200, "text/plain", "hello")}):
            reader = DocReader(SITES)
            reader.read_doc_page("https://docs.example.com/a")
            self.assertIn("already received", reader.read_doc_page("https://docs.example.com/a#section"))


class HtmlTest(unittest.TestCase):
    def convert(self, html):
        return html_to_text(html, "https://docs.example.com/a", SITES)

    def test_keeps_content_and_drops_the_rest(self):
        text, _ = self.convert("<nav>menu</nav><main><h2>Title</h2><!-- secret --><script>x()</script><p>Some\n <b>bold</b> text.</p></main>")
        self.assertEqual(text, "## Title\n\nSome bold text.")

    def test_keeps_code_indentation(self):
        text, _ = self.convert("<main><pre>on:\n  push:\n    branches: [main]</pre></main>")
        self.assertEqual(text, "on:\n  push:\n    branches: [main]")

    def test_lists_only_allowed_links(self):
        _, links = self.convert('<main><a href="/b#x">B</a> <a href="https://evil.com">E</a> <a href="#top">Top</a></main>')
        self.assertEqual(links, ["- B: https://docs.example.com/b"])


if __name__ == "__main__":
    unittest.main()
