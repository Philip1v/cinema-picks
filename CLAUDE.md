# Cinema Picks

A weekly verdict on which movies in Israeli cinemas are worth going to, sent to Philip on WhatsApp.

- PLAN.md is the source of truth. Read it before any work and follow its section "How this plan gets built".
- Work one phase per session and stop at the phase's "Done when" line.
- Philip is not a developer. Explain results in plain words, do routine setup yourself, and ask him only for things that need his own accounts or approval.
- Never commit keys or tokens. Local keys go in .env, which git ignores.
- Keys are stored on the "cinema-picks" cloud environment, never in the repo. TMDB uses the API Read Access Token, attached by the environment as a network secret. When a new key is needed, ask Philip for it through the secure form.
- OMDb takes its key in the URL, so it cannot be a network secret: Philip adds it himself as the environment variable OMDB_API_KEY in the cloud environment's settings.
