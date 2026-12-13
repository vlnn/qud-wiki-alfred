from qudwiki import session


def test_claim_is_latest_until_superseded(tmp_path):
    first = session.claim(tmp_path, "sna")
    assert session.is_latest(tmp_path, first), "a fresh claim should be the latest"
    second = session.claim(tmp_path, "snap")
    assert not session.is_latest(tmp_path, first), "an older claim should lose to a newer one"
    assert session.is_latest(tmp_path, second), "the newest claim should be the latest"


def test_latest_query_returns_last_claimed_query(tmp_path):
    session.claim(tmp_path, "glow")
    session.claim(tmp_path, "glowfish")
    assert session.latest_query(tmp_path) == "glowfish", "latest_query should return the newest claimed query"


def test_latest_query_is_blank_without_claims(tmp_path):
    assert session.latest_query(tmp_path) == "", "latest_query should be blank before any claim"


def test_claim_creates_cache_directory(tmp_path):
    session.claim(tmp_path / "missing" / "cache", "x")
    assert (tmp_path / "missing" / "cache").is_dir(), "claim should create the cache directory"


def test_channels_do_not_supersede_each_other(tmp_path):
    search = session.claim(tmp_path, "glow")
    preview = session.claim(tmp_path, "Glowfish", session.PREVIEW)
    assert session.is_latest(tmp_path, search), "a preview claim should not supersede a search claim"
    assert session.is_latest(tmp_path, preview, session.PREVIEW), "a preview claim should be the latest on its channel"
    assert session.latest_query(tmp_path) == "glow", "latest_query should ignore preview claims"


def test_latest_returns_the_newest_value_on_a_channel(tmp_path):
    assert session.latest(tmp_path, session.PREVIEW) == "", "latest should be blank before any claim"
    session.claim(tmp_path, "Glowfish", session.PREVIEW)
    session.claim(tmp_path, "Joppa", session.PREVIEW)
    assert session.latest(tmp_path, session.PREVIEW) == "Joppa", "latest should return the newest value claimed on the channel"
