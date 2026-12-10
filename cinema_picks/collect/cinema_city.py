"""Cinema City: a Wix site. The sitemap lists every movie page; each page embeds a full record.

The home page renders only 15 titles, so the reader walks the sitemap instead (about 120 pages).
"""

from __future__ import annotations

import json
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import requests

from ..models import FUTURE, NOW, Listing
from . import titles

CHAIN = "Cinema City"
SITEMAP_INDEX = "https://www.cinema-city.co.il/sitemap.xml"
_WARMUP = re.compile(r'<script[^>]*id="wix-warmup-data"[^>]*>(.*?)</script>', re.DOTALL)
_LOC = re.compile(r"<loc>(.*?)</loc>")
WORKERS = 3
MAX_FAILED_SHARE = 0.2

log = logging.getLogger(__name__)


def movie_urls(session: requests.Session) -> list[str]:
    index = session.get(SITEMAP_INDEX, timeout=30)
    index.raise_for_status()
    movie_maps = [u for u in _LOC.findall(index.text) if "dynamic-movie_" in u]
    if not movie_maps:
        raise RuntimeError("Cinema City sitemap index has no movie sitemap")
    urls: list[str] = []
    for sm in movie_maps:
        r = session.get(sm, timeout=30)
        r.raise_for_status()
        urls += [u for u in _LOC.findall(r.text) if "/movie/" in u]
    return urls


def extract_records(html: str) -> list[dict]:
    """The movie record(s) embedded in a movie page."""
    m = _WARMUP.search(html)
    if not m:
        return []
    data = json.loads(m.group(1))
    store = (
        data.get("appsWarmupData", {})
        .get("dataBinding", {})
        .get("dataStore", {})
        .get("recordsByCollectionId", {})
        .get("SyncFeatures", {})
    )
    return [r["payloadJson"] for r in store.values() if isinstance(r, dict) and r.get("payloadJson")]


def read(session: requests.Session, run_date: date, week_days: int) -> list[Listing]:
    urls = movie_urls(session)

    failed: list[str] = []

    def fetch(url: str) -> list[dict]:
        # Redirects to the current id are followed. The sitemap also lists dead pages (404),
        # so one bad page is skipped; many bad pages mean the site changed.
        try:
            r = session.get(url, timeout=60)
            r.raise_for_status()
            return extract_records(r.text)
        except requests.RequestException as exc:
            failed.append(f"{url}: {exc}")
            return []

    records: dict[int, dict] = {}
    with ThreadPoolExecutor(WORKERS) as pool:
        for recs in pool.map(fetch, urls):
            for rec in recs:
                records[rec["id"]] = rec
    if failed:
        log.info("Cinema City: %d of %d pages failed", len(failed), len(urls))
    if len(failed) > MAX_FAILED_SHARE * len(urls):
        raise RuntimeError(f"{len(failed)} of {len(urls)} movie pages failed, e.g. {failed[0]}")
    return parse_records(list(records.values()), run_date)


def is_show(rec: dict) -> bool:
    category = rec.get("categoryName") or ""
    return rec.get("featureTypeId") != 1 or "SHOW" in category or "מופע" in category


def parse_records(records: list[dict], run_date: date) -> list[Listing]:
    """Showing now = opened on or before the run date and has a next screening."""
    listings = []
    for rec in records:
        start = date.fromisoformat(rec["dateStarted"][:10]) if rec.get("dateStarted") else None
        if start and start > run_date:
            status = FUTURE
        elif rec.get("closestPresentationDateTime"):
            status = NOW
        else:
            continue  # Ended, or no screenings scheduled.

        raw = rec.get("name") or ""
        english_raw = rec.get("additionalName")
        if is_show(rec) or titles.is_non_film(raw, english_raw):
            continue
        dubbed = bool(rec.get("dubLanguageISO")) or titles.is_dubbed_title(raw)
        year = rec.get("releaseYear")
        listings.append(
            Listing(
                chain=CHAIN,
                hebrew_title=titles.clean_hebrew_title(raw),
                raw_title=raw,
                english_title=titles.clean_english_title(english_raw),
                year=int(year) if year and str(year).isdigit() else None,
                start_date=start,
                status=status,
                has_original=not dubbed,
                runtime=rec.get("duration") or None,
                source_id=str(rec["id"]),
            )
        )
    return listings
