from __future__ import annotations

from typing import NamedTuple, Optional
from urllib.parse import quote, unquote, urlsplit

TITLE_SLOT = "$1"
USUAL_ARTICLE_PATH = "/wiki/$1"
UNESCAPED_IN_TITLES = "/:(),!*"
OTHER_NAMESPACES = frozenset("file image media category special template user talk help mediawiki module".split())


class Site(NamedTuple):
    name: str
    server: str
    article_path: str


QUD = Site("Caves of Qud Wiki", "https://wiki.cavesofqud.com", USUAL_ARTICLE_PATH)


def root(site: Site) -> str:
    return f"{site.server}/"


def page_url(site: Site, title: str) -> str:
    encoded = quote(title.replace(" ", "_"), safe=UNESCAPED_IN_TITLES)
    return site.server + site.article_path.replace(TITLE_SLOT, encoded)


def article_prefix(site: Site) -> str:
    return site.article_path.split(TITLE_SLOT)[0]


def without_scheme(server: str) -> str:
    return server.split(":", 1)[1]


def is_on_wiki(site: Site, href: str) -> bool:
    return href.startswith((root(site), without_scheme(root(site))))


def is_external(site: Site, href: str) -> bool:
    return href.startswith(("http://", "https://", "//")) and not is_on_wiki(site, href)


def local_path(site: Site, href: str) -> str:
    for address in (site.server, without_scheme(site.server)):
        if href.startswith(f"{address}/"):
            href = href[len(address):]
    return href.split("#", 1)[0]


def in_other_namespace(title: str) -> bool:
    prefix, colon, _ = title.partition(":")
    namespace = prefix.casefold()
    return bool(colon) and (namespace in OTHER_NAMESPACES or namespace.endswith(" talk"))


def linked_title(site: Site, href: str) -> Optional[str]:
    path, prefix = local_path(site, href), article_prefix(site)
    encoded = path[len(prefix):]
    if not path.startswith(prefix) or "?" in encoded or "&" in encoded:
        return None
    title = unquote(encoded).replace("_", " ").strip()
    return title if title and not in_other_namespace(title) else None


def origin(api_url: str) -> str:
    parts = urlsplit(api_url)
    return f"{parts.scheme}://{parts.netloc}"


def assumed(api_url: str) -> Site:
    return Site(urlsplit(api_url).netloc, origin(api_url), USUAL_ARTICLE_PATH)


def absolute_server(api_url: str, server: str) -> str:
    if server.startswith("//"):
        return f"{urlsplit(api_url).scheme}:{server}"
    return server.rstrip("/") or origin(api_url)


def described(api_url: str, general: dict) -> Site:
    usual = assumed(api_url)
    return Site(
        general.get("sitename") or usual.name,
        absolute_server(api_url, general.get("server") or ""),
        general.get("articlepath") or usual.article_path,
    )


def api_endpoint(address: str) -> str:
    trimmed = address.strip()
    if not trimmed or trimmed.endswith(".php"):
        return trimmed
    return f"{trimmed.rstrip('/')}/api.php"
