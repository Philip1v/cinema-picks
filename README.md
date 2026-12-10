# Cinema Picks

A weekly verdict on which movies in Israeli cinemas are worth going to. See [PLAN.md](PLAN.md) for the design.

## Run it

Needs Python 3.11 or newer.

```bash
pip install -r requirements.txt
cp .env.example .env   # then put your TMDB token and OMDb key in .env
python -m cinema_picks
```

The verdict (in Hebrew) goes to the screen. A short run report follows it. Useful options:

- `--details` lists every film with its IMDb rating, votes, adjusted rating and critics scores.
- `--date 2026-12-17` checks a different day.
- `-v` shows progress.

A run takes about a minute: it reads five chains' sites, about 130 pages in all.

## Tests

```bash
python -m pytest
```

## How it works

1. **Collect** (`cinema_picks/collect/`): one reader per chain (Planet and Rav-Chen share one), merged into one list of films. Dubbed versions fold into the original; live shows and special screenings are dropped.
2. **Match** (`match.py`): each film is found on TMDB by English title and year, with the Hebrew title as a cross-check; TMDB gives the IMDb ID and genres.
3. **Enrich** (`enrich.py`): IMDb rating and votes from IMDb's daily datasets; Metascore and Rotten Tomatoes from OMDb.
4. **Decide** (`decide.py`): Go, Wait or Skip, plus who it suits and where it shows. The numbers live in `config.py`.

## Credits

This product uses the TMDB API but is not endorsed or certified by TMDB. Ratings come from the [IMDb non-commercial datasets](https://developer.imdb.com/non-commercial-datasets) (personal, non-commercial use) and the [OMDb API](https://www.omdbapi.com) (CC BY-NC 4.0).
