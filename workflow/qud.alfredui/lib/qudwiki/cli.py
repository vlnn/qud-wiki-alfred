from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import traceback
from pathlib import Path
from typing import Callable, Dict, List, NamedTuple, Optional, Sequence, Tuple

from qudwiki import actions, layout, pages, places, reader, rendered, session, trail, wiki
from qudwiki.pages import PageIndex
from qudwiki.places import Entry
from qudwiki.reader import Reading
from qudwiki.trail import Step

DEFAULT_REFRESH_DAYS = 7.0
UNSET_ARGUMENT = "<null>"
FALLBACK_CACHE = "~/Library/Caches/qud-wiki-alfred"
BUILDING_INDEX = "Building the page index — the first run takes a few seconds…"
RUNNER = Path(__file__).resolve().parent.parent / "run.py"


class Settings(NamedTuple):
    cache_dir: Path
    api_url: str
    refresh_days: float
    now: float


def refresh_days_from(text: str) -> float:
    try:
        return float(text)
    except ValueError:
        return DEFAULT_REFRESH_DAYS


def settings_from(environment: Dict[str, str]) -> Settings:
    return Settings(
        cache_dir=Path(environment.get("alfred_workflow_cache") or FALLBACK_CACHE).expanduser(),
        api_url=environment.get("wiki_api") or wiki.DEFAULT_API,
        refresh_days=refresh_days_from(environment.get("refresh_days", "")),
        now=time.time(),
    )


def cleaned(argument: str) -> str:
    return "" if argument == UNSET_ARGUMENT else argument.strip()


def fetched_reading(settings: Settings, title: str) -> Reading:
    article = wiki.article(settings.api_url, title)
    found = reader.reading_of(article, lambda linked: wiki.hop_url(settings.api_url, linked))
    rendered.save(settings.cache_dir, title, found)
    return found


def reading(settings: Settings, title: str) -> Reading:
    return rendered.load(settings.cache_dir, title) or fetched_reading(settings, title)


def fitting(settings: Settings, title: str, document: str) -> dict:
    size = rendered.load_size(settings.cache_dir, title)
    state = layout.load(settings.cache_dir)
    if size and layout.knows_pane(state, size.width):
        return actions.window_height(layout.window_height_for(size.height, state.pane_height_at_base))
    return actions.probe(reader.measuring(document, wiki.measuring_base(settings.api_url), title))


def page_view(settings: Settings, title: str) -> dict:
    try:
        found = reading(settings, title)
    except wiki.WikiUnreachable as error:
        return actions.preview(reader.failure(title, str(error)))
    return actions.merged(actions.preview(found.document), fitting(settings, title, found.document))


def remember_window_height(settings: Settings, height: int) -> None:
    layout.save(settings.cache_dir, layout.load(settings.cache_dir)._replace(window_height=height))


def emitted(settings: Settings, action: dict) -> dict:
    if "window" in action:
        remember_window_height(settings, action["window"]["resize"]["height"])
    return action


def links_of(settings: Settings, page: str) -> Tuple[str, ...]:
    if not page:
        return ()
    try:
        return reading(settings, page).links
    except wiki.WikiUnreachable:
        return ()


def entries_at(settings: Settings, index: PageIndex, steps: Sequence[Step], typed: str) -> List[Entry]:
    page = trail.current_page(steps)
    return places.entries(page, links_of(settings, page), typed, index)


def empty_list_text(index: PageIndex, typed: str) -> str:
    if not typed:
        return f"Type to search {actions.counted(len(index.pages), 'page')}"
    return f"No page matches “{typed}”"


def chosen(found: Sequence[Entry], preferred: str) -> str:
    titles = [entry.title for entry in found]
    return preferred if preferred in titles else (titles or [""])[0]


def view(settings: Settings, index: PageIndex, steps: Sequence[Step], typed: str, preferred: str) -> dict:
    found = entries_at(settings, index, steps, typed)
    listing = actions.listing(
        found, chosen(found, preferred), empty_list_text(index, typed), actions.index_summary(index, settings.now)
    )
    return actions.merged(listing, actions.trail(places.trail_line(steps)))


def known_index(settings: Settings) -> PageIndex:
    return pages.load(settings.cache_dir) or PageIndex((), settings.now)


def rebuilt_index(settings: Settings) -> PageIndex:
    index = PageIndex(tuple(wiki.all_pages(settings.api_url)), settings.now)
    pages.save(settings.cache_dir, index)
    rendered.clear(settings.cache_dir)
    return index


def start_quiet_refresh() -> None:
    subprocess.Popen(
        [sys.executable, "-I", str(RUNNER), "refresh-quietly"],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )


def usable_index(settings: Settings) -> PageIndex:
    index = pages.load(settings.cache_dir)
    if index is None:
        return rebuilt_index(settings)
    if pages.is_stale(index, settings.refresh_days, settings.now):
        start_quiet_refresh()
    return index


def remembered_row(settings: Settings) -> str:
    return session.latest(settings.cache_dir, session.PREVIEW)


def search(settings: Settings, arguments: List[str]) -> Optional[dict]:
    typed = cleaned(arguments[0])
    preferred = remembered_row(settings) if typed == session.latest_query(settings.cache_dir) else ""
    token = session.claim(settings.cache_dir, typed)
    index = pages.load(settings.cache_dir)
    if index is None:
        return actions.notice(BUILDING_INDEX)
    found = view(settings, index, trail.load(settings.cache_dir), typed, preferred)
    return found if session.is_latest(settings.cache_dir, token) else None


def shown(settings: Settings, title: str) -> Optional[dict]:
    if not title:
        return None
    token = session.claim(settings.cache_dir, title, session.PREVIEW)
    view_of_page = page_view(settings, title)
    return emitted(settings, view_of_page) if session.is_latest(settings.cache_dir, token, session.PREVIEW) else None


def preview(settings: Settings, arguments: List[str]) -> Optional[dict]:
    return shown(settings, cleaned(arguments[0]))


def first_row(settings: Settings, steps: Sequence[Step], typed: str, preferred: str = "") -> str:
    index = pages.load(settings.cache_dir)
    return chosen(entries_at(settings, index, steps, typed), preferred) if index else ""


def settle(settings: Settings, arguments: List[str]) -> Optional[dict]:
    return shown(settings, first_row(settings, trail.load(settings.cache_dir), cleaned(arguments[0])))


def resumed_row(settings: Settings) -> str:
    steps = trail.load(settings.cache_dir)
    return first_row(settings, steps, session.latest_query(settings.cache_dir), remembered_row(settings))


def resume(settings: Settings, arguments: List[str]) -> Optional[dict]:
    query = cleaned(arguments[0])
    return shown(settings, first_row(settings, [], query) if query else resumed_row(settings))


def arrived(settings: Settings, steps: Sequence[Step]) -> dict:
    page = trail.current_page(steps)
    try:
        found = reading(settings, page)
    except wiki.WikiUnreachable as error:
        return actions.preview(reader.failure(page, str(error)))
    trail.save(settings.cache_dir, steps)
    session.claim(settings.cache_dir, "")
    session.claim(settings.cache_dir, page, session.PREVIEW)
    listed = view(settings, known_index(settings), steps, "", page)
    shown_page = actions.merged(actions.preview(found.document), fitting(settings, page, found.document))
    return emitted(settings, actions.merged(listed, actions.typed(""), shown_page))


def walked(settings: Settings, title: str) -> Optional[dict]:
    steps = trail.load(settings.cache_dir)
    if not title or title == trail.current_page(steps):
        return None
    return arrived(settings, [*steps, Step(title, session.latest_query(settings.cache_dir))])


def next_sibling(settings: Settings, steps: Sequence[Step]) -> str:
    *parents, here = steps
    siblings = [entry.title for entry in entries_at(settings, known_index(settings), parents, here.query)]
    position = siblings.index(here.page) if here.page in siblings else len(siblings)
    return (siblings[position + 1:] or [""])[0]


def stepped(settings: Settings, steps: Sequence[Step]) -> Optional[dict]:
    following = next_sibling(settings, steps)
    return arrived(settings, [*steps[:-1], Step(following, steps[-1].query)]) if following else None


def open_page(settings: Settings, arguments: List[str]) -> Optional[dict]:
    return walked(settings, cleaned(arguments[0]))


def forward(settings: Settings, arguments: List[str]) -> Optional[dict]:
    title = cleaned(arguments[0])
    steps = trail.load(settings.cache_dir)
    on_current_page = bool(steps) and title == trail.current_page(steps)
    return stepped(settings, steps) if on_current_page else walked(settings, title)


def is_link_in_pane(settings: Settings, title: Optional[str], shown_page: str) -> bool:
    return bool(title) and title != shown_page and title in links_of(settings, shown_page)


def follow(settings: Settings, arguments: List[str]) -> Optional[dict]:
    title = wiki.hop_title(settings.api_url, cleaned(arguments[0]))
    shown_page = remembered_row(settings)
    # Only links of the page in the pane count, so a stale address can never start a walk.
    if not is_link_in_pane(settings, title, shown_page):
        return None
    steps = trail.load(settings.cache_dir)
    typed = session.latest_query(settings.cache_dir)
    if shown_page == trail.current_page(steps):
        return arrived(settings, [*steps, Step(title, typed)])
    return arrived(settings, [*steps, Step(shown_page, typed), Step(title, "")])


def back(settings: Settings, arguments: List[str]) -> Optional[dict]:
    steps = trail.load(settings.cache_dir)
    if not steps:
        return None
    *remaining, left = steps
    trail.save(settings.cache_dir, remaining)
    session.claim(settings.cache_dir, left.query)
    session.claim(settings.cache_dir, left.page, session.PREVIEW)
    listed = view(settings, known_index(settings), remaining, left.query, left.page)
    return emitted(settings, actions.merged(listed, actions.typed(left.query), page_view(settings, left.page)))


def measure(settings: Settings, arguments: List[str]) -> Optional[dict]:
    measured = wiki.measurement(settings.api_url, cleaned(arguments[0]))
    if measured is None:
        return None
    state = layout.calibrated(layout.load(settings.cache_dir), measured)
    layout.save(settings.cache_dir, state)
    rendered.save_size(settings.cache_dir, measured.title, rendered.PaneSize(measured.width, measured.body_height))
    if measured.title != remembered_row(settings):
        return None
    fitted = layout.window_height_for(measured.body_height, state.pane_height_at_base)
    return emitted(settings, actions.window_height(fitted))


def start_fresh_search(settings: Settings, query: str) -> None:
    trail.save(settings.cache_dir, [])
    session.claim(settings.cache_dir, query)


def reopened(settings: Settings, index: PageIndex, fresh: bool) -> dict:
    typed = session.latest_query(settings.cache_dir)
    preferred = "" if fresh else remembered_row(settings)
    listed = view(settings, index, trail.load(settings.cache_dir), typed, preferred)
    return listed if fresh or not typed else actions.merged(listed, actions.typed(typed))


def launch(settings: Settings, arguments: List[str]) -> dict:
    query = cleaned(arguments[0])
    remember_window_height(settings, layout.BASE_HEIGHT)
    if query:
        start_fresh_search(settings, query)
    try:
        index = usable_index(settings)
    except wiki.WikiUnreachable as error:
        return actions.notice(f"Couldn’t build the page index: {error}")
    return reopened(settings, index, fresh=bool(query))


def refresh(settings: Settings, arguments: List[str]) -> dict:
    try:
        index = rebuilt_index(settings)
    except wiki.WikiUnreachable as error:
        return actions.status(f"Refresh failed: {error}")
    steps = trail.load(settings.cache_dir)
    return view(settings, index, steps, session.latest_query(settings.cache_dir), remembered_row(settings))


def refresh_quietly(settings: Settings, arguments: List[str]) -> None:
    rebuilt_index(settings)


COMMANDS: Dict[str, Callable[[Settings, List[str]], Optional[dict]]] = {
    "launch": launch,
    "resume": resume,
    "search": search,
    "settle": settle,
    "preview": preview,
    "open": open_page,
    "forward": forward,
    "back": back,
    "follow": follow,
    "measure": measure,
    "refresh": refresh,
    "refresh-quietly": refresh_quietly,
}


def run(argv: List[str]) -> Optional[dict]:
    name, arguments = (argv[1:2] or [""])[0], argv[2:] or [""]
    if name not in COMMANDS:
        return actions.status(f"Unknown command: {name or '(none)'}")
    return COMMANDS[name](settings_from(dict(os.environ)), arguments)


def main(argv: List[str]) -> int:
    try:
        action = run(argv)
    except Exception as error:
        traceback.print_exc(file=sys.stderr)
        action = actions.status(f"Qud wiki search failed: {error}")
    if action is not None:
        sys.stdout.write(json.dumps(action, ensure_ascii=False))
    return 0
