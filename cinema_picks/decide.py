"""Step 4, decide: Go, Wait or Skip for each film, plus who it suits and where it shows.

Pure functions with no network access, so the rule can be tested with fixed inputs.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from .config import RULES, Rules
from .models import Film

GO, WAIT, SKIP = "Go", "Wait", "Skip"
BOTH, WIFE, PHILIP = "Both", "Wife", "Philip"

# TMDB genre names.
WIFE_GENRES = {
    "Action",
    "Adventure",
    "Animation",
    "Fantasy",
    "Science Fiction",
    "Comedy",
    "Romance",
    "Family",  # "lighter Drama": a Drama with Comedy, Romance or Family also lands here
}
PHILIP_GENRES = {"Drama", "Mystery", "Thriller", "Crime", "History"}
HEAVY_GENRES = {"War", "History"}


@dataclass
class Verdict:
    film: Film
    state: str
    adjusted: float | None = None
    tag: str | None = None  # Both, Wife, Philip, or None when no genre fits either list
    heavy: bool = False
    only_at: str | None = None  # branch or chain, when a single chain shows the film
    was_wait: bool = False  # last week's Wait that is now a Go


@dataclass
class Week:
    go: list[Verdict] = field(default_factory=list)
    wait: list[Verdict] = field(default_factory=list)
    skip: list[Verdict] = field(default_factory=list)
    could_not_rate: list[Film] = field(default_factory=list)
    back: list[Verdict] = field(default_factory=list)  # re-releases that pass the Go bar


def adjusted_rating(rating: float, votes: int, rules: Rules = RULES) -> float:
    """Shrink the IMDb rating toward a neutral prior until it has enough votes."""
    v, m = votes, rules.prior_votes
    return v / (v + m) * rating + m / (v + m) * rules.prior_rating


def critics_pass(film: Film, rules: Rules = RULES) -> bool:
    if film.metascore is not None:
        return film.metascore >= rules.go_min_metascore
    if film.rotten_tomatoes is not None:
        return film.rotten_tomatoes >= rules.go_min_rotten_tomatoes
    return False


def has_critics(film: Film) -> bool:
    return film.metascore is not None or film.rotten_tomatoes is not None


def critics_acclaim(film: Film, rules: Rules = RULES) -> bool:
    if film.metascore is not None:
        return film.metascore >= rules.critics_acclaim_metascore
    if film.rotten_tomatoes is not None:
        return film.rotten_tomatoes >= rules.critics_acclaim_rotten_tomatoes
    return False


def state_of(film: Film, rules: Rules = RULES) -> tuple[str, float | None]:
    if film.only_dubbed:
        return SKIP, None
    if film.imdb_rating is None or film.imdb_votes is None:
        return SKIP, None
    adjusted = adjusted_rating(film.imdb_rating, film.imdb_votes, rules)
    if adjusted >= rules.go_min_adjusted_imdb and critics_pass(film, rules):
        return GO, adjusted
    if film.imdb_rating >= rules.wait_min_raw_imdb and (
        film.imdb_votes < rules.wait_max_votes or not has_critics(film)
    ):
        return WAIT, adjusted
    return SKIP, adjusted


def tag_of(film: Film, rules: Rules = RULES) -> tuple[str | None, bool]:
    """Who it suits, from genres. The tag is a label only; it never changes the state."""
    genres = set(film.genres)
    wife = bool(genres & WIFE_GENRES)
    philip = bool(genres & PHILIP_GENRES) or critics_acclaim(film, rules)
    heavy = bool(genres & HEAVY_GENRES) or (film.runtime or 0) >= rules.heavy_min_runtime
    tag = BOTH if wife and philip else WIFE if wife else PHILIP if philip else None
    return tag, heavy


def only_at(film: Film) -> str | None:
    """'Rav-Chen Dizengoff'-style branch when one chain and one branch show it, else the chain."""
    chains = film.chains
    if len(chains) != 1:
        return None
    branches = film.branches
    return branches[0] if len(branches) == 1 else chains[0]


def release_year(film: Film) -> int | None:
    return film.tmdb_year or film.year_hint


def is_rerelease(film: Film, run_date: date, rules: Rules = RULES) -> bool:
    """An old film back in cinemas. It is judged apart, so "nothing worth it" means new films."""
    year = release_year(film)
    return year is not None and year <= run_date.year - rules.rerelease_min_age_years


def is_rateable(film: Film) -> bool:
    return film.imdb_rating is not None and film.imdb_votes is not None


def presumed_non_film(film: Film) -> bool:
    """A Hot-only entry with no IMDb rating is almost always a kids' play or a live show that
    slipped past the keyword filter (TMDB may still return a namesake), so it is dropped."""
    return film.chains == ["Hot Cinema"] and not is_rateable(film)


_TAG_ORDER = {BOTH: 0, WIFE: 1, PHILIP: 1, None: 2}


def decide(
    films: list[Film],
    run_date: date,
    previous_waits: set[str] | None = None,
    rules: Rules = RULES,
) -> Week:
    """Sort the week's films into Go, Wait, Skip, "back in cinemas" and "could not rate".

    previous_waits holds IMDb IDs that were Wait last week, so a new Go can say so.
    Re-releases never go to Go or Wait. Those that would pass the Go bar go to week.back;
    the rest are skipped.
    """
    previous_waits = previous_waits or set()
    week = Week()
    for film in films:
        if not is_rateable(film):
            if not film.only_dubbed and not presumed_non_film(film):
                week.could_not_rate.append(film)
            continue
        state, adjusted = state_of(film, rules)
        tag, heavy = tag_of(film, rules)
        verdict = Verdict(
            film=film,
            state=state,
            adjusted=adjusted,
            tag=tag,
            heavy=heavy,
            only_at=only_at(film),
            was_wait=state == GO and film.imdb_id in previous_waits,
        )
        if is_rerelease(film, run_date, rules):
            # Only re-releases good enough to be a Go are worth a line (state_of already
            # skips dubbed-only films).
            (week.back if state == GO else week.skip).append(verdict)
            continue
        {GO: week.go, WAIT: week.wait, SKIP: week.skip}[state].append(verdict)

    def order(v: Verdict):
        return (_TAG_ORDER[v.tag], -(v.adjusted or 0))

    week.go.sort(key=order)
    week.wait.sort(key=lambda v: (_TAG_ORDER[v.tag], -(v.film.imdb_rating or 0)))
    week.back.sort(key=lambda v: -(v.film.imdb_rating or 0))
    week.could_not_rate.sort(key=lambda f: f.title)
    return week
