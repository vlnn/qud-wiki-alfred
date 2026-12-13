import pytest

from qudwiki import rendered
from qudwiki.reader import Reading

READING = Reading("<p>x</p>", ("Joppa", "Glowfish"))


@pytest.mark.parametrize("title", ["Snapjaw", "Modding:Tiles/Colors", "What is Qud?", "Märchen"])
def test_save_then_load_round_trips(tmp_path, title):
    rendered.save(tmp_path, title, READING)
    assert rendered.load(tmp_path, title) == READING, f"load should return the saved reading for {title!r}"


def test_load_returns_none_for_unknown_page(tmp_path):
    assert rendered.load(tmp_path, "Snapjaw") is None, "load should return None for a page never saved"


@pytest.mark.parametrize("content", ["", "<p>old format</p>", '{"document": "x"}'])
def test_load_ignores_damaged_files(tmp_path, content):
    rendered.path_for(tmp_path, "Snapjaw").parent.mkdir(parents=True)
    rendered.path_for(tmp_path, "Snapjaw").write_text(content)
    assert rendered.load(tmp_path, "Snapjaw") is None, f"load should ignore a damaged file ({content!r})"


def test_clear_forgets_every_page(tmp_path):
    rendered.save(tmp_path, "Snapjaw", READING)
    rendered.clear(tmp_path)
    assert rendered.load(tmp_path, "Snapjaw") is None, "clear should forget saved pages"


def test_clear_without_pages_is_harmless(tmp_path):
    rendered.clear(tmp_path / "missing")
    assert not (tmp_path / "missing").exists(), "clear should not create anything"


def test_size_round_trips_and_is_cleared_with_the_pages(tmp_path):
    assert rendered.load_size(tmp_path, "Snapjaw") is None, "an unmeasured page should have no size"
    rendered.save_size(tmp_path, "Snapjaw", rendered.PaneSize(432, 612))
    assert rendered.load_size(tmp_path, "Snapjaw") == rendered.PaneSize(432, 612), "load_size should return the saved size"
    rendered.clear(tmp_path)
    assert rendered.load_size(tmp_path, "Snapjaw") is None, "clear should forget measured sizes"
