"""Planet and Rav-Chen: both run the same ticketing platform with a public JSON API.

The film list gives titles, production year, opening date and an English slug. The per-cinema
event list gives which branch shows which film on which day, and whether each screening is dubbed.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

import requests

from ..models import FUTURE, NOW, Listing
from . import titles

TENANTS = {
    "Planet": "https://www.planetcinema.co.il/il/data-api-service/v1/quickbook/10100",
    "Rav-Chen": "https://www.rav-hen.co.il/rh/data-api-service/v1/quickbook/10104",
}
PARAMS = {"attr": "", "lang": "he_IL"}


def _get(session: requests.Session, url: str) -> dict:
    r = session.get(url, params=PARAMS, timeout=30)
    r.raise_for_status()
    return r.json()["body"]


def _parse_date(s: str | None) -> date | None:
    if not s:
        return None
    return datetime.fromisoformat(s[:10]).date()


def read(session: requests.Session, chain: str, run_date: date, week_days: int) -> list[Listing]:
    base = TENANTS[chain]
    week_end = run_date + timedelta(days=week_days - 1)
    far = run_date + timedelta(days=365)

    films = _get(session, f"{base}/films/until/{far.isoformat()}")["films"]
    cinemas = _get(session, f"{base}/cinemas/with-event/until/{far.isoformat()}")["cinemas"]

    # filmId -> {"branches": set, "original": bool}
    shows: dict[str, dict] = {}
    for cinema in cinemas:
        cid, branch = cinema["id"], cinema["displayName"]
        days = _get(session, f"{base}/dates/in-cinema/{cid}/until/{week_end.isoformat()}")["dates"]
        for day in days:
            if not (run_date.isoformat() <= day <= week_end.isoformat()):
                continue
            events = _get(session, f"{base}/film-events/in-cinema/{cid}/at-date/{day}")["events"]
            for ev in events:
                s = shows.setdefault(ev["filmId"], {"branches": set(), "original": False})
                s["branches"].add(branch)
                if not ev.get("languages", {}).get("dubbed"):
                    s["original"] = True

    return parse_films(films, shows, chain, run_date)


def parse_films(films: list[dict], shows: dict[str, dict], chain: str, run_date: date) -> list[Listing]:
    """Turn the API's film list plus this week's screenings into listings.

    A film counts when it has screenings this week. Its status is FUTURE when it opens after the
    run date (previews and presales), NOW otherwise.
    """
    listings = []
    for f in films:
        show = shows.get(f["id"])
        start = _parse_date(f.get("releaseDate"))
        if show is None:
            if start and start > run_date:
                # Not screening this week but announced: keep it so other chains' listings of a
                # presale can be recognised as one.
                status = FUTURE
            else:
                continue
        else:
            status = FUTURE if start and start > run_date else NOW

        raw = f["name"]
        slug = f.get("link", "").rstrip("/").split("/")[-2] if f.get("link") else ""
        english = titles.slug_to_title(slug)
        # Russian dubs are separate entries named "РУССКОЕ НАЗВАНИЕ - English Title", cut at 40
        # characters, so the slug is the better English title; the name's tail is a fallback.
        if not english and titles.has_cyrillic(raw) and " - " in raw:
            english = titles.clean_english_title(raw.split(" - ", 1)[1])
        year = f.get("releaseYear")
        listings.append(
            Listing(
                chain=chain,
                hebrew_title=titles.clean_hebrew_title(raw),
                raw_title=raw,
                english_title=english,
                year=int(year) if year and str(year).isdigit() else None,
                start_date=start,
                status=status,
                has_original=show["original"] if show else True,
                branches=sorted(show["branches"]) if show else [],
                runtime=f.get("length") or None,
                source_id=f["id"],
            )
        )
    return listings
