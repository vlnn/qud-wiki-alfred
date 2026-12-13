from __future__ import annotations

import json
import os
from pathlib import Path
from typing import NamedTuple, Optional, Tuple

from qudwiki import sites
from qudwiki.sites import Site

INDEX_FILE = "pages.json"
SECONDS_PER_DAY = 86400


class Page(NamedTuple):
    title: str
    is_redirect: bool = False


class PageIndex(NamedTuple):
    pages: Tuple[Page, ...]
    fetched_at: float
    site: Site = sites.QUD


def write_atomically(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    scratch = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    scratch.write_text(text, encoding="utf-8")
    os.replace(scratch, path)


def titles_of(index: PageIndex, redirects: bool) -> list:
    return [page.title for page in index.pages if page.is_redirect is redirects]


def save(cache_dir: Path, index: PageIndex) -> None:
    document = {
        "fetched_at": index.fetched_at,
        "site": list(index.site),
        "articles": titles_of(index, redirects=False),
        "redirects": titles_of(index, redirects=True),
    }
    write_atomically(cache_dir / INDEX_FILE, json.dumps(document, ensure_ascii=False))


def index_from(document: dict) -> PageIndex:
    articles = (Page(title) for title in document["articles"])
    redirects = (Page(title, is_redirect=True) for title in document["redirects"])
    return PageIndex((*articles, *redirects), float(document["fetched_at"]), Site(*document["site"]))


def load(cache_dir: Path) -> Optional[PageIndex]:
    try:
        return index_from(json.loads((cache_dir / INDEX_FILE).read_text(encoding="utf-8")))
    except (OSError, ValueError, KeyError, TypeError):
        return None


def age_in_days(index: PageIndex, now: float) -> float:
    return (now - index.fetched_at) / SECONDS_PER_DAY


def is_stale(index: PageIndex, max_age_days: float, now: float) -> bool:
    return max_age_days > 0 and age_in_days(index, now) > max_age_days
