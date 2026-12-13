import json
import os

import pytest

from qudwiki import cli, layout, pages, rendered, session, trail, wiki
from qudwiki.layout import Layout
from qudwiki.pages import Page, PageIndex
from qudwiki.reader import Reading
from qudwiki.sites import Site
from qudwiki.trail import Step

NOW = 1_000_000.0
DAY = 86400
API = "https://wiki.example/api.php"
SITE = Site("Example Wiki", "https://wiki.example", "/w/$1")
SNAPJAWS = (Page("Snapjaw"), Page("Snapjaw scavenger"), Page("Glowfish"))
ARTICLES = {
    "Snapjaw": '<p>See <a href="/wiki/Snapjaw_scavenger">scavengers</a> and <a href="/wiki/Glowfish">glowfish</a>.</p>',
    "Snapjaw scavenger": '<p class="lead">A <a href="/wiki/Snapjaw">snapjaw</a> near <a href="/wiki/Joppa">Joppa</a>.</p>',
    "Glowfish": '<p class="lead">A fish.</p>',
    "Joppa": "<p>A village.</p>",
}


@pytest.fixture
def cache(tmp_path, mocker):
    mocker.patch.dict(os.environ, {"alfred_workflow_cache": str(tmp_path), "refresh_days": "7", "wiki_api": API})
    mocker.patch("qudwiki.cli.time.time", return_value=NOW)
    mocker.patch("qudwiki.cli.wiki.site_info", return_value=SITE)
    return cli.settings_from(dict(os.environ)).cache_dir


@pytest.fixture
def fresh_index(cache):
    pages.save(cache, PageIndex(SNAPJAWS, fetched_at=NOW - DAY))
    return cache


@pytest.fixture
def articles(mocker):
    return mocker.patch("qudwiki.cli.wiki.article", side_effect=lambda api_url, title: wiki.Article(title, ARTICLES[title]))


def run_action(capsys, *arguments):
    assert cli.main(["qud", *arguments]) == 0, f"{arguments[0]} should exit 0"
    out = capsys.readouterr().out
    return json.loads(out) if out else None


def run(capsys, *arguments):
    action = run_action(capsys, *arguments)
    return action["update"]["ids"] if action else None


def report(title, width=432, pane=478, body=600):
    return f"{wiki.measuring_base(API)}&measured={title}&width={width}&pane={pane}&body={body}"


def rows(ids):
    return [(row["uid"], row["kind.text"]) for row in ids["results"]["data"]["src"]]


def titles(ids):
    return [row["uid"] for row in ids["results"]["data"]["src"]]


def test_search_lists_matches_without_touching_the_preview(fresh_index, capsys):
    ids = run(capsys, "search", "snap")
    assert titles(ids) == ["Snapjaw", "Snapjaw scavenger"], "search should list fuzzy matches"
    assert ids["results"]["select"] == "Snapjaw", "search should select the best match"
    assert ids["trail"]["text"] == "All pages", "search at the root should show the root trail"
    assert "preview" not in ids, "search should leave the preview alone while typing"


@pytest.mark.parametrize("query", ["", "<null>", "   "])
def test_blank_query_invites_typing(fresh_index, capsys, query):
    results = run(capsys, "search", query)["results"]
    assert results["data"]["src"] == [], f"a blank query ({query!r}) should list nothing"
    assert results["placeholder"] == "Type to search 3 pages", "a blank query should invite typing"


def test_search_without_index_reports_building(cache, capsys):
    placeholder = run(capsys, "search", "snap")["results"]["placeholder"]
    assert "index" in placeholder.lower(), "search should explain that the index is still being built"


def test_superseded_search_prints_nothing(fresh_index, capsys, mocker):
    mocker.patch("qudwiki.cli.session.is_latest", return_value=False)
    assert run(capsys, "search", "snap") is None, "a superseded search should print nothing"


def test_repeated_search_keeps_the_remembered_selection(fresh_index, capsys):
    session.claim(fresh_index, "snap")
    session.claim(fresh_index, "Snapjaw scavenger", session.PREVIEW)
    ids = run(capsys, "search", "snap")
    assert ids["results"]["select"] == "Snapjaw scavenger", "searching the same text again should keep the selected row"


def test_settle_previews_the_best_match_as_plain_content(fresh_index, capsys, articles):
    ids = run(capsys, "settle", "glow")
    assert articles.call_args.args == (API, "Glowfish"), "settle should fetch the best match"
    assert "<h1>Glowfish</h1>" in ids["preview"]["text"], "settle should head the preview with the page title"
    assert "<p>A fish.</p>" in ids["preview"]["text"], "settle should preview the cleaned page body"
    assert "results" not in ids, "settle should not resend rows, which would reset the selection"


@pytest.mark.parametrize("query", ["zzz", "", "<null>"])
def test_settle_without_a_match_prints_nothing(fresh_index, capsys, articles, query):
    assert run(capsys, "settle", query) is None, f"settle should print nothing for {query!r}"
    assert not articles.called, "settle should not fetch anything without a match"


def test_settle_without_index_prints_nothing(cache, capsys):
    assert run(capsys, "settle", "glow") is None, "settle should stay quiet until the index exists"


def test_settle_inside_a_page_previews_that_page(fresh_index, capsys, articles):
    run(capsys, "open", "Snapjaw")
    ids = run(capsys, "settle", "")
    assert "<h1>Snapjaw</h1>" in ids["preview"]["text"], "settle with no text inside a page should show the page itself"


def test_preview_fetches_a_page_once(fresh_index, capsys, articles):
    first = run(capsys, "preview", "Glowfish")
    second = run(capsys, "preview", "Glowfish")
    assert first["preview"] == second["preview"], "preview should show the same document from the cache"
    assert articles.call_count == 1, "preview should fetch each page only once"
    assert first["preview"]["opacity"] == 1, "preview should reveal the pane"


def test_preview_links_lead_back_into_the_pane(fresh_index, capsys, articles):
    text = run(capsys, "preview", "Snapjaw scavenger")["preview"]["text"]
    assert wiki.hop_url(API, "Joppa").replace("&", "&amp;") in text, "wiki links in the pane should be hop links"
    assert "/wiki/Joppa" not in text, "wiki links in the pane should not point at the full page"


@pytest.mark.parametrize("title", ["", "<null>", "  "])
def test_preview_without_selection_prints_nothing(fresh_index, capsys, articles, title):
    assert run(capsys, "preview", title) is None, f"preview should print nothing for selection {title!r}"
    assert not articles.called, "preview should not fetch without a selection"


def test_superseded_preview_prints_nothing(fresh_index, capsys, mocker):
    def fetch_while_user_moves_on(api_url, title):
        session.claim(fresh_index, "Snapjaw", session.PREVIEW)
        return wiki.Article("Glowfish", "<p>A fish.</p>")

    mocker.patch("qudwiki.cli.wiki.article", side_effect=fetch_while_user_moves_on)
    assert run(capsys, "preview", "Glowfish") is None, "a preview overtaken by a newer selection should print nothing"


def test_failed_preview_explains_and_is_not_cached(fresh_index, capsys, mocker):
    fetch = mocker.patch("qudwiki.cli.wiki.article", side_effect=wiki.WikiUnreachable("timed out"))
    assert "timed out" in run(capsys, "preview", "Glowfish")["preview"]["text"], "a failed preview should say why"
    run(capsys, "preview", "Glowfish")
    assert fetch.call_count == 2, "a failed preview should be retried next time"


@pytest.mark.parametrize("command", ["open", "forward"])
def test_walking_into_a_page_lists_it_and_its_links(fresh_index, capsys, articles, command):
    session.claim(fresh_index, "snap")
    ids = run(capsys, command, "Snapjaw")
    assert rows(ids) == [("Snapjaw", "here"), ("Snapjaw scavenger", "link"), ("Glowfish", "link")], f"{command} should list the page, then its links"
    assert ids["results"]["select"] == "Snapjaw", f"{command} should select the page itself"
    assert ids["search"] == {"text": ""}, f"{command} should clear the search field"
    assert ids["trail"]["text"] == "All pages › Snapjaw", f"{command} should extend the trail line"
    assert "<h1>Snapjaw</h1>" in ids["preview"]["text"], f"{command} should show the page in the pane"
    assert trail.load(fresh_index) == [Step("Snapjaw", "snap")], f"{command} should remember the page and the text it was found with"
    assert session.latest_query(fresh_index) == "", f"{command} should start the page with no typed text"


@pytest.mark.parametrize(
    "typed, expected",
    [
        ("jo", [("Joppa", "link")]),
        ("glow", [("Glowfish", "elsewhere")]),
        ("sn", [("Snapjaw", "link")]),
    ],
)
def test_typing_inside_a_page_narrows_its_links_first(fresh_index, capsys, articles, typed, expected):
    run(capsys, "open", "Snapjaw scavenger")
    ids = run(capsys, "search", typed)
    assert rows(ids) == expected, f"typing {typed!r} inside a page should list its matching links, then pages elsewhere"
    assert ids["trail"]["text"] == "All pages › Snapjaw scavenger", "typing inside a page should stay in that page"


@pytest.mark.parametrize("title", ["", "<null>"])
def test_open_without_a_selection_prints_nothing(fresh_index, capsys, articles, title):
    assert run(capsys, "open", title) is None, f"open should print nothing for selection {title!r}"


def test_open_on_the_current_page_prints_nothing(fresh_index, capsys, articles):
    run(capsys, "open", "Snapjaw")
    assert run(capsys, "open", "Snapjaw") is None, "open on the page already shown should do nothing"
    assert trail.load(fresh_index) == [Step("Snapjaw", "")], "open on the current page should not extend the trail"


def test_failed_walk_explains_and_stays_put(fresh_index, capsys, mocker):
    mocker.patch("qudwiki.cli.wiki.article", side_effect=wiki.WikiUnreachable("timed out"))
    ids = run(capsys, "open", "Snapjaw")
    assert "timed out" in ids["preview"]["text"], "a failed walk should say why in the pane"
    assert "results" not in ids, "a failed walk should leave the list alone"
    assert trail.load(fresh_index) == [], "a failed walk should not extend the trail"


def test_back_restores_the_list_text_and_selection(fresh_index, capsys, articles):
    session.claim(fresh_index, "snap")
    run(capsys, "open", "Snapjaw scavenger")
    ids = run(capsys, "back")
    assert titles(ids) == ["Snapjaw", "Snapjaw scavenger"], "back should restore the list the page was picked from"
    assert ids["results"]["select"] == "Snapjaw scavenger", "back should select the page just left"
    assert ids["search"] == {"text": "snap"}, "back should restore the typed text"
    assert ids["trail"]["text"] == "All pages", "back should shorten the trail line"
    assert "<h1>Snapjaw scavenger</h1>" in ids["preview"]["text"], "back should keep showing the selected page"
    assert trail.load(fresh_index) == [], "back should drop the last step"
    assert session.latest_query(fresh_index) == "snap", "back should make the restored text current"


def test_back_from_a_nested_page_returns_to_its_parent(fresh_index, capsys, articles):
    run(capsys, "open", "Snapjaw")
    run(capsys, "open", "Snapjaw scavenger")
    ids = run(capsys, "back")
    assert rows(ids) == [("Snapjaw", "here"), ("Snapjaw scavenger", "link"), ("Glowfish", "link")], "back should list the parent page and its links"
    assert ids["results"]["select"] == "Snapjaw scavenger", "back should select the link that was followed"
    assert ids["trail"]["text"] == "All pages › Snapjaw", "back should show the parent in the trail"


def test_back_at_the_root_prints_nothing(fresh_index, capsys):
    assert run(capsys, "back") is None, "back at the root should do nothing"


def test_forward_on_the_current_page_steps_to_the_next_sibling(fresh_index, capsys, articles):
    session.claim(fresh_index, "snap")
    run(capsys, "open", "Snapjaw")
    ids = run(capsys, "forward", "Snapjaw")
    assert ids["trail"]["text"] == "All pages › Snapjaw scavenger", "forward on the page itself should step to the next page of the list it came from"
    assert rows(ids)[0] == ("Snapjaw scavenger", "here"), "stepping should list the next page first"
    assert trail.load(fresh_index) == [Step("Snapjaw scavenger", "snap")], "stepping should replace the last step, keeping its list"
    back = run(capsys, "back")
    assert back["results"]["select"] == "Snapjaw scavenger", "back after stepping should select the page stepped to"
    assert back["search"] == {"text": "snap"}, "back after stepping should restore the original text"


def test_forward_past_the_last_sibling_prints_nothing(fresh_index, capsys, articles):
    session.claim(fresh_index, "snap")
    run(capsys, "open", "Snapjaw scavenger")
    assert run(capsys, "forward", "Snapjaw scavenger") is None, "forward on the last page of its list should do nothing"


def test_follow_walks_into_a_link_clicked_in_the_pane(fresh_index, capsys, articles):
    run(capsys, "open", "Snapjaw scavenger")
    ids = run(capsys, "follow", wiki.hop_url(API, "Joppa"))
    assert ids["trail"]["text"] == "All pages › Snapjaw scavenger › Joppa", "follow should walk into the clicked page"
    assert "<h1>Joppa</h1>" in ids["preview"]["text"], "follow should show the clicked page in the pane"


def test_follow_from_a_previewed_row_walks_through_that_row(fresh_index, capsys, articles):
    session.claim(fresh_index, "snap")
    run(capsys, "preview", "Snapjaw scavenger")
    ids = run(capsys, "follow", wiki.hop_url(API, "Joppa"))
    assert ids["trail"]["text"] == "All pages › Snapjaw scavenger › Joppa", "a link clicked in a previewed page should walk through that page"
    assert trail.load(fresh_index) == [Step("Snapjaw scavenger", "snap"), Step("Joppa", "")], "the previewed page should become a step of its own"
    back = run(capsys, "back")
    assert back["results"]["select"] == "Joppa", "back should land on the previewed page's list with the followed link selected"


def test_follow_ignores_links_the_shown_page_does_not_have(fresh_index, capsys, articles):
    run(capsys, "open", "Snapjaw")
    assert run(capsys, "follow", wiki.hop_url(API, "Joppa")) is None, "a hop to a page the pane does not link to should be ignored"
    assert trail.load(fresh_index) == [Step("Snapjaw", "")], "an ignored hop should not extend the trail"


@pytest.mark.parametrize("address", ["about:blank", "", "<null>", "https://example.com/", wiki.hop_url(API, "Snapjaw scavenger")])
def test_follow_ignores_other_addresses_and_the_current_page(fresh_index, capsys, articles, address):
    run(capsys, "open", "Snapjaw scavenger")
    assert run(capsys, "follow", address) is None, f"follow should ignore {address!r}"


def test_launch_builds_a_missing_index(cache, capsys, mocker):
    fetch = mocker.patch("qudwiki.cli.wiki.all_pages", return_value=list(SNAPJAWS))
    ids = run(capsys, "launch", "glow")
    assert fetch.call_args_list == [mocker.call(API)], "launch should fetch titles once from the configured API"
    assert pages.load(cache) == PageIndex(SNAPJAWS, fetched_at=NOW, site=SITE), "launch should save the fetched index with the site it describes"
    assert titles(ids) == ["Glowfish"], "launch should answer its query"
    assert "preview" not in ids, "launch should list rows without waiting for a page"


def test_launch_answers_the_query_typed_while_building(cache, capsys, mocker):
    def fetch_while_user_types(api_url):
        session.claim(cache, "snapjaw sc")
        return list(SNAPJAWS)

    mocker.patch("qudwiki.cli.wiki.all_pages", side_effect=fetch_while_user_types)
    assert titles(run(capsys, "launch", "")) == ["Snapjaw scavenger"], "launch should answer the newest query"


def test_launch_reports_unreachable_wiki(cache, capsys, mocker):
    mocker.patch("qudwiki.cli.wiki.all_pages", side_effect=wiki.WikiUnreachable("could not resolve host"))
    placeholder = run(capsys, "launch", "")["results"]["placeholder"]
    assert "could not resolve host" in placeholder, "launch should show why the index could not be built"


def test_launch_with_stale_index_answers_now_and_refreshes_in_background(cache, capsys, mocker):
    pages.save(cache, PageIndex(SNAPJAWS, fetched_at=NOW - 30 * DAY))
    popen = mocker.patch("qudwiki.cli.subprocess.Popen")
    fetch = mocker.patch("qudwiki.cli.wiki.all_pages")
    assert titles(run(capsys, "launch", "snap")) == ["Snapjaw", "Snapjaw scavenger"], "launch should answer from the stale index"
    assert not fetch.called, "launch should not block on the wiki when a stale index exists"
    assert popen.call_args.args[0][-1] == "refresh-quietly", "launch should start a detached quiet refresh for a stale index"
    assert popen.call_args.kwargs["start_new_session"] is True, "the quiet refresh should outlive the launch script"


def test_launch_with_fresh_index_does_not_refresh(fresh_index, capsys, mocker):
    popen = mocker.patch("qudwiki.cli.subprocess.Popen")
    assert run(capsys, "launch", "") is not None, "launch should still answer"
    assert not popen.called, "launch should not refresh a fresh index"


def test_launch_with_a_query_starts_a_fresh_search(fresh_index, capsys, articles):
    run(capsys, "open", "Snapjaw")
    ids = run(capsys, "launch", "glow")
    assert titles(ids) == ["Glowfish"], "launch with a query should search all pages"
    assert ids["trail"]["text"] == "All pages", "launch with a query should return to the root"
    assert trail.load(fresh_index) == [], "launch with a query should forget the trail"
    assert "text" not in ids["search"], "launch with a query should leave the typed text alone"


def test_launch_without_a_query_reopens_the_last_place(fresh_index, capsys, articles):
    run(capsys, "open", "Snapjaw")
    run(capsys, "search", "glo")
    run(capsys, "preview", "Glowfish")
    ids = run(capsys, "launch", "")
    assert rows(ids) == [("Glowfish", "link")], "launch without a query should restore the last list"
    assert ids["results"]["select"] == "Glowfish", "launch without a query should restore the selection"
    assert ids["search"]["text"] == "glo", "launch without a query should restore the typed text"
    assert ids["trail"]["text"] == "All pages › Snapjaw", "launch without a query should restore the trail"


def test_resume_with_a_query_previews_the_best_match(fresh_index, capsys, articles):
    run(capsys, "open", "Snapjaw")
    ids = run(capsys, "resume", "glow")
    assert "<h1>Glowfish</h1>" in ids["preview"]["text"], "resume with a query should preview the best match of a fresh search"


def test_resume_without_a_query_previews_the_remembered_row(fresh_index, capsys, articles):
    run(capsys, "open", "Snapjaw")
    run(capsys, "preview", "Glowfish")
    ids = run(capsys, "resume", "")
    assert "<h1>Glowfish</h1>" in ids["preview"]["text"], "resume without a query should show the row that was selected last"


def test_resume_at_an_empty_root_prints_nothing(fresh_index, capsys, articles):
    assert run(capsys, "resume", "") is None, "resume with nothing listed should print nothing"


def test_refresh_replaces_the_index_and_answers_latest_query(fresh_index, capsys, mocker):
    session.claim(fresh_index, "agol")
    mocker.patch("qudwiki.cli.wiki.all_pages", return_value=[Page("Agolgot")])
    ids = run(capsys, "refresh")
    assert titles(ids) == ["Agolgot"], "refresh should answer the latest query from the new index"
    assert ids["status"]["text"].startswith("1 page"), "refresh should report the new index size"


def test_refresh_forgets_rendered_pages(fresh_index, capsys, mocker):
    rendered.save(fresh_index, "Glowfish", Reading("<p>old</p>", ()))
    mocker.patch("qudwiki.cli.wiki.all_pages", return_value=[Page("Agolgot")])
    run(capsys, "refresh")
    assert rendered.load(fresh_index, "Glowfish") is None, "refresh should drop pages rendered from the old wiki state"


def test_failed_refresh_keeps_the_list(fresh_index, capsys, mocker):
    mocker.patch("qudwiki.cli.wiki.all_pages", side_effect=wiki.WikiUnreachable("timed out"))
    ids = run(capsys, "refresh")
    assert list(ids) == ["status"], "a failed refresh should only touch the status label"
    assert "timed out" in ids["status"]["text"], "a failed refresh should say why"
    assert pages.load(fresh_index).pages == SNAPJAWS, "a failed refresh should keep the old index"


def test_quiet_refresh_prints_nothing(fresh_index, capsys, mocker):
    mocker.patch("qudwiki.cli.wiki.all_pages", return_value=[Page("Agolgot")])
    assert run(capsys, "refresh-quietly") is None, "a quiet refresh should print nothing"
    assert pages.load(fresh_index).pages == (Page("Agolgot"),), "a quiet refresh should replace the index"


@pytest.mark.parametrize("arguments", [[], ["dance"]])
def test_unknown_command_reports_in_status(cache, capsys, arguments):
    assert cli.main(["qud", *arguments]) == 0, "an unknown command should exit 0"
    assert "status" in json.loads(capsys.readouterr().out)["update"]["ids"], "an unknown command should report through the status label"


def test_unexpected_error_reports_in_status(fresh_index, capsys, mocker):
    mocker.patch("qudwiki.places.fuzzy.rank", side_effect=RuntimeError("boom"))
    assert "boom" in run(capsys, "search", "snap")["status"]["text"], "an unexpected error should surface in the status label"


@pytest.mark.parametrize(
    "configured, expected",
    [("7", 7.0), ("0", 0.0), ("0.5", 0.5), ("", 7.0), ("weekly", 7.0)],
)
def test_settings_read_refresh_days(configured, expected):
    settings = cli.settings_from({"refresh_days": configured})
    assert settings.refresh_days == expected, f"refresh_days {configured!r} should be read as {expected}"


@pytest.mark.parametrize(
    "environment, expected",
    [({"wiki_api": API}, API), ({"wiki_api": ""}, wiki.DEFAULT_API), ({}, wiki.DEFAULT_API)],
)
def test_settings_fall_back_to_the_qud_wiki_api(environment, expected):
    assert cli.settings_from(environment).api_url == expected, f"api_url should be {expected} for {environment}"


def test_unmeasured_page_is_sent_to_the_probe(fresh_index, capsys, articles):
    action = run_action(capsys, "preview", "Glowfish")
    ids = action["update"]["ids"]
    assert "window" not in action, "an unmeasured page should not resize the window yet"
    assert "<script>" in ids["probe"]["text"], "an unmeasured page should be loaded into the probe with the measuring script"
    assert "<script>" not in ids["preview"]["text"], "the visible pane should get the document without the script"
    assert "<p>A fish.</p>" in ids["probe"]["text"], "the probe should measure the same content"


def test_failed_preview_is_not_measured(fresh_index, capsys, mocker):
    mocker.patch("qudwiki.cli.wiki.article", side_effect=wiki.WikiUnreachable("timed out"))
    assert "probe" not in run(capsys, "preview", "Glowfish"), "a failure notice should not be measured"


def test_measure_grows_the_window_for_a_short_article(fresh_index, capsys, articles):
    run(capsys, "preview", "Glowfish")
    action = run_action(capsys, "measure", report("Glowfish", body=600))
    assert action == {"window": {"resize": {"height": 702}}}, "a report for the shown page should grow the window to fit it"
    assert layout.load(fresh_index) == Layout(702, 432, 478), "measure should remember the window height and the pane size"
    assert rendered.load_size(fresh_index, "Glowfish") == rendered.PaneSize(432, 600), "measure should remember the article height"


def test_measure_returns_to_base_for_a_long_article(fresh_index, capsys, articles):
    layout.save(fresh_index, Layout(702, 432, 478))
    run(capsys, "preview", "Glowfish")
    action = run_action(capsys, "measure", report("Glowfish", pane=600, body=4000))
    assert action == {"window": {"resize": {"height": 580}}}, "a long article should bring the window back to its base height"
    assert layout.load(fresh_index) == Layout(580, 432, 478), "calibration should account for the growth already applied"


def test_measure_for_a_page_no_longer_shown_only_remembers(fresh_index, capsys, articles):
    run(capsys, "preview", "Glowfish")
    run(capsys, "preview", "Snapjaw")
    assert run_action(capsys, "measure", report("Glowfish")) is None, "a report for a page no longer shown should not resize the window"
    assert rendered.load_size(fresh_index, "Glowfish") == rendered.PaneSize(432, 600), "a late report should still be remembered"
    assert layout.load(fresh_index).window_height == 580, "a late report should leave the recorded window height alone"


@pytest.mark.parametrize("address", ["about:blank", "", "<null>", wiki.hop_url(API, "Glowfish")])
def test_measure_ignores_other_addresses(fresh_index, capsys, address):
    assert run_action(capsys, "measure", address) is None, f"measure should ignore {address!r}"


def test_measured_page_resizes_at_once_without_the_probe(fresh_index, capsys, articles):
    run(capsys, "preview", "Glowfish")
    run_action(capsys, "measure", report("Glowfish", body=600))
    run(capsys, "preview", "Snapjaw")
    run_action(capsys, "measure", report("Snapjaw", pane=600, body=3000))
    action = run_action(capsys, "preview", "Glowfish")
    assert action["window"] == {"resize": {"height": 702}}, "a measured page should resize the window with the preview"
    assert "probe" not in action["update"]["ids"], "a measured page should not be measured again"
    assert layout.load(fresh_index).window_height == 702, "the new window height should be remembered"


def test_size_measured_at_another_pane_width_is_measured_again(fresh_index, capsys, articles):
    rendered.save_size(fresh_index, "Glowfish", rendered.PaneSize(600, 300))
    layout.save(fresh_index, Layout(580, 432, 478))
    action = run_action(capsys, "preview", "Glowfish")
    assert "window" not in action and "probe" in action["update"]["ids"], "a size measured at another width should be measured again"


def test_superseded_preview_does_not_record_a_resize(fresh_index, capsys, mocker):
    rendered.save_size(fresh_index, "Glowfish", rendered.PaneSize(432, 600))
    layout.save(fresh_index, Layout(580, 432, 478))

    def fetch_while_user_moves_on(api_url, title):
        session.claim(fresh_index, "Snapjaw", session.PREVIEW)
        return wiki.Article("Glowfish", "<p>A fish.</p>")

    mocker.patch("qudwiki.cli.wiki.article", side_effect=fetch_while_user_moves_on)
    assert run_action(capsys, "preview", "Glowfish") is None, "a superseded preview should print nothing"
    assert layout.load(fresh_index).window_height == 580, "a superseded preview should not record a window height it never set"


def test_walking_into_a_measured_page_resizes_the_window(fresh_index, capsys, articles):
    rendered.save_size(fresh_index, "Glowfish", rendered.PaneSize(432, 600))
    layout.save(fresh_index, Layout(580, 432, 478))
    assert run_action(capsys, "open", "Glowfish")["window"] == {"resize": {"height": 702}}, "walking into a measured page should fit the window to it"


def test_launch_starts_from_the_base_window_height(fresh_index, capsys):
    layout.save(fresh_index, Layout(702, 432, 478))
    run(capsys, "launch", "")
    assert layout.load(fresh_index) == Layout(580, 432, 478), "launch should forget the growth of the last session but keep the pane size"


def test_filter_prints_script_filter_items(fresh_index, capsys):
    listing = run_action(capsys, "filter", "snap", API)
    assert [item["title"] for item in listing["items"]] == ["Snapjaw", "Snapjaw scavenger"], "filter should print Alfred Script Filter items for the matches"
    assert "update" not in listing, "filter should not print a window action"


def test_filter_without_index_still_prints_a_row(cache, capsys):
    assert len(run_action(capsys, "filter", "snap", API)["items"]) == 1, "filter should print a notice row while there is no index"


def test_filter_reports_unexpected_errors_as_a_row(fresh_index, capsys, mocker):
    mocker.patch("qudwiki.bar.fuzzy.rank", side_effect=RuntimeError("boom"))
    listing = run_action(capsys, "filter", "snap", API)
    assert "boom" in listing["items"][0]["subtitle"], "an error in filter should be shown as a Script Filter row, not a window action"


def test_launch_selects_the_row_picked_in_the_bar(fresh_index, capsys):
    ids = run(capsys, "launch", "snap", "Snapjaw scavenger")
    assert titles(ids) == ["Snapjaw", "Snapjaw scavenger"], "launch should list the matches for the typed text"
    assert ids["results"]["select"] == "Snapjaw scavenger", "launch should select the row picked in Alfred's bar"


@pytest.mark.parametrize("picked", ["", "<null>", "Glowfish"])
def test_launch_falls_back_to_the_best_match(fresh_index, capsys, picked):
    ids = run(capsys, "launch", "snap", picked)
    assert ids["results"]["select"] == "Snapjaw", f"launch should select the best match when the picked row is {picked!r}"


def test_resume_previews_the_row_picked_in_the_bar(fresh_index, capsys, articles):
    ids = run(capsys, "resume", "snap", "Snapjaw scavenger")
    assert "<h1>Snapjaw scavenger</h1>" in ids["preview"]["text"], "resume should show the page picked in Alfred's bar"


@pytest.fixture
def example_index(cache):
    pages.save(cache, PageIndex(SNAPJAWS, fetched_at=NOW - DAY, site=SITE))
    return cache


def test_each_endpoint_keeps_its_own_cache(tmp_path):
    def cache_for(api_url):
        return cli.settings_from({"alfred_workflow_cache": str(tmp_path), "wiki_api": api_url}).cache_dir

    qud, balatro = cache_for(wiki.DEFAULT_API), cache_for("https://balatrowiki.org/api.php")
    assert qud != balatro, "two wikis should not share an index or cached pages"
    assert cache_for("https://balatrowiki.org/api.php") == balatro, "one wiki should always use the same folder"
    assert tmp_path in balatro.parents and "balatrowiki.org" in balatro.name, "a wiki's folder should sit in Alfred's cache folder and be recognisable"


def test_rows_point_at_the_indexed_wiki(example_index, capsys):
    ids = run(capsys, "search", "glow")
    assert ids["results"]["data"]["src"][0]["url"] == "https://wiki.example/w/Glowfish", "rows should carry addresses on the indexed wiki"


def test_pages_are_cleaned_for_the_indexed_wiki(example_index, capsys, mocker):
    html = '<p><img src="/images/Glowfish.png" width="40" height="40"> See <a href="/w/Snapjaw">snapjaws</a>.</p>'
    mocker.patch("qudwiki.cli.wiki.article", return_value=wiki.Article("Glowfish", html))
    text = run(capsys, "preview", "Glowfish")["preview"]["text"]
    assert '<base href="https://wiki.example/">' in text, "pictures should resolve against the indexed wiki"
    assert wiki.hop_url(API, "Snapjaw").replace("&", "&amp;") in text, "links under the wiki's article path should lead back into the pane"
    assert rendered.load(example_index, "Glowfish").links == ("Snapjaw",), "the wiki's article links should be listed"


def test_launch_names_the_wiki_in_the_search_field(example_index, capsys):
    assert "Example Wiki" in run(capsys, "launch", "glow")["search"]["placeholder"], "launch should say which wiki is being searched"


def test_reopening_sets_both_the_text_and_the_wiki_name(example_index, capsys):
    session.claim(example_index, "glow")
    search = run(capsys, "launch", "")["search"]
    assert search["text"] == "glow" and "Example Wiki" in search["placeholder"], "reopening should restore the text and name the wiki"


def test_refresh_reads_the_site_information_again(example_index, capsys, mocker):
    mocker.patch("qudwiki.cli.wiki.all_pages", return_value=[Page("Agolgot")])
    moved = Site("Example Wiki", "https://wiki.example", "/wiki/$1")
    mocker.patch("qudwiki.cli.wiki.site_info", return_value=moved)
    run(capsys, "refresh")
    assert pages.load(example_index).site == moved, "refresh should store the site information the wiki reports now"


OTHER_API = "https://balatrowiki.org/api.php"


def test_filter_rows_carry_their_wiki_into_the_window(fresh_index, capsys):
    items = run_action(capsys, "filter", "snap", API)["items"]
    assert all(item["variables"]["wiki_api"] == API for item in items), "every row should tell the window which wiki it belongs to"


def test_filter_reads_the_wiki_of_its_own_keyword(fresh_index, capsys):
    (item,) = run_action(capsys, "filter", "snap", OTHER_API)["items"]
    assert "index" in item["subtitle"], "a keyword for a wiki without an index should not list another wiki's pages"
    assert item["variables"] == {"wiki_api": OTHER_API}, "the notice should open the keyword's own wiki"


def test_filter_accepts_a_site_address_as_endpoint(fresh_index, capsys):
    (item,) = run_action(capsys, "filter", "snap", "https://balatrowiki.org/")["items"]
    assert item["variables"] == {"wiki_api": OTHER_API}, "a site address should be completed to its api.php"


@pytest.mark.parametrize("endpoint", ["", "<null>", "  "])
def test_filter_without_an_endpoint_explains(fresh_index, capsys, endpoint):
    (item,) = run_action(capsys, "filter", "snap", endpoint)["items"]
    assert item["valid"] is False and "API endpoint" in item["title"] + item["subtitle"], f"a keyword with endpoint {endpoint!r} should explain what to configure"


def test_window_settings_complete_a_site_address():
    settings = cli.settings_from({"wiki_api": "https://balatrowiki.org"})
    assert settings.api_url == OTHER_API, "the window should accept a site address in place of its api.php"
