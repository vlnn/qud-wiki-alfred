import pytest

from qudwiki import fuzzy
from qudwiki.pages import Page


def titles(pages):
    return [page.title for page in pages]


def pages_named(*names):
    return [Page(name) for name in names]


@pytest.mark.parametrize(
    "token, text",
    [
        ("snap", "snapjaw scavenger"),
        ("snpjw", "snapjaw scavenger"),
        ("sscv", "snapjaw scavenger"),
        ("r", "snapjaw scavenger"),
        ("q girl", "q girl"),
    ],
)
def test_token_score_accepts_subsequences(token, text):
    assert fuzzy.token_score(token, text) is not None, f"{token!r} should match {text!r} as a subsequence"


@pytest.mark.parametrize(
    "token, text",
    [
        ("wajs", "snapjaw"),
        ("snapjaws", "snapjaw"),
        ("x", "snapjaw"),
        ("a", ""),
    ],
)
def test_token_score_rejects_non_subsequences(token, text):
    assert fuzzy.token_score(token, text) is None, f"{token!r} should not match {text!r}"


@pytest.mark.parametrize(
    "token, better, worse, reason",
    [
        ("jaw", "jaws", "snapjaw", "a match at the title start should beat one inside a word"),
        ("sc", "snapjaw scavenger", "mascot", "a match at a word start should beat one inside a word"),
        ("snap", "snapjaw", "sun and pear", "consecutive letters should beat scattered ones"),
        ("sj", "snap jaw", "snapjaw", "word initials should beat a mid-word letter"),
        ("ab", "xabx", "xaxxbx", "a shorter gap should beat a longer one"),
        ("sc", "snapjaw scavenger", "snapjaw carbide", "letters typed together at a word start should beat initials"),
        ("cls", "carbide long sword", "classes", "word initials should beat a prefix with a gap"),
    ],
)
def test_token_score_prefers_tighter_matches(token, better, worse, reason):
    assert fuzzy.token_score(token, better) > fuzzy.token_score(token, worse), reason


@pytest.mark.parametrize(
    "query, names, expected",
    [
        ("snapjaw", ["Snapjaw scavenger", "Snapjaw", "Snapjaw hunter"], ["Snapjaw", "Snapjaw hunter", "Snapjaw scavenger"]),
        ("SNAP", ["Glowfish", "Snapjaw"], ["Snapjaw"]),
        ("sword carbide", ["Carbide long sword", "Carbide hammer", "Steel long sword"], ["Carbide long sword"]),
        ("cls", ["Classes", "Carbide long sword"], ["Carbide long sword", "Classes"]),
        ("  glow  ", ["Glowmoth", "Glowfish", "Glowpad"], ["Glowpad", "Glowfish", "Glowmoth"]),
        ("zzz", ["Glowfish", "Snapjaw"], []),
    ],
)
def test_rank_orders_best_matches_first(query, names, expected):
    ranked = fuzzy.rank(query, pages_named(*names), limit=10)
    assert titles(ranked) == expected, f"rank({query!r}) should return {expected}"


@pytest.mark.parametrize("query", ["", "   "])
def test_rank_returns_nothing_for_blank_query(query):
    assert fuzzy.rank(query, pages_named("Snapjaw"), limit=10) == [], "a blank query should match no page"


def test_rank_puts_articles_before_redirects_on_equal_score():
    pages = [Page("Glowfish", is_redirect=True), Page("Glowpads")]
    ranked = fuzzy.rank("glow", pages, limit=10)
    assert titles(ranked) == ["Glowpads", "Glowfish"], "an article should outrank a redirect with the same score"


def test_rank_honours_limit():
    pages = pages_named(*(f"Snapjaw {number}" for number in range(30)))
    assert len(fuzzy.rank("snap", pages, limit=7)) == 7, "rank should return at most `limit` pages"
