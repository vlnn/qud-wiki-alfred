import json
import plistlib
import re
import zipfile
from pathlib import Path

import pytest

pytest.importorskip("tomllib", reason="build.py needs Python 3.11 or newer")

import build  # noqa: E402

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


def test_keyword_default_is_long_enough(manifest):
    defaults = {field["variable"]: field["config"]["default"] for field in manifest["userconfigurationconfig"]}
    assert len(defaults["keyword"]) >= 3, "the default keyword should have at least 3 characters"


def test_user_configuration_feeds_every_workflow_variable_the_window_reads(manifest):
    configured = {field["variable"] for field in manifest["userconfigurationconfig"]}
    wanted = {name for name, source in UI["variablesconfig"].items() if source["src"] == "variable"}
    assert wanted <= configured, "every workflow variable the window imports should be in User Configuration"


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
