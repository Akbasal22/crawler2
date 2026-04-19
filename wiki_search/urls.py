"""URL normalization and en.wikipedia.org/wiki scope checks."""

from __future__ import annotations

import urllib.parse
from typing import Optional

_WIKI_HOST = "en.wikipedia.org"
_WIKI_PREFIX = "/wiki/"

# Wikipedia namespaces that are not encyclopedic article pages.
# Path after /wiki/ takes the form "Namespace:Title"; we reject any known namespace.
_FILTERED_NAMESPACES: frozenset[str] = frozenset({
    "special", "talk",
    "user", "user_talk",
    "wikipedia", "wikipedia_talk",
    "file", "image", "file_talk",
    "mediawiki", "mediawiki_talk",
    "template", "template_talk",
    "help", "help_talk",
    "category", "category_talk",
    "portal", "portal_talk",
    "draft", "draft_talk",
    "timedtext", "timedtext_talk",
    "module", "module_talk",
    "gadget", "gadget_talk",
    "gadget_definition", "gadget_definition_talk",
    "book", "book_talk",
})


def _canonical_title_from_query(path: str, query: str) -> Optional[str]:
    pl = path.lower()
    if "index.php" not in pl:
        return None
    qs = urllib.parse.parse_qs(query)
    titles = qs.get("title")
    if not titles or len(titles) != 1:
        return None
    title = titles[0]
    if not title or any(c in title for c in ("\n", "\r")):
        return None
    return title


def normalize_wiki_url(url: str, base: Optional[str] = None) -> str:
    """HTTPS, strip fragment, lower host only, preserve path case, resolve relative."""
    joined = urllib.parse.urljoin(base or url, url)
    p = urllib.parse.urlsplit(joined)
    scheme = "https"
    netloc = p.netloc.lower()
    if netloc.endswith(":443"):
        netloc = netloc[:-4]
    path = p.path or "/"
    query = p.query

    title_from_q = _canonical_title_from_query(path, query)
    if title_from_q is not None:
        path = "/wiki/" + title_from_q.replace(" ", "_")
        query = ""

    # Rebuild without fragment
    return urllib.parse.urlunsplit((scheme, netloc, path, query, ""))


def is_wiki_article_url(norm: str) -> bool:
    p = urllib.parse.urlsplit(norm)
    if p.scheme != "https":
        return False
    if p.netloc.lower() != _WIKI_HOST:
        return False
    if not p.path.startswith(_WIKI_PREFIX):
        return False
    title = p.path[len(_WIKI_PREFIX):]
    if not title:
        return False
    # Reject non-article namespaces: Special:, Talk:, Category:, File:, etc.
    if ":" in title:
        ns = title.split(":", 1)[0].lower().replace(" ", "_")
        if ns in _FILTERED_NAMESPACES:
            return False
    return True


def resolve_href(href: str, base_url: str) -> str:
    return normalize_wiki_url(href, base=base_url)
