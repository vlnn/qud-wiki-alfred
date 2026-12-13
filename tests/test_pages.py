import pytest

from qudwiki import pages
from qudwiki.pages import Page, PageIndex
from qudwiki.sites import Site

DAY = 86400


def test_save_then_load_round_trips(tmp_path):
    index = PageIndex((Page("Snapjaw"), Page("AV", is_redirect=True)), fetched_at=1000.0, site=Site("Balatro Wiki", "https://balatrowiki.org", "/w/$1"))
    pages.save(tmp_path / "cache", index)
    assert pages.load(tmp_path / "cache") == index, "load should return what save stored"


def test_load_returns_none_without_index(tmp_path):
    assert pages.load(tmp_path) is None, "load should return None when no index was saved"


@pytest.mark.parametrize("content", ["", "{not json", '{"fetched_at": 1}', "[]", '{"fetched_at": 1, "articles": [], "redirects": []}'])
def test_load_returns_none_for_damaged_index(tmp_path, content):
    (tmp_path / pages.INDEX_FILE).write_text(content)
    assert pages.load(tmp_path) is None, f"load should ignore a damaged index file ({content!r})"


@pytest.mark.parametrize(
    "age_days, max_age_days, expected",
    [
        (1, 7, False),
        (7.5, 7, True),
        (400, 0, False),
        (0.5, 0.25, True),
    ],
)
def test_is_stale_compares_age_with_limit(age_days, max_age_days, expected):
    index = PageIndex((), fetched_at=0.0)
    verdict = pages.is_stale(index, max_age_days, now=age_days * DAY)
    assert verdict is expected, f"an index {age_days} days old with limit {max_age_days} should be stale={expected}"
