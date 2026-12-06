# CLARA — Stage 1 Foundation

## What changed
- Added the central CLARA design-token system in `frontend/src/app/globals.css`.
- Preserved compatibility aliases so the existing authentication and workspace styles continue to work.
- Added reusable UI primitives:
  - `Button`: primary, secondary, tertiary, quiet and danger variants; small, medium and large sizes.
  - `Input` and `Textarea`: labels, hints and validation states.
  - `Card`, `CardHeader` and `CardBody`.
  - `Badge`: neutral, accent, success, warning and danger tones.
- Added the reusable `SectionHeading` layout component.
- Added a responsive design-system showcase at `/design-system`.

## How to inspect
From the `frontend` directory:

```bash
npm ci
npm run dev
```

Open:
- `http://localhost:3000/design-system` — design-system showcase
- `http://localhost:3000/` — existing CLARA application

## Implementation notes
- Existing application routes, API helper, authentication logic, job polling and document interactions were not replaced.
- Existing workspace styles remain in place, with legacy CSS variables mapped to the new token system.
- This is the foundation layer only. Tool-specific workflows and the public marketing experience are intentionally not redesigned in this stage.
- No dependencies were added.

## Verification status
The source and route structure were inspected. A production build and browser-level visual/accessibility test have **not** been run because frontend dependencies were not installed in the build environment. Run `npm ci`, `npm run lint` and `npm run build` before merging this foundation into the main branch.
