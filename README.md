# CLARA

CLARA has exactly three AI features:
1. AI Detector
2. AI Remover
3. Rewrite in Human Language

## Current implementation baseline
- Next.js / React / TypeScript frontend
- FastAPI backend
- PostgreSQL for accounts, documents, versions and jobs
- Redis-backed processing queue and worker
- Anthropic Claude API for all three AI feature workflows
- No rented GPU or self-hosted inference server

The historical `README_PHASE*.md` documents and `deployment/` templates describe
earlier self-hosted model milestones. They are retained as project history, not
the active inference architecture.

See `backend/README_CLAUDE_MIGRATION.md` for applying the Claude API patch.
