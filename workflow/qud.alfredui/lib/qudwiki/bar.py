from __future__ import annotations

from typing import Optional

from qudwiki import fuzzy, sites
from qudwiki.pages import Page, PageIndex
from qudwiki.sites import Site

LIMIT = 30
READ_HINT = "↩ read in Alfred · ⌘↩ open in browser"
NO_BROWSER = {"cmd": {"valid": False, "subtitle": "Nothing to open in the browser"}}


def match_item(page: Page, query: str, site: Site) -> dict:
    address = sites.page_url(site, page.title)
    return {
        "title": page.title,
        "subtitle": f"Redirect · {READ_HINT}" if page.is_redirect else READ_HINT,
        "arg": query,
        "variables": {"picked": page.title},
        "valid": True,
        "autocomplete": page.title,
        "quicklookurl": address,
        "mods": {"cmd": {"valid": True, "arg": address, "subtitle": f"Open {page.title} in your browser"}},
    }


def notice_item(title: str, subtitle: str, query: str) -> dict:
    return {"title": title, "subtitle": subtitle, "arg": query, "valid": True, "mods": NO_BROWSER}


def invitation(index: PageIndex) -> dict:
    count = len(index.pages)
    return notice_item(index.site.name, f"Type to search {count:,} pages · ↩ reopens where you left off", "")


def building(query: str) -> dict:
    return notice_item("Open the wiki", "The page index is built when the window first opens", query)


def no_match(query: str) -> dict:
    return notice_item(f"No page matches “{query}”", "↩ opens the window with this text anyway", query)


def rows(query: str, index: Optional[PageIndex]) -> list:
    if index is None:
        return [building(query)]
    if not query:
        return [invitation(index)]
    found = fuzzy.rank(query, index.pages, LIMIT)
    return [match_item(page, query, index.site) for page in found] or [no_match(query)]


def listing(query: str, index: Optional[PageIndex]) -> dict:
    return {"items": rows(query, index)}


def failure(error: Exception) -> dict:
    return {"items": [{"title": "Wiki search failed", "subtitle": str(error), "valid": False}]}
