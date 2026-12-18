# SE-SEP2026-Team-027 · Sangam Platform

**Student Mentoring and Career Support Platform**  
**IITM BS Degree Program — Software Engineering Course (Sep 2026 Term)**

Sangam connects IITM BS students with verified alumni mentors through an **IIC (Industry Interaction Cell)** review and approval workflow. It tracks structured mentorship milestones (requests, mentor availability checks, approvals, shared goals, meeting logs, feedback, and outcomes) while keeping private discussion content out of logs and admin views.

---

## Live Deployment (Vercel)

- **Web App (Frontend):** https://frontend-orpin-iota-73.vercel.app
- **REST API (Backend):** https://team-027-backend.vercel.app/api/v1/
- **OpenAPI / Swagger UI:** https://team-027-backend.vercel.app/api/docs/
- **ReDoc UI:** https://team-027-backend.vercel.app/api/redoc/

---

## Repository Structure

```text
SE-SEP2026-Team-027/
├── backend/                 # Django + DRF REST API, SimpleJWT auth, SQLite/PostgreSQL, AI assistant
│   ├── apps/
│   │   ├── accounts/        # Users, Student & Mentor profiles, JWT auth
│   │   ├── mentoring/       # Requests, availability checks, mentorships, goals, meetings, outcomes, seed
│   │   └── assistant_ai/    # Ask Sangam RAG, priority assessment, mentor suggestions
│   ├── config/              # Django settings and URL routing
│   ├── reports/test_cases/  # Pytest API regression suite
│   ├── requirements.txt
│   └── .env.example
├── frontend/                # React 19 + TypeScript + Vite + Tailwind CSS v4 + DaisyUI
│   ├── src/
│   ├── package.json
│   └── .env.example
├── ML/                      # Matching/priority notebooks & prototypes
├── docs/                    # Architecture and milestone documentation
├── package.json             # Root frontend helper scripts
└── run_local.sh             # One-command local launcher (Ubuntu / macOS / WSL)
```

---

## Prerequisites

Install the following before running Sangam locally:

| Tool | Minimum Version | Check Command |
|---|---|---|
| **Git** | Any recent | `git --version` |
| **Python** | **3.10+** (with `pip` and `venv`) | `python3 --version` (Linux/macOS) or `py --version` (Windows) |
| **Node.js & npm** | **Node 18+** / npm 9+ | `node --version && npm --version` |
| **Ollama** *(optional)* | Latest | `ollama --version` (AI features gracefully fall back if not installed) |

---

## Getting the Code

```bash
git clone https://github.com/nasirsaikh111/SE-SEP2026-Team-027.git
cd SE-SEP2026-Team-027
```

---

## Running on Ubuntu / Linux & macOS

### Option A: One-Command Quick Start (`run_local.sh`)

> **Ubuntu / Debian prerequisite check:** If `python3 -m venv` is not installed yet, run:
> ```bash
> sudo apt update && sudo apt install -y python3 python3-venv python3-pip
> ```

Make the launcher executable once and run it from the repository root:

```bash
chmod +x run_local.sh
./run_local.sh
```

What `run_local.sh` does automatically:
1. Creates `backend/.venv` and installs `backend/requirements.txt` if missing.
2. Creates a default `backend/.env` (`USE_SUPABASE=0`, SQLite) and `frontend/.env` (`VITE_API_BASE_URL=http://127.0.0.1:8000/api/v1`) if missing.
3. Runs `python manage.py migrate` and `python manage.py seed_sangam_demo`.
4. Runs `npm install` in `frontend/` if `node_modules/` is missing.
5. Starts Ollama (if installed), Django (`http://127.0.0.1:8000`), and Vite (`http://127.0.0.1:5173`).

Press `Ctrl+C` in the terminal to stop both servers.

### Option B: Manual Two-Terminal Setup (Ubuntu / macOS)

**Terminal 1 — Backend API (`http://127.0.0.1:8000`)**

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# Create local .env if needed
cat <<'EOF' > .env
USE_SUPABASE=0
AI_PROVIDER=none
SANGAM_EMBEDDING_BACKEND=none
EOF

python manage.py migrate
python manage.py seed_sangam_demo
python manage.py runserver 127.0.0.1:8000
```

**Terminal 2 — Frontend App (`http://127.0.0.1:5173`)**

```bash
cd frontend
echo "VITE_API_BASE_URL=http://127.0.0.1:8000/api/v1" > .env
npm install
npm run dev -- --host 127.0.0.1
```

Open **http://127.0.0.1:5173** in your browser.

---

## Running on Windows

### Option A: Native Windows (PowerShell — Recommended)

> **Note:** `run_local.sh` is a Bash script (`source .venv/bin/activate`), so run the native two-terminal steps below in **Windows PowerShell** (or use **Option B: WSL**).

If PowerShell blocks activating virtual environments, allow local scripts for your user once:

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

**PowerShell Terminal 1 — Backend API (`http://127.0.0.1:8000`)**

```powershell
cd backend
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt

# Create backend\.env using local SQLite
@"
USE_SUPABASE=0
AI_PROVIDER=none
SANGAM_EMBEDDING_BACKEND=none
"@ | Set-Content -Encoding UTF8 .env

python manage.py migrate
python manage.py seed_sangam_demo
python manage.py runserver 127.0.0.1:8000
```

> **Using Command Prompt (`cmd.exe`) instead of PowerShell?**
> Activate with `.venv\Scripts\activate.bat` and create `backend\.env` manually in Notepad/VS Code with the 3 lines above.

**PowerShell Terminal 2 — Frontend App (`http://127.0.0.1:5173`)**

```powershell
cd frontend
"VITE_API_BASE_URL=http://127.0.0.1:8000/api/v1" | Set-Content -Encoding UTF8 .env
npm install
npm run dev -- --host 127.0.0.1
```

Open **http://127.0.0.1:5173** in your browser.

### Option B: Windows via WSL (Ubuntu)

If you have Windows Subsystem for Linux (`wsl`) with Ubuntu, clone the repo inside your Linux filesystem (e.g. `~/projects/SE-SEP2026-Team-027`) and follow the **Ubuntu / Linux** instructions (`./run_local.sh`).

---

## Local URLs

Once running locally:

- **Frontend App:** http://127.0.0.1:5173
- **Sign-in Page:** http://127.0.0.1:5173/login
- **Django REST API:** http://127.0.0.1:8000/api/v1/
- **Swagger / OpenAPI Docs:** http://127.0.0.1:8000/api/docs/
- **ReDoc API Docs:** http://127.0.0.1:8000/api/redoc/
- **Django Admin:** http://127.0.0.1:8000/admin/

---

## Seeded Demo Accounts

Running `python manage.py seed_sangam_demo` populates a 6-month institutional dataset (IIC staff, 20 alumni mentors, 28 students, active & closed mentorships, goals, meetings, outcomes, alerts, and audit logs). To wipe and re-create fresh seed data at any time, run:

```bash
python manage.py seed_sangam_demo --reset
```

| Role | Email | Password | Key Workflows |
|---|---|---|---|
| **Student** | `hemant@ds.study.iitm.ac.in` | `SangamDemo!2026` | Discover mentors, submit/track requests, shared goals, log meetings, Ask Sangam |
| **Student** | `asha@ds.study.iitm.ac.in` | `SangamDemo!2026` | Active mentorship workspace, goals, outcomes, feedback |
| **IIC Admin** | `iic.admin@iitm.ac.in` | `SangamDemo!2026` | Student approvals, mentor verification, request review queue, match approvals, alerts, reports & audit log |
| **Alumni Mentor** | `arjun.k@alumni.example.org` | `SangamDemo!2026` | Availability requests, mentorship workspace, confirm meetings, progress feedback |

---

## Environment Variables Reference

### `backend/.env` (see `backend/.env.example`)

- `USE_SUPABASE`: `0` for local SQLite (`backend/db.sqlite3`), `1` for PostgreSQL/Supabase (`POSTGRES_HOST`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `POSTGRES_PORT`).
- `AI_PROVIDER`: `none` (graceful deterministic fallback), `ollama` (local Ollama server on `127.0.0.1:11434`), or `gemini` (requires `GEMINI_API_KEYS`).
- `SANGAM_EMBEDDING_BACKEND`: `none`, `minilm`, or `gemini`.

### `frontend/.env` (see `frontend/.env.example`)

- `VITE_API_BASE_URL`: Backend API base URL including `/api/v1` (e.g., `http://127.0.0.1:8000/api/v1` for local dev).

---

## Running Tests & Production Builds

### Backend Checks & Tests

**Ubuntu / macOS**
```bash
cd backend
source .venv/bin/activate
python manage.py check
python manage.py test apps.accounts apps.mentoring.tests
pytest -c reports/test_cases/pytest.ini reports/test_cases/test_api.py
```

**Windows (PowerShell)**
```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python manage.py check
python manage.py test apps.accounts apps.mentoring.tests
pytest -c reports\test_cases\pytest.ini reports\test_cases\test_api.py
```

### Frontend Typecheck & Production Build

Works identically on **Ubuntu, macOS, and Windows**:

```bash
cd frontend
npm run typecheck
npm run build
```

Production static assets are output to `frontend/dist/`.

---

## Troubleshooting

- **Ubuntu error `ensurepip is not available` when creating `.venv`:** Install `sudo apt install -y python3-venv python3-pip`, delete the partial `backend/.venv`, and recreate it.
- **Windows error `running scripts is disabled on this system`:** Run `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned` in PowerShell before running `.\.venv\Scripts\Activate.ps1`.
- **Windows error `'python' is not recognized`:** Use `py -3` when creating `.venv` (`py -3 -m venv .venv`), or enable "Add Python to PATH" in the Python installer.
- **Frontend cannot reach local backend / CORS error:** Verify `frontend/.env` has `VITE_API_BASE_URL=http://127.0.0.1:8000/api/v1` (no trailing slash) and restart `npm run dev`.
- **Port `8000` or `5173` already in use:** Stop the existing process or pass a different port (e.g., `python manage.py runserver 127.0.0.1:8001` and `npm run dev -- --port 5174`, updating `VITE_API_BASE_URL` accordingly).
