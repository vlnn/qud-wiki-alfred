# Architecture

The workflow has one Script Filter per configurable wiki (six by default), an Alfred UI object
and an Open URL object. Script Filter *n* uses the keyword in `keyword_n` and lists matching
pages of the wiki at `api_n` as you type; a row with an empty keyword is never triggered.
`↩` on a result passes the typed text to the Alfred UI object, which opens
`workflow/qud.alfredui`, together with two workflow variables: `picked`, the chosen title, and
`wiki_api`, the endpoint of the wiki the row came from. `⌘↩` passes the page address to the
Open URL object instead.

`build.py` generates these objects and the matching configuration rows from `WIKI_SLOTS`.
Alfred has no way to create keywords from a list at run time, which is why the number of rows
is fixed at build time.

The Script Filter and the window run the same launcher, so both rank pages with the same code:
`scripts/qud filter <text> <endpoint>` prints Script Filter rows, and every other command
prints an action for the window. The window learns which wiki to read from `wiki_api`.

## The loop

Alfred UI components fire events, events run actions, and a script action's standard output
is applied as one JSON action. Every script action in this workflow runs the same launcher,
`scripts/qud <command> [argument]`, in the background. The launcher finds a Python 3 and runs
`lib/run.py`, which dispatches to a function in `lib/qudwiki/cli.py`. A command prints one
JSON action or nothing, and always exits 0; errors are shown in the window instead.

| Window event | Command | What it prints |
|---|---|---|
| Window opened | `launch <query> <picked>` | The list: a fresh search with the picked row selected, or the place you left. Builds the title index on first run. |
| Window opened | `resume <query> <picked>` | The page for the selected row. |
| Search text changed | `search <text>` | The list for that text. |
| Typing paused | `settle <text>` | The page for the first row. |
| `↩` in the search field, double-click on a row | `open <title>` | A walk into the page: list, trail, cleared search text, page. |
| `→` | `forward <title>` | The same, or a step to the next sibling when pressed on the page itself. |
| `←` | `back` | The previous list with its text and selection. |
| List selection changed | `preview <title>` | The page for that row. |
| Pane address changed | `follow <address>` | A walk into the clicked link. |
| Probe address changed | `measure <address>` | A window resize. |
| `⌘R` | `refresh` | The list, from a rebuilt index. |
| (started by `launch`) | `refresh-quietly` | Nothing; it rebuilds a stale index in the background. |

`tests/test_bundle.py` fails if `ui.json` calls a command that does not exist, if a command
is not wired to the window, or if a script updates a component id the window lacks.

## Modules

| Module | Responsibility |
|---|---|
| `fuzzy` | Scores a query against titles: subsequence matching with bonuses for word starts and consecutive letters, free jumps to later word starts so initials rank well. |
| `wiki` | The MediaWiki API (`siteinfo`, `allpages`, `parse`) through curl, and the two special addresses described below. |
| `sites` | What is known about the wiki being read: its name, address and article path, and from those its page URLs and which links count as its own pages. |
| `pages` | The title index and its cache file. |
| `reader` | Turns a page's HTML into plain content and collects its wiki links. |
| `rendered` | Caches cleaned pages and their measured heights. |
| `trail` | The path walked: each step is a page and the text typed in the list it was picked from. |
| `places` | What a list shows: a search at the root; inside a page, the page, its links and matches elsewhere. |
| `layout` | The window height rule and what is known about the pane's size. |
| `session` | The latest-wins guard. |
| `actions` | Builds the JSON actions. |
| `bar` | Builds the Script Filter rows for Alfred's bar. |
| `cli` | The commands. |

## Three mechanisms worth knowing

### Latest wins

Script actions run in the background, so results can arrive out of order: the search for `s`
may finish after the search for `sn`. Each `search` and each page request therefore claims a
token in a small file before working and checks it before printing. If a newer request has
claimed the file meanwhile, the older one prints nothing. Searches and pages use separate
channels (`session.json` and `preview.json`); the values stored with the tokens double as the
remembered search text and selected row.

### Links that lead back into the pane

The pane is a web view fed with HTML text, and the only thing it reports to the workflow is a
change of its address. Wiki links in a cleaned page are therefore rewritten to
`api.php?action=query&format=none&titles=<Title>`. That address returns an empty answer, so a
click shows a blank page for a moment instead of the full wiki page, the web view reports the
new address, and `follow` reads the title from it and prints the walk. `follow` only accepts
titles the page in the pane really links to, so a stale address can never start a walk. Links
to other sites are left alone and open in the browser (the pane sends out every address that
lacks `format=none`, whatever the wiki's host); file, category and missing-page links
become plain text.

### Measuring a page without disturbing it

To grow the window only when an article will then fit, the workflow has to know how tall the
article is at the pane's width. The first time a page is shown, the same document plus a small
script is also loaded into a second, invisible web view of the same size (`probe`). The script
waits for the pictures, measures the body, and sends the probe to
`api.php?action=query&format=none&measured=<Title>&width=…&pane=…&body=…`. `measure` reads the
numbers, stores the article height for that pane width, works out how tall the pane is at the
window's base height, and resizes the window if the page is still the one shown. Later views
of the page resize at once, with no probe.

The rule is in `layout.window_height_for`: the base height is 580 points; if the article needs
no more than 30% on top of that, the window takes exactly what it needs; otherwise it stays at,
or returns to, the base height. Nothing visible depends on the probe, so if its report never
arrives the window simply keeps its height.

## What the reader removes

`reader.digest` walks the HTML once and keeps a small set of structural tags without their
attributes. It drops scripts, styles, forms and media; elements hidden with inline
`display:none`; section edit links, the contents box, navigation boxes and collapse toggles
(`DROPPED_CLASSES`). Pictures keep their source and get an explicit size no larger than
120 × 72. The document it produces carries a few lines of neutral CSS and nothing from the wiki.

## Cache files

All state lives in Alfred's cache folder for the workflow, in one folder per API endpoint
(`wikis/<host>-<hash>/`), so several wikis never mix.

| File | Content |
|---|---|
| `pages.json` | The title index, when it was fetched, and the site information the wiki reported. |
| `session.json`, `preview.json` | Latest-wins tokens with the current search text and selected row. |
| `trail.json` | The path walked. |
| `layout.json` | The window height last set and the measured pane size. |
| `rendered/<hash>.json`, `.size` | A cleaned page with its links, and its measured height. Cleared when the index is rebuilt. |
| `pycache/` (shared) | Compiled Python modules. |

## Testing

- Unit tests cover each module; network and process calls are replaced with pytest-mock.
- `tests/test_cli.py` drives the commands the way the window does and checks the JSON they print.
- `tests/test_bundle.py` and `tests/test_build.py` are contract tests between `ui.json`, the
  commands and the generated manifest.
- The window's look and the events Alfred fires cannot be tested outside Alfred; changes to
  `ui.json` need a look in the app.
