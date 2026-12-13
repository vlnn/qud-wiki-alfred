from __future__ import annotations

import json
import subprocess
from typing import Iterator, List, NamedTuple, Optional
from urllib.parse import parse_qs, quote, unquote, urlencode

from qudwiki.pages import Page

SITE_ROOT = "https://wiki.cavesofqud.com/"
ARTICLE_ROOT = SITE_ROOT + "wiki/"
DEFAULT_API = "https://wiki.cavesofqud.com/api.php"
USER_AGENT = "QudWikiAlfredWorkflow/1.0 (Alfred 6 workflow; local title index)"
CURL = "/usr/bin/curl"
TIMEOUT_SECONDS = "30"
UNESCAPED_IN_TITLES = "/:(),!*"
MAIN_NAMESPACE = "0"
ARTICLE_PATH = "/wiki/"
OTHER_NAMESPACES = frozenset("file image media category special template user talk help mediawiki module".split())


class WikiUnreachable(Exception):
    pass


class Article(NamedTuple):
    title: str
    html: str


class Measurement(NamedTuple):
    title: str
    width: int
    pane_height: int
    body_height: int


def page_url(title: str) -> str:
    return ARTICLE_ROOT + quote(title.replace(" ", "_"), safe=UNESCAPED_IN_TITLES)


def curl_command(url: str) -> List[str]:
    return [
        CURL, "--fail", "--silent", "--show-error", "--location", "--compressed",
        "--max-time", TIMEOUT_SECONDS, "--user-agent", USER_AGENT, url,
    ]


def download(url: str) -> str:
    try:
        result = subprocess.run(curl_command(url), capture_output=True, text=True, encoding="utf-8")
    except OSError as error:
        raise WikiUnreachable(str(error)) from error
    if result.returncode != 0:
        raise WikiUnreachable(result.stderr.strip() or f"curl exited with {result.returncode}")
    return result.stdout


def decoded(body: str) -> dict:
    try:
        payload = json.loads(body)
    except ValueError as error:
        raise WikiUnreachable("the wiki API did not answer with JSON") from error
    if not isinstance(payload, dict):
        raise WikiUnreachable("the wiki API answered with unexpected JSON")
    return payload


def fetch_json(url: str) -> dict:
    payload = decoded(download(url))
    if "error" in payload:
        raise WikiUnreachable(f"wiki API error: {payload['error'].get('info', payload['error'])}")
    return payload


def all_pages_url(api_url: str, redirect_filter: str, continuation: dict) -> str:
    parameters = {
        "action": "query",
        "format": "json",
        "list": "allpages",
        "apnamespace": MAIN_NAMESPACE,
        "apfilterredir": redirect_filter,
        "aplimit": "max",
        **continuation,
    }
    return f"{api_url}?{urlencode(parameters)}"


def titles(api_url: str, redirect_filter: str) -> Iterator[str]:
    continuation: dict = {}
    while continuation is not None:
        payload = fetch_json(all_pages_url(api_url, redirect_filter, continuation))
        yield from (entry["title"] for entry in payload.get("query", {}).get("allpages", []))
        continuation = payload.get("continue")


def all_pages(api_url: str) -> List[Page]:
    articles = [Page(title) for title in titles(api_url, "nonredirects")]
    redirects = [Page(title, is_redirect=True) for title in titles(api_url, "redirects")]
    return articles + redirects


def article_url(api_url: str, title: str) -> str:
    parameters = {
        "action": "parse",
        "format": "json",
        "formatversion": "2",
        "page": title,
        "prop": "text",
        "redirects": "1",
        "disableeditsection": "1",
        "disabletoc": "1",
        "disablelimitreport": "1",
    }
    return f"{api_url}?{urlencode(parameters)}"


def rendered_text(parsed: dict) -> str:
    text = parsed["text"]
    return text["*"] if isinstance(text, dict) else text


def article(api_url: str, title: str) -> Article:
    parsed = fetch_json(article_url(api_url, title)).get("parse")
    if not parsed or "text" not in parsed:
        raise WikiUnreachable("the wiki API returned no page content")
    return Article(parsed.get("title", title), rendered_text(parsed))


def hop_url(api_url: str, title: str) -> str:
    return f"{api_url}?{urlencode({'action': 'query', 'format': 'none', 'titles': title})}"


def hop_title(api_url: str, url: str) -> Optional[str]:
    endpoint, _, query = url.partition("?")
    fields = parse_qs(query)
    if endpoint != api_url or fields.get("format") != ["none"]:
        return None
    return (fields.get("titles") or [None])[0]


def is_on_wiki(href: str) -> bool:
    return href.startswith((SITE_ROOT, SITE_ROOT.split(":", 1)[1]))


def is_external(href: str) -> bool:
    return href.startswith(("http://", "https://", "//")) and not is_on_wiki(href)


def local_path(href: str) -> str:
    path = href[len(SITE_ROOT) - 1:] if href.startswith(SITE_ROOT) else href
    return path.split("#", 1)[0]


def in_other_namespace(title: str) -> bool:
    prefix, colon, _ = title.partition(":")
    namespace = prefix.casefold()
    return bool(colon) and (namespace in OTHER_NAMESPACES or namespace.endswith(" talk"))


def linked_title(href: str) -> Optional[str]:
    path = local_path(href)
    if not path.startswith(ARTICLE_PATH) or "?" in path:
        return None
    title = unquote(path[len(ARTICLE_PATH):]).replace("_", " ").strip()
    return title if title and not in_other_namespace(title) else None


def measuring_base(api_url: str) -> str:
    return f"{api_url}?{urlencode({'action': 'query', 'format': 'none'})}"


def whole_number(text: str) -> int:
    return int(text) if text.isdigit() else 0


def measurement(api_url: str, url: str) -> Optional[Measurement]:
    endpoint, _, query = url.partition("?")
    fields = {name: values[0] for name, values in parse_qs(query).items()}
    sizes = [whole_number(fields.get(name, "")) for name in ("width", "pane", "body")]
    reported = endpoint == api_url and fields.get("format") == "none" and fields.get("measured")
    return Measurement(fields["measured"], *sizes) if reported and all(sizes) else None
