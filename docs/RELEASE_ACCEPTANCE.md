# CLARA release acceptance checklist

This checklist separates automated repository checks from environment-dependent acceptance. A green CI run is necessary, not sufficient, for production release.

## Automated evidence

- [x] Frontend ESLint and production build pass on the current PR head (CI run #350).
- [x] Django compile and system checks pass on the current PR head (CI run #350).
- [x] Migration consistency check passes on the current PR head (CI run #350).
- [x] CI applies migrations against PostgreSQL on the current PR head (CI run #350).
- [x] Backend regression tests pass with PostgreSQL and Redis services on the current PR head (CI run #350).
- [x] Processing API tests cover owner isolation and the Free word limit.
- [x] Document tests cover owner-scoped search, pagination validation, version restore and ownership.
- [x] Bulk tests cover retry ownership/limits and downloadable failure explanations.
- [ ] Plus entitlement tests confirm active Plus subscriptions grant Plus only when the signed Paddle event contains a configured Plus price ID and approved higher limits.
- [ ] Webhook tests reject unknown prices, mismatched plan metadata and conflicting price mappings without persisting an entitlement.
- [ ] Plus single-operation, bulk submission, selected-file humanization and retry limits are enforced server-side.
- [ ] Frontend Plus account typing, word-limit display and bulk workspace access match the backend plan catalog.
- [x] Semantic-review and protected-detail checks have regression coverage.
- [x] Detector evaluation metrics distinguish coverage from selective accuracy.

## 1. Version history

- [ ] Create a document and confirm its initial version appears.
- [ ] Edit the title and content several times; confirm snapshots are ordered newest first.
- [ ] Preview a previous version and confirm the content is readable on desktop and mobile.
- [ ] Restore an older version; confirm the current copy is first saved as a new version.
- [ ] Confirm the document title, content and character count update together.
- [ ] Attempt to read and restore another account's document; expect 404.
- [ ] Test two simultaneous edits/restores against the same document.

## 2. Bulk processing

- [ ] Upload TXT, MD, DOCX, PDF and RTF files; verify per-file status and extracted text.
- [ ] Test ZIP uploads, nested folders, duplicate names, malformed archives, encrypted entries and traversal paths.
- [ ] Test per-file 25 MB, 100-page PDF, 200 MB batch, Pro 5,000-word combined limit and the approved Plus combined-word limit.
- [ ] Test a mixed-success batch and confirm successful results remain downloadable when other files fail.
- [ ] Retry one failed file; confirm only that file is queued and the retry count increments.
- [ ] Retry a file three times; confirm a fourth retry is rejected.
- [ ] Humanize selected completed files and confirm detector reports remain available.
- [ ] Download a ZIP containing only failed files; confirm each failure explanation is included.
- [ ] Confirm a user cannot read, retry, humanize or download another user's batch.
- [ ] Test worker restart and a task that remains in a processing state after an interrupted worker.

## 3. Vocabulary Enhancement

- [ ] Run vocabulary enhancement with short, long, technical, academic and informal text.
- [ ] Confirm the feature preserves names, facts, numbers, dates, units, quotations and citations.
- [ ] Compare output with source for meaning, tone and formality; reject inflated or obscure wording.
- [ ] Confirm preservation-review warnings appear when protected details are missing.
- [ ] Confirm the feature works for Guest, Free and Pro limits.

## 4. Account, settings and subscriptions

- [ ] Open Settings from the bottom-left workspace sidebar and verify account, plan, usage, privacy and workspace information.
- [ ] Verify Settings remains reachable from the mobile workspace header at phone widths.
- [ ] Open Upgrade your plan from Settings and verify the current plan, usage, Pro billing intervals and disabled states are accurate.
- [ ] Confirm Plus remains unavailable by default and checkout stays disabled until its higher limits, Paddle price IDs, API key and webhook secret are explicitly configured.
- [ ] Verify Plus remains unavailable when either approved higher limit or the corresponding Paddle price ID is missing.
- [ ] Verify Plus monthly and annual checkout use only their matching configured Paddle price IDs, and signed subscription webhooks independently verify the actual purchased price.
- [ ] Verify signed Paddle subscription events grant the plan mapped to the actual configured purchased price, not client-supplied plan metadata.
- [ ] Verify a Plus subscription grants the configured Plus per-operation and bulk limits, and cancellation returns the account to its highest remaining active paid plan.
- [ ] Confirm Pro and Plus public pricing copy clearly states that paid checkout is not yet available until commercial and Paddle configuration is approved.

Before checkout testing, configure the Paddle sandbox API key, webhook secret, approved monthly/annual price IDs, default checkout URL, and any approved custom checkout host. Never use live credentials for acceptance tests.

- [ ] Register, login, refresh, logout and verify revoked sessions cannot access protected APIs.
- [ ] Test simultaneous API requests that need refresh; confirm only one refresh-token rotation occurs.
- [ ] Confirm plan, monthly usage and operation limits refresh after processing completes.
- [ ] Test monthly and annual Paddle sandbox checkout.
- [ ] Test signed subscription-created/updated/canceled events, duplicate delivery and invalid signatures.
- [ ] Test past-due, paused, canceled and renewed subscription states.
- [ ] Open the Paddle customer portal and test subscription management there.
- [ ] Confirm no paid entitlement is granted from an unsigned or invalid webhook.
- [ ] Finalize Pro pricing and Plus entitlements before enabling public purchase.
- [ ] Add email verification and password recovery only after an email provider and delivery domain are configured.

## 5. AI quality and detector evaluation

- [ ] Assemble a representative, independently labeled, rights-cleared AI/human evaluation dataset.
- [ ] Keep training/prompt-development examples separate from the final holdout set.
- [ ] Run predictions and record the predicted label, uncertainty/abstention and ground-truth label.
- [ ] Calculate coverage, selective accuracy, per-class precision/recall/F1 and macro-F1 with `services.evaluation.evaluate_detector_records`.
- [ ] Review false positives and false negatives by language, length, domain and writing style.
- [ ] Evaluate rewriting on meaning, factual claims, names, dates, numbers, units, negation, conditions, scope, quotations and citations.
- [ ] Do not describe heuristic scores as calibrated probabilities or claim a detector accuracy target without representative holdout evidence.
- [ ] Treat long-document excerpt review as partial and require human review.

## 6. Security

- [ ] Verify the Redis-backed shared throttle cache is reachable; dependency health must report it separately.
- [ ] Exercise login, registration, refresh, logout, processing, bulk, document and health throttles.
- [ ] Verify all object ownership boundaries using two separate accounts.
- [ ] Test invalid/oversized uploads, MIME/signature mismatch, ZIP traversal, symlinks, encrypted archives and compression bombs.
- [ ] Confirm production startup fails when DEBUG is enabled, SECRET_KEY is missing/default, ALLOWED_HOSTS is wildcard/empty, development CORS origins remain, or required database/Redis/Claude settings are missing.
- [ ] Review token storage against the final XSS threat model; the current browser client stores bearer/refresh tokens in localStorage.
- [ ] Run dependency vulnerability scanning and an independent application security review before launch.

## 7. Responsive and accessibility acceptance

Test real browser sessions at these viewport widths:

- [ ] 390 px phone
- [ ] 430 px large phone
- [ ] 768 px tablet portrait
- [ ] 1024 px tablet/compact laptop
- [ ] 1440 px desktop

For each viewport:

- [ ] Sign in, navigate workspace, open documents, edit/rename, inspect version history and restore.
- [ ] Run each single-document tool and inspect result/report actions.
- [ ] Upload and review a bulk batch; retry and download results.
- [ ] Open plan management and verify dialog scrolling and checkout actions.
- [ ] Check no horizontal overflow, clipped dialogs, inaccessible controls or overlapping fixed banners.
- [ ] Verify keyboard navigation, visible focus, labels, escape/close behaviour and reduced-motion preference.

## Production deployment gates

- [ ] Confirm AWS account, region, domain and production secrets with the project owner.
- [ ] Provision production database, Redis/cache, private object storage for uploaded documents, compute, load balancer and TLS.
- [ ] Configure private networking, security groups, IAM roles, secrets management and least-privilege access.
- [ ] Configure database backups and perform a restore drill; verify uploaded-file backup/retention policy.
- [ ] Configure structured logs, metrics, error tracking, alerts and health/readiness probes.
- [ ] Run production migration rehearsal and rollback/recovery plan.
- [ ] Run load, concurrency and abuse tests before opening global registration.
- [ ] Verify Paddle live merchant approval, live prices, tax settings and webhook destination before live billing.

## Release decision

Do not mark CLARA production-ready until all environment-dependent boxes above are completed and reviewed. CI success alone does not certify real-browser behaviour, live billing, security posture, AI accuracy or AWS operations.
