# CLARA release checklist

This checklist is a release gate, not a claim that the items have already passed.

## Repository and architecture
- [ ] One selected backend is used by local run scripts, CI, deployment and frontend configuration.
- [ ] Django migration is compared with the actual Alembic/PostgreSQL schema.
- [ ] No database volume, existing table or user data is deleted during migration.
- [ ] FastAPI is retired only after parity and rollback are proven.

## Backend and data
- [ ] Django system checks pass.
- [ ] Migrations are reviewed and tested against both an empty disposable database and a copy of the existing schema.
- [ ] Register/login/logout/refresh rotation and account status checks pass.
- [ ] User/document/job ownership isolation passes with two accounts.
- [ ] Document CRUD and version history pass.
- [ ] Job queue retries, failure handling and idempotency pass.
- [ ] Failed jobs do not consume successful-operation entitlements.

## Product rules
- [ ] Guest: 250 words per operation.
- [ ] Free: 700 words per operation.
- [ ] Pro: 5,000 words per operation.
- [ ] Plus: only an explicitly approved higher per-operation word limit; default is disabled.
- [ ] Plus bulk: only an explicitly approved higher combined-word limit; default is disabled.
- [ ] Free users cannot submit bulk processing; Pro and configured Plus users can.
- [ ] Paddle webhooks map entitlements from configured purchased price IDs, not custom metadata alone.
- [ ] Plus monthly and annual checkout remain disabled unless matching Paddle price IDs and approved higher limits are configured.
- [ ] Detection and humanization have independent operation limits.
- [ ] Pro bulk: maximum 5,000 combined extracted words per batch.
- [ ] Guest/Free cannot submit bulk processing.
- [ ] Over-limit input is rejected; no silent truncation.
- [ ] Pro price and payment provider remain unset until explicitly decided.

## AI workflows
- [ ] Claude credentials are loaded only server-side from secrets.
- [ ] AI Detector clearly describes its heuristic uncertainty and is not marketed as proof or calibrated probability.
- [ ] AI Remover and Rewrite preserve supplied names, numbers, facts, citations and technical terms in evaluation cases.
- [ ] Empty, malformed, timed-out, rate-limited and provider-error responses are handled safely.
- [ ] Evaluation corpus and quality metrics are documented; no unsupported accuracy guarantee is made.

## Uploads and privacy
- [ ] ZIP path traversal, symlinks, encrypted entries, decompression bombs and duplicate names are tested.
- [ ] PDF extraction and scanned-PDF behavior are explicit.
- [ ] File size, count, extracted character and word limits are enforced server-side.
- [ ] Essential cookies work without analytics consent.
- [ ] Analytics run only after opt-in; reject and later withdrawal are tested.
- [ ] User data is not joined across browsers using covert fingerprinting.

## Frontend and release
- [ ] Guest demo calls a real supported endpoint or is clearly labelled as a non-processing preview.
- [ ] Auth refresh behavior and token storage are security-reviewed.
- [ ] All pages pass responsive and accessibility checks.
- [ ] Frontend lint and production build pass in CI.
- [ ] Backend tests and database-backed integration tests pass in CI.
- [ ] AWS deployment, health checks, backups, observability, rollback and secret management are tested.
- [ ] Security review and final human acceptance are complete.
