from __future__ import annotations

import plistlib
import stat
import uuid
import tomllib
import zipfile
from pathlib import Path
from typing import Iterator

ROOT = Path(__file__).resolve().parent
WORKFLOW = ROOT / "workflow"
PACKAGE = ROOT / "dist" / "Caves-of-Qud-Wiki.alfredworkflow"
WIKI_SLOTS = 6
OBJECT_NAMESPACE = uuid.UUID("6E0C4D7A-2B1F-4C59-9A3E-5D8F0B7C1A42")
FIRST_KEYWORD = "qud"
FIRST_API = "https://wiki.cavesofqud.com/api.php"
BROWSER_UID = "2A7D9C31-5E64-4B0F-A1C8-9F3E6D2B7045"
COMMAND_KEY = 1048576
UI_UID = "B3F9A1D2-7C46-4E8B-8F05-1E2D3C4B5A69"
UNPACKAGED = {"__pycache__", ".pytest_cache", ".DS_Store"}

README = """## Caves of Qud Wiki

Type `qud` and a few letters: matching page titles from wiki.cavesofqud.com
appear in Alfred as you type. `↩` on one opens the reading window with it
selected; `⌘↩` opens it in your browser; `⇧` previews it with Quick Look.

The pane on the right shows the article body only: text, tables and small
pictures, without the wiki's styling, menus or navigation boxes. When an
article is short enough to fit, the window grows by up to 30% to show it whole.

* `↑` `↓` move through the list; the pane follows
* `↩` walk into the selected page: the list becomes that page, then the
  pages it links to
* `→` the same on a link; on the page itself it steps to the next page of
  the list you picked it from
* `←` go back to that list, with its typed text and selection restored
* typing inside a page narrows its links first; matches from the rest of
  the wiki follow, marked "elsewhere"
* clicking a wiki link in the pane walks into it as well
* `⌘↩` open the selected page in your browser, `⌥↩` copy its link
* `⌘R` rebuild the page index and forget cached pages

More wikis: in the workflow's configuration, fill in another *Wiki* row with
a keyword and any MediaWiki `api.php` (for example `bal` and
`https://balatrowiki.org/api.php`). Each wiki keeps its own index and place.

Closing keeps your place: `qud` alone reopens it, `qud something` starts a
fresh search. The first launch downloads the list of page titles; it is
refreshed in the background when older than the configured number of days.
"""


def version() -> str:
    with open(ROOT / "pyproject.toml", "rb") as project:
        return tomllib.load(project)["project"]["version"]


def filter_uid(slot: int) -> str:
    return str(uuid.uuid5(OBJECT_NAMESPACE, f"wiki-{slot}")).upper()


def script_filter_object(slot: int) -> dict:
    return {
        "uid": filter_uid(slot),
        "type": "alfred.workflow.input.scriptfilter",
        "version": 3,
        "config": {
            "alfredfiltersresults": False,
            "alfredfiltersresultsmatchmode": 0,
            "argumenttreatemptyqueryasnil": True,
            "argumenttrimmode": 0,
            "argumenttype": 1,
            "escaping": 102,
            "keyword": f"{{var:keyword_{slot}}}",
            "queuedelaycustom": 3,
            "queuedelayimmediatelyinitially": True,
            "queuedelaymode": 0,
            "queuemode": 1,
            "runningsubtext": "Searching the wiki…",
            "script": f'./qud.alfredui/scripts/qud filter "${{1}}" "${{api_{slot}}}"',
            "scriptargtype": 1,
            "scriptfile": "",
            "skipuniversalaction": True,
            "subtext": "Fuzzy-search pages and read them here",
            "title": "{const:alfred_workflow_name}",
            "type": 11,
            "withspace": True,
        },
    }


def browser_object() -> dict:
    return {
        "uid": BROWSER_UID,
        "type": "alfred.workflow.action.openurl",
        "version": 1,
        "config": {"browser": "", "skipqueryencode": True, "skipvarencode": True, "spaces": "", "url": "{query}"},
    }


def connection(destination: str, modifiers: int = 0, hint: str = "") -> dict:
    return {"destinationuid": destination, "modifiers": modifiers, "modifiersubtext": hint, "vitoclose": False}


def ui_object() -> dict:
    return {
        "uid": UI_UID,
        "type": "alfred.workflow.userinterface.alfredui",
        "version": 1,
        "config": {"path": "qud.alfredui", "launchmode": 0, "stackview": False},
    }


def text_setting(variable: str, label: str, default: str, description: str, placeholder: str = "") -> dict:
    return {
        "variable": variable,
        "type": "textfield",
        "label": label,
        "description": description,
        "config": {"default": default, "placeholder": placeholder, "required": False, "trim": True},
    }


def wiki_settings(slot: int) -> list:
    is_first = slot == 1
    keyword_help = "Typed into Alfred to search this wiki." if is_first else "Leave empty to keep this row unused."
    api_help = "The wiki’s api.php, or just its address. Any MediaWiki works; each keeps its own index."
    return [
        text_setting(f"keyword_{slot}", f"Wiki {slot}: keyword", FIRST_KEYWORD if is_first else "", keyword_help, "bal"),
        text_setting(f"api_{slot}", f"Wiki {slot}: API endpoint", FIRST_API if is_first else "", api_help, "https://balatrowiki.org/api.php"),
    ]


def user_configuration() -> list:
    wikis = [field for slot in slots() for field in wiki_settings(slot)]
    refresh = text_setting("refresh_days", "Refresh index after (days)", "7", "0 never refreshes automatically; ⌘R always does.")
    return [*wikis, refresh]


def slots() -> range:
    return range(1, WIKI_SLOTS + 1)


def routes() -> list:
    return [connection(UI_UID), connection(BROWSER_UID, COMMAND_KEY, "Open in browser")]


def canvas() -> dict:
    filters = {filter_uid(slot): {"xpos": 80.0, "ypos": 40.0 + 130.0 * (slot - 1)} for slot in slots()}
    return {**filters, UI_UID: {"xpos": 380.0, "ypos": 170.0}, BROWSER_UID: {"xpos": 380.0, "ypos": 430.0}}


def manifest() -> dict:
    return {
        "bundleid": "com.qudwiki.alfred",
        "name": "Caves of Qud Wiki",
        "description": "Fuzzy-search the Caves of Qud wiki and read pages inside Alfred",
        "createdby": "",
        "version": version(),
        "webaddress": "https://wiki.cavesofqud.com/wiki/Caves_of_Qud_Wiki",
        "readme": README,
        "disabled": False,
        "objects": [*(script_filter_object(slot) for slot in slots()), ui_object(), browser_object()],
        "connections": {filter_uid(slot): routes() for slot in slots()},
        "uidata": canvas(),
        "userconfigurationconfig": user_configuration(),
    }


def write_manifest() -> None:
    with open(WORKFLOW / "info.plist", "wb") as plist:
        plistlib.dump(manifest(), plist, fmt=plistlib.FMT_XML)


def is_packaged(path: Path) -> bool:
    parts = path.relative_to(WORKFLOW).parts
    return path.is_file() and path.suffix != ".pyc" and not any(part in UNPACKAGED or part.startswith(".") for part in parts)


def packaged_files() -> Iterator[Path]:
    return (path for path in sorted(WORKFLOW.rglob("*")) if is_packaged(path))


def package() -> Path:
    PACKAGE.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(PACKAGE, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in packaged_files():
            archive.write(path, path.relative_to(WORKFLOW).as_posix())
    return PACKAGE


def executables_in(archive_path: Path) -> list:
    with zipfile.ZipFile(archive_path) as archive:
        return [info.filename for info in archive.infolist() if (info.external_attr >> 16) & stat.S_IXUSR]


if __name__ == "__main__":
    write_manifest()
    built = package()
    print(f"{built} (executables: {', '.join(executables_in(built))})")
