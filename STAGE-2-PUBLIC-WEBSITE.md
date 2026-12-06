# CLARA — Stage 2: Public Website

## Routes
- `/` — public-facing CLARA website.
- `/workspace` — existing sign-in, registration and private writing workspace.
- `/design-system` — Stage 1 design-system showcase.

## Public website sections
1. Navigation and primary call to action.
2. Editorial hero and product positioning.
3. CLARA introduction / product philosophy.
4. Three tool overview cards.
5. Human-centred design principles and limitations.
6. Three-step workflow.
7. Audience overview.
8. FAQ with accessible native disclosure controls.
9. Closing call to action and footer.

## Tool deep links
- `/workspace?tool=ai_detector`
- `/workspace?tool=ai_remover`
- `/workspace?tool=human_language_rewrite`

The workspace reads the selected tool query parameter and opens the corresponding tool. The existing authentication and API workflow has been retained in the moved workspace route.

## Local run
From `frontend`:

```powershell
npm ci
npm run dev
```

Visit `http://localhost:3000/` for the public website and `http://localhost:3000/workspace` for the existing application.

## Scope and limitations
This stage implements the public website and separates it from the private workspace route. It does not yet implement pricing or subscription checkout, legal policy pages, contact/support backend, SEO analytics, consent management, or production content management. No unsupported customer counts, testimonials, performance claims or detector accuracy claims have been added.

## Verification
Source-level route and link wiring has been checked. Run `npm run lint` and `npm run build` in the local frontend folder, then manually test the three tool deep links and authentication. A successful development-server start alone is not a production-build verification.
