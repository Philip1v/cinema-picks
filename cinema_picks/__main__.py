"""Run the weekly check and print the verdict: python -m cinema_picks"""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import date, datetime
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

from . import report
from .collect import collect
from .decide import decide
from .enrich import enrich
from .http import make_session
from .match import Tmdb, match_all


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="This week's movie verdict for Israeli cinemas.")
    parser.add_argument("--date", help="run date, YYYY-MM-DD (default: today in Israel)")
    parser.add_argument("--details", action="store_true", help="also list every film's numbers")
    parser.add_argument("-v", "--verbose", action="store_true", help="show progress")
    args = parser.parse_args(argv)

    load_dotenv()
    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING,
        format="%(levelname)s %(name)s: %(message)s",
        stream=sys.stderr,
    )
    run_date = (
        date.fromisoformat(args.date)
        if args.date
        else datetime.now(ZoneInfo("Asia/Jerusalem")).date()
    )

    session = make_session()
    collection = collect(session, run_date)
    collection.films = match_all(Tmdb(session), collection.films, run_date)
    warnings = enrich(session, collection.films)
    week = decide(collection.films, run_date)

    print(report.message(week, collection))
    print("\n---", file=sys.stderr)
    print(report.run_report(collection, week, warnings), file=sys.stderr)
    if args.details:
        print("\n" + report.details(week), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
