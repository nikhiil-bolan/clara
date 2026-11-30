# CLARA — Claude API migration

This patch is designed for the existing CLARA project under
`C:\Users\DELL\OneDrive\Documents\clara`.

The existing PostgreSQL data, auth, documents, version history, Redis queue,
worker, and frontend are preserved. The patch fixes the login ORM relationship
and changes all three feature pipelines to the Anthropic Claude API.

See `backend/README_CLAUDE_MIGRATION.md` for exact installation steps.
