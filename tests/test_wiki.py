import json
from types import SimpleNamespace
from urllib.parse import quote

import pytest

from qudwiki import sites, wiki
from qudwiki.pages import Page

API = "https://wiki.example/api.php"


def curl_result(returncode=0, stdout="{}", stderr=""):
    return SimpleNamespace(returncode=returncode, stdout=stdout, stderr=stderr)


def test_fetch_json_parses_curl_output(mocker):
    run = mocker.patch("qudwiki.wiki.subprocess.run", return_value=curl_result(stdout='{"query": {}}'))
    assert wiki.fetch_json("https://wiki.example/x") == {"query": {}}, "fetch_json should decode the response body"
    assert run.call_args.args[0][-1] == "https://wiki.example/x", "fetch_json should pass the URL to curl last"


@pytest.mark.parametrize(
    "result, reason",
    [
        (curl_result(returncode=6, stderr="curl: (6) Could not resolve host"), "a curl failure"),
        (curl_result(stdout="<html>blocked</html>"), "a non-JSON body"),
        (curl_result(stdout='{"error": {"code": "readapidenied", "info": "no"}}'), "an API error payload"),
    ],
)
def test_fetch_json_raises_wiki_unreachable(mocker, result, reason):
    mocker.patch("qudwiki.wiki.subprocess.run", return_value=result)
    with pytest.raises(wiki.WikiUnreachable):
        wiki.fetch_json("https://wiki.example/x")
        pytest.fail(f"fetch_json should raise WikiUnreachable on {reason}")


def batch(names, continuation=None):
    payload = {"query": {"allpages": [{"pageid": 1, "ns": 0, "title": name} for name in names]}}
    if continuation:
        payload["continue"] = {"apcontinue": continuation, "continue": "-||"}
    return payload


def test_all_pages_follows_continuation_and_tags_redirects(mocker):
    fetch = mocker.patch(
        "qudwiki.wiki.fetch_json",
        side_effect=[batch(["Agolgot", "Bethsaida"], continuation="C"), batch(["Chavvah"]), batch(["AV"])],
    )
    expected = [Page("Agolgot"), Page("Bethsaida"), Page("Chavvah"), Page("AV", is_redirect=True)]
    assert wiki.all_pages(API) == expected, "all_pages should list articles first, then redirects"
    urls = [call.args[0] for call in fetch.call_args_list]
    assert all(url.startswith(API + "?") for url in urls), "all_pages should query the configured API endpoint"
    assert "apcontinue=C" in urls[1], "the second request should carry the continuation token"
    assert "apcontinue" not in urls[2], "the redirect listing should start without a continuation token"
    assert "apfilterredir=nonredirects" in urls[0], "the first listing should exclude redirects"
    assert "apfilterredir=redirects" in urls[2], "the last listing should contain only redirects"


def test_fetch_json_identifies_itself(mocker):
    run = mocker.patch("qudwiki.wiki.subprocess.run", return_value=curl_result(stdout=json.dumps({})))
    wiki.fetch_json("https://wiki.example/x")
    command = run.call_args.args[0]
    agent = command[command.index("--user-agent") + 1]
    assert "Alfred" in agent, "fetch_json should send a descriptive user agent"


@pytest.mark.parametrize(
    "text, reason",
    [
        ("<p>A fish.</p>", "formatversion 2 text"),
        ({"*": "<p>A fish.</p>"}, "legacy text wrapped in an object"),
    ],
)
def test_article_returns_resolved_title_and_html(mocker, text, reason):
    fetch = mocker.patch("qudwiki.wiki.fetch_json", return_value={"parse": {"title": "Glowfish", "text": text}})
    assert wiki.article(API, "Glow fish") == wiki.Article("Glowfish", "<p>A fish.</p>"), f"article should read {reason}"
    url = fetch.call_args.args[0]
    assert url.startswith(API + "?"), "article should query the configured API endpoint"
    assert "action=parse" in url and "page=Glow+fish" in url, "article should ask the API to render the page"
    assert "redirects=1" in url, "article should follow redirects"
    assert "disableeditsection=1" in url and "disabletoc=1" in url, "article should ask for content without edit links or contents box"


def test_article_without_content_raises_wiki_unreachable(mocker):
    mocker.patch("qudwiki.wiki.fetch_json", return_value={"batchcomplete": True})
    with pytest.raises(wiki.WikiUnreachable):
        wiki.article(API, "Glowfish")
        pytest.fail("article should raise WikiUnreachable when the API returns no page content")


@pytest.mark.parametrize("title", ["Joppa", "Six Day Stilt", "Ptoh's star", "What is Qud?", "Bey Lah & co", "Märchen", "A=B"])
def test_hop_title_reads_back_what_hop_url_wrote(title):
    assert wiki.hop_title(API, wiki.hop_url(API, title)) == title, f"a hop link should carry {title!r} unchanged"


def test_hop_url_asks_the_api_for_an_empty_answer():
    url = wiki.hop_url(API, "Joppa")
    assert url.startswith(API + "?"), "a hop link should point at the configured API"
    assert "format=none" in url, "a hop link should load a blank page"


@pytest.mark.parametrize(
    "url",
    [
        "about:blank",
        "",
        "https://wiki.example/wiki/Joppa",
        "https://wiki.example/api.php?action=query&format=json&titles=Joppa",
        "https://other.example/api.php?action=query&format=none&titles=Joppa",
    ],
)
def test_hop_title_ignores_other_addresses(url):
    assert wiki.hop_title(API, url) is None, f"{url!r} should not be read as a hop link"


def measured_url(**fields):
    query = {"measured": "Six Day Stilt", "width": "432", "pane": "478", "body": "612", **fields}
    return wiki.measuring_base(API) + "".join(f"&{name}={quote(value)}" for name, value in query.items())


def test_measurement_reads_what_the_probe_reports():
    expected = wiki.Measurement("Six Day Stilt", width=432, pane_height=478, body_height=612)
    assert wiki.measurement(API, measured_url()) == expected, "measurement should read the title and sizes from the probe address"


def test_measuring_base_loads_a_blank_page():
    base = wiki.measuring_base(API)
    assert base.startswith(API + "?") and "format=none" in base, "the probe should report to a blank API address"
    assert wiki.hop_title(API, measured_url()) is None, "a probe report should never be read as a link hop"


@pytest.mark.parametrize(
    "url, reason",
    [
        ("about:blank", "an unrelated address"),
        (wiki.hop_url(API, "Joppa"), "a link hop"),
        (measured_url(body="tall"), "a non-numeric size"),
        (measured_url(width="0"), "a zero size"),
        (measured_url(measured=""), "a missing title"),
        (measured_url().replace(API, "https://other.example/api.php"), "another site"),
    ],
)
def test_measurement_ignores_other_addresses(url, reason):
    assert wiki.measurement(API, url) is None, f"measurement should ignore {reason}"


def test_site_info_asks_the_api_about_the_wiki(mocker):
    general = {"sitename": "Balatro Wiki", "server": "https://balatrowiki.org", "articlepath": "/w/$1"}
    fetch = mocker.patch("qudwiki.wiki.fetch_json", return_value={"query": {"general": general}})
    expected = sites.Site("Balatro Wiki", "https://balatrowiki.org", "/w/$1")
    assert wiki.site_info("https://balatrowiki.org/api.php") == expected, "site_info should read the wiki's name, address and article path"
    url = fetch.call_args.args[0]
    assert url.startswith("https://balatrowiki.org/api.php?"), "site_info should query the configured API endpoint"
    assert "meta=siteinfo" in url and "siprop=general" in url, "site_info should ask for the general site information"


def test_site_info_falls_back_when_the_api_says_nothing(mocker):
    mocker.patch("qudwiki.wiki.fetch_json", return_value={"batchcomplete": True})
    assert wiki.site_info(API) == sites.Site("wiki.example", "https://wiki.example", "/wiki/$1"), "site_info should assume the usual layout when the API gives no details"
