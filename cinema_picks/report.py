"""The weekly message (in Hebrew, for the Telegram group) and a run report (English, for the log)."""

from __future__ import annotations

from .collect import Collection
from .decide import BOTH, PHILIP, WIFE, Verdict, Week, release_year

CHAIN_NAMES_HE = {
    "Planet": "פלאנט",
    "Rav-Chen": "רב חן",
    "Cinema City": "סינמה סיטי",
    "Lev": "לב",
    "Hot Cinema": "הוט סינמה",
}
# Shown after each Go and Wait. "Wife" stays generic until Philip gives the name to use.
TAG_LABELS_HE = {BOTH: "לשניכם", PHILIP: "לפיליפ", WIFE: "לבת הזוג"}


def votes_short(votes: int) -> str:
    if votes < 1_000:
        return str(votes)
    if votes < 10_000:
        return f"{votes / 1000:.1f}k".replace(".0k", "k")
    if votes < 1_000_000:
        return f"{round(votes / 1000)}k"
    return f"{votes / 1_000_000:.1f}M"


def critics_label(v: Verdict) -> str:
    f = v.film
    if f.metascore is not None:
        return f"Metascore {f.metascore}"
    if f.rotten_tomatoes is not None:
        return f"Rotten Tomatoes {f.rotten_tomatoes}%"
    return "אין עדיין ציון מבקרים"


def line(v: Verdict, label: str) -> str:
    f = v.film
    parts = [label, f.title, f"IMDb {f.imdb_rating:.1f} ({votes_short(f.imdb_votes)} הצבעות)"]
    parts.append(critics_label(v))
    if v.tag:
        parts.append(TAG_LABELS_HE[v.tag] + (", כבד" if v.heavy else ""))
    elif v.heavy:
        parts.append("כבד")
    if v.only_at:
        parts.append("רק ב" + CHAIN_NAMES_HE.get(v.only_at, v.only_at))
    if v.was_wait:
        parts.append("בשבוע שעבר: לחכות")
    return " | ".join(parts)


def back_item(v: Verdict) -> str:
    """A re-release: title, its year and IMDb rating. Never a Go, so no verdict word."""
    f = v.film
    return f"{f.title} ({release_year(f)}, IMDb {f.imdb_rating:.1f})"


def message(week: Week, collection: Collection) -> str:
    """The text the group gets."""
    broken = [CHAIN_NAMES_HE.get(c, c) for c in collection.below_floor]
    if not collection.trustworthy:
        text = [
            "לא הצלחנו לבדוק השבוע.",
            f"נאספו רק {len(collection.films)} סרטים מכל הרשתות, פחות מדי כדי לסמוך על התוצאה.",
        ]
        if broken:
            text.append("רשתות בבעיה: " + ", ".join(broken))
        return "\n".join(text)

    lines = []
    if not week.go:
        lines.append("אין השבוע סרט ששווה ללכת אליו.")
    lines.append(f"השבוע: {len(week.go)} ללכת, {len(week.wait)} לחכות")
    lines += [line(v, "ללכת") for v in week.go]
    lines += [line(v, "לחכות") for v in week.wait]
    if week.back:
        lines.append("חוזרים לקולנוע: " + ", ".join(back_item(v) for v in week.back))
    if week.could_not_rate:
        lines.append("לא הצלחנו לדרג: " + ", ".join(f.title for f in week.could_not_rate))
    if broken:
        lines.append("לא נבדקו כראוי השבוע: " + ", ".join(broken))
    return "\n".join(lines)


def run_report(collection: Collection, week: Week, warnings: list[str]) -> str:
    """A short English summary of the run, for the terminal or the CI log."""
    films = collection.films
    matched = sum(1 for f in films if f.imdb_id)
    rated = sum(1 for f in films if f.imdb_rating is not None)
    out = [
        "Films per chain: "
        + ", ".join(f"{c} {n}" for c, n in collection.chain_counts.items()),
        f"Distinct films: {len(films)}; matched to IMDb: {matched}; with an IMDb rating: {rated}",
        (
            f"Go {len(week.go)}, Wait {len(week.wait)}, Skip {len(week.skip)}, "
            f"back in cinemas {len(week.back)}, could not rate {len(week.could_not_rate)}"
        ),
    ]
    for chain, err in collection.errors.items():
        out.append(f"ERROR {chain}: {err}")
    if collection.below_floor:
        out.append("Below floor: " + ", ".join(collection.below_floor))
    out += [f"WARNING {w}" for w in warnings]
    return "\n".join(out)


def details(week: Week) -> str:
    """Every rated film with its numbers, for checking the rule by eye."""
    rows = []
    groups = (("Go", week.go), ("Wait", week.wait), ("Back", week.back), ("Skip", week.skip))
    for state, verdicts in groups:
        for v in sorted(verdicts, key=lambda v: -(v.film.imdb_rating or 0)):
            f = v.film
            adj = f"{v.adjusted:.2f}" if v.adjusted is not None else "-"
            meta = f.metascore if f.metascore is not None else "-"
            rt = f"{f.rotten_tomatoes}%" if f.rotten_tomatoes is not None else "-"
            rows.append(
                f"{state:<4} | {f.tmdb_title} ({f.tmdb_year}) | IMDb {f.imdb_rating} "
                f"/ {f.imdb_votes} votes / adj {adj} | Meta {meta} | RT {rt} | "
                f"{v.tag or '-'}{' heavy' if v.heavy else ''} | {', '.join(f.chains)}"
                f"{' | dubbed only' if f.only_dubbed else ''}"
            )
    for f in week.could_not_rate:
        rows.append(f"N/A  | {f.title} | {', '.join(f.english_titles) or '-'} | {', '.join(f.chains)}")
    return "\n".join(rows)
