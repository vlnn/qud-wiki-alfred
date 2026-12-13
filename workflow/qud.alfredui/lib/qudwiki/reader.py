from __future__ import annotations

import json
import re
from html import escape
from html.parser import HTMLParser
from typing import Callable, Dict, Iterator, List, NamedTuple, Optional, Tuple

from qudwiki import sites, wiki
from qudwiki.sites import Site

Attributes = List[Tuple[str, Optional[str]]]
HrefFor = Callable[[str], str]


class Digest(NamedTuple):
    body: str
    links: Tuple[str, ...]


class Reading(NamedTuple):
    document: str
    links: Tuple[str, ...]

VOID_TAGS = frozenset("area base br col embed hr img input link meta param source track wbr".split())
DROPPED_TAGS = frozenset(
    "script style noscript link meta iframe form input button select textarea audio video object embed svg map".split()
)
KEPT_TAGS = frozenset(
    "p br hr h1 h2 h3 h4 h5 h6 ul ol li dl dt dd table thead tbody tfoot tr td th caption img "
    "b strong i em u s del ins sub sup small code pre kbd blockquote abbr div span figure figcaption".split()
)
KEPT_ATTRIBUTES = {"img": ("src", "alt", "width", "height"), "td": ("colspan", "rowspan"), "th": ("colspan", "rowspan")}
DROPPED_CLASSES = frozenset(
    "mw-editsection toc navbox noprint mw-empty-elt sortkey catlinks printfooter mw-jump-link mw-collapsible-toggle".split()
)
DROPPED_CLASS_PREFIXES = ("mw-customtoggle",)
DROPPED_IDS = frozenset({"toc"})
THUMBNAIL_WIDTH = 120
THUMBNAIL_HEIGHT = 72
MEASURING_TIMEOUT_MS = 2500
MEASURING_SCRIPT = (
    "(function(){{var sent=false;function report(){{if(sent)return;sent=true;"
    "var body=Math.ceil(document.body.getBoundingClientRect().height);"
    "location.replace({base}+'&measured='+encodeURIComponent({title})+'&width='+window.innerWidth"
    "+'&pane='+window.innerHeight+'&body='+body);}}"
    "window.addEventListener('load',report);setTimeout(report,{timeout});}})();"
)
HIDDEN_STYLE = re.compile(r"display\s*:\s*none|visibility\s*:\s*hidden", re.IGNORECASE)

STYLE = (
    ":root{color-scheme:light dark}"
    "body{font:13px/1.45 -apple-system,sans-serif;margin:0;padding:12px 14px;overflow-wrap:anywhere}"
    f"img{{max-width:{THUMBNAIL_WIDTH}px;max-height:{THUMBNAIL_HEIGHT}px;vertical-align:middle}}"
    "table{border-collapse:collapse;margin:8px 0}"
    "td,th{padding:2px 10px 2px 0;text-align:left;vertical-align:top}"
    "h1{font-size:18px}h2{font-size:15px}h3,h4,h5,h6{font-size:13px}"
)


def has_dropped_class(names: str) -> bool:
    return any(name in DROPPED_CLASSES or name.startswith(DROPPED_CLASS_PREFIXES) for name in names.split())


def is_dropped(tag: str, attributes: Dict[str, str]) -> bool:
    return (
        tag in DROPPED_TAGS
        or attributes.get("id") in DROPPED_IDS
        or has_dropped_class(attributes.get("class", ""))
        or bool(HIDDEN_STYLE.search(attributes.get("style", "")))
    )


def thumbnail_size(width: str, height: str) -> Optional[Tuple[int, int]]:
    if not (width.isdigit() and height.isdigit() and int(width) and int(height)):
        return None
    scale = min(1.0, THUMBNAIL_WIDTH / int(width), THUMBNAIL_HEIGHT / int(height))
    return max(1, round(int(width) * scale)), max(1, round(int(height) * scale))


def as_thumbnail(attributes: Dict[str, str]) -> Dict[str, str]:
    unsized = {name: value for name, value in attributes.items() if name not in ("width", "height")}
    source = {"src": attributes["data-src"]} if attributes.get("data-src") else {}
    size = thumbnail_size(attributes.get("width", ""), attributes.get("height", ""))
    sized = {"width": str(size[0]), "height": str(size[1])} if size else {}
    return {**unsized, **source, **sized}


def kept_attributes(tag: str, attributes: Dict[str, str]) -> Iterator[str]:
    for name in KEPT_ATTRIBUTES.get(tag, ()):
        if name in attributes:
            yield f' {name}="{escape(attributes[name], quote=True)}"'


def opening(tag: str, attributes: Dict[str, str]) -> str:
    shown = as_thumbnail(attributes) if tag == "img" else attributes
    return f"<{tag}{''.join(kept_attributes(tag, shown))}>"


class Cleaner(HTMLParser):
    def __init__(self, href_for: HrefFor, site: Site) -> None:
        super().__init__(convert_charrefs=True)
        self.href_for = href_for
        self.site = site
        self.pieces: List[str] = []
        self.links: Dict[str, None] = {}
        self.dropped_depth = 0
        self.anchor_is_open = False

    def anchor_target(self, href: str) -> str:
        title = sites.linked_title(self.site, href)
        if title:
            self.links[title] = None
            return self.href_for(title)
        return href if sites.is_external(self.site, href) else ""

    def open_anchor(self, href: str) -> None:
        target = self.anchor_target(href)
        self.anchor_is_open = bool(target)
        if target:
            self.pieces.append(f'<a href="{escape(target, quote=True)}">')

    def close_anchor(self) -> None:
        if self.anchor_is_open:
            self.pieces.append("</a>")
        self.anchor_is_open = False

    def handle_starttag(self, tag: str, attrs: Attributes) -> None:
        attributes = {name: value or "" for name, value in attrs}
        nests = tag not in VOID_TAGS
        if self.dropped_depth:
            self.dropped_depth += nests
        elif is_dropped(tag, attributes):
            self.dropped_depth = int(nests)
        elif tag == "a":
            self.open_anchor(attributes.get("href", ""))
        elif tag in KEPT_TAGS:
            self.pieces.append(opening(tag, attributes))

    def handle_endtag(self, tag: str) -> None:
        if tag in VOID_TAGS:
            return
        if self.dropped_depth:
            self.dropped_depth -= 1
        elif tag == "a":
            self.close_anchor()
        elif tag in KEPT_TAGS:
            self.pieces.append(f"</{tag}>")

    def handle_data(self, data: str) -> None:
        if not self.dropped_depth:
            self.pieces.append(escape(data, quote=False))


def digest(html: str, href_for: HrefFor, site: Site) -> Digest:
    cleaner = Cleaner(href_for, site)
    cleaner.feed(html)
    cleaner.close()
    return Digest("".join(cleaner.pieces), tuple(cleaner.links))


def document(title: str, body: str, site: Site) -> str:
    return (
        '<!doctype html><html><head><meta charset="utf-8">'
        f'<base href="{escape(sites.root(site), quote=True)}"><style>{STYLE}</style></head>'
        f"<body><h1>{escape(title, quote=False)}</h1>{body}</body></html>"
    )


def failure(title: str, reason: str, site: Site) -> str:
    return document(title, f"<p>Couldn’t load this page: {escape(reason, quote=False)}</p>", site)


def reading_of(article: wiki.Article, href_for: HrefFor, site: Site) -> Reading:
    digested = digest(article.html, href_for, site)
    return Reading(document(article.title, digested.body, site), digested.links)


def script_literal(text: str) -> str:
    return json.dumps(text).replace("</", "<\\/")


def measuring(document: str, report_base: str, title: str) -> str:
    script = MEASURING_SCRIPT.format(
        base=script_literal(report_base), title=script_literal(title), timeout=MEASURING_TIMEOUT_MS
    )
    content, closing, _ = document.rpartition("</body></html>")
    return f"{content}<script>{script}</script>{closing}"
