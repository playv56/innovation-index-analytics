"""Give every indicator an id that does not depend on its published number.

A number such as 4.1.1 only says where an indicator is printed. A later edition can print another
indicator there, and a join on the number would then draw one line through both.

Ids are a pure function of the stored indicator lists and the crosswalk. They do not depend on
the order in which editions were loaded, and the start-up check can recompute them.
"""

from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from difflib import SequenceMatcher

from .crosswalk import Crosswalk

#: Raise this number whenever a rule below changes, so stored ids are worked out again.
RULES_VERSION = 1

NAME_CUTOFF = 0.85
WORD_CUTOFF = 0.80
#: More new ids than this in a later edition points to a failed match, not to a new framework.
MASS_NEW_SHARE = 0.20


@dataclass(frozen=True)
class Listing:
    """An indicator as one edition publishes it."""

    year: int
    code: str
    name: str
    source: str


@dataclass(frozen=True)
class Resolution:
    canonical_id: str
    #: crosswalk, exact, similar or new
    method: str
    matched_name: str | None = None
    similarity: float | None = None


@dataclass(frozen=True)
class _Alias:
    canonical_id: str
    name: str
    clean: str
    organisation: str


def clean_name(name: str) -> str:
    """Lower case, without footnote marks, possessives or punctuation."""
    text = unicodedata.normalize("NFKC", name).lower()
    text = re.sub(r"['’‘ʼ`]s\b", "", text)
    return " ".join(re.sub(r"[^\w%$&]+", " ", text).split())


def source_organisation(source: str) -> str:
    """The body that publishes the figures, without the dataset title or year behind it."""
    return clean_name(re.split(r"[,;(]", source, maxsplit=1)[0])


def similarity(left: str, right: str) -> float:
    return SequenceMatcher(None, left, right).ratio()


def swaps_a_word(left: str, right: str) -> bool:
    """True when each name has a word that the other lacks.

    "ICT services exports" and "ICT services imports" are 90% alike as text and opposite in
    meaning. A dropped word or a corrected spelling does not count as a swap.
    """
    left_words, right_words = set(left.split()), set(right.split())
    only_left, only_right = left_words - right_words, right_words - left_words

    def unmatched(words: set[str], others: set[str]) -> set[str]:
        return {
            word for word in words if all(similarity(word, other) < WORD_CUTOFF for other in others)
        }

    return bool(unmatched(only_left, only_right) and unmatched(only_right, only_left))


def _likeness(left: str, right: str) -> float:
    score = similarity(left, right)
    return 0.0 if score >= NAME_CUTOFF and swaps_a_word(left, right) else score


def _slug(text: str) -> str:
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "_", ascii_text.lower().replace("&", " and ")).strip("_")


def _same_source(left: str, right: str) -> bool:
    return not left or not right or similarity(left, right) >= NAME_CUTOFF


def resolve(listings: Iterable[Listing], crosswalk: Crosswalk) -> dict[tuple[int, str], Resolution]:
    by_year: dict[int, list[Listing]] = defaultdict(list)
    for listing in listings:
        by_year[listing.year].append(listing)

    aliases: list[_Alias] = []
    result: dict[tuple[int, str], Resolution] = {}
    for year in sorted(by_year):
        edition = sorted(by_year[year], key=lambda listing: listing.code)
        found = _resolve_edition(edition, crosswalk.identities.get(year, {}), aliases)
        for listing in edition:
            resolution = found[listing.code]
            result[(year, listing.code)] = resolution
            aliases.append(
                _Alias(
                    resolution.canonical_id,
                    listing.name,
                    clean_name(listing.name),
                    source_organisation(listing.source),
                )
            )
    return result


def _resolve_edition(
    edition: list[Listing], overrides: dict[str, str], aliases: list[_Alias]
) -> dict[str, Resolution]:
    found = {
        listing.code: Resolution(overrides[listing.code], "crosswalk")
        for listing in edition
        if listing.code in overrides
    }
    taken = {resolution.canonical_id for resolution in found.values()}

    # Exact names are settled first, so a similar name can never take an id that belongs to one.
    for method in ("exact", "similar"):
        candidates = []
        for listing in edition:
            if listing.code in found:
                continue
            name, organisation = clean_name(listing.name), source_organisation(listing.source)
            for alias in aliases:
                if alias.canonical_id in taken:
                    continue
                if method == "exact":
                    score = 1.0 if name == alias.clean else 0.0
                else:
                    score = _likeness(name, alias.clean)
                if score >= NAME_CUTOFF and _same_source(organisation, alias.organisation):
                    candidates.append((score, listing.code, alias))
        for score, code, alias in sorted(candidates, key=lambda c: (-c[0], c[1])):
            if code not in found and alias.canonical_id not in taken:
                found[code] = Resolution(alias.canonical_id, method, alias.name, round(score, 3))
                taken.add(alias.canonical_id)

    used = taken | {alias.canonical_id for alias in aliases}
    for listing in edition:
        if listing.code not in found:
            cid = _new_id(listing, used)
            used.add(cid)
            found[listing.code] = Resolution(cid, "new")
    return found


def _new_id(listing: Listing, used: set[str]) -> str:
    name = _slug(clean_name(listing.name)) or f"indicator_{_slug(listing.code)}"
    organisation = _slug(source_organisation(listing.source))
    for candidate in (name, f"{name}_{organisation}".strip("_"), f"{name}_{listing.year}"):
        if candidate not in used:
            return candidate
    return f"{name}_{listing.year}_{_slug(listing.code)}"
