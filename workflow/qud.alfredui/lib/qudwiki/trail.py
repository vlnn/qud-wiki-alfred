from __future__ import annotations

import json
from pathlib import Path
from typing import List, NamedTuple, Sequence

from qudwiki.pages import write_atomically

TRAIL_FILE = "trail.json"


class Step(NamedTuple):
    page: str
    query: str


def load(cache_dir: Path) -> List[Step]:
    try:
        stored = json.loads((cache_dir / TRAIL_FILE).read_text(encoding="utf-8"))
        return [Step(page, query) for page, query in stored["steps"]]
    except (OSError, ValueError, KeyError, TypeError):
        return []


def save(cache_dir: Path, steps: Sequence[Step]) -> None:
    write_atomically(cache_dir / TRAIL_FILE, json.dumps({"steps": [list(step) for step in steps]}, ensure_ascii=False))


def current_page(steps: Sequence[Step]) -> str:
    return steps[-1].page if steps else ""
