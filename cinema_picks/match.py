"""Step 2, match: find each film on TMDB, then take its IMDb ID, genres and runtime.

English title (plus production year when a chain gives one) is searched first; the Hebrew title
is always searched too and acts as a cross-check. Candidates are scored on title agreement,
year, and whether both searches found them. No recent release year is assumed: re-releases
(Dune, Shrek) carry their real year from Planet, and other films get only a mild recency hint.
"""

from __future__ import annotations

import logging
import math
import os
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import date
from difflib import SequenceMatcher

import requests

from .collect.titles import merge_key
from .models import Film

log = logging.getLogger(__name__)

API = "https://api.themoviedb.org/3"
MIN_TITLE_SIMILARITY = 0.85
WORKERS = 4
_TRAILING_ONE = re.compile(r"\s+(1|part one)$", re.IGNORECASE)
_NON_HEBREW_SCRIPTS = re.compile(r"[؀-ۿЀ-ӿ]+")


class Tmdb:
    def __init__(self, session: requests.Session, token: str | None = None):
        self.session = session
        token = token if token is not None else os.environ.get("TMDB_READ_TOKEN")
        # In the cloud environment the network proxy adds the token itself.
        self.headers = {"Authorization": f"Bearer {token}"} if token else {}

    def get(self, path: str, **params) -> dict:
        r = self.session.get(f"{API}{path}", params=params, headers=self.headers, timeout=30)
        r.raise_for_status()
        return r.json()

    def search(self, query: str, language: str, year: int | None = None) -> list[dict]:
        params = {"query": query, "language": language, "include_adult": "false"}
        if year:
            params["year"] = year
        return self.get("/search/movie", **params).get("results", [])

    def details(self, tmdb_id: int) -> dict:
        return self.get(f"/movie/{tmdb_id}", language="en-US")


@dataclass
class Candidate:
    data: dict
    en_similarity: float = 0.0
    he_similarity: float = 0.0
    found_by: set = field(default_factory=set)

    @property
    def release_date(self) -> date | None:
        try:
            return date.fromisoformat(self.data.get("release_date") or "")
        except ValueError:
            return None


def similarity(a: str | None, b: str | None) -> float:
    ka, kb = merge_key(a), merge_key(b)
    if not ka or not kb:
        return 0.0
    if ka == kb:
        return 1.0
    return SequenceMatcher(None, ka, kb).ratio()


def search_titles(film: Film) -> tuple[list[str], str | None]:
    """English queries (proper titles before URL slugs, no repeats) and one Hebrew query."""
    english = sorted(film.english_titles, key=lambda t: t == t.lower())
    queries, keys = [], set()
    for t in english:
        k = merge_key(t)
        if k and k not in keys:
            keys.add(k)
            queries.append(t)
    hebrew = _NON_HEBREW_SCRIPTS.sub(" ", film.title)
    hebrew = " ".join(hebrew.split()) or None
    return queries[:3], hebrew


def score(c: Candidate, year: int | None, opening: date) -> float:
    s = 2.0 * c.en_similarity + 1.5 * c.he_similarity
    if {"en", "he"} <= c.found_by:
        s += 0.5
    released = c.release_date
    if released is None:
        s -= 0.5
    elif year:
        s += {0: 1.0, 1: 0.5}.get(abs(released.year - year), -1.0)
    else:
        # No production year from the chains: compare the TMDB release date with the date the
        # film opened in Israel (or the run date). New films reach Israel within a year or so.
        # Older films and re-releases score 0 here, not a penalty, so they can still match.
        days = (opening - released).days
        if days < -60:
            s -= 1.0  # TMDB says it comes out well after it is already playing here.
        elif days <= 365:
            s += 1.0
        elif days <= 730:
            s += 0.4
    s += min(math.log10(1 + (c.data.get("vote_count") or 0)) / 10, 0.3)
    return s


def find(tmdb: Tmdb, film: Film, run_date: date) -> dict | None:
    """The best TMDB search result for a film, or None."""
    english, hebrew = search_titles(film)
    year = film.year_hint
    opening = film.opening_date or run_date
    pool: dict[int, Candidate] = {}

    def add(results: list[dict], lang: str, query: str) -> None:
        for r in results[:10]:
            c = pool.setdefault(r["id"], Candidate(r))
            c.found_by.add(lang)
            if lang == "en":
                sim = max(similarity(query, r.get("title")), similarity(query, r.get("original_title")))
                c.en_similarity = max(c.en_similarity, sim)
            else:
                c.he_similarity = max(c.he_similarity, similarity(query, r.get("title")))

    def eligible() -> list[Candidate]:
        return [
            c for c in pool.values() if max(c.en_similarity, c.he_similarity) >= MIN_TITLE_SIMILARITY
        ]

    for q in english:
        results = tmdb.search(q, "en-US", year) if year else []
        add(results or tmdb.search(q, "en-US"), "en", q)
    if hebrew:
        results = tmdb.search(hebrew, "he-IL", year) if year else []
        add(results or tmdb.search(hebrew, "he-IL"), "he", hebrew)
    if not eligible():
        # Planet's slugs number first parts ("dune-1") where the real title has no number.
        for q in english:
            if _TRAILING_ONE.search(q):
                q = _TRAILING_ONE.sub("", q)
                add(tmdb.search(q, "en-US", year) if year else tmdb.search(q, "en-US"), "en", q)

    found = eligible()
    if not found:
        return None
    return max(found, key=lambda c: score(c, year, opening)).data


def match_film(tmdb: Tmdb, film: Film, run_date: date) -> None:
    try:
        hit = find(tmdb, film, run_date)
        if hit is None:
            return
        d = tmdb.details(hit["id"])
    except requests.RequestException as exc:
        log.warning("TMDB lookup failed for %s: %s", film.title, exc)
        return
    film.tmdb_id = d["id"]
    film.imdb_id = d.get("imdb_id") or None
    film.tmdb_title = d.get("title")
    rd = d.get("release_date") or ""
    film.tmdb_year = int(rd[:4]) if rd[:4].isdigit() else None
    film.genres = [g["name"] for g in d.get("genres", [])]
    film.runtime = d.get("runtime") or next((l.runtime for l in film.listings if l.runtime), None)


def match_all(tmdb: Tmdb, films: list[Film], run_date: date) -> list[Film]:
    """Match every film, then fold together films that turned out to be the same TMDB entry."""
    with ThreadPoolExecutor(WORKERS) as pool:
        list(pool.map(lambda f: match_film(tmdb, f, run_date), films))
    merged: dict[int, Film] = {}
    out = []
    for f in films:
        if f.tmdb_id is None:
            out.append(f)
        elif f.tmdb_id in merged:
            merged[f.tmdb_id].listings += f.listings
        else:
            merged[f.tmdb_id] = f
            out.append(f)
    return out
