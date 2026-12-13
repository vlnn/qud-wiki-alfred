import json
import plistlib
import re
import zipfile
from pathlib import Path

import pytest

pytest.importorskip("tomllib", reason="build.py needs Python 3.11 or newer")

import build  # noqa: E402
from qudwiki import bar, sites  # noqa: E402
from qudwiki.pages import Page  # noqa: E402

UPPERCASE_UUID = re.compile(r"^[0-9A-F]{8}(-[0-9A-F]{4}){3}-[0-9A-F]{12}$")
UI = json.loads((build.WORKFLOW / "qud.alfredui" / "ui.json").read_text(encoding="utf-8"))


@pytest.fixture
def manifest():
    return build.manifest()


@pytest.fixture
def package(tmp_path, mocker):
    mocker.patch.object(build, "PACKAGE", tmp_path / "out" / "test.alfredworkflow")
    build.write_manifest()
    return build.package()


def test_version_comes_from_pyproject(manifest):
    declared = re.search(r'^version = "([^"]+)"', (build.ROOT / "pyproject.toml").read_text(), re.MULTILINE).group(1)
    assert manifest["version"] == declared, "the workflow version should be the one declared in pyproject.toml"


def test_object_ids_are_uppercase_uuids(manifest):
    uids = [item["uid"] for item in manifest["objects"]]
    assert all(UPPERCASE_UUID.match(uid) for uid in uids), "every object uid should be an uppercase UUID"
    assert len(set(uids)) == len(uids), "object uids should be unique"


def test_every_object_is_placed_and_every_connection_resolves(manifest):
    uids = {item["uid"] for item in manifest["objects"]}
    assert set(manifest["uidata"]) == uids, "every object should have a canvas position"
    targets = {link["destinationuid"] for links in manifest["connections"].values() for link in links}
    assert set(manifest["connections"]) | targets <= uids, "connections should only join existing objects"


def test_manifest_is_valid_xml_plist(manifest):
    assert plistlib.loads(plistlib.dumps(manifest, fmt=plistlib.FMT_XML)) == manifest, "the manifest should survive an XML plist round trip"


def defaults_of(manifest):
    return {field["variable"]: field["config"]["default"] for field in manifest["userconfigurationconfig"]}


def test_first_wiki_is_the_caves_of_qud_wiki(manifest):
    defaults = defaults_of(manifest)
    assert defaults["keyword_1"] == "qud" and len(defaults["keyword_1"]) >= 3, "the first keyword should default to qud"
    assert defaults["api_1"] == "https://wiki.cavesofqud.com/api.php", "the first endpoint should default to the Caves of Qud wiki"


@pytest.mark.parametrize("slot", range(2, build.WIKI_SLOTS + 1))
def test_other_wikis_start_empty(manifest, slot):
    defaults = defaults_of(manifest)
    assert defaults[f"keyword_{slot}"] == "" and defaults[f"api_{slot}"] == "", f"wiki {slot} should be empty until the user fills it in"


def test_there_is_room_for_several_wikis():
    assert build.WIKI_SLOTS >= 4, "the configuration should offer room for several wikis"


def test_user_configuration_feeds_every_workflow_variable_the_window_reads(manifest):
    configured = {field["variable"] for field in manifest["userconfigurationconfig"]}
    set_by_bar_rows = set(bar.match_item(Page("Joppa"), "jo", sites.QUD, "https://wiki.example/api.php")["variables"])
    wanted = {name for name, source in UI["variablesconfig"].items() if source["src"] == "variable"}
    assert wanted <= configured | set_by_bar_rows, "every workflow variable the window imports should come from User Configuration or a Script Filter row"


def test_ui_object_points_at_the_bundle(manifest):
    paths = [item["config"]["path"] for item in manifest["objects"] if item["type"].endswith("alfredui")]
    assert paths == ["qud.alfredui"], "the Alfred UI object should load the bundle"
    assert (build.WORKFLOW / paths[0] / "ui.json").is_file(), "the bundle the object points at should exist"


def test_package_holds_the_manifest_at_its_root_and_an_executable_launcher(package):
    with zipfile.ZipFile(package) as archive:
        names = archive.namelist()
    assert "info.plist" in names, "info.plist should sit at the root of the package"
    assert build.executables_in(package) == ["qud.alfredui/scripts/qud"], "only the launcher should be executable, and it should stay so"


def test_package_leaves_out_caches_and_hidden_files(package):
    with zipfile.ZipFile(package) as archive:
        names = archive.namelist()
    unwanted = [name for name in names if "__pycache__" in name or name.endswith(".pyc") or Path(name).name.startswith(".")]
    assert not unwanted, f"the package should not contain {unwanted}"


def objects_of(manifest, kind):
    return [item for item in manifest["objects"] if item["type"].endswith(kind)]


SLOTS = range(1, build.WIKI_SLOTS + 1)


def filter_for(manifest, slot):
    (found,) = [item for item in objects_of(manifest, "scriptfilter") if item["config"]["keyword"] == f"{{var:keyword_{slot}}}"]
    return found


def test_each_wiki_has_its_own_script_filter(manifest):
    assert len(objects_of(manifest, "scriptfilter")) == build.WIKI_SLOTS, "there should be one Script Filter per configurable wiki"


@pytest.mark.parametrize("slot", SLOTS)
def test_script_filter_passes_its_wikis_endpoint_to_the_filter_command(manifest, slot):
    config = filter_for(manifest, slot)["config"]
    assert config["script"] == f'./qud.alfredui/scripts/qud filter "${{1}}" "${{api_{slot}}}"', "the Script Filter should pass the typed text and its own endpoint"
    assert config["alfredfiltersresults"] is False, "the script, not Alfred, should rank the rows"
    assert config["argumenttype"] == 1, "the argument should be optional so that the bare keyword works"
    assert config["scriptargtype"] == 1, "the typed text should arrive as an argument"


@pytest.mark.parametrize("slot", SLOTS)
def test_return_opens_the_window_and_command_return_opens_the_browser(manifest, slot):
    (window,) = objects_of(manifest, "alfredui")
    (browser,) = objects_of(manifest, "openurl")
    routes = {link["modifiers"]: link["destinationuid"] for link in manifest["connections"][filter_for(manifest, slot)["uid"]]}
    assert routes == {0: window["uid"], build.COMMAND_KEY: browser["uid"]}, "↩ should open the window and ⌘↩ the browser"
    assert browser["config"]["url"] == "{query}", "the browser object should open the address it is given"


def test_object_ids_do_not_change_between_builds():
    first = [item["uid"] for item in build.manifest()["objects"]]
    second = [item["uid"] for item in build.manifest()["objects"]]
    assert first == second, "object ids should be the same on every build so that upgrades replace objects in place"
