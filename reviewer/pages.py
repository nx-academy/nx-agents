"""The read_doc_page tool: open a page of an allowed site and return its text. The model asks, the code decides."""

import argparse
import re
import time
import tomllib
import urllib.request
from http.client import HTTPException
from pathlib import Path
from urllib.parse import unquote, urldefrag, urljoin, urlsplit

from bs4 import BeautifulSoup, NavigableString, Tag
from pydantic import BaseModel

SITES_FILE = Path(__file__).parent / "sites.toml"

SOCKET_TIMEOUT_SECONDS = 20  # Longest silence accepted from the server.
MAX_DOWNLOAD_SECONDS = 40  # Longest download, even if the server keeps sending.
MAX_PAGE_BYTES = 5_000_000
MAX_PART_CHARS = 20_000  # About 5,000 tokens.
MAX_LINKS = 80
MAX_OUTLINE_CHARS = 1_500  # For each part.
USER_AGENT = "Mozilla/5.0 (compatible; doc-reader/1.0)"

NOT_CONTENT = ["script", "style", "noscript", "template", "nav", "footer", "aside", "button", "svg", "form"]
BLOCKS = ["h1", "h2", "h3", "h4", "h5", "h6", "p", "div", "section", "ul", "ol", "li", "pre", "table", "tr", "blockquote", "br"]


class PageError(Exception):
    """A page that cannot be read. The message is written for the model."""


class Site(BaseModel):
    name: str
    allowed: list[str]
    start_pages: list[str]


def load_sites(path: Path = SITES_FILE) -> list[Site]:
    with path.open("rb") as file:
        return [Site(**site) for site in tomllib.load(file)["sites"]]


def is_allowed(url: str, sites: list[Site]) -> bool:
    try:
        parts = urlsplit(url)
    except ValueError:
        return False
    # "/allowed/../other" starts like an allowed address, but leads somewhere else.
    if ".." in unquote(parts.path).replace("\\", "/").split("/"):
        return False
    # netloc also contains any user name or port, so the comparison refuses them.
    address = f"{parts.scheme}://{parts.netloc.lower()}{parts.path or '/'}"
    return any(address.startswith(allowed) for site in sites for allowed in site.allowed)


class CheckedRedirects(urllib.request.HTTPRedirectHandler):
    """Check the address again at each redirect: an allowed site can send us to another one."""

    def __init__(self, sites: list[Site]) -> None:
        self.sites = sites

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not is_allowed(newurl, self.sites):
            raise PageError(f"this page redirects to {newurl}, which is not on an allowed site")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def html_to_text(html: str | bytes, base_url: str, sites: list[Site]) -> tuple[str, list[str]]:
    """Return the text of the main content, and its links to allowed sites."""
    soup = BeautifulSoup(html, "html.parser")
    main = soup.find("main") or soup.body or soup
    for tag in main(NOT_CONTENT):
        tag.decompose()
    links = find_links(main, base_url, sites)

    # In HTML, spaces and line breaks only matter inside <pre>, which holds the code examples.
    for node in main.find_all(string=True):
        if type(node) is NavigableString and not node.find_parent("pre"):  # Other types are comments: never shown.
            node.replace_with(re.sub(r"\s+", " ", node))
    for cell in main(["td", "th"]):
        cell.append(" | ")
    for block in main(BLOCKS):
        if block.name[0] == "h":
            block.insert(0, "#" * int(block.name[1]) + " ")
        block.insert_before("\n")
        block.insert_after("\n")

    text = re.sub(r"\n (?! )", "\n", main.get_text())
    return re.sub(r"\n\s*\n", "\n\n", text).strip(), links


def find_links(main: Tag, base_url: str, sites: list[Site]) -> list[str]:
    links: dict[str, str] = {}
    for tag in main("a", href=True):
        try:
            url = urldefrag(urljoin(base_url, tag["href"])).url
        except ValueError:
            continue
        label = " ".join(tag.get_text().split())
        if label and url != base_url and is_allowed(url, sites):
            links.setdefault(url, label)
    return [f"- {label}: {url}" for url, label in links.items()]


def split_text(text: str) -> list[str]:
    """Cut a long text into parts, at the end of a line when possible."""
    parts = []
    while len(text) > MAX_PART_CHARS:
        cut = text.rfind("\n", 1, MAX_PART_CHARS) + 1 or MAX_PART_CHARS
        parts.append(text[:cut])
        text = text[cut:]
    return [*parts, text]


def outline(parts: list[str]) -> str:
    """The titles found in the parts after the first one, so the model can go straight to the right one."""
    lines = []
    for number, part in enumerate(parts[1:], 2):
        titles = re.findall(r"(?m)^#{2,3} (.+)$", part)
        lines.append(f"- Part {number}: {' | '.join(titles)[:MAX_OUTLINE_CHARS] or 'no title'}")
    return "\n".join(lines)


class DocReader:
    """Read pages during one run, and remember their text to check the quotes later."""

    def __init__(self, sites: list[Site]) -> None:
        self.sites = sites
        self.opener = urllib.request.build_opener(CheckedRedirects(sites))
        self.pages: dict[str, tuple[str, list[str]]] = {}
        self.given: set[tuple[str, int]] = set()
        self.reads = 0  # Counted by the loop, which sets the limit.

    def read_doc_page(self, url: str, part: int = 1) -> str:
        """The tool itself. It never raises: the model reads the error and can try something else."""
        url = urldefrag(url.strip()).url
        try:
            if url not in self.pages:
                self.pages[url] = self.load(url)
            text, links = self.pages[url]
            parts = split_text(text)
            if not 1 <= part <= len(parts):
                raise PageError(f"this page has {len(parts)} part(s), part {part} does not exist")
            if (url, part) in self.given:
                raise PageError(f"you already received part {part} of {len(parts)} of this page, it is above in the conversation")
        except (PageError, OSError, HTTPException, ValueError) as error:
            return f"Error: {error}"

        self.given.add((url, part))
        answer = f"Page: {url}\nPart {part} of {len(parts)}\n\n{parts[part - 1]}"
        if part == 1 and len(parts) > 1:
            answer += "\n\nSections of the other parts:\n" + outline(parts)
        if part == 1 and links:
            answer += "\n\nLinks of this page to allowed sites:\n" + "\n".join(links[:MAX_LINKS])
        return answer

    def text_of(self, url: str) -> str | None:
        """The full text of a page read during this run, or None."""
        page = self.pages.get(urldefrag(url.strip()).url)
        return page[0] if page else None

    def load(self, url: str) -> tuple[str, list[str]]:
        if not is_allowed(url, self.sites):
            raise PageError(f"{url} is not on an allowed site")
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        start = time.monotonic()
        content = b""
        with self.opener.open(request, timeout=SOCKET_TIMEOUT_SECONDS) as response:
            kind = response.headers.get_content_type()
            if kind not in ("text/html", "text/plain", "text/markdown"):
                raise PageError(f"this is not a text page, but {kind}")
            while chunk := response.read1(65_536):
                content += chunk
                if len(content) > MAX_PAGE_BYTES:
                    raise PageError("this page is too large")
                if time.monotonic() - start > MAX_DOWNLOAD_SECONDS:
                    raise PageError("this page is too slow to download")
            final_url = response.geturl()

        if kind == "text/html":
            text, links = html_to_text(content, final_url, self.sites)
        else:
            text, links = content.decode("utf-8", errors="replace"), []
        if not text.strip():
            raise PageError("this page has no text")
        return text, links


def main() -> None:
    parser = argparse.ArgumentParser(description="Show what the agent receives when it reads a page.")
    parser.add_argument("url")
    parser.add_argument("--part", type=int, default=1)
    args = parser.parse_args()
    print(DocReader(load_sites()).read_doc_page(args.url, args.part))


if __name__ == "__main__":
    main()
