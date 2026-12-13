import pytest

from qudwiki import places
from qudwiki.pages import Page, PageIndex
from qudwiki.places import Entry
from qudwiki.trail import Step

INDEX = PageIndex((Page("Snapjaw"), Page("Snapjaw scavenger"), Page("Glowfish"), Page("Joppa"), Page("Stilt", is_redirect=True)), 0.0)
LINKS = ("Snapjaw", "Joppa", "Snapjaw", "Snapjaw scavenger")


@pytest.mark.parametrize(
    "typed, expected",
    [
        ("snap", [Entry("Snapjaw", ""), Entry("Snapjaw scavenger", "")]),
        ("stilt", [Entry("Stilt", "redirect")]),
        ("", []),
    ],
)
def test_root_lists_fuzzy_matches(typed, expected):
    assert places.entries("", (), typed, INDEX) == expected, f"the root list for {typed!r} should be {expected}"


def test_page_lists_itself_then_its_links():
    expected = [Entry("Snapjaw scavenger", "here"), Entry("Snapjaw", "link"), Entry("Joppa", "link")]
    assert places.entries("Snapjaw scavenger", LINKS, "", INDEX) == expected, "a page should list itself, then each linked page once"


@pytest.mark.parametrize(
    "typed, expected",
    [
        ("jo", [Entry("Joppa", "link")]),
        ("glow", [Entry("Glowfish", "elsewhere")]),
        ("s", [Entry("Snapjaw", "link"), Entry("Stilt", "elsewhere"), Entry("Glowfish", "elsewhere")]),
        ("scav", []),
    ],
)
def test_typing_in_a_page_narrows_links_before_the_rest(typed, expected):
    found = places.entries("Snapjaw scavenger", LINKS, typed, INDEX)
    assert found == expected, f"typing {typed!r} in a page should list matching links first, then other pages"


@pytest.mark.parametrize(
    "steps, expected",
    [
        ([], "All pages"),
        ([Step("Snapjaw", "snap")], "All pages › Snapjaw"),
        ([Step("Snapjaw", "snap"), Step("Joppa", "")], "All pages › Snapjaw › Joppa"),
    ],
)
def test_trail_line_names_the_path(steps, expected):
    assert places.trail_line(steps) == expected, f"trail_line should read {expected!r}"
