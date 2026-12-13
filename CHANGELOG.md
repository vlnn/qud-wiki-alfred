# Changelog

## 1.6.0

- Several wikis side by side: the configuration has six rows, each with a keyword and an API endpoint. Every wiki keeps its own index, cached pages and place.
- An endpoint may be given as the wiki's plain address when `api.php` sits at its root.
- The single *Keyword* and *Wiki API endpoint* settings are replaced by the first row; re-enter them there if you had changed them.

## 1.5.0

- Any MediaWiki can be read by changing the API endpoint: the wiki's name, address and article path are read from the wiki, so pictures, links and browser addresses follow it. Before, pictures and links broke on wikis other than the Caves of Qud wiki.
- Each endpoint has its own index, cached pages and place.

## 1.4.0

- Matching pages appear in Alfred's bar as you type after the keyword. `↩` opens the window with the picked page selected, `⌘↩` opens it in the browser and `⇧` previews it with Quick Look.

## 1.3.0

- The window grows by up to 30% when that is enough to show the whole article, and returns to its base height for longer ones.
- Pictures are scaled to thumbnail size before they load, so the page does not shift.
- The version lives in `pyproject.toml` only; continuous integration builds and releases the workflow on every merge to `main`.

## 1.2.0

- `↩` walks into a page: the list becomes the page and the pages it links to.
- `→` walks into a link or steps to the next page of the list it came from; `←` goes back with the typed text and selection restored.
- Typing inside a page narrows its links first, then the rest of the wiki.
- Wiki links clicked in the pane open in the pane.
- Closing keeps the place; `qud` alone reopens it.

## 1.1.0

- The pane shows the article body only: no site styling, menus, navigation boxes or backgrounds, and small pictures.

## 1.0.0

- Fuzzy search over page titles with a preview pane.
