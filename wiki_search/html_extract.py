"""Extract visible text and wiki links using html.parser (stdlib)."""

from __future__ import annotations

import html.parser
from typing import List, Set
from wiki_search.urls import is_wiki_article_url, resolve_href


class _WikiHTMLParser(html.parser.HTMLParser):
    def __init__(self, base_url: str):
        super().__init__(convert_charrefs=True)
        self._base = base_url
        self._ignore = 0
        self.text_chunks: List[str] = []
        self.links: Set[str] = set()

    def handle_starttag(self, tag, attrs):
        t = tag.lower()
        if t in ("script", "style"):
            self._ignore += 1
        if t == "a":
            href = dict(attrs).get("href")
            if href:
                n = resolve_href(href, self._base)
                if is_wiki_article_url(n):
                    self.links.add(n)

    def handle_endtag(self, tag):
        t = tag.lower()
        if t in ("script", "style") and self._ignore > 0:
            self._ignore -= 1

    def handle_data(self, data):
        if self._ignore > 0:
            return
        if data.strip():
            self.text_chunks.append(data)


def extract_text_and_links(html_bytes: bytes, final_url: str) -> tuple[str, List[str]]:
    text = html_bytes.decode("utf-8", errors="replace")
    parser = _WikiHTMLParser(base_url=final_url)
    parser.feed(text)
    parser.close()
    body = " ".join(parser.text_chunks)
    return body, sorted(parser.links)
