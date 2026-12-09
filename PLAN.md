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
- [ ] Sign up for free TMDB and OMDb API keys.
- [ ] In Phase 2, create a Telegram bot, a group with his wife, and add the bot. Claude Code walks him through it.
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

- It covers every major chain, not one: Cinema City, Planet and Rav-Chen, Hot Cinema, Movieland and Lev (the final list is confirmed in Phase 0).
- Every "Go" rests on two independent signals: audiences (IMDb) and critics (Metacritic or Rotten Tomatoes).
- A new release with too few votes is held as "Wait", not judged on its early, inflated score.
- The message lands Thursday morning, when new releases open in Israel, in a chat both Philip and his wife read.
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
| Go | Adjusted IMDb at least 7.3 and Metascore at least 65 (or Rotten Tomatoes at least 80% if no Metascore) | Listed first, with both scores and who it suits |
| Wait | Raw IMDb at least 7.3, but fewer than 10,000 votes or no critics score yet | "Promising, too early to trust". Rechecked next week |
| Skip | Everything else, and any film shown only in a dubbed version | Not shown |

A Wait movie is stored and rechecked each week. When it becomes Go, the message says so: "Last week's Wait is now a Go". This makes the "go two weeks later" idea automatic.

**Who it suits.** Each Go and Wait gets a tag from its genres. Genre is a rough proxy, so the tag never changes the state, only the label:

- **Wife**: Action, Adventure, Animation, Fantasy, Science Fiction, Comedy, Romance and lighter Drama.
- **Philip**: Drama, Mystery, Thriller, Crime, History. A high critics score also counts, since critics reward story and characters. Heavy films (War or History genres, or longer than 150 minutes, as a starting rule) keep their tag and get a "heavy" note, so both know what to expect. Heavy never lowers a film's state.
- **Both**: tags from both lists. These go to the top.

Sample message (the bot writes in Hebrew, with titles as the cinemas list them):

```
This week: 1 Go, 1 Wait
Go   | <title> | IMDb 7.9 (42k votes) | Metascore 81 | Both
Wait | <title> | IMDb 8.2 (3k votes)  | no critics yet | Philip
```

## Data sources

Ratings, IDs and genres come from free, official sources. No chain offers an official data feed, but each chain's website lists what is playing, and a script can read those pages directly. Cinema City's home page carries the titles in its HTML (checked 9 Dec 2026); Phase 0 confirms the other chains before any other code is written.

| Need | Source | Cost and limits | Notes |
| --- | --- | --- | --- |
| What is playing in Israel, option A | Each chain's own site: [Cinema City](https://www.cinema-city.co.il), Planet, Rav-Chen, Hot Cinema, Movieland, Lev | Free | Most complete. Plain HTTP requests, no browser; where a page fills its list by script, use the JSON request behind it. One small reader per chain to maintain |
| What is playing in Israel, option B | [TMDB](https://developer.themoviedb.org/docs/faq) "now playing" with region IL | Free for non-commercial use, with TMDB credited | One call, no scraping. Israeli dates on TMDB are community-entered, so films can be missing |
| Hebrew title to IMDb ID | TMDB search in Hebrew, then the movie's external IDs | Free, as above | Solves the hardest matching problem; TMDB carries Hebrew titles |
| IMDb rating and vote count | [IMDb non-commercial datasets](https://developer.imdb.com/non-commercial-datasets), file title.ratings | Free for personal, non-commercial use; refreshed daily | The sanctioned route. Never scrape imdb.com |
| Metascore and Rotten Tomatoes | [OMDb API](https://www.omdbapi.com), looked up by IMDb ID | Free key, 1,000 requests a day; data licensed CC BY-NC 4.0 | A week needs a few dozen calls |
| Genres for the "who it suits" tag | TMDB movie details | Free, as above | Already fetched during matching |

The plan starts with option B plus one chain (Cinema City) and compares the two lists. If B misses films, the tool moves to option A, one chain at a time. TMDB's own forum has a user reporting [dozens of current films missing](https://www.themoviedb.org/talk/5a7ce6cb9251414b0f01a151) from "now playing" in the US, so B is not trusted untested.

## Architecture

One scheduled job does all the work. There is no server, database or website to keep alive.

```
Schedule: Thursday 06:00, Israel time
  -> Weekly job (Python in Docker, run by GitHub Actions)
     1. Collect  <- cinema listings (TMDB now playing IL, or the chain sites)
     2. Match    <- TMDB: search by Hebrew title, returns IMDb ID and genres
     3. Enrich   <- IMDb datasets (rating, votes) + OMDb (Metascore, Rotten Tomatoes)
     4. Decide   <-> state.json in the repo (the Wait list from past weeks)
     5. Notify   -> Telegram group (Philip and his wife) + heartbeat ping
```

Steps 1 to 3 can switch sources (option A or B) without touching step 4, where the Go, Wait or Skip rule lives.

- **Runtime.** A GitHub Actions scheduled workflow. Standard runners are [free in public repositories](https://docs.github.com/en/actions/reference/usage-limits-billing-and-administration). Cron runs in UTC, so 04:00 UTC lands at 06:00 in Israeli winter and 07:00 in summer.
- **Code.** Python 3, packaged as a Docker image, so it runs the same on a laptop and in CI.
- **Secrets.** The TMDB key, OMDb key, Telegram bot token and chat ID live in GitHub Actions secrets, never in the repo.
- **State.** The workflow commits state.json back after each run. It holds the Wait list and gives a free weekly history.
- **Notify.** A Telegram bot posts to a group with both of them. A failed run posts "Run failed" to Philip only.
- **Cost.** Zero.

## Build phases

Five phases, and each ends with something that works. Phases 0 to 2 are the useful tool; 3 and 4 make it trustworthy and portfolio-grade.

**Phase 0 · Data-source check** (one session)

- [ ] Fetch each chain's "now showing" page with a plain HTTP request and check that the titles are in the response. Cinema City's home page already carries them in its HTML (checked 9 Dec 2026). Dubbed versions appear as separate entries, marked "-מדובב", and must be merged with the original. The message always names the original-language version, and a film shown only dubbed is skipped.
- [ ] Cover the other chains: Planet and Rav-Chen (same owner, Israel Theatres), Hot Cinema, Movieland and Lev. Where a page fills its list by script, use the JSON request behind it.
- [ ] Call TMDB "now playing" with region IL and compare it with the chain lists.
- [ ] Match 10 Hebrew titles to IMDb IDs through TMDB. Count the misses.

Done when: a short report says which source works for each chain, and at least 9 of 10 titles match.

**Phase 1 · Working script on the laptop**

- [ ] Python project, keys in a .env file that git ignores.
- [ ] collect, match, enrich and decide as separate modules; print the verdict to the terminal.
- [ ] Unit tests for decide() with fixed inputs, including a week where nothing is a Go.

Done when: one command prints this week's verdict.

**Phase 2 · Runs by itself**

- [ ] Telegram bot, and a group with Philip and his wife.
- [ ] Dockerfile; GitHub Actions workflow with the Thursday schedule plus a manual run button; keys as secrets.
- [ ] state.json committed back after each run, so Wait movies carry over.

Done when: two Thursdays in a row arrive with no hands on it.

**Phase 3 · Tuned to their taste**

- [ ] Export Philip's own IMDb ratings (IMDb offers a ratings export).
- [ ] Replay the rule over last year's releases he has rated. Check that Go matches what he rated well, then tune the prior, the vote threshold and the score cut-offs.
- [ ] After each outing, both rate the movie with a thumbs up or down in the Telegram group. Log it and revisit the cut-offs every few months.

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
| Listing source breaks | A chain changes its site; few or no films collected | If fewer titles than a floor (set in Phase 0) are collected, send "Could not check this week" instead of a verdict |
| Wrong or missing match | Remakes and shared titles pick the wrong IMDb entry; some films have none | Match on title plus release year. List unmatched titles at the end: "Could not rate: ..." |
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
