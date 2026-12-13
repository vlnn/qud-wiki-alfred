import json
import re
from pathlib import Path

import pytest

from qudwiki import actions, cli, layout, wiki

BUNDLE = Path(__file__).resolve().parent.parent / "workflow" / "qud.alfredui"
FILES = [BUNDLE / "ui.json", *sorted((BUNDLE / "actions").glob("*.json"))]
TEXTS = [path.read_text(encoding="utf-8") for path in FILES]
UI = json.loads(TEXTS[0])


def nodes(tree):
    if isinstance(tree, dict):
        yield tree
        for value in tree.values():
            yield from nodes(value)
    elif isinstance(tree, list):
        for item in tree:
            yield from nodes(item)


EVERY_NODE = [node for text in TEXTS for node in nodes(json.loads(text))]
IDS = [node["id"] for node in nodes(UI) if "id" in node]
SCRIPT_ACTIONS = [node for node in EVERY_NODE if node.get("type") == "script"]
CALLED_COMMANDS = {action["args"][0] for action in SCRIPT_ACTIONS}


def test_component_ids_are_unique():
    assert len(IDS) == len(set(IDS)), "every component id in ui.json should be unique"


@pytest.mark.parametrize(
    "component",
    [actions.RESULTS, actions.PREVIEW, actions.PROBE, actions.HINT, actions.STATUS, actions.SEARCH, actions.TRAIL],
)
def test_every_component_the_scripts_update_exists(component):
    assert component in IDS, f"ui.json should contain the {component!r} component the scripts update"


@pytest.mark.parametrize("cell", ["title", "kind"])
def test_row_keys_match_cell_components(cell):
    assert cell in IDS, f"ui.json should contain the {cell!r} cell that rows fill"


def test_window_opens_at_the_height_the_scripts_assume():
    assert UI["window"]["size"]["height"] == layout.BASE_HEIGHT, "ui.json and layout.BASE_HEIGHT should agree on the base window height"


def test_every_script_action_names_a_known_command():
    unknown = CALLED_COMMANDS - set(cli.COMMANDS)
    assert not unknown, f"the window should only call known commands, not {unknown}"


def test_every_interactive_command_is_wired_to_the_window():
    unwired = set(cli.COMMANDS) - CALLED_COMMANDS
    assert unwired == {"refresh-quietly", "filter"}, "every command except the background refresh and Alfred's bar filter should be reachable from the window"


def test_script_actions_run_the_launcher_in_the_background():
    assert SCRIPT_ACTIONS, "the window should run script actions"
    assert all(action["src"] == "scripts/qud" and action["async"] is True for action in SCRIPT_ACTIONS), "script actions should run the launcher asynchronously"


def test_launcher_is_executable():
    assert (BUNDLE / "scripts" / "qud").stat().st_mode & 0o111, "the launcher script should be executable"


def test_every_variable_placeholder_has_a_source():
    used = set(re.findall(r"\{var:([a-z_]+)\}", "".join(TEXTS)))
    set_by_actions = {name for node in EVERY_NODE for name in node.get("variables", {})}
    undeclared = used - set(UI["variablesconfig"]) - set_by_actions
    assert not undeclared, f"every {{var:}} placeholder should have a declared source, unlike {undeclared}"


@pytest.mark.parametrize("name", ["query", "picked"])
def test_launch_inputs_are_declared(name):
    assert name in UI["variablesconfig"], f"the window should declare where {name!r} comes from"


def test_launch_and_resume_receive_the_query_and_the_picked_row():
    opening = {action["args"][0]: action["args"][1:] for action in SCRIPT_ACTIONS if action["args"][0] in ("launch", "resume")}
    expected = ["{var:query}", "{var:picked}"]
    assert opening == {"launch": expected, "resume": expected}, "launch and resume should receive the typed text and the picked row"


PREVIEW_VIEW = next(node for node in nodes(UI) if node.get("id") == "preview")
OTHER_API = "https://balatrowiki.org/api.php"


@pytest.mark.parametrize(
    "address, opens_in_browser",
    [
        (wiki.hop_url(OTHER_API, "Poker hands"), False),
        (wiki.hop_url(wiki.DEFAULT_API, "Joppa"), False),
        ("https://store.steampowered.com/app/2379780/Balatro/", True),
        ("http://example.com/", True),
    ],
)
def test_only_links_to_other_sites_leave_the_pane(address, opens_in_browser):
    rule = re.compile(PREVIEW_VIEW["openlinksexternally"])
    assert bool(rule.search(address)) is opens_in_browser, f"{address} should {'open in the browser' if opens_in_browser else 'stay in the pane'} on any wiki"


def test_window_text_does_not_name_one_wiki():
    text = TEXTS[0].replace(wiki.DEFAULT_API, "").lower()
    assert "cavesofqud" not in text and "caves of qud" not in text, "the window definition should work for whichever wiki the endpoint points at"
