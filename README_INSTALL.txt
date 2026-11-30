CLARA FRONTEND INTEGRATION

Install from frontend folder:
1) Back up src\app\page.tsx and src\app\globals.css.
2) Replace src\app\page.tsx with frontend\src\app\page.tsx from this package.
3) Copy frontend\src\lib\api.ts to your frontend\src\lib\api.ts (create lib folder).
4) Append styles\clara-workspace.css to the end of src\app\globals.css.
5) Create frontend\.env.local containing:
NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000
6) Restart Next.js: npm run dev

Use http://localhost:3000 on the same laptop. Your backend CORS already permits localhost:3000. For LAN use, add the exact LAN origin to allow_origins in backend\app\main.py. Edit Python files in an editor; do not paste Python syntax into PowerShell.

This package does not claim that inference models are deployed. It submits real jobs and displays actual job status/output. The model gateway can report not_configured until self-hosted models are deployed.
