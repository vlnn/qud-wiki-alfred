import pytest

from qudwiki import trail
from qudwiki.trail import Step


def test_save_then_load_round_trips(tmp_path):
    steps = [Step("Snapjaw", "snap"), Step("Joppa", "")]
    trail.save(tmp_path / "cache", steps)
    assert trail.load(tmp_path / "cache") == steps, "load should return the saved steps"


@pytest.mark.parametrize("content", [None, "", "{broken", '{"steps": [["only-page"]]}'])
def test_load_starts_at_the_root_without_a_usable_file(tmp_path, content):
    if content is not None:
        (tmp_path / trail.TRAIL_FILE).write_text(content)
    assert trail.load(tmp_path) == [], f"load should start at the root for file content {content!r}"


@pytest.mark.parametrize(
    "steps, expected",
    [([], ""), ([Step("Snapjaw", "snap")], "Snapjaw"), ([Step("Snapjaw", "snap"), Step("Joppa", "")], "Joppa")],
)
def test_current_page_is_the_last_step(steps, expected):
    assert trail.current_page(steps) == expected, f"current_page should be {expected!r}"
