import pytest

from qudwiki import sites
from qudwiki.sites import Site

QUD = sites.QUD
BALATRO = Site("Balatro Wiki", "https://balatrowiki.org", "/w/$1")
PLAIN = Site("Plain Wiki", "https://plain.example", "/index.php?title=$1")


@pytest.mark.parametrize(
    "site, title, expected",
    [
        (QUD, "Snapjaw", "https://wiki.cavesofqud.com/wiki/Snapjaw"),
        (QUD, "Snapjaw scavenger", "https://wiki.cavesofqud.com/wiki/Snapjaw_scavenger"),
        (QUD, "Chavvah, Tree of Life", "https://wiki.cavesofqud.com/wiki/Chavvah,_Tree_of_Life"),
        (QUD, "Modding:Tiles/Colors", "https://wiki.cavesofqud.com/wiki/Modding:Tiles/Colors"),
        (QUD, "Ptoh's star", "https://wiki.cavesofqud.com/wiki/Ptoh%27s_star"),
        (QUD, "What is Qud?", "https://wiki.cavesofqud.com/wiki/What_is_Qud%3F"),
        (QUD, "Bey Lah & co", "https://wiki.cavesofqud.com/wiki/Bey_Lah_%26_co"),
        (QUD, "Märchen", "https://wiki.cavesofqud.com/wiki/M%C3%A4rchen"),
        (BALATRO, "Poker hands", "https://balatrowiki.org/w/Poker_hands"),
        (PLAIN, "Poker hands", "https://plain.example/index.php?title=Poker_hands"),
    ],
)
def test_page_url_follows_the_sites_article_path(site, title, expected):
    assert sites.page_url(site, title) == expected, f"page_url({title!r}) on {site.name} should be {expected}"


@pytest.mark.parametrize(
    "site, expected",
    [(QUD, "https://wiki.cavesofqud.com/"), (BALATRO, "https://balatrowiki.org/")],
)
def test_root_is_where_relative_addresses_resolve(site, expected):
    assert sites.root(site) == expected, f"root of {site.name} should be {expected}"


@pytest.mark.parametrize(
    "site, href, expected",
    [
        (QUD, "/wiki/Joppa", "Joppa"),
        (QUD, "/wiki/Six_Day_Stilt#History", "Six Day Stilt"),
        (QUD, "/wiki/Chavvah,_Tree_of_Life", "Chavvah, Tree of Life"),
        (QUD, "https://wiki.cavesofqud.com/wiki/M%C3%A4rchen", "Märchen"),
        (QUD, "/wiki/Modding:Tiles", "Modding:Tiles"),
        (QUD, "/wiki/File:Snapjaw.png", None),
        (QUD, "/wiki/Category:Creatures", None),
        (QUD, "/wiki/Special:Random", None),
        (QUD, "/wiki/Template_talk:Infobox", None),
        (QUD, "/index.php?title=Joppa&action=edit", None),
        (QUD, "#Inventory", None),
        (QUD, "https://example.com/wiki/Joppa", None),
        (QUD, "/wiki/", None),
        (QUD, "", None),
        (QUD, "/w/Jokers", None),
        (BALATRO, "/w/Jokers", "Jokers"),
        (BALATRO, "/w/Poker_hands#Flush", "Poker hands"),
        (BALATRO, "https://balatrowiki.org/w/Tarot_cards", "Tarot cards"),
        (BALATRO, "//balatrowiki.org/w/Tarot_cards", "Tarot cards"),
        (BALATRO, "/w/File:Joker.png", None),
        (BALATRO, "/w/Jokers?action=history", None),
        (BALATRO, "/wiki/Jokers", None),
        (BALATRO, "https://wiki.cavesofqud.com/w/Jokers", None),
        (PLAIN, "/index.php?title=Poker_hands", "Poker hands"),
        (PLAIN, "/index.php?title=Poker_hands&action=edit", None),
    ],
)
def test_linked_title_recognises_the_sites_article_links(site, href, expected):
    assert sites.linked_title(site, href) == expected, f"linked_title({href!r}) on {site.name} should be {expected!r}"


@pytest.mark.parametrize(
    "site, href, expected",
    [
        (QUD, "https://example.com/", True),
        (QUD, "http://example.com/x", True),
        (QUD, "//example.com/x", True),
        (QUD, "https://wiki.cavesofqud.com/wiki/File:X.png", False),
        (QUD, "/wiki/Joppa", False),
        (QUD, "#x", False),
        (QUD, "mailto:a@example.com", False),
        (BALATRO, "https://wiki.cavesofqud.com/wiki/Joppa", True),
        (BALATRO, "https://balatrowiki.org/w/File:Joker.png", False),
        (BALATRO, "//balatrowiki.org/images/Joker.png", False),
    ],
)
def test_is_external_spots_other_sites(site, href, expected):
    assert sites.is_external(site, href) is expected, f"is_external({href!r}) on {site.name} should be {expected}"


@pytest.mark.parametrize(
    "api_url, general, expected",
    [
        (
            "https://balatrowiki.org/api.php",
            {"sitename": "Balatro Wiki", "server": "https://balatrowiki.org", "articlepath": "/w/$1"},
            BALATRO,
        ),
        (
            "https://wiki.example/w/api.php",
            {"sitename": "Example", "server": "//wiki.example", "articlepath": "/wiki/$1"},
            Site("Example", "https://wiki.example", "/wiki/$1"),
        ),
        (
            "https://wiki.example/w/api.php",
            {},
            Site("wiki.example", "https://wiki.example", "/wiki/$1"),
        ),
        (
            "http://localhost:8080/api.php",
            {"sitename": "Local", "server": "", "articlepath": ""},
            Site("Local", "http://localhost:8080", "/wiki/$1"),
        ),
    ],
)
def test_described_reads_site_information_with_sensible_fallbacks(api_url, general, expected):
    assert sites.described(api_url, general) == expected, f"described({api_url!r}, {general}) should be {expected}"


@pytest.mark.parametrize(
    "typed, expected",
    [
        ("https://balatrowiki.org/api.php", "https://balatrowiki.org/api.php"),
        ("  https://balatrowiki.org/api.php ", "https://balatrowiki.org/api.php"),
        ("https://wiki.example/w/api.php", "https://wiki.example/w/api.php"),
        ("https://balatrowiki.org", "https://balatrowiki.org/api.php"),
        ("https://balatrowiki.org/", "https://balatrowiki.org/api.php"),
        ("", ""),
        ("   ", ""),
    ],
)
def test_api_endpoint_accepts_a_site_address_too(typed, expected):
    assert sites.api_endpoint(typed) == expected, f"api_endpoint({typed!r}) should be {expected!r}"
