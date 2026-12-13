import pytest

from qudwiki import bar
from qudwiki.pages import Page, PageIndex
from qudwiki.sites import Site

API = "https://wiki.example/api.php"
INDEX = PageIndex((Page("Snapjaw"), Page("Snapjaw scavenger"), Page("Glowfish"), Page("Stilt", is_redirect=True)), 0.0)


def titles(listing):
    return [item["title"] for item in listing["items"]]


def test_matches_are_listed_in_rank_order():
    assert titles(bar.listing("snap", INDEX, API)) == ["Snapjaw", "Snapjaw scavenger"], "the bar should list fuzzy matches, best first"


def test_a_match_opens_the_window_on_the_typed_text_with_itself_picked():
    item = bar.listing("snpjw sc", INDEX, API)["items"][0]
    assert item["arg"] == "snpjw sc", "a match should pass the typed text on to the window"
    assert item["variables"] == {"picked": "Snapjaw scavenger", "wiki_api": API}, "a match should tell the window which row was picked, on which wiki"
    assert item["valid"] is True, "a match should be actionable"
    assert item["autocomplete"] == "Snapjaw scavenger", "Tab on a match should complete its title"
    assert item["quicklookurl"] == "https://wiki.cavesofqud.com/wiki/Snapjaw_scavenger", "a match should offer the page to Quick Look"
    assert "uid" not in item, "matches should carry no uid, so Alfred keeps the fuzzy order"


def test_command_return_on_a_match_carries_the_page_address():
    command = bar.listing("glow", INDEX, API)["items"][0]["mods"]["cmd"]
    assert command["arg"] == "https://wiki.cavesofqud.com/wiki/Glowfish", "⌘↩ on a match should pass the page address"
    assert command["valid"] is True, "⌘↩ on a match should be actionable"


@pytest.mark.parametrize("query, expected", [("stilt", True), ("glow", False)])
def test_redirects_are_marked(query, expected):
    subtitle = bar.listing(query, INDEX, API)["items"][0]["subtitle"]
    assert ("Redirect" in subtitle) is expected, f"the subtitle for {query!r} should mention a redirect only when it is one"


def test_listing_honours_the_limit():
    index = PageIndex(tuple(Page(f"Snapjaw {number}") for number in range(80)), 0.0)
    assert len(bar.listing("snap", index, API)["items"]) == bar.LIMIT, "the bar should list at most LIMIT matches"


@pytest.mark.parametrize(
    "query, index, argument, wording, reason",
    [
        ("", INDEX, "", "4 pages", "a blank query should offer to open the window and say how much there is to search"),
        ("zzz", INDEX, "zzz", "No page matches", "a query without matches should say so and still open the window"),
        ("snap", None, "snap", "index", "a missing index should explain that the window builds it"),
    ],
)
def test_single_row_notices(query, index, argument, wording, reason):
    items = bar.listing(query, index, API)["items"]
    assert len(items) == 1, reason
    assert wording in items[0]["title"] + items[0]["subtitle"], reason
    assert items[0]["arg"] == argument and items[0]["valid"] is True, "a notice should open the window with the typed text"
    assert items[0]["variables"] == {"wiki_api": API}, "a notice should open its own wiki without picking a row"
    assert items[0]["mods"]["cmd"]["valid"] is False, "⌘↩ on a notice should do nothing"


def test_failure_reports_the_error_as_a_row():
    items = bar.failure(RuntimeError("boom"))["items"]
    assert "boom" in items[0]["subtitle"], "a failure should show the error in Alfred's bar"
    assert items[0]["valid"] is False, "a failure row should not be actionable"


def test_rows_follow_the_indexed_wiki():
    balatro = PageIndex((Page("Poker hands"),), 0.0, Site("Balatro Wiki", "https://balatrowiki.org", "/w/$1"))
    item = bar.listing("pok", balatro, API)["items"][0]
    assert item["quicklookurl"] == "https://balatrowiki.org/w/Poker_hands", "a row should point at the page on the indexed wiki"
    assert item["mods"]["cmd"]["arg"] == "https://balatrowiki.org/w/Poker_hands", "⌘↩ should open the page on the indexed wiki"
    assert bar.listing("", balatro, API)["items"][0]["title"] == "Balatro Wiki", "the invitation should name the indexed wiki"


def test_unconfigured_keyword_explains_what_is_missing():
    (item,) = bar.unconfigured()["items"]
    assert "API endpoint" in item["title"] + item["subtitle"], "a keyword without an endpoint should say what to fill in"
    assert item["valid"] is False, "a keyword without an endpoint should not open anything"
