# Phase 0 report: data-source check

Checked 9 to 10 Dec 2026. Status: **done and approved.** Philip's decisions for v1 (keep Rav-Chen and Hot, drop only Movieland) are in PLAN.md. Readers work for five of six chains, TMDB "now playing" misses about half the films, and 10 of 10 test titles matched.

## Result per chain

| Chain | Works with plain HTTP? | How | What we get | Now showing (10 Dec) |
| --- | --- | --- | --- | --- |
| Planet (6 cinemas) | Yes, best source | Public JSON the site itself calls: `https://www.planetcinema.co.il/il/data-api-service/v1/quickbook/10100/films/until/{date}?attr=&lang=he_IL` | Hebrew title, English slug, release date, original and dubbed languages, one entry per film | 47 films |
| Rav-Chen (2 cinemas) | Yes | Same platform: `https://www.rav-hen.co.il/rh/data-api-service/v1/quickbook/10104/films/until/{date}?attr=&lang=he_IL` | Same as Planet | 14 films, all also at Planet |
| Cinema City | Yes, but heavy | Sitemap `dynamic-movie_..._sitemap.xml` lists 117 movie pages; each page's HTML carries a full record from the ticketing system | Hebrew title, **English title**, original and dub language, start date, next screening time, genres, runtime | 58 titles |
| Hot Cinema | Yes | `https://www.hotcinema.co.il/ShowingNow`, one HTML page | Hebrew title (image alt), English slug in the link | ~50 films plus ~45 stand-up shows, lectures and kids' plays |
| Lev | Yes | `https://www.lev.co.il/movie/`, one HTML page with tabs "now", "coming soon", "kids", "events" | Hebrew title, **English title**, premiere date | 29 films |
| Movieland | **No** | Every page, including robots.txt and the sitemap, returns a Cloudflare "checking your browser" page (HTTP 403) | Nothing | Unknown |

## Corrections to PLAN.md

1. **Cinema City's home page does not carry the full list.** It shows a 15-poster carousel that mixes now-showing and coming-soon films. The "now playing" page also renders only 15 and loads the rest with a script. The full list needs the sitemap plus one request per movie page: about 117 pages of ~1.3 MB, so ~150 MB a week. Workable, but slow (about 2 minutes with a polite pause).
2. **Planet moved to planetcinema.co.il** (yesplanet.co.il redirects there). Planet and Rav-Chen run on the same ticketing platform, not just under the same owner, and expose a clean JSON list. This is the most reliable reader to build.
3. **Rav-Chen is down to two cinemas** (Givatayim, Dizengoff) and showed no film that Planet lacks. It can be dropped without losing anything, or kept as a cheap check.
4. **Movieland cannot be read with plain HTTP.** Getting past Cloudflare would need a real browser, which the plan rules out. I recommend dropping it from v1. I could not check what it shows, so I can't prove its films all appear elsewhere. Its programme is mainstream, so they probably do.
5. **Dubbed versions are marked differently per chain:** Cinema City and Lev use "-מדובב" / "– מדובב"; Hot uses "מדובב לעברית" without a dash; Planet and Rav-Chen fold the dub into the same entry (`languages.dubbed`) and list only Russian dubs separately. There are also Russian, French and Arabic dubs. "Film shown only dubbed" is easiest to read from Planet's data (empty `languages.original`).
6. **The lists contain many non-films**: opera broadcasts, stand-up, lectures, kids' plays, marathons, "surprise screening", special pre-premieres. Hot Cinema alone has ~45. Unless they are filtered out first, the "Could not rate: ..." line will be long and noisy. Phase 1 needs a filter (no English title plus Hebrew words like סטנדאפ, הרצאה, מופע, הצגה, אופרה, מרתון, טרום בכורה, הקרנה רגישה).
7. **English titles are available almost everywhere** (Cinema City, Lev, Planet and Hot via the link). Matching on English title plus year is likely more reliable than the plan's Hebrew TMDB search; Hebrew search stays as the fallback. The 10-title test below will check this.

## Coverage across chains

Merged by English title, the four readable chains list about 140 distinct entries, of which roughly 75 are real films. Every chain adds something:

- Lev: art-house films found nowhere else (Primavera, Jim Queen, Ray Gunn, The Stranger).
- Planet: The Odyssey and older kids' films still running.
- Cinema City: Verity, Wicker, Young Washington, Piglet, The Beast, The Fix.
- Hot: almost only live shows; its films also show at others.

So no single chain is enough. Planet + Cinema City + Lev cover the films; Hot adds little.

## Proposed floor for "Could not check this week"

Per chain, about half of what it lists today: Planet 20, Cinema City 25, Lev 12, Hot 20 films after the non-film filter. If a chain falls below its floor, the run reports that chain as broken instead of quietly skipping it.

## TMDB "now playing" (option B) versus the chains

TMDB lists 45 films for Israel. After removing live shows and events, Planet, Cinema City, Lev and Rav-Chen show about 65 distinct films. **Only 31 of them are on TMDB's list.** The missing ones are not obscure:

- Adult films: The Odyssey, Verity, The Christophers, Wicker, Primavera, Jim Queen, Double Panther, Wolfgang, Tell Me Everything, What is to Come, Matchmaking 3, Clayface.
- Kids' films: Toy Story 5, Minions & Monsters, North, Shaun the Sheep.

TMDB's list also includes films no chain shows this week (Dune 1 and 2 as catalogue items, several one-off festival screenings).

**Decision: option B fails. The tool reads the chain sites (option A).** TMDB is still used for matching and genres, where it works well.

## Matching 10 Hebrew titles to IMDb IDs

Method: TMDB search with the Hebrew title as the chain lists it (suffixes such as "-מדובב" removed), first result released 2025 or later, then its IMDb ID from TMDB. The chain's English title was used only to check the answer.

| Hebrew title | Chain's English title | TMDB match | IMDb ID |
| --- | --- | --- | --- |
| שבורות | The Wrong Girls | The Wrong Girls | tt35060353 |
| לראות את הכל | You Can See Everything | You Can See Everything | tt45368240 |
| עצום! | Behemoth | Behemoth! | tt36415529 |
| מלך הדבורים | The Rivals of Amziah King | The Rivals of Amziah King | tt27706593 |
| הבדחן (Israeli) | The Wedding Entertainer | The Wedding Entertainer (or the Tale of Moishe Badhan) | tt9123406 |
| פנתר כפול (Israeli) | Double Panther | Double Panther | tt33054921 |
| פרימוורה (Italian, Lev only) | Primavera | Primavera | tt33586629 |
| משחקי הרעב: זריחה על האסיף | The Hunger Games: Sunrise on the Reaping | same | tt32558705 |
| הקס: עולם מכושף-מדובב (dubbed listing) | Hexed | Hexed | tt38077943 |
| נמר של נייר | Paper Tiger | Paper Tiger | tt34385689 |

**10 of 10 matched**, including two Israeli films, a foreign art-house film and a dubbed listing. The IDs were checked by title agreement, not against IMDb itself. Ten titles is a small sample. Phase 1 should still match on title plus year and use the chain's English title as a cross-check.

## Notes for Phase 1

- TMDB access uses the **API Read Access Token** (sent as `Authorization: Bearer`). The short API Key does not work that way.
- The cloud environment "cinema-picks" allows the chain sites, TMDB, the IMDb datasets and OMDb.
