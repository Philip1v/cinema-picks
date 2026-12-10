"""Lev: one HTML page; the "now in cinemas" tab lists Hebrew and English titles."""

from __future__ import annotations

import requests
from bs4 import BeautifulSoup

from ..models import UNKNOWN, Listing
from . import titles

CHAIN = "Lev"
URL = "https://www.lev.co.il/movie/"
NOW_TAB = "#tab-1"


def read(session: requests.Session) -> list[Listing]:
    r = session.get(URL, timeout=30)
    r.raise_for_status()
    return parse(r.text)


def parse(html: str) -> list[Listing]:
    soup = BeautifulSoup(html, "lxml")
    tab = soup.select_one(NOW_TAB)
    if tab is None:
        raise RuntimeError("Lev page has no 'now' tab")
    listings = []
    for item in tab.select("li.featureItem"):
        name = item.select_one(".movieName")
        english = item.select_one(".englishName")
        raw = name.get_text(" ", strip=True) if name else ""
        english_raw = english.get_text(" ", strip=True) if english else None
        if not raw or titles.is_non_film(raw, english_raw):
            continue
        link = item.select_one("a.movieLink")
        listings.append(
            Listing(
                chain=CHAIN,
                hebrew_title=titles.clean_hebrew_title(raw),
                raw_title=raw,
                english_title=titles.clean_english_title(english_raw),
                status=UNKNOWN,
                has_original=not titles.is_dubbed_title(f"{raw} {english_raw or ''}"),
                source_id=link["href"] if link else "",
            )
        )
    return listings
