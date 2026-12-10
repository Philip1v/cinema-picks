"""Data records passed between the steps: collect -> match -> enrich -> decide."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import date

_HEBREW = re.compile(r"[\u0590-\u05FF]")

# Listing status relative to the run date.
NOW = "now"  # the chain's data confirms it plays this week
FUTURE = "future"  # the chain's data says it opens after the run date (presale, preview)
UNKNOWN = "unknown"  # the chain gives no date (Lev, Hot): trust that it is in "now showing"


@dataclass
class Listing:
    """One entry in one chain's list, after title clean-up."""

    chain: str
    hebrew_title: str  # cleaned: dub markers removed
    raw_title: str  # exactly as the chain lists it
    english_title: str | None = None
    year: int | None = None  # production year, when the chain gives it
    start_date: date | None = None  # opening date in Israel, when the chain gives it
    status: str = UNKNOWN
    has_original: bool = True  # False when every screening of this entry is dubbed
    branches: list[str] = field(default_factory=list)
    runtime: int | None = None
    source_id: str = ""


@dataclass
class Film:
    """One film after merging the chains' entries."""

    listings: list[Listing]
    # Filled by match.
    tmdb_id: int | None = None
    imdb_id: str | None = None
    tmdb_title: str | None = None
    tmdb_year: int | None = None
    genres: list[str] = field(default_factory=list)
    runtime: int | None = None
    # Filled by enrich.
    imdb_rating: float | None = None
    imdb_votes: int | None = None
    metascore: int | None = None
    rotten_tomatoes: int | None = None

    @property
    def title(self) -> str:
        """The Hebrew title as the cinemas list it; the most common Hebrew one wins."""
        hebrew = [l.hebrew_title for l in self.listings if _HEBREW.search(l.hebrew_title)]
        counts = Counter(hebrew or [l.hebrew_title for l in self.listings])
        return counts.most_common(1)[0][0]

    @property
    def english_titles(self) -> list[str]:
        seen: list[str] = []
        for l in self.listings:
            if l.english_title and l.english_title not in seen:
                seen.append(l.english_title)
        return seen

    @property
    def chains(self) -> list[str]:
        return sorted({l.chain for l in self.listings})

    @property
    def branches(self) -> list[str]:
        return sorted({b for l in self.listings for b in l.branches})

    @property
    def only_dubbed(self) -> bool:
        return not any(l.has_original for l in self.listings)

    @property
    def year_hint(self) -> int | None:
        years = [l.year for l in self.listings if l.year]
        return Counter(years).most_common(1)[0][0] if years else None

    @property
    def opening_date(self) -> date | None:
        dates = [l.start_date for l in self.listings if l.start_date]
        return min(dates) if dates else None
