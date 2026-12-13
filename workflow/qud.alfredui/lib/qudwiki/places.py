from __future__ import annotations

from typing import List, NamedTuple, Sequence

from qudwiki import fuzzy
from qudwiki.pages import Page, PageIndex
from qudwiki.trail import Step

RESULT_LIMIT = 60
LINK_LIMIT = 300
ROOT_NAME = "All pages"
HERE = "here"
LINK = "link"
ELSEWHERE = "elsewhere"
REDIRECT = "redirect"


class Entry(NamedTuple):
    title: str
    label: str


def search_entries(typed: str, index: PageIndex) -> List[Entry]:
    found = fuzzy.rank(typed, index.pages, RESULT_LIMIT)
    return [Entry(page.title, REDIRECT if page.is_redirect else "") for page in found]


def neighbours(page: str, links: Sequence[str]) -> List[str]:
    return [title for title in dict.fromkeys(links) if title != page][:LINK_LIMIT]


def page_entries(page: str, links: Sequence[str]) -> List[Entry]:
    return [Entry(page, HERE), *(Entry(title, LINK) for title in neighbours(page, links))]


def narrowed_entries(page: str, links: Sequence[str], typed: str, index: PageIndex) -> List[Entry]:
    nearby = neighbours(page, links)
    linked = fuzzy.rank(typed, map(Page, nearby), RESULT_LIMIT)
    known = {page, *nearby}
    others = (candidate for candidate in index.pages if candidate.title not in known)
    elsewhere = fuzzy.rank(typed, others, RESULT_LIMIT - len(linked))
    return [*(Entry(found.title, LINK) for found in linked), *(Entry(found.title, ELSEWHERE) for found in elsewhere)]


def entries(page: str, links: Sequence[str], typed: str, index: PageIndex) -> List[Entry]:
    if not page:
        return search_entries(typed, index)
    return narrowed_entries(page, links, typed, index) if typed else page_entries(page, links)


def trail_line(steps: Sequence[Step]) -> str:
    return " › ".join([ROOT_NAME, *(step.page for step in steps)])
