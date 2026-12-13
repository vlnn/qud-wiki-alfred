from __future__ import annotations

import json
import subprocess
from typing import Iterator, List, NamedTuple, Optional
from urllib.parse import parse_qs, urlencode

from qudwiki import sites
from qudwiki.pages import Page
from qudwiki.sites import Site

DEFAULT_API = "https://wiki.cavesofqud.com/api.php"
USER_AGENT = "WikiReaderAlfredWorkflow/1.5 (Alfred 6 workflow; local title index)"
CURL = "/usr/bin/curl"
TIMEOUT_SECONDS = "30"
MAIN_NAMESPACE = "0"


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


def site_info_url(api_url: str) -> str:
    parameters = {"action": "query", "format": "json", "formatversion": "2", "meta": "siteinfo", "siprop": "general"}
    return f"{api_url}?{urlencode(parameters)}"


def site_info(api_url: str) -> Site:
    general = fetch_json(site_info_url(api_url)).get("query", {}).get("general", {})
    return sites.described(api_url, general)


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
