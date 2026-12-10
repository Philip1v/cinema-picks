"""Step 1, collect: read every chain, merge each film's entries, check the per-chain floors."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date, timedelta

import requests

from ..config import FLOORS, WEEK_DAYS, Floors
from ..models import FUTURE, NOW, UNKNOWN, Film, Listing
from . import cinema_city, hot, lev, planet, titles

log = logging.getLogger(__name__)

CHAINS = ("Planet", "Rav-Chen", "Cinema City", "Lev", "Hot Cinema")
# A film that a chain says opens within this many days is a presale, even if another chain
# (Lev, Hot) already lists it under "now showing".
PRESALE_DAYS = 14


@dataclass
class Collection:
    films: list[Film]
    chain_counts: dict[str, int]
    errors: dict[str, str] = field(default_factory=dict)
    below_floor: list[str] = field(default_factory=list)
    total_below_floor: bool = False

    @property
    def trustworthy(self) -> bool:
        return not self.total_below_floor


def read_chain(session: requests.Session, chain: str, run_date: date) -> list[Listing]:
    if chain in planet.TENANTS:
        return planet.read(session, chain, run_date, WEEK_DAYS)
    if chain == cinema_city.CHAIN:
        return cinema_city.read(session, run_date, WEEK_DAYS)
    if chain == lev.CHAIN:
        return lev.read(session)
    if chain == hot.CHAIN:
        return hot.read(session)
    raise ValueError(chain)


def collect(session: requests.Session, run_date: date, floors: Floors = FLOORS) -> Collection:
    listings: list[Listing] = []
    errors: dict[str, str] = {}
    for chain in CHAINS:
        try:
            got = read_chain(session, chain, run_date)
            log.info("%s: %d entries", chain, len(got))
            listings += got
        except Exception as exc:  # noqa: BLE001 -- one broken chain must not stop the others.
            log.warning("%s failed: %s", chain, exc)
            errors[chain] = f"{type(exc).__name__}: {exc}"
    films = merge(listings, run_date)
    return check_floors(films, errors, floors)


def merge(listings: list[Listing], run_date: date) -> list[Film]:
    """Group the chains' entries into films by shared English or Hebrew title.

    Dubbed and original versions share a cleaned title, so they fold into one film here.
    """
    parent = list(range(len(listings)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    owner: dict[str, int] = {}
    for i, l in enumerate(listings):
        for key in (titles.merge_key(l.english_title), titles.merge_key(l.hebrew_title)):
            if not key:
                continue
            if key in owner:
                parent[find(i)] = find(owner[key])
            else:
                owner[key] = i

    groups: dict[int, list[Listing]] = {}
    for i, l in enumerate(listings):
        groups.setdefault(find(i), []).append(l)

    films = []
    for group in groups.values():
        kept = settle_status(group, run_date)
        if not kept:
            continue
        if all(hot.needs_confirmation(l) for l in kept):
            continue  # Hot-only item with a Hebrew slug: a live show, not a film.
        films.append(Film(listings=kept))
    return films


def settle_status(group: list[Listing], run_date: date) -> list[Listing]:
    """Keep the listings that show the film this week; drop presales.

    - Any chain confirms it plays now: keep the NOW and UNKNOWN listings.
    - A chain says it opens within PRESALE_DAYS: it is a presale; drop the film.
    - It opens later than that: a chain without dates (Lev, Hot) really is showing it already.
    """
    statuses = {l.status for l in group}
    if NOW in statuses:
        return [l for l in group if l.status != FUTURE]
    if FUTURE in statuses:
        opening = min(l.start_date for l in group if l.status == FUTURE and l.start_date)
        if opening <= run_date + timedelta(days=PRESALE_DAYS):
            return []
    return [l for l in group if l.status == UNKNOWN]


def check_floors(films: list[Film], errors: dict[str, str], floors: Floors) -> Collection:
    counts = {chain: 0 for chain in CHAINS}
    for f in films:
        for chain in f.chains:
            counts[chain] += 1
    below = [c for c, floor in floors.per_chain.items() if counts.get(c, 0) < floor]
    below += [c for c in errors if c not in below]
    return Collection(
        films=films,
        chain_counts=counts,
        errors=errors,
        below_floor=below,
        total_below_floor=len(films) < floors.total,
    )
