# CLARA Phase 2 — Authentication implementation

This patch adds email/password registration and login, short-lived signed access tokens, persisted rotating refresh tokens, logout/revocation, and the authenticated `/api/v1/auth/me` endpoint.

## Important
- This patch is designed to be overlaid on the CLARA Phase 1 backend, not used as a replacement for the whole project.
- Keep the project-root `.env` file. Do not overwrite it.
- The patch includes a migration `0002_auth_sessions` that depends on Phase 1 migration `0001_core_tables`.
- This is a development milestone, not a production security sign-off. Email verification, password reset, brute-force throttling, MFA, account recovery, security review and deployment hardening remain future work.

## 1. Back up the backend
From the project root in PowerShell:

```powershell
Copy-Item backend backend_backup_phase2 -Recurse
```

## 2. Overlay the patch
Extract the ZIP. Copy the contents of `CLARA_Phase2_Authentication/backend` into your existing project `backend` folder, preserving all other files. Replace files when prompted. Do not replace the root `.env`.

## 3. Add environment settings
Append these lines to the existing project-root `.env` (do not erase existing variables):

```env
SECRET_KEY=REPLACE_WITH_A_LONG_RANDOM_SECRET
JWT_ALGORITHM=HS256
ACCESS_TOKEN_MINUTES=30
REFRESH_TOKEN_DAYS=7
```

Generate a local secret in PowerShell with:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```
Copy its output as the `SECRET_KEY` value. Never commit `.env` or share this secret.

## 4. Install dependencies

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python -m pip install "PyJWT>=2.9,<3" "pwdlib[argon2]>=0.2,<1" "email-validator>=2.2,<3"
```

## 5. Apply migration

```powershell
python -m alembic upgrade head
```

This assumes Phase 1 migration `0001_core_tables` has already been applied. It does not drop existing tables or user data.

## 6. Restart API
Stop the old server with Ctrl+C, then run:

```powershell
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000/docs`.

## 7. Test endpoints in Swagger
1. `POST /api/v1/auth/register` — create a new test account. Password must be at least 12 characters.
2. Copy the returned `access_token`.
3. Click **Authorize** in Swagger and enter `Bearer YOUR_ACCESS_TOKEN` (if Swagger's dialog asks only for the token, paste the token without `Bearer `).
4. `GET /api/v1/auth/me` — should return the signed-in account.
5. `POST /api/v1/auth/refresh` with the returned `refresh_token` — should return a new token pair and revoke the old refresh token.
6. `POST /api/v1/auth/logout` with the current refresh token — revokes that refresh session.

## Endpoints
- `POST /api/v1/auth/register`
- `POST /api/v1/auth/login`
- `GET /api/v1/auth/me` (Bearer access token required)
- `POST /api/v1/auth/refresh`
- `POST /api/v1/auth/logout`

## What is not yet complete
No email verification, password reset, MFA, login throttling, account deletion/privacy workflow, document APIs, AI inference, billing, or production deployment is included in this phase.
