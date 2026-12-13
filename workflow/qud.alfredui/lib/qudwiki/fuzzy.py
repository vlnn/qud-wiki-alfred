from __future__ import annotations

import heapq
import re
from typing import Iterable, List, NamedTuple, Optional, Sequence

from qudwiki.pages import Page

MATCH = 16
CONSECUTIVE = 18
WORD_START = 10
TITLE_START = 6
GAP = 1
NO_MATCH = float("-inf")


class Hit(NamedTuple):
    score: float
    page: Page


def starts_word(text: str, position: int) -> bool:
    return text[position].isalnum() and (position == 0 or not text[position - 1].isalnum())


def position_bonus(text: str, position: int) -> int:
    word_bonus = WORD_START if starts_word(text, position) else 0
    return word_bonus + (TITLE_START if position == 0 else 0)


def first_letter_scores(letter: str, text: str) -> List[float]:
    return [
        MATCH + position_bonus(text, position) if char == letter else NO_MATCH
        for position, char in enumerate(text)
    ]


def next_letter_scores(letter: str, text: str, previous: Sequence[float]) -> List[float]:
    scores = [NO_MATCH] * len(text)
    best_nearby = best_anywhere = NO_MATCH
    for position in range(1, len(text)):
        best_nearby = max(previous[position - 1], best_nearby - GAP)
        best_anywhere = max(previous[position - 1], best_anywhere)
        if text[position] == letter:
            # Jumping to the start of a later word costs nothing, so initials ("cls") rank well.
            reached = best_anywhere if starts_word(text, position) else best_nearby
            adjacent = previous[position - 1] + CONSECUTIVE
            scores[position] = MATCH + position_bonus(text, position) + max(adjacent, reached)
    return scores


def token_score(token: str, text: str) -> Optional[float]:
    scores = first_letter_scores(token[0], text)
    for letter in token[1:]:
        scores = next_letter_scores(letter, text, scores)
    best = max(scores, default=NO_MATCH)
    return None if best == NO_MATCH else best


def subsequence_pattern(token: str) -> "re.Pattern[str]":
    return re.compile(".*?".join(map(re.escape, token)), re.DOTALL)


def title_score(tokens: Sequence[str], patterns: Sequence["re.Pattern[str]"], title: str) -> Optional[float]:
    text = title.casefold()
    if not all(pattern.search(text) for pattern in patterns):
        return None
    return sum(token_score(token, text) for token in tokens)


def hits(tokens: Sequence[str], pages: Iterable[Page]) -> Iterable[Hit]:
    patterns = [subsequence_pattern(token) for token in tokens]
    for page in pages:
        score = title_score(tokens, patterns, page.title)
        if score is not None:
            yield Hit(score, page)


def best_first(hit: Hit):
    return (-hit.score, hit.page.is_redirect, len(hit.page.title), hit.page.title)


def rank(query: str, pages: Iterable[Page], limit: int) -> List[Page]:
    tokens = query.casefold().split()
    if not tokens:
        return []
    return [hit.page for hit in heapq.nsmallest(limit, hits(tokens, pages), key=best_first)]
