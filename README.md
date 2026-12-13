# Caves of Qud Wiki for Alfred

An [Alfred 6](https://www.alfredapp.com/) workflow that fuzzy-searches the
[Caves of Qud wiki](https://wiki.cavesofqud.com/wiki/Caves_of_Qud_Wiki) and lets you read
and walk through its pages without leaving Alfred.

This is an unofficial tool. It is not affiliated with Freehold Games or the wiki, and all
page content belongs to the wiki and its contributors under the wiki's own licence.

## What it does

- **Fuzzy search over page titles.** `snpjw` finds *Snapjaw*, `cls` finds *Carbide long sword*,
  and words match in any order. Redirects are searched too.
- **Live results in Alfred's bar.** Matches appear while you type, before the window opens.
- **Reads pages in place.** The pane beside the list shows the article body only: text, tables
  and thumbnail-sized pictures, without the wiki's styling, menus or navigation boxes.
- **Walks links.** Enter a page and the list becomes that page and the pages it links to, so
  you can keep following links from the keyboard.
- **Fits short articles.** When an article would fit with the window up to 30% taller, the
  window grows to show it whole, and shrinks back for longer ones.
- **Keeps your place.** Close Alfred and `qud` reopens where you were.
- **Reads other wikis too.** Give any MediaWiki site its own keyword; each one keeps its own
  index and place.

## Requirements

- Alfred 6 with the Powerpack (the window is an Alfred UI bundle, new in Alfred 6).
- Python 3.9 or newer. macOS provides one with the Xcode Command Line Tools
  (`xcode-select --install`); a Homebrew Python works as well.

## Install

Download `Caves-of-Qud-Wiki.alfredworkflow` from the latest release of this repository and
double-click it. Alfred shows its import dialog, where you can change the keyword.

To build it yourself, see [Development](#development).

## Use

### In Alfred's bar

Type `qud` and a few letters. Matching pages appear as you type, best match first.

| Key | What it does |
|---|---|
| `↩` | Open the reading window on your search, with this page selected and shown. |
| `⌘↩` | Open the page in your browser. |
| `⇧` | Preview the page with Quick Look. |
| `⇥` | Complete the page's title. |

`qud` alone, then `↩`, reopens the window where you left it.

### In the reading window

| Key | What it does |
|---|---|
| `↑` `↓` | Move through the list. The pane shows the selected page. |
| `↩` | Walk into the selected page. The list becomes the page (`here`) and the pages it links to (`link`). |
| `→` | On a link, walk in like `↩`. On the page itself, step to the next page of the list you picked it from. |
| `←` | Go back to that list, with its typed text and selection restored. |
| `⌘↩` | Open the selected page in your browser. |
| `⌥↩` | Copy the selected page's link. |
| `⌘R` | Rebuild the page index and forget cached pages. |

- **Typing inside a page** narrows its links first; matches from the rest of the wiki follow,
  marked `elsewhere`.
- **Clicking a wiki link in the pane** walks into that page too. Links to other sites open in
  your browser.
- **The trail** under the search field shows the path you walked, for example
  `All pages › Snapjaw scavenger › Joppa`.
- **A filtered list is also a reading path.** Search, walk into the first match, and `→` reads
  the matches one after another.
- **Closing keeps your place.** `qud` alone reopens it; picking a page from Alfred's bar starts
  a fresh search.

Because `←` and `→` navigate, they do not move the cursor in the search field.

## Configure

Open the workflow in Alfred's preferences and choose *Configure Workflow*.

| Setting | Default | Meaning |
|---|---|---|
| Wiki 1: keyword | `qud` | Typed into Alfred to search the first wiki. |
| Wiki 1: API endpoint | `https://wiki.cavesofqud.com/api.php` | That wiki's MediaWiki `api.php`. |
| Wiki 2 … 6: keyword, API endpoint | empty | More wikis, one keyword each. See [More wikis](#more-wikis). |
| Refresh index after (days) | `7` | Age at which a title index is refreshed in the background. `0` never refreshes on its own. |

### More wikis

The workflow is not tied to the Caves of Qud wiki: it reads any MediaWiki site, and several
side by side. To add one, fill in the next empty *Wiki* row with a keyword and the wiki's API
endpoint, for example:

| Keyword | API endpoint |
|---|---|
| `qud` | `https://wiki.cavesofqud.com/api.php` |
| `bal` | `https://balatrowiki.org/api.php` |

After that `qud …` searches one wiki and `bal …` the other.

- **The endpoint** is the wiki's `api.php`. The wiki's plain address (`https://balatrowiki.org`)
  works too when `api.php` sits at its root. Everything else, including the wiki's name, its
  address and its page paths (`/wiki/Title`, `/w/Title`, …), is read from the wiki itself.
- **Each wiki is separate.** It has its own title index, cached pages and remembered place, so
  `qud` alone and `bal` alone each reopen where you left that wiki.
- **Rows with an empty keyword are unused.** A keyword without an endpoint shows a reminder
  instead of results.
- **Size.** It suits wikis of up to some tens of thousands of pages, because the whole title
  list is downloaded. It is not meant for Wikipedia-sized sites.
- **Access.** The wiki must allow anonymous API reads.
- **More than six wikis?** Raise `WIKI_SLOTS` in `build.py` and rebuild.

## What it sends over the network

The workflow talks only to the wikis you configured, through `/usr/bin/curl`:

- **Title index:** one `meta=siteinfo` request and a few `list=allpages` requests the first time
  a wiki's window opens, then again when the index
  is older than the configured number of days or when you press `⌘R`.
- **Pages:** one `action=parse` request the first time a page is shown. The cleaned page is
  cached until the index is next rebuilt.
- **Pictures:** loaded by the pane straight from the wiki.
- **Two kinds of empty request:** clicking a link in the pane, and measuring a page the first
  time it is shown, each load an API address that returns nothing. That is how the pane tells
  the workflow what happened. See [docs/architecture.md](docs/architecture.md).

Nothing is sent anywhere else, and nothing about you is stored outside Alfred's cache folder
for this workflow.

## Troubleshooting

- **"Python 3 is missing"** in the list: run `xcode-select --install` or `brew install python`,
  then reopen the workflow.
- **"Couldn't build the page index"**: the list shows curl's error. Check the connection and
  the API endpoint setting, then press `⌘R`.
- **A page shows leftover clutter** (a block the wiki normally hides): add its CSS class to
  `DROPPED_CLASSES` in `workflow/qud.alfredui/lib/qudwiki/reader.py`.
- **The pane stays blank after clicking a link**: press `↑` or `↓` to redraw it, and please
  open an issue; link clicks rely on the pane reporting its address to the workflow.
- **To see what the window is doing**, set `"log": {"level": "all", "internal": true}` in
  `workflow/qud.alfredui/ui.json` and open Alfred's workflow debugger.
- **"This keyword has no API endpoint yet"**: fill in the endpoint next to that keyword in the
  workflow's configuration.
- **Pictures or links break after changing an endpoint**: press `⌘R`. The wiki's address and
  page paths are read when its index is built.
- **To start over**, delete the workflow's cache folder; it is rebuilt on the next launch.

## Development

The project uses [uv](https://docs.astral.sh/uv/) and pytest. The code that ships inside the
workflow uses the Python standard library only and runs on Python 3.9; the build script needs
Python 3.11 or newer.

```sh
uv run pytest                      # all tests
uv run --python 3.9 pytest         # the shipped code on the Python macOS provides
uv run python build.py             # writes workflow/info.plist and dist/Caves-of-Qud-Wiki.alfredworkflow
```

Layout:

| Path | What it is |
|---|---|
| `workflow/qud.alfredui/ui.json`, `actions/` | The window and its shared actions. |
| `workflow/qud.alfredui/scripts/qud` | Launcher that finds Python 3 and runs `lib/run.py`. |
| `workflow/qud.alfredui/lib/qudwiki/` | The commands behind every key. See [docs/architecture.md](docs/architecture.md). |
| `build.py` | Generates `info.plist` and zips the workflow. |
| `tests/` | Unit tests, plus contract tests that keep `ui.json`, the scripts and the manifest in step. |

To try a change in Alfred, run `build.py` and import the built file; it replaces the installed
copy because the bundle id is the same.

### Continuous integration and releases

`.github/workflows/build.yml` runs on every pull request and every push to `main`:

1. The tests run on Python 3.9 and 3.13.
2. The workflow is built and its Alfred UI bundle is checked with the checker from
   [Hemmingsson/alfred-ui-skill](https://github.com/Hemmingsson/alfred-ui-skill), pinned to one commit.
3. The built file is kept as a run artifact.
4. On pushes to `main` only, the file is attached to the GitHub release named after the
   version in `pyproject.toml` (`v1.6.0`, say). The release is created if it does not exist;
   otherwise its file is replaced.

So merging to `main` always refreshes the downloadable build, and bumping `version` in
`pyproject.toml` (and adding a `CHANGELOG.md` entry) cuts a new release.

## Credits

- The Caves of Qud wiki and its contributors, for the content.
- [Hemmingsson/alfred-ui-skill](https://github.com/Hemmingsson/alfred-ui-skill) (MIT), for the
  Alfred UI reference and checker used while building and in CI.

## Licence

MIT. See [LICENSE](LICENSE).
