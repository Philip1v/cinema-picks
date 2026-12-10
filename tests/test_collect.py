"""Readers and merging, on small samples shaped like the real chain pages. No network."""

from datetime import date

from cinema_picks.collect import check_floors, merge, titles
from cinema_picks.collect.cinema_city import parse_records
from cinema_picks.collect.hot import parse as parse_hot
from cinema_picks.collect.lev import parse as parse_lev
from cinema_picks.collect.planet import parse_films
from cinema_picks.config import Floors
from cinema_picks.models import FUTURE, NOW, UNKNOWN, Listing

RUN = date(2026, 12, 10)


# --- Titles ---------------------------------------------------------------------------------


def test_dub_markers_are_removed():
    assert titles.clean_hebrew_title("הקס: עולם מכושף-מדובב לרוסית") == "הקס: עולם מכושף"
    assert titles.clean_hebrew_title("חתול תעלול – מדובב") == "חתול תעלול"
    assert titles.clean_hebrew_title("חתול תעלול מדובב לערבית - القط ذو القبعة") == "חתול תעלול"
    assert titles.clean_hebrew_title("חתול תעלול-אנגלית") == "חתול תעלול"
    assert titles.clean_hebrew_title("שרק - חגיגות 25 שנה!") == "שרק"
    assert titles.clean_english_title("The Cat in the Hat Dubbed") == "The Cat in the Hat"
    assert titles.is_dubbed_title("הקסם הצפוני-מדובב")
    assert not titles.is_dubbed_title("הקסם הצפוני")


def test_english_title_rejects_other_scripts():
    assert titles.clean_english_title("Билли и мир магии") is None
    assert titles.clean_english_title("הבדחן") is None


def test_non_films_are_recognised():
    assert titles.is_non_film("מיקי גבע - סטנדאפ")
    assert titles.is_non_film("לינור אברגיל – הרצאה")
    assert titles.is_non_film("אופרה בשלייקס: חליל הקסם")
    assert titles.is_non_film("מרתון חולית: חלק 1+2")
    assert titles.is_non_film("טרום בכורה מיוחד למנויי לב – פיורד")
    assert titles.is_non_film("הקרנה בהפתעה", "Surprise Screening")
    assert titles.is_non_film("האגר - ארץ - שיח יוצרים")
    assert not titles.is_non_film("משחקי הרעב: זריחה על האסיף")


def test_merge_key_ignores_punctuation_and_other_scripts():
    assert titles.merge_key("Behemoth!") == titles.merge_key("behemoth")
    assert titles.merge_key("Minions & Monsters") == titles.merge_key("minions monsters")
    assert titles.merge_key("לאן لوين") == "לאן"


# --- Readers --------------------------------------------------------------------------------

PLANET_FILMS = [
    {
        "id": "7803s2r",
        "name": "משחקי הרעב: זריחה על האסיף",
        "link": "https://www.planetcinema.co.il/films/the-hunger-games-sunrise-on-the-reaping/7803s2r",
        "releaseYear": "2026",
        "releaseDate": "2026-11-19T00:00:00",
        "length": 158,
    },
    {
        "id": "8105s2r",
        "name": "חולית: חלק שלישי",
        "link": "https://www.planetcinema.co.il/films/dune-part-three/8105s2r",
        "releaseYear": "2026",
        "releaseDate": "2026-12-15T00:00:00",
    },
    {
        "id": "8297d2r1",
        "name": "БИЛЛИ И МИР МАГИИ - Hexed",
        "link": "https://www.planetcinema.co.il/films/hexed/8297d2r1",
        "releaseYear": "2026",
        "releaseDate": "2026-12-10T00:00:00",
    },
    {
        "id": "1111s2r",
        "name": "סרט שירד",
        "link": "https://www.planetcinema.co.il/films/gone/1111s2r",
        "releaseYear": "2026",
        "releaseDate": "2026-08-01T00:00:00",
    },
]


def test_planet_reader():
    shows = {
        "7803s2r": {"branches": {"פלאנט אילון", "פלאנט חיפה"}, "original": True},
        "8105s2r": {"branches": {"פלאנט אילון"}, "original": True},  # preview before opening
        "8297d2r1": {"branches": {"פלאנט חיפה"}, "original": False},
    }
    listings = {l.source_id: l for l in parse_films(PLANET_FILMS, shows, "Planet", RUN)}
    assert "1111s2r" not in listings  # no screenings this week
    hunger = listings["7803s2r"]
    assert hunger.status == NOW
    assert hunger.english_title == "the hunger games sunrise on the reaping"
    assert hunger.year == 2026
    assert hunger.branches == ["פלאנט אילון", "פלאנט חיפה"]
    assert listings["8105s2r"].status == FUTURE
    russian = listings["8297d2r1"]
    assert russian.english_title == "hexed" and not russian.has_original


def cc_record(id, name, english, start, next_show, dub=None, type_id=1, category="דרמה"):
    return {
        "id": id,
        "name": name,
        "additionalName": english,
        "dateStarted": start,
        "closestPresentationDateTime": next_show,
        "dubLanguageISO": dub,
        "featureTypeId": type_id,
        "categoryName": category,
        "duration": 100,
        "releaseYear": None,
    }


def test_cinema_city_reader():
    records = [
        cc_record(1, "תעתוע", "Verity", "2026-10-01", "2026-12-10T23:40:00"),
        cc_record(2, "הקס: עולם מכושף-מדובב", "Hexed", "2026-12-03", "2026-12-10T15:00:00", dub="he"),
        cc_record(3, "הנוקמים: עלייתו של ד\"ר דום", "Avengers: Doomsday", "2026-12-16", "2026-12-16T11:20:00"),
        cc_record(4, "סרט שירד", "Gone", "2026-08-01", None),
        cc_record(5, "סינדרלה - המחזמר", None, "2026-12-01", "2026-12-30T10:00:00", type_id=3),
        cc_record(6, "אלי פיניש - מופע חדש!", None, "2026-12-01", "2026-12-31T21:30:00", category="SHOW"),
    ]
    listings = {l.source_id: l for l in parse_records(records, RUN)}
    assert set(listings) == {"1", "2", "3"}
    assert listings["1"].status == NOW and listings["1"].english_title == "Verity"
    assert listings["2"].hebrew_title == "הקס: עולם מכושף" and not listings["2"].has_original
    assert listings["3"].status == FUTURE


LEV_HTML = """
<div id="tab-1" class="tab-content current"><ul>
<li class="featureItem"><a class="movieLink" href="/movies/a/"><div class="movieName">פרימוורה</div>
  <div class="englishName">Primavera</div></a></li>
<li class="featureItem"><a class="movieLink" href="/movies/b/"><div class="movieName">חתול תעלול – מדובב</div>
  <div class="englishName">The Cat in the Hat Dubbed</div></a></li>
<li class="featureItem"><a class="movieLink" href="/movies/c/"><div class="movieName">הקרנה בהפתעה</div>
  <div class="englishName">Surprise Screening</div></a></li>
</ul></div>
<div id="tab-2" class="tab-content"><ul>
<li class="featureItem"><a class="movieLink" href="/movies/d/"><div class="movieName">בקרוב</div>
  <div class="englishName">Coming Soon</div></a></li>
</ul></div>
"""


def test_lev_reader_reads_only_the_now_tab():
    listings = parse_lev(LEV_HTML)
    assert [(l.hebrew_title, l.english_title, l.has_original) for l in listings] == [
        ("פרימוורה", "Primavera", True),
        ("חתול תעלול", "The Cat in the Hat", False),
    ]
    assert all(l.status == UNKNOWN for l in listings)


HOT_HTML = """
<a href="https://hotcinema.co.il/movie/3530/avengers:-doomsday"><img alt="banner"></a>
<a href="/movie/3581/the-hunger-games:-sunrise-on-the-reaping"><img alt="משחקי הרעב: זריחה על האסיף"></a>
<a href="/movie/3581/the-hunger-games:-sunrise-on-the-reaping#order-panel">רכישת כרטיסים</a>
<a href="/movie/3798/hexed"><img alt="הקס: עולם מכושף מדובב לעברית"></a>
<a href="/movie/3944/%D7%94%D7%91%D7%93%D7%97%D7%9F"><img alt="הבדחן"></a>
<a href="/movie/3195/%D7%9E%D7%99%D7%A7%D7%99"><img alt="מיקי גבע - סטנדאפ"></a>
"""


def test_hot_reader():
    listings = parse_hot(HOT_HTML)
    got = [(l.hebrew_title, l.english_title, l.has_original) for l in listings]
    assert got == [
        ("משחקי הרעב: זריחה על האסיף", "the hunger games: sunrise on the reaping", True),
        ("הקס: עולם מכושף", "hexed", False),
        ("הבדחן", None, True),  # Hebrew slug: kept only if another chain has it
    ]


# --- Merging --------------------------------------------------------------------------------


def L(chain, he, en=None, status=UNKNOWN, original=True, start=None):
    return Listing(
        chain=chain, hebrew_title=he, raw_title=he, english_title=en,
        status=status, has_original=original, start_date=start,
    )


def test_dubbed_and_original_entries_fold_into_one_film():
    films = merge(
        [
            L("Planet", "הקס: עולם מכושף", "hexed", NOW),
            L("Cinema City", "הקס: עולם מכושף", "Hexed", NOW, original=False),
            L("Cinema City", "הקס: עולם מכושף", None, NOW, original=False),  # Russian dub
            L("Lev", "הקס: עולם מכושף", "Hexed", original=False),
        ],
        RUN,
    )
    assert len(films) == 1
    assert films[0].chains == ["Cinema City", "Lev", "Planet"]
    assert not films[0].only_dubbed


def test_film_shown_only_dubbed():
    films = merge([L("Planet", "הקסם הצפוני", "north", NOW, original=False),
                   L("Lev", "הקסם הצפוני", "North", original=False)], RUN)
    assert films[0].only_dubbed


def test_english_or_hebrew_title_links_entries():
    films = merge([L("Planet", "פנתר כפול", "panther", NOW), L("Lev", "פנתר כפול", "Double Panther"),
                   L("Hot Cinema", "שבורות", "the wrong girls"), L("Planet", "שבורות", "the wrong girls", NOW)], RUN)
    assert sorted(len(f.listings) for f in films) == [2, 2]


def test_presale_is_dropped_even_where_a_chain_lists_it_as_now():
    films = merge([L("Planet", "הנוקמים", "avengers doomsday", FUTURE, start=date(2026, 12, 17)),
                   L("Lev", "הנוקמים", "Avengers: Doomsday")], RUN)
    assert films == []


def test_chain_opening_later_does_not_count_as_showing():
    films = merge([L("Planet", "שבורות", "the wrong girls", NOW),
                   L("Cinema City", "שבורות", "The Wrong Girls", FUTURE, start=date(2026, 12, 24))], RUN)
    assert films[0].chains == ["Planet"]


def test_hot_only_entry_without_english_slug_is_dropped():
    films = merge([L("Hot Cinema", "כובע הקסמים"), L("Hot Cinema", "הבדחן"), L("Planet", "הבדחן", None, NOW)], RUN)
    assert [f.title for f in films] == ["הבדחן"]


def test_floors_report_broken_chains_and_too_few_films():
    films = merge([L("Planet", f"סרט {i}", f"film {i}", NOW) for i in range(30)], RUN)
    c = check_floors(films, {"Lev": "HTTPError"}, Floors())
    assert "Cinema City" in c.below_floor and "Lev" in c.below_floor and "Planet" not in c.below_floor
    assert not c.trustworthy
