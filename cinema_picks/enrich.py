"""Step 3, enrich: IMDb rating and votes from IMDb's own datasets, critics scores from OMDb."""

from __future__ import annotations

import csv
import gzip
import logging
import os
import time
from pathlib import Path

import requests

from .config import RULES
from .models import Film

log = logging.getLogger(__name__)

IMDB_RATINGS_URL = "https://datasets.imdbws.com/title.ratings.tsv.gz"
OMDB_URL = "https://www.omdbapi.com/"
CACHE_DIR = Path(os.environ.get("CINEMA_PICKS_CACHE", ".cache"))
RATINGS_MAX_AGE = 20 * 3600  # IMDb refreshes the file daily.


def ratings_file(session: requests.Session) -> Path:
    """The IMDb ratings file, downloaded at most once a day (about 8 MB)."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = CACHE_DIR / "title.ratings.tsv.gz"
    if path.exists() and time.time() - path.stat().st_mtime < RATINGS_MAX_AGE:
        return path
    tmp = path.with_suffix(".part")
    with session.get(IMDB_RATINGS_URL, stream=True, timeout=120) as r:
        r.raise_for_status()
        with open(tmp, "wb") as f:
            f.writelines(r.iter_content(1 << 16))
    tmp.replace(path)
    return path


def read_ratings(path: Path, wanted: set[str]) -> dict[str, tuple[float, int]]:
    """IMDb ID -> (rating, votes), for the wanted IDs only."""
    out = {}
    with gzip.open(path, "rt", encoding="utf-8", newline="") as f:
        reader = csv.reader(f, delimiter="\t")
        next(reader)  # tconst, averageRating, numVotes
        for tconst, rating, votes in reader:
            if tconst in wanted:
                out[tconst] = (float(rating), int(votes))
    return out


def parse_omdb(data: dict) -> tuple[int | None, int | None]:
    """(Metascore, Rotten Tomatoes critics %) from an OMDb response."""
    metascore = data.get("Metascore")
    meta = int(metascore) if metascore and metascore.isdigit() else None
    rt = None
    for r in data.get("Ratings", []):
        if r.get("Source") == "Rotten Tomatoes" and r.get("Value", "").endswith("%"):
            rt = int(r["Value"].rstrip("%"))
    return meta, rt


def omdb_get(session: requests.Session, imdb_id: str, key: str | None) -> dict:
    params = {"i": imdb_id}
    if key:
        params["apikey"] = key
    r = session.get(OMDB_URL, params=params, timeout=30)
    r.raise_for_status()
    return r.json()


def omdb_works_without_key(session: requests.Session) -> bool:
    """True when the network adds the key itself (a cloud environment's network secret that
    puts apikey in the web address), so no OMDB_API_KEY variable is needed."""
    try:
        data = omdb_get(session, "tt0111161", None)
    except (requests.RequestException, ValueError):
        return False
    return data.get("Response") == "True"


def omdb_scores(session: requests.Session, imdb_id: str, key: str | None) -> tuple[int | None, int | None]:
    data = omdb_get(session, imdb_id, key)
    if data.get("Response") == "False":
        if "API key" in data.get("Error", ""):
            raise ValueError(data["Error"])
        return None, None
    return parse_omdb(data)


def enrich(session: requests.Session, films: list[Film], omdb_key: str | None = None) -> list[str]:
    """Fill in ratings. Returns warnings for the run report."""
    warnings = []
    ids = {f.imdb_id for f in films if f.imdb_id}

    try:
        ratings = read_ratings(ratings_file(session), ids)
    except (requests.RequestException, OSError) as exc:
        warnings.append(f"IMDb ratings file unavailable: {exc}")
        ratings = {}
    for f in films:
        if f.imdb_id in ratings:
            f.imdb_rating, f.imdb_votes = ratings[f.imdb_id]

    omdb_key = omdb_key if omdb_key is not None else os.environ.get("OMDB_API_KEY")
    if not omdb_key and not omdb_works_without_key(session):
        warnings.append("No OMDB_API_KEY: no critics scores, so no film can be a Go this run.")
        return warnings
    failed = 0
    for f in films:
        # A film below the Wait cut-off on raw IMDb can be neither Go nor Wait (the adjusted
        # rating is never above the raw one there), so skip it and save the daily OMDb quota.
        if not f.imdb_id or f.imdb_rating is None or f.imdb_rating < RULES.wait_min_raw_imdb:
            continue
        try:
            f.metascore, f.rotten_tomatoes = omdb_scores(session, f.imdb_id, omdb_key)
        except (requests.RequestException, ValueError) as exc:
            failed += 1
            log.warning("OMDb failed for %s: %s", f.imdb_id, exc)
    if failed:
        warnings.append(f"OMDb failed for {failed} films; they have no critics score this run.")
    return warnings
