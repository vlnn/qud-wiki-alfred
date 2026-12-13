import pytest

from qudwiki import actions, sites
from qudwiki.sites import Site
from qudwiki.pages import Page, PageIndex
from qudwiki.places import Entry

DAY = 86400


@pytest.mark.parametrize("label", ["", "redirect", "here", "link", "elsewhere"])
def test_row_describes_an_entry(label):
    expected = {
        "uid": "Snapjaw scavenger",
        "title.text": "Snapjaw scavenger",
        "kind.text": label,
        "url": "https://wiki.cavesofqud.com/wiki/Snapjaw_scavenger",
    }
    assert actions.row(Entry("Snapjaw scavenger", label), sites.QUD) == expected, f"row should fill the cell, label it {label!r} and carry the page URL"


def test_listing_replaces_rows_and_selects_the_chosen_one():
    entries = [Entry("Snapjaw", "here"), Entry("Snapjaw hunter", "link")]
    action = actions.listing(entries, "Snapjaw hunter", placeholder="none", status="2 pages", site=sites.QUD)
    results = action["update"]["ids"]["results"]
    assert [row["uid"] for row in results["data"]["src"]] == ["Snapjaw", "Snapjaw hunter"], "listing should keep entry order"
    assert results["select"] == "Snapjaw hunter", "listing should select the chosen row"
    assert results["data"]["select"] == "Snapjaw hunter", "listing should also select through data.select"
    assert results["placeholder"] == "none", "listing should set the empty-list placeholder"
    assert action["update"]["ids"]["status"] == {"text": "2 pages"}, "listing should update the status label"


def test_preview_renders_the_document_and_reveals_the_pane():
    ids = actions.preview("<p>x</p>")["update"]["ids"]
    assert ids == {"preview": {"text": "<p>x</p>", "opacity": 1}, "hint": {"hidden": True}}, "preview should render the document and hide the hint"


def test_typed_sets_the_search_field():
    assert actions.typed("snap") == {"update": {"ids": {"search": {"text": "snap"}}}}, "typed should set the search field text"


def test_trail_sets_the_trail_line():
    assert actions.trail("All pages › Joppa") == {"update": {"ids": {"trail": {"text": "All pages › Joppa"}}}}, "trail should set the trail label"


def test_merged_combines_updates_into_one_action():
    action = actions.merged(actions.status("ok"), actions.typed("x"), actions.trail("All pages"))
    assert list(action) == ["update"], "merged should produce a single update command"
    assert set(action["update"]["ids"]) == {"status", "search", "trail"}, "merged should keep every component update"


def test_notice_shows_a_message_in_an_empty_list():
    ids = actions.notice("Building…")["update"]["ids"]
    assert ids["results"]["placeholder"] == "Building…", "notice should put the message in the list placeholder"
    assert ids["results"]["data"]["src"] == [], "notice should empty the list"


def test_status_touches_only_the_status_label():
    assert actions.status("Refresh failed") == {"update": {"ids": {"status": {"text": "Refresh failed"}}}}, "status should update only the status label"


@pytest.mark.parametrize(
    "count, age_days, expected",
    [
        (6214, 0.2, "6,214 pages · indexed today"),
        (1, 1.4, "1 page · indexed yesterday"),
        (980, 5.0, "980 pages · indexed 5 days ago"),
    ],
)
def test_index_summary_reports_size_and_age(count, age_days, expected):
    index = PageIndex(tuple(Page(str(number)) for number in range(count)), fetched_at=0.0)
    assert actions.index_summary(index, now=age_days * DAY) == expected, f"index_summary should read {expected!r}"


def test_probe_loads_the_measuring_document_out_of_sight():
    assert actions.probe("<p>x</p>") == {"update": {"ids": {"probe": {"text": "<p>x</p>"}}}}, "probe should load the document into the hidden web view"


def test_window_height_resizes_the_window():
    assert actions.window_height(702) == {"window": {"resize": {"height": 702}}}, "window_height should issue a window resize"


def test_merged_keeps_a_window_resize_next_to_updates():
    action = actions.merged(actions.status("ok"), actions.window_height(702), actions.typed("x"))
    assert action["window"] == {"resize": {"height": 702}}, "merged should keep the window command"
    assert set(action["update"]["ids"]) == {"status", "search"}, "merged should still combine the updates"


def test_merged_of_only_a_resize_has_no_update():
    assert actions.merged(actions.window_height(580)) == {"window": {"resize": {"height": 580}}}, "merged should not invent an empty update"


def test_row_address_follows_the_site():
    balatro = Site("Balatro Wiki", "https://balatrowiki.org", "/w/$1")
    assert actions.row(Entry("Poker hands", "link"), balatro)["url"] == "https://balatrowiki.org/w/Poker_hands", "a row should carry the page address on its own wiki"


def test_named_puts_the_wiki_name_in_the_search_field():
    assert actions.named("Balatro Wiki") == {"update": {"ids": {"search": {"placeholder": "Search Balatro Wiki, or filter this page’s links"}}}}, "named should say which wiki is being searched"


def test_merged_combines_changes_to_the_same_component():
    action = actions.merged(actions.typed("jok"), actions.named("Balatro Wiki"))
    assert set(action["update"]["ids"]["search"]) == {"text", "placeholder"}, "merged should keep every change to one component"
