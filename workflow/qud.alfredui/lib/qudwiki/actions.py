from __future__ import annotations

from typing import Sequence

from qudwiki import pages, wiki
from qudwiki.pages import PageIndex
from qudwiki.places import Entry

RESULTS = "results"
PREVIEW = "preview"
HINT = "hint"
STATUS = "status"
SEARCH = "search"
TRAIL = "trail"
PROBE = "probe"


def row(entry: Entry) -> dict:
    return {
        "uid": entry.title,
        "title.text": entry.title,
        "kind.text": entry.label,
        "url": wiki.page_url(entry.title),
    }


def update(ids: dict) -> dict:
    return {"update": {"ids": ids}}


def merged(*actions: dict) -> dict:
    ids = {name: change for action in actions for name, change in action.get("update", {}).get("ids", {}).items()}
    others = {command: value for action in actions for command, value in action.items() if command != "update"}
    return {**(update(ids) if ids else {}), **others}


def status(text: str) -> dict:
    return update({STATUS: {"text": text}})


def typed(text: str) -> dict:
    return update({SEARCH: {"text": text}})


def trail(text: str) -> dict:
    return update({TRAIL: {"text": text}})


def results(entries: Sequence[Entry], selected: str, placeholder: str) -> dict:
    return {
        "placeholder": placeholder,
        "data": {"type": "basic", "src": [row(entry) for entry in entries], "select": selected},
        "select": selected,
    }


def listing(entries: Sequence[Entry], selected: str, placeholder: str, status: str) -> dict:
    return update({RESULTS: results(entries, selected, placeholder), STATUS: {"text": status}})


def notice(placeholder: str) -> dict:
    return update({RESULTS: results([], "", placeholder)})


def preview(document: str) -> dict:
    return update({PREVIEW: {"text": document, "opacity": 1}, HINT: {"hidden": True}})


def probe(document: str) -> dict:
    return update({PROBE: {"text": document}})


def window_height(height: int) -> dict:
    return {"window": {"resize": {"height": height}}}


def counted(count: int, noun: str) -> str:
    return f"{count:,} {noun}" if count == 1 else f"{count:,} {noun}s"


def age_phrase(days: float) -> str:
    whole_days = int(days)
    if whole_days == 0:
        return "today"
    return "yesterday" if whole_days == 1 else f"{whole_days} days ago"


def index_summary(index: PageIndex, now: float) -> str:
    return f"{counted(len(index.pages), 'page')} · indexed {age_phrase(pages.age_in_days(index, now))}"
