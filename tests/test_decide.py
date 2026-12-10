"""decide() with fixed inputs: no network."""

from datetime import date

import pytest

from cinema_picks.decide import (
    BOTH,
    GO,
    PHILIP,
    SKIP,
    WAIT,
    WIFE,
    adjusted_rating,
    decide,
    state_of,
    tag_of,
)
from cinema_picks.models import Film, Listing

RUN = date(2026, 12, 10)


def film(
    rating=None,
    votes=None,
    meta=None,
    rt=None,
    genres=("Drama",),
    runtime=110,
    chains=("Planet", "Cinema City"),
    dubbed=False,
    imdb_id="tt0000001",
    title="סרט",
    branches=(),
    year=None,
):
    listings = [
        Listing(chain=c, hebrew_title=title, raw_title=title, has_original=not dubbed, branches=list(branches))
        for c in chains
    ]
    return Film(
        listings=listings,
        tmdb_id=1 if imdb_id else None,
        imdb_id=imdb_id,
        tmdb_title=title,
        tmdb_year=year,
        genres=list(genres),
        runtime=runtime,
        imdb_rating=rating,
        imdb_votes=votes,
        metascore=meta,
        rotten_tomatoes=rt,
    )


# --- The shrink, with the examples from PLAN.md ---------------------------------------------


def test_adjusted_rating_few_votes_lands_near_prior():
    assert adjusted_rating(8.4, 800) == pytest.approx(6.76, abs=0.01)


def test_adjusted_rating_many_votes_stays_near_raw():
    assert adjusted_rating(8.4, 60_000) == pytest.approx(8.25, abs=0.01)


# --- States ---------------------------------------------------------------------------------


def test_go_needs_audiences_and_critics():
    assert state_of(film(7.9, 42_000, meta=81))[0] == GO


def test_rotten_tomatoes_is_the_fallback_without_metascore():
    assert state_of(film(7.9, 42_000, rt=85))[0] == GO
    assert state_of(film(7.9, 42_000, rt=70))[0] == SKIP


def test_metascore_wins_over_rotten_tomatoes():
    assert state_of(film(7.9, 42_000, meta=55, rt=95))[0] == SKIP


def test_new_release_with_few_votes_waits():
    # 8.2 on 3k votes: adjusted ~7.2, so not yet a Go even with good critics.
    assert state_of(film(8.2, 3_000, meta=80))[0] == WAIT


def test_strong_film_without_critics_waits():
    assert state_of(film(8.0, 50_000))[0] == WAIT


def test_many_votes_and_weak_critics_is_skip():
    assert state_of(film(7.6, 50_000, meta=50))[0] == SKIP


def test_mediocre_film_is_skip():
    assert state_of(film(6.8, 50_000, meta=70))[0] == SKIP


def test_dubbed_only_is_skip_even_if_great():
    assert state_of(film(8.5, 200_000, meta=90, dubbed=True))[0] == SKIP


def test_cut_offs_are_inclusive():
    assert state_of(film(7.4, 1_000_000, meta=65))[0] == GO  # adjusted 7.40, Metascore at 65
    assert state_of(film(7.4, 1_000_000, rt=80))[0] == GO
    assert state_of(film(7.3, 2_000))[0] == WAIT


# --- Who it suits ---------------------------------------------------------------------------


def test_tags_from_genres():
    assert tag_of(film(genres=["Comedy"]))[0] == WIFE
    assert tag_of(film(genres=["Thriller"]))[0] == PHILIP
    assert tag_of(film(genres=["Drama", "Romance"]))[0] == BOTH
    assert tag_of(film(genres=["Horror"]))[0] is None


def test_high_critics_score_counts_for_philip():
    assert tag_of(film(genres=["Animation"], meta=85))[0] == BOTH


def test_heavy_note_from_war_or_long_runtime():
    assert tag_of(film(genres=["War", "Drama"]))[1] is True
    assert tag_of(film(genres=["Comedy"], runtime=158))[1] is True
    assert tag_of(film(genres=["Comedy"], runtime=150))[1] is False


def test_heavy_never_lowers_the_state():
    f = film(8.3, 400_000, meta=88, genres=["War", "History"], runtime=180)
    assert state_of(f)[0] == GO


# --- The week ---------------------------------------------------------------------------------


def test_week_where_nothing_is_a_go():
    week = decide(
        [
            film(6.2, 30_000, meta=55, imdb_id="tt1"),
            film(8.1, 2_000, meta=80, imdb_id="tt2"),  # Wait
            film(7.0, 90_000, meta=70, imdb_id="tt3"),
        ],
        RUN,
    )
    assert week.go == []
    assert [v.film.imdb_id for v in week.wait] == ["tt2"]
    assert len(week.skip) == 2


def test_both_goes_to_the_top():
    week = decide(
        [
            film(8.5, 300_000, meta=90, genres=["Thriller"], imdb_id="tt1"),
            film(7.6, 100_000, meta=70, genres=["Comedy", "Drama"], imdb_id="tt2"),
        ],
        RUN,
    )
    assert [v.film.imdb_id for v in week.go] == ["tt2", "tt1"]


def test_last_weeks_wait_now_a_go_is_flagged():
    week = decide([film(7.9, 42_000, meta=81, imdb_id="tt9")], RUN, previous_waits={"tt9"})
    assert week.go[0].was_wait


def test_unrated_real_films_are_listed_but_shows_and_dubbed_kids_films_are_not():
    week = decide(
        [
            film(imdb_id=None, title="ישראלי"),  # no match: could not rate
            film(imdb_id="tt5", title="חדש מאוד"),  # matched, no IMDb rating yet
            film(imdb_id=None, chains=("Hot Cinema",), title="הצגה"),  # Hot-only: a show
            film(imdb_id=None, dubbed=True, title="מדובב"),  # dubbed only: skipped quietly
        ],
        RUN,
    )
    assert sorted(f.title for f in week.could_not_rate) == sorted(["ישראלי", "חדש מאוד"])


def test_only_at_names_the_branch_when_the_data_gives_one():
    one_branch = film(7.9, 42_000, meta=81, chains=("Rav-Chen",), branches=("רב חן דיזינגוף",))
    one_chain = film(7.9, 42_000, meta=81, chains=("Lev",), imdb_id="tt2")
    week = decide([one_branch, one_chain], RUN)
    assert sorted(v.only_at for v in week.go) == ["Lev", "רב חן דיזינגוף"]


# --- Re-releases ------------------------------------------------------------------------------


def test_re_release_is_never_a_go_and_gets_its_own_list():
    week = decide(
        [
            film(8.0, 1_000_000, meta=74, genres=["Science Fiction"], imdb_id="tt1", year=2021),
            film(7.9, 800_000, meta=84, genres=["Animation"], imdb_id="tt2", year=2001),
            film(6.0, 50_000, meta=50, imdb_id="tt3", year=2026),
        ],
        RUN,
    )
    assert week.go == [] and week.wait == []
    assert [v.film.imdb_id for v in week.back] == ["tt1", "tt2"]


def test_last_years_film_is_still_new():
    week = decide([film(7.9, 42_000, meta=81, year=2025)], RUN)
    assert len(week.go) == 1 and week.back == []


def test_dubbed_only_re_release_is_not_listed():
    week = decide([film(7.9, 800_000, meta=84, dubbed=True, year=2001)], RUN)
    assert week.back == [] and len(week.skip) == 1


def test_only_re_releases_that_pass_the_go_bar_are_listed():
    week = decide(
        [
            film(8.0, 1_000_000, meta=74, imdb_id="tt1", year=2021),  # passes the Go bar
            film(7.0, 500_000, meta=70, imdb_id="tt2", year=2010),  # IMDb too low
            film(8.0, 500_000, meta=55, imdb_id="tt3", year=2010),  # critics too low
            film(8.0, 500_000, imdb_id="tt4", year=2010),  # no critics score
        ],
        RUN,
    )
    assert [v.film.imdb_id for v in week.back] == ["tt1"]
    assert sorted(v.film.imdb_id for v in week.skip) == ["tt2", "tt3", "tt4"]
    assert week.go == [] and week.wait == []
