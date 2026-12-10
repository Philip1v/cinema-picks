"""Hot Cinema: one HTML page. Each "now showing" item links to /movie/{id}/{english-slug}.

About half the items are stand-up, lectures and kids' plays. Their slugs are in Hebrew, so an
item without an English slug is kept only if another chain lists the same film (see merge).
"""

from __future__ import annotations

import re
from urllib.parse import unquote

import requests
from bs4 import BeautifulSoup

from ..models import UNKNOWN, Listing
from . import titles

CHAIN = "Hot Cinema"
URL = "https://www.hotcinema.co.il/ShowingNow"
_MOVIE_LINK = re.compile(r"^/movie/(\d+)/([^#]+)$")


def read(session: requests.Session) -> list[Listing]:
    r = session.get(URL, timeout=30)
    r.raise_for_status()
    return parse(r.text)


def parse(html: str) -> list[Listing]:
    soup = BeautifulSoup(html, "lxml")
    listings = []
    seen = set()
    # Relative links are the "now showing" grid; absolute ones belong to the banner carousel.
    for a in soup.select('a[href^="/movie/"]'):
        m = _MOVIE_LINK.match(a["href"])
        img = a.find("img")
        if not m or img is None or not img.get("alt"):
            continue
        movie_id, slug = m.group(1), unquote(m.group(2))
        if movie_id in seen:
            continue
        seen.add(movie_id)
        raw = " ".join(img["alt"].split())
        english = None if titles.has_hebrew(slug) else titles.slug_to_title(slug)
        if titles.is_non_film(raw, slug):
            continue
        listings.append(
            Listing(
                chain=CHAIN,
                hebrew_title=titles.clean_hebrew_title(raw),
                raw_title=raw,
                english_title=english,
                status=UNKNOWN,
                has_original=not titles.is_dubbed_title(raw),
                source_id=movie_id,
            )
        )
    return listings


def needs_confirmation(listing: Listing) -> bool:
    """A Hot item with no English slug is probably a live show unless another chain has it."""
    return listing.chain == CHAIN and not listing.english_title
