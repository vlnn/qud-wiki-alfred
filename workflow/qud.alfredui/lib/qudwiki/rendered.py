from __future__ import annotations

import json
import shutil
from hashlib import sha1
from pathlib import Path
from typing import NamedTuple, Optional

from qudwiki.pages import write_atomically
from qudwiki.reader import Reading

FOLDER = "rendered"


class PaneSize(NamedTuple):
    width: int
    height: int


def path_for(cache_dir: Path, title: str) -> Path:
    return cache_dir / FOLDER / f"{sha1(title.encode('utf-8')).hexdigest()}.json"


def load(cache_dir: Path, title: str) -> Optional[Reading]:
    try:
        stored = json.loads(path_for(cache_dir, title).read_text(encoding="utf-8"))
        return Reading(stored["document"], tuple(stored["links"]))
    except (OSError, ValueError, KeyError, TypeError):
        return None


def save(cache_dir: Path, title: str, reading: Reading) -> None:
    stored = {"document": reading.document, "links": list(reading.links)}
    write_atomically(path_for(cache_dir, title), json.dumps(stored, ensure_ascii=False))


def clear(cache_dir: Path) -> None:
    shutil.rmtree(cache_dir / FOLDER, ignore_errors=True)


def size_path_for(cache_dir: Path, title: str) -> Path:
    return path_for(cache_dir, title).with_suffix(".size")


def load_size(cache_dir: Path, title: str) -> Optional[PaneSize]:
    try:
        width, height = json.loads(size_path_for(cache_dir, title).read_text(encoding="utf-8"))
        return PaneSize(int(width), int(height))
    except (OSError, ValueError, TypeError):
        return None


def save_size(cache_dir: Path, title: str, size: PaneSize) -> None:
    write_atomically(size_path_for(cache_dir, title), json.dumps(list(size)))
