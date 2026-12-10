"""Tunable values in one place. Starting values come from PLAN.md and are tuned in Phase 3."""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Rules:
    # Bayesian shrink of the IMDb rating toward a neutral prior.
    prior_rating: float = 6.5  # C
    prior_votes: int = 5_000  # m
    # Go needs both signals.
    go_min_adjusted_imdb: float = 7.3
    go_min_metascore: int = 65
    go_min_rotten_tomatoes: int = 80  # used only when there is no Metascore
    # Wait: promising, but too early to trust.
    wait_min_raw_imdb: float = 7.3
    wait_max_votes: int = 10_000
    # "Who it suits".
    critics_acclaim_metascore: int = 75  # a high critics score also counts for Philip
    critics_acclaim_rotten_tomatoes: int = 90
    heavy_min_runtime: int = 151  # longer than 150 minutes
    # Re-release: first released this many calendar years or more before the run date
    # (Dune 2021, Shrek 2001). Never a Go or Wait; listed apart only if it passes the Go bar.
    rerelease_min_age_years: int = 2


@dataclass(frozen=True)
class Floors:
    """Minimum films per chain before the chain is reported as broken."""

    per_chain: dict = field(
        default_factory=lambda: {
            "Planet": 20,
            "Cinema City": 25,
            "Lev": 12,
            "Hot Cinema": 20,
            # Rav-Chen has no floor: only ~14 films, all also at Planet.
        }
    )
    # Below this many films in total, send "Could not check this week" instead of a verdict.
    total: int = 40


RULES = Rules()
FLOORS = Floors()

# How many days ahead count as "this week" (Thursday to Wednesday).
WEEK_DAYS = 7
