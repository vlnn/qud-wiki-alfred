from __future__ import annotations

import plistlib
import stat
import tomllib
import zipfile
from pathlib import Path
from typing import Iterator

ROOT = Path(__file__).resolve().parent
WORKFLOW = ROOT / "workflow"
PACKAGE = ROOT / "dist" / "Caves-of-Qud-Wiki.alfredworkflow"
FILTER_UID = "6E0C4D7A-2B1F-4C59-9A3E-5D8F0B7C1A42"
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

Other wikis: set *Wiki API endpoint* in the workflow's configuration to any
MediaWiki `api.php` (for example `https://balatrowiki.org/api.php`).

Closing keeps your place: `qud` alone reopens it, `qud something` starts a
fresh search. The first launch downloads the list of page titles; it is
refreshed in the background when older than the configured number of days.
"""


def version() -> str:
    with open(ROOT / "pyproject.toml", "rb") as project:
        return tomllib.load(project)["project"]["version"]


def script_filter_object() -> dict:
    return {
        "uid": FILTER_UID,
        "type": "alfred.workflow.input.scriptfilter",
        "version": 3,
        "config": {
            "alfredfiltersresults": False,
            "alfredfiltersresultsmatchmode": 0,
            "argumenttreatemptyqueryasnil": True,
            "argumenttrimmode": 0,
            "argumenttype": 1,
            "escaping": 102,
            "keyword": "{var:keyword}",
            "queuedelaycustom": 3,
            "queuedelayimmediatelyinitially": True,
            "queuedelaymode": 0,
            "queuemode": 1,
            "runningsubtext": "Searching the wiki…",
            "script": './qud.alfredui/scripts/qud filter "${1}"',
            "scriptargtype": 1,
            "scriptfile": "",
            "skipuniversalaction": True,
            "subtext": "Fuzzy-search pages and read them here",
            "title": "Caves of Qud Wiki",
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


def text_setting(variable: str, label: str, default: str, description: str) -> dict:
    return {
        "variable": variable,
        "type": "textfield",
        "label": label,
        "description": description,
        "config": {"default": default, "placeholder": "", "required": False, "trim": True},
    }


def user_configuration() -> list:
    return [
        text_setting("keyword", "Keyword", "qud", "Typed into Alfred to open the wiki search."),
        text_setting("refresh_days", "Refresh index after (days)", "7", "0 never refreshes automatically; ⌘R always does."),
        text_setting("wiki_api", "Wiki API endpoint", "https://wiki.cavesofqud.com/api.php", "Any MediaWiki api.php. The wiki's name, address and page paths are read from it; each wiki keeps its own index."),
    ]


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
        "objects": [script_filter_object(), ui_object(), browser_object()],
        "connections": {
            FILTER_UID: [connection(UI_UID), connection(BROWSER_UID, COMMAND_KEY, "Open in browser")],
        },
        "uidata": {
            FILTER_UID: {"xpos": 80.0, "ypos": 80.0},
            UI_UID: {"xpos": 300.0, "ypos": 50.0},
            BROWSER_UID: {"xpos": 300.0, "ypos": 190.0},
        },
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
