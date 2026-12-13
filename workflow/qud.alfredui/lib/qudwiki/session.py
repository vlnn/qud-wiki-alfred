from __future__ import annotations

import json
import os
import time
from pathlib import Path

from qudwiki.pages import write_atomically

SEARCH = "session"
PREVIEW = "preview"


def channel_file(cache_dir: Path, channel: str) -> Path:
    return cache_dir / f"{channel}.json"


def read(cache_dir: Path, channel: str) -> dict:
    try:
        return json.loads(channel_file(cache_dir, channel).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def claim(cache_dir: Path, value: str, channel: str = SEARCH) -> str:
    token = f"{time.time_ns()}-{os.getpid()}"
    write_atomically(channel_file(cache_dir, channel), json.dumps({"token": token, "query": value}))
    return token


def is_latest(cache_dir: Path, token: str, channel: str = SEARCH) -> bool:
    return read(cache_dir, channel).get("token") == token


def latest(cache_dir: Path, channel: str) -> str:
    return read(cache_dir, channel).get("query", "")


def latest_query(cache_dir: Path) -> str:
    return latest(cache_dir, SEARCH)
