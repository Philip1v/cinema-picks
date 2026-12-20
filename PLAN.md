# Cinema Picks — Build Plan

Dec 9, 2026 · Philip Ivahiv

## How this plan gets built

Claude Code builds the tool, one phase per session. Philip is not a developer; he does only the steps that need his own accounts. Once built, the weekly job is a plain script with no AI in it, so it costs no tokens to run.

**Rules for Claude Code**

1. One phase per session. Stop at the phase's "Done when" line, show the result and wait for Philip's go-ahead.
2. Before writing code, restate the phase in a few lines and flag anything in this plan that turns out to be wrong.
3. Read cinema sites with plain HTTP requests from code. No browser automation. Never scrape imdb.com; use the IMDb datasets.
4. Keys live only in environment variables: a .env file locally, GitHub Actions secrets in CI. Never commit them.
5. Code, comments, README and commit messages are in English.
6. End each phase with a short summary in plain words, written for a non-developer: what was built, how to run it, what to check.
7. Commit at the end of each phase.

**Philip's part**

- [x] Create a GitHub repo for the project.
- [x] Sign up for a free TMDB key. The code uses the **API Read Access Token** (the long one, sent as `Authorization: Bearer`), not the short API Key.
- [x] Sign up for a free OMDb API key (needed to finish Phase 1).
- [ ] Before Phase 2, activate CallMeBot for WhatsApp on his phone and add WHATSAPP_PHONE and CALLMEBOT_API_KEY to the cinema-picks environment. Claude Code walks him through it if it isn't done yet.
- [ ] Add the keys as GitHub Actions secrets, under the names Claude Code gives.
- [ ] In Phase 3, download his IMDb ratings export.
- [ ] Approve each phase before the next one starts.

Kickoff prompt for the first session:

```
Read PLAN.md and follow "How this plan gets built". Do Phase 0 only, then stop and report what you found.
```

## Goal and success criteria

Every Thursday, one message answers one question: is any movie in Israeli cinemas worth going to this week? "Nothing worth it this week" is a normal answer. The tool never fills the slot with a best of a weak week.

The tool is working when:

- It covers every major chain, not one: Planet, Rav-Chen, Cinema City, Lev and Hot Cinema (confirmed in Phase 0). Movieland is dropped: its site blocks plain HTTP requests.
- Every "Go" rests on two independent signals: audiences (IMDb) and critics (Metacritic or Rotten Tomatoes).
- A new release with too few votes is held as "Wait", not judged on its early, inflated score.
- The message lands Thursday morning, when new releases open in Israel, on Philip's WhatsApp. It is for him only; he passes picks on to his wife.
- It runs for free and needs no attention in a normal week.

Out of scope for v1: showtimes, ticket booking and TV series.

## Decision logic

Each movie gets one of three states: **Go**, **Wait** or **Skip**. The week's message lists only Go and Wait movies. With no Go, it opens with "Nothing worth it this week".

**Confidence comes from vote count, not from the calendar.** IMDb itself notes that early ratings skew high because fans vote first, and drift down over the following months ([IMDb help](https://help.imdb.com/article/imdb/track-movies-tv/why-do-the-user-ratings-on-many-movies-and-tv-shows-seem-to-decrease-over-time/G4SK7DG5EA35B4GF)). Waiting a fixed two weeks is a rough proxy. Many films open in Israel after their US release and arrive with plenty of votes, while others need longer. The tool therefore shrinks each IMDb rating toward a neutral prior, the same idea IMDb once used for its Top 250:

```
adjusted = v / (v + m) * R + m / (v + m) * C
```

R is the IMDb rating, v its vote count, C a neutral prior (start at 6.5) and m the votes needed before R counts fully (start at 5,000). A 8.4 on 800 votes lands near 6.8. The same 8.4 on 60,000 votes stays near 8.3.

**Critics are the second, independent signal.** Metascore (0 to 100) comes first; the Rotten Tomatoes critics score is the fallback. Critics review before release, so their score does not inflate the way early fan votes do.

| State | Rule (starting values, tuned in Phase 3) | In the message |
| --- | --- | --- |
| Go | Adjusted IMDb at least 7.3 and Metascore at least 65 (or Rotten Tomatoes at least 80% if no Metascore) | Listed first, with both scores, who it suits and, if only one chain shows it, where |
| Wait | Raw IMDb at least 7.3, but fewer than 10,000 votes or no critics score yet | "Promising, too early to trust". Rechecked next week |
| Skip | Everything else, and any film shown only in a dubbed version | Not shown |

A Wait movie is stored and rechecked each week. When it becomes Go, the message says so: "Last week's Wait is now a Go". This makes the "go two weeks later" idea automatic.

**Who it suits.** Each Go and Wait gets a tag from its genres. Genre is a rough proxy, so the tag never changes the state, only the label:

- **Wife**: Action, Adventure, Animation, Fantasy, Science Fiction, Comedy, Romance and lighter Drama.
- **Philip**: Drama, Mystery, Thriller, Crime, History. A high critics score also counts, since critics reward story and characters. Heavy films (War or History genres, or longer than 150 minutes, as a starting rule) keep their tag and get a "heavy" note, so both know what to expect. Heavy never lowers a film's state.
- **Both**: tags from both lists. These go to the top.

**Where it shows.** The tool records which chains show each film. When only one chain shows it, the message says so, naming the branch where the chain's data gives it (for example "only at Rav-Chen Dizengoff"), otherwise the chain ("only at Lev").

**Back in cinemas.** Re-releases of older films (released two or more years before) are never Go or Wait. Only those that would pass the Go bar (adjusted IMDb and critics) get a "Back in cinemas" line with their year, in the week they first appear; the rest are skipped.

**Could not rate.** Real films that could not be matched or rated are listed at the end. Live shows, lectures and other non-film events are filtered out before matching and never appear.

Sample message (the bot writes in Hebrew, with titles as the cinemas list them):

```
This week: 1 Go, 1 Wait
Go   | <title> | IMDb 7.9 (42k votes) | Metascore 81 | Both
Wait | <title> | IMDb 8.2 (3k votes)  | no critics yet | Philip | only at Lev
Could not rate: <title>, <title>
```

## Data sources

Ratings, IDs and genres come from free, official sources. No chain offers an official data feed, but each chain's website lists what is playing, and a script can read it with plain HTTP. Phase 0 checked every chain and TMDB; the full findings are in [docs/phase0-report.md](docs/phase0-report.md).

**What is playing comes from the chain sites.** TMDB "now playing" for Israel was tested in Phase 0 and listed only 31 of about 65 films actually showing, missing major titles. It is not used for listings.

| Chain | Reader (plain HTTP) | Gives | Notes |
| --- | --- | --- | --- |
| Planet (6 cinemas) | JSON the site itself calls: `https://www.planetcinema.co.il/il/data-api-service/v1/quickbook/10100/films/until/{date}?attr=&lang=he_IL` | Hebrew title, English slug, release date, original and dubbed languages | Best source. One entry per film, dub folded in. The list includes presales, so keep only films released on or before the run date. Planet moved from yesplanet.co.il |
| Rav-Chen (2 cinemas) | Same reader as Planet, tenant 10104: `https://www.rav-hen.co.il/rh/data-api-service/v1/quickbook/10104/films/until/{date}?attr=&lang=he_IL` | Same as Planet | Only Givatayim and Dizengoff remain. Kept because chain-only films do happen |
| Cinema City | Sitemap `dynamic-movie_..._sitemap.xml` lists every movie page; each page's HTML carries a full record | Hebrew title, English title, original and dub language, start date, next screening, genres, runtime | The home page and "now playing" page render only 15 titles; the rest load by script. About 117 pages of ~1.3 MB a week. Showing now = start date on or before the run date and a next screening present |
| Lev | `https://www.lev.co.il/movie/`, the "now" tab | Hebrew title, English title | Art-house films found at no other chain |
| Hot Cinema | `https://www.hotcinema.co.il/ShowingNow` | Hebrew title, English slug in the link | About half the entries are stand-up, lectures and kids' plays |
| Movieland | None | Nothing | Dropped: every page returns a Cloudflare browser check |

Dubbed versions are marked differently per chain: "-מדובב" at Cinema City and Lev, "מדובב לעברית" at Hot, and a `languages.dubbed` field at Planet and Rav-Chen. Russian, French and Arabic dubs also appear as separate entries. All are merged with the original before matching.

| Need | Source | Cost and limits | Notes |
| --- | --- | --- | --- |
| Title to IMDb ID | TMDB: search by the chain's English title plus year first, Hebrew title search as fallback; then the movie's external IDs | Free for non-commercial use, with TMDB [credited](https://developer.themoviedb.org/docs/faq) | Phase 0: 10 of 10 Hebrew test titles matched. Never assume a recent release year: older films and re-releases still run |
| IMDb rating and vote count | [IMDb non-commercial datasets](https://developer.imdb.com/non-commercial-datasets), file title.ratings | Free for personal, non-commercial use; refreshed daily | The sanctioned route. Never scrape imdb.com |
| Metascore and Rotten Tomatoes | [OMDb API](https://www.omdbapi.com), looked up by IMDb ID | Free key, 1,000 requests a day; data licensed CC BY-NC 4.0 | A week needs a few dozen calls |
| Genres for the "who it suits" tag | TMDB movie details | Free, as above | Already fetched during matching |

## Architecture

One scheduled job does all the work. There is no server, database or website to keep alive.

```
Schedule: Thursday 06:00, Israel time
  -> Weekly job (Python in Docker, run by GitHub Actions)
     1. Collect  <- chain sites (Planet, Rav-Chen, Cinema City, Lev, Hot); merge dubs, drop non-films
     2. Match    <- TMDB: English title + year, Hebrew search as fallback; returns IMDb ID and genres
     3. Enrich   <- IMDb datasets (rating, votes) + OMDb (Metascore, Rotten Tomatoes)
     4. Decide   <-> state.json in the repo (the Wait list from past weeks)
     5. Notify   -> WhatsApp to Philip only (CallMeBot) + heartbeat ping
```

Each chain has its own small reader in step 1, so a broken or new chain changes nothing in step 4, where the Go, Wait or Skip rule lives.

- **Runtime.** A GitHub Actions scheduled workflow. Standard runners are [free in public repositories](https://docs.github.com/en/actions/reference/usage-limits-billing-and-administration). Cron runs in UTC, so 04:00 UTC lands at 06:00 in Israeli winter and 07:00 in summer.
- **Code.** Python 3, packaged as a Docker image, so it runs the same on a laptop and in CI.
- **Secrets.** The TMDB token, OMDb key, CallMeBot key and Philip's phone number live in GitHub Actions secrets, never in the repo.
- **State.** The workflow commits state.json back after each run. It holds the Wait list and gives a free weekly history.
- **Notify.** One WhatsApp message to Philip through CallMeBot's free personal API (`https://api.callmebot.com/whatsapp.php?phone=...&text=...&apikey=...`; the key goes in the web address). The sending code is a small standalone module that Philip's later projects can reuse. If sending fails, the run fails visibly so he hears about it.
- **Cost.** Zero.

## Build phases

Five phases, and each ends with something that works. Phases 0 to 2 are the useful tool; 3 and 4 make it trustworthy and portfolio-grade.

**Phase 0 · Data-source check** (one session) · **Done, 10 Dec 2026**

- [x] Fetch each chain's "now showing" list with a plain HTTP request and check that the titles are in the response.
- [x] Cover the other chains: Planet, Rav-Chen, Hot Cinema, Movieland and Lev.
- [x] Call TMDB "now playing" with region IL and compare it with the chain lists.
- [x] Match 10 Hebrew titles to IMDb IDs through TMDB. Count the misses.

Done when: a short report says which source works for each chain, and at least 9 of 10 titles match.

Result: [docs/phase0-report.md](docs/phase0-report.md). Five of six chains readable (Movieland blocked); TMDB "now playing" misses about half the films, so listings come from the chains; 10 of 10 titles matched.

Phase 0 corrected these assumptions in the original plan:

- Cinema City's home page does not carry the full list; only a 15-title carousel.
- Planet moved to planetcinema.co.il. Planet and Rav-Chen share one ticketing platform with a clean JSON list.
- Rav-Chen is down to two cinemas.
- Movieland cannot be read without a browser.
- Dubbed versions are marked differently per chain, not always "-מדובב".
- The lists contain many non-films (live shows, lectures, opera, marathons, special screenings).
- Almost every chain gives an English title, which makes matching easier than a Hebrew-only search.

**Phase 1 · Working script on the laptop** · **Built, 10 Dec 2026; critics scores wait for the OMDb key**

- [x] Python project, keys in a .env file that git ignores.
- [x] collect, match, enrich and decide as separate modules; print the verdict to the terminal.
- [x] One reader per chain: Planet and Rav-Chen (one shared reader), Cinema City, Lev, Hot Cinema. Each returns Hebrew title, English title where given, year, dub flags, and branch where the data gives it.
- [x] Merge dubbed entries with the original; mark a film shown only dubbed. Record which chains (and branches) show each film.
- [x] Filter out non-films before matching (live shows, lectures, opera, marathons, special screenings). Drop them silently.
- [x] Match on English title plus year first, Hebrew TMDB search as fallback. Do not assume a recent release year. Unmatched real films go to "Could not rate".
- [x] Per-chain floor for "Could not check" (see Risks).
- Skipped for v1 (Philip's call): cache Cinema City records by movie ID and the sitemap's lastmod date, and fetch only pages whose date changed. Phase 0 found lastmod tracks record changes (111 of 113 agree, the other 2 err on the safe side), so this is safe, but it saves only about a third and adds complexity: 78 of 117 pages changed in one week.
- [x] Unit tests for decide() with fixed inputs, including a week where nothing is a Go.
- [x] Run once with the OMDb key, so Go verdicts appear.

Done when: one command prints this week's verdict.

Result: `python -m cinema_picks` prints the verdict in about a minute. On 10 Dec it found 69 distinct films across the five chains (Planet 47, Cinema City 41, Lev 22, Hot 46, Rav-Chen 14), matched 65 to IMDb and rated 64. Final run with the OMDb key (10 Dec): 6 Go, 4 Wait, 2 back in cinemas (Dune and Dune: Part Two), 2 could not rate. 47 unit tests pass.

Phase 1 found and settled these points:

- **Branches.** Planet and Rav-Chen give a per-branch screening list, so "only at Rav-Chen Dizengoff" works. Cinema City, Lev and Hot give no branch in their lists; for them the message names the chain.
- **"Showing this week" per chain.** Planet and Rav-Chen: a screening in the next seven days and an opening date on or before the run date. Cinema City: opening date on or before the run date and a next screening. Lev and Hot give no dates, so their "now" list is trusted.
- **Presales.** Lev and Hot list presales under "now" (Avengers: Doomsday, a week before opening). When another chain dates the film to open within 14 days, the film is dropped as a presale. A chain that opens a film later than the others does not count as showing it.
- **Hot's live shows.** Hot items with a Hebrew-only link are kept only if another chain lists the same film. A Hot-only item with no IMDb rating is dropped silently, not listed under "Could not rate"; these were kids' plays and shows the keyword filter missed.
- **Matching.** Planet gives the production year, which keeps re-releases right (Dune 2021, Shrek 2001). Without a year, the TMDB release date is compared with the Israeli opening date; this fixed two wrong picks (The Beast, Where To). The Hebrew title search runs every time as a cross-check.
- **Go is checked before Wait** (Philip agreed). A film whose adjusted rating and critics both pass is a Go even under 10,000 votes (for example 8.5 on 8,000 votes adjusts to 7.7). This follows the shrink's intent; the vote count is already inside the adjusted rating.
- **Re-releases** (Philip's call). A film first released two or more calendar years before the run date (Dune 2021, Dune: Part Two 2024, Shrek 2001) is never a Go or a Wait, so "Nothing worth it this week" refers to new films only. It goes on a separate "Back in cinemas" line with its year and IMDb rating, but only if it would pass the Go bar (adjusted IMDb and critics); otherwise it is skipped. A re-release shown only dubbed is skipped like any dubbed-only film (Shrek this week). Until Phase 2 adds state.json, the line repeats every week.
- **OMDb key.** OMDb reads its key only from the web address (`apikey=`); a header or a form body is ignored (checked 10 Dec). The secure form Claude Code can open saves only header keys, so the key goes in an environment variable named `OMDB_API_KEY`: in .env on the laptop, in the cloud environment's variables, and as a GitHub Actions secret in Phase 2. If the environment's network secret ever adds `apikey` to the address itself, the code notices and works with no variable.
- **Label for his wife.** Decided 12 Dec: "לאשתך" (the message is for Philip only, and her name stays out of the public repo). Change it in `cinema_picks/report.py` (`TAG_LABELS_HE`) in Phase 2.
- **Speed.** Cinema City's ~120 pages take about 10 seconds with three parallel requests, far less than the 2 minutes Phase 0 estimated.


**Phase 2 · Runs by itself**

- [ ] WhatsApp sending through CallMeBot, as a small standalone module reusable by later projects. A failed send fails the run. No Telegram, no group (decided 12 Dec).
- [ ] Change the wife's label to "לאשתך".
- [ ] Dockerfile; GitHub Actions workflow with the Thursday schedule plus a manual run button; keys as secrets.
- [ ] state.json committed back after each run, so Wait movies carry over.
- [ ] A Go film already shown in full in an earlier week gets one short "still showing" line instead of a full entry.
- [ ] Each re-release appears once, on the "Back in cinemas" line in the week it first shows up, and not again.

Done when: two Thursdays in a row arrive with no hands on it.

**Phase 3 · Tuned to their taste**

- [ ] Export Philip's own IMDb ratings (IMDb offers a ratings export).
- [ ] Replay the rule over last year's releases he has rated. Check that Go matches what he rated well, then tune the prior, the vote threshold and the score cut-offs.
- [ ] After each outing, Philip logs a thumbs up or down for the movie (how is decided in Phase 3; CallMeBot can't receive replies). Revisit the cut-offs every few months.

Done when: the rule agrees with his own past ratings on most films.

**Phase 4 · Hardening**

- [ ] A failed run messages Philip. An outside heartbeat monitor alerts if no run reports by Thursday 09:00.
- [ ] Guard against GitHub's 60-day inactivity rule (see Risks).
- [ ] Lint and tests run on every pull request.
- [ ] A README with the diagram and the main design decisions.
- [ ] Optional stretch: the same job on AWS Lambda with an EventBridge schedule, built with Terraform. It adds portfolio value, not function.

## Risks and open questions

The biggest risk is a silent false "nothing worth it": a broken scraper returns zero films, and the tool reports an empty week as if it had checked.

| Risk | What goes wrong | Guard |
| --- | --- | --- |
| Listing source breaks | A chain changes its site; few or no films collected | Per-chain floor, set in Phase 0 at about half of today's count after removing non-films: Planet 20, Cinema City 25, Lev 12, Hot 20; Rav-Chen has no floor (only 14 films, all shared). A chain below its floor is reported by name. If the total falls below 40 films, send "Could not check this week" instead of a verdict |
| Wrong or missing match | Remakes and shared titles pick the wrong IMDb entry; some films have none | Match on the chain's English title plus release year, Hebrew search as fallback. List unmatched real films at the end: "Could not rate: ..." |
| Non-film entries | Stand-up, lectures and opera in the lists swamp "Could not rate" | Filter by keywords and missing English title before matching; drop silently |
| Movieland not covered | A film shown only at Movieland is missed | Accepted for v1. Its programme is mainstream, but this was not verified |
| Israeli films | Few IMDb votes and rarely a Metascore, so they sit in Wait | Accept for v1. Revisit if a local film they want keeps getting stuck |
| Schedule switched off | GitHub [disables scheduled workflows](https://docs.github.com/en/enterprise-server@3.13/actions/how-tos/managing-workflow-runs-and-deployments/managing-workflow-runs/disabling-and-enabling-a-workflow) in a public repo after 60 days with no repo activity | Check in Phase 2 whether the weekly state.json commit keeps it alive; if not, add a keep-alive. The heartbeat monitor catches it either way |
| Late runs | Scheduled runs can be delayed under heavy load on GitHub | Schedule early (04:00 UTC); the message only needs to land by morning |
| Skewed audience scores | Early fan votes and a mostly male voter base push IMDb scores around | Handled by the vote-count shrink and the critics check, not by IMDb alone |
| Terms of use | TMDB needs credit; OMDb data is non-commercial; IMDb datasets are personal use only | Fine for a personal tool. Credit TMDB in the README and revisit before any public product |

Open questions:

- Should the list be limited to branches near home? A film shown in one far-away branch counts as "playing" in v1.
- Is Thursday morning the right moment, or would Wednesday evening suit planning the weekend better?

## Sources

- [IMDb: why ratings drop after release](https://help.imdb.com/article/imdb/track-movies-tv/why-do-the-user-ratings-on-many-movies-and-tv-shows-seem-to-decrease-over-time/G4SK7DG5EA35B4GF)
- [IMDb non-commercial datasets](https://developer.imdb.com/non-commercial-datasets)
- [TMDB developer FAQ: free non-commercial use](https://developer.themoviedb.org/docs/faq)
- [OMDb API](https://www.omdbapi.com)
- [GitHub: disabling and enabling workflows](https://docs.github.com/en/enterprise-server@3.13/actions/how-tos/managing-workflow-runs-and-deployments/managing-workflow-runs/disabling-and-enabling-a-workflow)
- [GitHub Actions billing and limits](https://docs.github.com/en/actions/reference/usage-limits-billing-and-administration)
