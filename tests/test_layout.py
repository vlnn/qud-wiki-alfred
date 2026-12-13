import pytest

from qudwiki import layout
from qudwiki.layout import Layout
from qudwiki.wiki import Measurement


def test_load_starts_at_the_base_height_with_nothing_known(tmp_path):
    assert layout.load(tmp_path) == Layout(layout.BASE_HEIGHT, 0, 0), "an unknown layout should assume the base window height and no pane size"


def test_save_then_load_round_trips(tmp_path):
    state = Layout(700, 432, 478)
    layout.save(tmp_path / "cache", state)
    assert layout.load(tmp_path / "cache") == state, "load should return the saved layout"


@pytest.mark.parametrize("content", ["", "{broken", '{"window_height": 700}', "[1, 2, 3]"])
def test_load_ignores_damaged_files(tmp_path, content):
    (tmp_path / layout.LAYOUT_FILE).write_text(content)
    assert layout.load(tmp_path) == Layout(layout.BASE_HEIGHT, 0, 0), f"load should ignore a damaged file ({content!r})"


def test_growth_limit_is_thirty_percent():
    assert layout.TALLEST_HEIGHT == 754, "the window should grow by at most 30% of its 580-point base height"


@pytest.mark.parametrize(
    "body_height, expected, reason",
    [
        (300, 580, "an article shorter than the pane should keep the base height"),
        (478, 580, "an article that exactly fits should keep the base height"),
        (600, 702, "an article a little taller than the pane should grow the window by the difference"),
        (652, 754, "an article needing exactly 30% more should get it"),
        (653, 580, "an article needing more than 30% should leave the window at its base height"),
        (5000, 580, "a long article should leave the window at its base height"),
    ],
)
def test_window_height_for_grows_only_when_the_article_then_fits(body_height, expected, reason):
    assert layout.window_height_for(body_height, pane_height_at_base=478) == expected, reason


@pytest.mark.parametrize(
    "window_height, pane_height, expected",
    [(580, 478, 478), (702, 600, 478), (754, 652, 478)],
)
def test_calibrated_works_out_the_pane_height_at_base(window_height, pane_height, expected):
    measured = Measurement("Joppa", width=432, pane_height=pane_height, body_height=300)
    state = layout.calibrated(Layout(window_height, 0, 0), measured)
    assert state == Layout(window_height, 432, expected), "calibration should subtract any growth already applied to the window"


@pytest.mark.parametrize(
    "state, width, expected",
    [
        (Layout(580, 432, 478), 432, True),
        (Layout(580, 432, 478), 500, False),
        (Layout(580, 0, 0), 432, False),
        (Layout(580, 432, 0), 432, False),
    ],
)
def test_knows_pane_only_for_the_measured_width(state, width, expected):
    assert layout.knows_pane(state, width) is expected, f"knows_pane({state}, {width}) should be {expected}"
