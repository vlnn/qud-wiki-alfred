# Changelog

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
