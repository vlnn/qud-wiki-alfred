from __future__ import annotations

from typing import Optional

from qudwiki import fuzzy, sites
from qudwiki.pages import Page, PageIndex
from qudwiki.sites import Site

LIMIT = 30
READ_HINT = "↩ read in Alfred · ⌘↩ open in browser"
NO_BROWSER = {"cmd": {"valid": False, "subtitle": "Nothing to open in the browser"}}


def match_item(page: Page, query: str, site: Site, api_url: str) -> dict:
    address = sites.page_url(site, page.title)
    return {
        "title": page.title,
        "subtitle": f"Redirect · {READ_HINT}" if page.is_redirect else READ_HINT,
        "arg": query,
        "variables": {"picked": page.title, "wiki_api": api_url},
        "valid": True,
        "autocomplete": page.title,
        "quicklookurl": address,
        "mods": {"cmd": {"valid": True, "arg": address, "subtitle": f"Open {page.title} in your browser"}},
    }


def notice_item(title: str, subtitle: str, query: str, api_url: str) -> dict:
    return {
        "title": title,
        "subtitle": subtitle,
        "arg": query,
        "variables": {"wiki_api": api_url},
        "valid": True,
        "mods": NO_BROWSER,
    }


def invitation(index: PageIndex, api_url: str) -> dict:
    hint = f"Type to search {len(index.pages):,} pages · ↩ reopens where you left off"
    return notice_item(index.site.name, hint, "", api_url)


def building(query: str, api_url: str) -> dict:
    return notice_item("Open the wiki", "The page index is built when the window first opens", query, api_url)


def no_match(query: str, api_url: str) -> dict:
    return notice_item(f"No page matches “{query}”", "↩ opens the window with this text anyway", query, api_url)


def rows(query: str, index: Optional[PageIndex], api_url: str) -> list:
    if index is None:
        return [building(query, api_url)]
    if not query:
        return [invitation(index, api_url)]
    found = fuzzy.rank(query, index.pages, LIMIT)
    return [match_item(page, query, index.site, api_url) for page in found] or [no_match(query, api_url)]


def listing(query: str, index: Optional[PageIndex], api_url: str) -> dict:
    return {"items": rows(query, index, api_url)}


def unconfigured() -> dict:
    hint = "Open the workflow’s configuration and fill in the API endpoint next to this keyword"
    return {"items": [{"title": "This keyword has no API endpoint yet", "subtitle": hint, "valid": False}]}


def failure(error: Exception) -> dict:
    return {"items": [{"title": "Wiki search failed", "subtitle": str(error), "valid": False}]}
