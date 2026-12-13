from __future__ import annotations

import json
from pathlib import Path
from typing import NamedTuple

from qudwiki.pages import write_atomically
from qudwiki.wiki import Measurement

LAYOUT_FILE = "layout.json"
BASE_HEIGHT = 580
TALLEST_HEIGHT = BASE_HEIGHT * 13 // 10


class Layout(NamedTuple):
    window_height: int
    pane_width: int
    pane_height_at_base: int


UNKNOWN = Layout(BASE_HEIGHT, 0, 0)


def load(cache_dir: Path) -> Layout:
    try:
        stored = json.loads((cache_dir / LAYOUT_FILE).read_text(encoding="utf-8"))
        return Layout(*(int(stored[field]) for field in Layout._fields))
    except (OSError, ValueError, KeyError, TypeError):
        return UNKNOWN


def save(cache_dir: Path, state: Layout) -> None:
    write_atomically(cache_dir / LAYOUT_FILE, json.dumps(state._asdict()))


def window_height_for(body_height: int, pane_height_at_base: int) -> int:
    needed = BASE_HEIGHT + max(0, body_height - pane_height_at_base)
    return needed if needed <= TALLEST_HEIGHT else BASE_HEIGHT


def calibrated(state: Layout, measured: Measurement) -> Layout:
    growth = state.window_height - BASE_HEIGHT
    return Layout(state.window_height, measured.width, measured.pane_height - growth)


def knows_pane(state: Layout, width: int) -> bool:
    return state.pane_height_at_base > 0 and state.pane_width == width
