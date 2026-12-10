"""TMDB candidate scoring, OMDb parsing and the message text. No network."""

from datetime import date

from cinema_picks import report
from cinema_picks.collect import Collection
from cinema_picks.decide import decide
from cinema_picks.enrich import parse_omdb
from cinema_picks.match import Candidate, score
from cinema_picks.models import Film, Listing

RUN = date(2026, 12, 10)


def cand(id, released, en=1.0, he=0.0, found=("en",), votes=0):
    return Candidate({"id": id, "release_date": released, "vote_count": votes}, en, he, set(found))


def test_recent_release_beats_an_older_namesake_when_no_year_is_known():
    opening = date(2026, 11, 5)
    new = cand(1, "2026-10-08", he=1.0, found=("en", "he"), votes=78)
    old = cand(2, "2024-02-07", he=1.0, found=("en", "he"), votes=300)
    assert score(new, None, opening) > score(old, None, opening)


def test_production_year_from_the_chain_wins_for_re_releases():
    opening = date(2026, 12, 8)
    dune_2021 = cand(1, "2021-09-15", votes=16000)
    dune_1984 = cand(2, "1984-12-14", votes=3600)
    assert score(dune_2021, 2021, opening) > score(dune_1984, 2021, opening)


def test_parse_omdb():
    data = {
        "Metascore": "81",
        "Ratings": [
            {"Source": "Internet Movie Database", "Value": "7.9/10"},
            {"Source": "Rotten Tomatoes", "Value": "93%"},
        ],
    }
    assert parse_omdb(data) == (81, 93)
    assert parse_omdb({"Metascore": "N/A", "Ratings": []}) == (None, None)


def rated(title, rating, votes, meta=None, genres=("Drama",), year=2026):
    return Film(
        listings=[Listing(chain="Planet", hebrew_title=title, raw_title=title),
                  Listing(chain="Lev", hebrew_title=title, raw_title=title)],
        tmdb_id=1, imdb_id=f"tt{abs(hash(title))}", tmdb_year=year, genres=list(genres), runtime=100,
        imdb_rating=rating, imdb_votes=votes, metascore=meta,
    )


def collection(films):
    return Collection(films=films, chain_counts={}, below_floor=[], total_below_floor=False)


def test_message_with_a_go():
    films = [rated("טוב", 7.9, 42_000, meta=81, genres=["Drama", "Comedy"]), rated("מבטיח", 8.2, 3_000)]
    text = report.message(decide(films, RUN), collection(films))
    lines = text.splitlines()
    assert lines[0] == "השבוע: 1 ללכת, 1 לחכות"
    assert lines[1] == "ללכת | טוב | IMDb 7.9 (42k הצבעות) | Metascore 81 | לשניכם"
    assert lines[2] == "לחכות | מבטיח | IMDb 8.2 (3k הצבעות) | אין עדיין ציון מבקרים | לפיליפ"


def test_message_when_nothing_is_worth_it():
    films = [rated("חלש", 5.5, 20_000, meta=40)]
    text = report.message(decide(films, RUN), collection(films))
    assert text.splitlines()[0] == "אין השבוע סרט ששווה ללכת אליו."


def test_re_releases_do_not_break_nothing_worth_it():
    films = [rated("חלש", 5.5, 20_000, meta=40), rated("חולית", 8.0, 1_000_000, meta=74, year=2021)]
    lines = report.message(decide(films, RUN), collection(films)).splitlines()
    assert lines[0] == "אין השבוע סרט ששווה ללכת אליו."
    assert lines[1] == "השבוע: 0 ללכת, 0 לחכות"
    assert lines[2] == "חוזרים לקולנוע: חולית (2021, IMDb 8.0)"


def test_message_when_the_check_could_not_run():
    c = Collection(films=[], chain_counts={}, below_floor=["Cinema City"], total_below_floor=True)
    text = report.message(decide([], RUN), c)
    assert text.startswith("לא הצלחנו לבדוק השבוע.")
    assert "סינמה סיטי" in text


def test_votes_short():
    assert report.votes_short(800) == "800"
    assert report.votes_short(3_000) == "3k"
    assert report.votes_short(6_600) == "6.6k"
    assert report.votes_short(42_400) == "42k"
    assert report.votes_short(1_110_577) == "1.1M"
