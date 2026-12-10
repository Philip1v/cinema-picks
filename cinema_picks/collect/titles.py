"""Title clean-up shared by all chain readers: dub markers, non-film events, merge keys."""

from __future__ import annotations

import re
import unicodedata

# "-מדובב", "– מדובב", "מדובב לעברית", "-מדובב לרוסית", "מדובב לצרפתי"... Anything after the
# marker (a Russian or Arabic title, "הקרנה רגישה") is dropped from the clean title.
_DUB_HE = re.compile(r"\s*[-–]?\s*מדובב\b.*$")
_DUB_EN = re.compile(r"\s*[-–]?\s*\bdubbed\b.*$", re.IGNORECASE)
# "-אנגלית" / " אנגלית" marks the original English version, next to a dubbed one.
_ENGLISH_VERSION = re.compile(r"\s*[-–]?\s*אנגלית\s*$")
# Anniversary re-release labels, so "שרק - חגיגות 25 שנה!" merges with "שרק".
_ANNIVERSARY_HE = re.compile(r"\s*[-–]?\s*חגיגות\s+\d+\s+שנה!?\s*$")
_ANNIVERSARY_EN = re.compile(r"\s*[-–(]?\s*\d+(st|nd|rd|th)?\s+ann+iversary\)?\s*$", re.IGNORECASE)

# Non-film events: live shows, lectures, opera, marathons, special screenings.
NON_FILM_WORDS_HE = (
    "סטנדאפ",
    "סטנד אפ",
    "סטנד-אפ",
    "הרצאה",
    "מופע",
    "הצגה",
    "המחזמר",
    "אופרה",
    "מרתון",
    "טרום בכורה",
    "הקרנה רגישה",
    "הקרנה בהפתעה",
    "שיח יוצר",
    "מפגש יוצר",
    "מפגש עם",
    "סינמה נוסטלגיה",
    "סינמה אישי",
    "מחווה",
    "מגיע לעשות",
    "מגיעה לעשות",
    "סילבסטר",
    "קומדי בר",
)
NON_FILM_WORDS_EN = (
    "surprise screening",
    "comedy bar",
    "comedy-bar",
    "marathon",
)

_HEBREW = re.compile(r"[֐-׿]")
_LATIN = re.compile(r"[A-Za-z]")
_CYRILLIC = re.compile(r"[Ѐ-ӿ]")


def is_dubbed_title(title: str) -> bool:
    return bool(re.search(r"מדובב", title) or re.search(r"\bdubbed\b", title, re.IGNORECASE))


def clean_hebrew_title(title: str) -> str:
    t = " ".join(title.split())
    t = _DUB_HE.sub("", t)
    t = _ENGLISH_VERSION.sub("", t)
    t = _ANNIVERSARY_HE.sub("", t)
    return t.strip(" -–")


def clean_english_title(title: str | None) -> str | None:
    if not title:
        return None
    t = " ".join(title.split())
    if not _LATIN.search(t) or _HEBREW.search(t) or _CYRILLIC.search(t):
        return None  # Not an English title (Hebrew repeated, or a Russian dub's title).
    t = _DUB_EN.sub("", t)
    t = _ANNIVERSARY_EN.sub("", t)
    return t.strip(" -–") or None


def slug_to_title(slug: str) -> str | None:
    """'the-hunger-games:-sunrise-on-the-reaping' -> 'the hunger games: sunrise on the reaping'."""
    t = slug.replace("-", " ").strip()
    return clean_english_title(t)


def is_non_film(*titles: str | None) -> bool:
    for title in titles:
        if not title:
            continue
        low = title.lower()
        if any(w in title for w in NON_FILM_WORDS_HE) or any(w in low for w in NON_FILM_WORDS_EN):
            return True
    return False


def merge_key(title: str | None) -> str | None:
    """A loose key for comparing titles across chains: letters and digits only, lower case.

    Arabic and Cyrillic parts are dropped ("לאן لوين" -> "לאן").
    """
    if not title:
        return None
    t = unicodedata.normalize("NFKC", title).lower().replace("&", " and ")
    out = []
    for ch in t:
        if ch.isalnum() and not ("؀" <= ch <= "ۿ" or "Ѐ" <= ch <= "ӿ"):
            out.append(ch)
        else:
            out.append(" ")
    key = " ".join("".join(out).split())
    key = key.replace(" and ", " ")
    return key or None


def has_hebrew(text: str) -> bool:
    return bool(_HEBREW.search(text))


def has_cyrillic(text: str) -> bool:
    return bool(_CYRILLIC.search(text))
