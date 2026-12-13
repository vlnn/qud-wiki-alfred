import pytest

from qudwiki import reader, sites, wiki
from qudwiki.sites import Site

BALATRO = Site("Balatro Wiki", "https://balatrowiki.org", "/w/$1")


def hop(title):
    return f"hop:{title}"


def body_of(html):
    return reader.digest(html, hop, sites.QUD).body


@pytest.mark.parametrize(
    "html, expected, reason",
    [
        ('<p class="lead" style="color:red" id="x">Hi</p>', "<p>Hi</p>", "attributes should be stripped"),
        ("<p>a</p><style>p{color:red}</style><script>alert(1)</script><p>b</p>", "<p>a</p><p>b</p>", "style and script blocks should vanish with their content"),
        ('<h2>Lore<span class="mw-editsection">[edit]</span></h2>', "<h2>Lore</h2>", "section edit links should be dropped"),
        ('<div id="toc" class="toc"><ul><li>1 Lore</li></ul></div><p>x</p>', "<p>x</p>", "the table of contents should be dropped"),
        ('<table class="navbox wide"><tr><td>Creatures</td></tr></table><p>x</p>', "<p>x</p>", "navigation boxes should be dropped"),
        ('<span class="mw-customtoggle-stats">toggle detailed stats</span><p>x</p>', "<p>x</p>", "collapse toggles should be dropped"),
        ('<div style="display: none"><div>a</div>b</div>c', "c", "hidden elements should be dropped with everything nested in them"),
        ('<div class="navbox"><img src="x.png"><br>gone</div><p>kept</p>', "<p>kept</p>", "void tags inside a dropped element should not unbalance it"),
        ('<font color="red"><center>x</center></font>', "x", "presentational tags should be unwrapped"),
        ("<p>a<!-- note -->b</p>", "<p>ab</p>", "comments should be dropped"),
        ("<p>a &lt; b &amp; c</p>", "<p>a &lt; b &amp; c</p>", "text should stay escaped"),
        ('<td colspan="2" style="background:#000" class="c">x</td>', '<td colspan="2">x</td>', "cells should keep only their spans"),
        ("<p>a<br/>b</p>", "<p>a<br>b</p>", "line breaks should survive"),
    ],
)
def test_digest_reduces_markup_to_plain_content(html, expected, reason):
    assert body_of(html) == expected, reason


@pytest.mark.parametrize(
    "html, expected, reason",
    [
        (
            '<img alt="tile" src="/images/a.png" width="160" height="240" srcset="/images/b.png 2x" class="thumbimage">',
            '<img src="/images/a.png" alt="tile" width="48" height="72">',
            "images should lose srcset and classes and be scaled down to thumbnail size",
        ),
        (
            '<img src="data:image/gif;base64,R0" data-src="/images/a.png" class="lazyload">',
            '<img src="/images/a.png">',
            "lazy-loaded images should use their real source",
        ),
    ],
)
def test_digest_keeps_bare_images(html, expected, reason):
    assert body_of(html) == expected, reason


@pytest.mark.parametrize(
    "html, expected, reason",
    [
        ('<a href="/wiki/Joppa" title="Joppa" class="mw-redirect">Joppa</a>', '<a href="hop:Joppa">Joppa</a>', "a wiki link should point at the in-pane hop"),
        ('<a href="/wiki/Six_Day_Stilt#History">Stilt</a>', '<a href="hop:Six Day Stilt">Stilt</a>', "underscores and section anchors should be resolved to the page title"),
        ('<a href="https://wiki.cavesofqud.com/wiki/Ptoh%27s_star">star</a>', '<a href="hop:Ptoh&#x27;s star">star</a>', "absolute links to the wiki should count as wiki links"),
        ('<a href="/wiki/File:Snapjaw.png" class="image"><img src="/images/s.png"></a>', '<img src="/images/s.png">', "file page links should be unwrapped"),
        ('<a href="/wiki/Category:Creatures">Creatures</a>', "Creatures", "category links should be unwrapped"),
        ('<a href="/index.php?title=Qudzu&amp;action=edit&amp;redlink=1" class="new">qudzu</a>', "qudzu", "links to missing pages should be unwrapped"),
        ('<a href="#Inventory">Inventory</a>', "Inventory", "same-page anchors should be unwrapped"),
        ('<a class="mw-selflink selflink">Snapjaw</a>', "Snapjaw", "self links should be unwrapped"),
        ('<a href="https://store.steampowered.com/app/333640/" class="external">Steam</a>', '<a href="https://store.steampowered.com/app/333640/">Steam</a>', "links to other sites should be kept"),
    ],
)
def test_digest_routes_links(html, expected, reason):
    assert body_of(html) == expected, reason


def test_digest_lists_wiki_links_once_in_reading_order():
    html = (
        '<p><a href="/wiki/Joppa">Joppa</a>, <a href="/wiki/Glowfish">glowfish</a>, <a href="/wiki/Joppa">Joppa again</a>,'
        ' <a href="/wiki/File:X.png">file</a>, <a href="https://example.com/">site</a></p>'
        '<div class="navbox"><a href="/wiki/Snapjaw">Snapjaw</a></div>'
    )
    assert reader.digest(html, hop, sites.QUD).links == ("Joppa", "Glowfish"), "links should be unique wiki pages in reading order, ignoring dropped boxes"


def test_document_wraps_body_without_site_styling():
    page = reader.document("Bey Lah & co", "<p>Hidden village.</p>", sites.QUD)
    assert "<h1>Bey Lah &amp; co</h1>" in page, "document should head the page with its escaped title"
    assert "<p>Hidden village.</p>" in page, "document should include the cleaned body"
    assert '<base href="https://wiki.cavesofqud.com/">' in page, "document should resolve relative picture addresses against the wiki"
    assert "<link" not in page and "<script" not in page, "document should not load stylesheets or scripts"
    assert "max-height" in page, "document should cap picture size"


def test_reading_of_combines_document_and_links():
    article = wiki.Article("Snapjaw", '<p class="x">Near <a href="/wiki/Joppa">Joppa</a>.</p>')
    reading = reader.reading_of(article, hop, sites.QUD)
    assert reading.links == ("Joppa",), "reading_of should list the page's wiki links"
    assert "<h1>Snapjaw</h1>" in reading.document, "reading_of should title the document"
    assert '<p>Near <a href="hop:Joppa">Joppa</a>.</p>' in reading.document, "reading_of should include the cleaned body"


def test_failure_explains_what_went_wrong():
    page = reader.failure("Glowfish", "timed out <30s>", sites.QUD)
    assert "Glowfish" in page, "failure should name the page"
    assert "timed out &lt;30s&gt;" in page, "failure should show the escaped reason"


@pytest.mark.parametrize(
    "width, height, expected",
    [
        ("160", "240", (48, 72)),
        ("16", "24", (16, 24)),
        ("400", "100", (120, 30)),
        ("1200", "1200", (72, 72)),
        ("3", "900", (1, 72)),
        ("", "240", None),
        ("wide", "240", None),
        ("0", "0", None),
    ],
)
def test_thumbnail_size_fits_pictures_into_the_limit(width, height, expected):
    assert reader.thumbnail_size(width, height) == expected, f"a {width}×{height} picture should be shown at {expected}"


def test_measuring_adds_a_report_script_to_the_document():
    page = reader.measuring(reader.document("Bey Lah </script>", "<p>x</p>", sites.QUD), "https://wiki.example/api.php?format=none", "Bey Lah </script>")
    assert page.count("<script>") == 1, "measuring should add exactly one script"
    assert page.endswith("</script></body></html>"), "the script should come last in the body"
    assert "https://wiki.example/api.php?format=none" in page, "the script should report to the given address"
    assert "</script>" not in page.split("<script>")[1].rsplit("</script>", 1)[0], "the title should not be able to close the script early"
    assert "<p>x</p>" in page, "measuring should keep the document content"


def test_document_resolves_pictures_against_the_site_it_came_from():
    page = reader.document("Joker", '<img src="/images/Joker.png">', BALATRO)
    assert '<base href="https://balatrowiki.org/">' in page, "relative picture addresses should resolve against the wiki the page came from"
    assert "cavesofqud" not in page, "a page from another wiki should not mention the Qud wiki"


def test_digest_follows_the_sites_article_path():
    html = '<p><a href="/w/Jokers">Jokers</a>, <a href="/w/File:Joker.png">file</a>, <a href="/wiki/Old">old</a>, <a href="https://wiki.cavesofqud.com/wiki/Joppa">Qud</a></p>'
    digested = reader.digest(html, hop, BALATRO)
    assert digested.links == ("Jokers",), "only links under the site's own article path should count as wiki links"
    assert '<a href="hop:Jokers">Jokers</a>' in digested.body, "the site's article links should become hop links"
    assert '<a href="https://wiki.cavesofqud.com/wiki/Joppa">Qud</a>' in digested.body, "links to another wiki should stay external"
