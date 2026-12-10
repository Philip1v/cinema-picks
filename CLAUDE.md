# Cinema Picks

A weekly verdict on which movies in Israeli cinemas are worth going to, sent to Telegram.

- PLAN.md is the source of truth. Read it before any work and follow its section "How this plan gets built".
- Work one phase per session and stop at the phase's "Done when" line.
- Philip is not a developer. Explain results in plain words, do routine setup yourself, and ask him only for things that need his own accounts or approval.
- Never commit keys or tokens. Local keys go in .env, which git ignores.
- API keys arrive as environment variables named TMDB_API_KEY (the short v3 "API Key") and OMDB_API_KEY. In cloud sessions they are set on the "cinema" environment, which has full network access.
