# CLARA single-page frontend quality update

Replaces only `frontend/src/app/page.tsx` and `frontend/src/app/globals.css`.

Includes the single-page three-tool workspace, existing API routes, document library, job polling, detector assessment explanation/confidence display, and a 12-character minimum password matching the current backend registration schema.

The backend documents endpoint returns `{ items, total, limit, offset }`, which is what this frontend expects. The authentication response contains `access_token`, `refresh_token`, and `user`.

Apply from the project root in PowerShell:

```powershell
$PatchZip = "$env:USERPROFILE\Downloads\CLARA_Frontend_Quality_Update.zip"
$PatchDir = "$env:TEMP\CLARA_Frontend_Quality_Update"
Expand-Archive -LiteralPath $PatchZip -DestinationPath $PatchDir -Force
Copy-Item "$PatchDir\frontend\src\app\page.tsx" ".\frontend\src\app\page.tsx" -Force
Copy-Item "$PatchDir\frontend\src\app\globals.css" ".\frontend\src\app\globals.css" -Force
```

Then run `npm run build` in `frontend`. This package has not been verified against the user's live Windows environment or deployed backend.
