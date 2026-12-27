# SiteLedger — Installation Guide

**Application:** Shree Jay Ganesh Enterprises — Construction Expense Management  
**Target:** Fresh Windows 10/11 client computer (nothing pre-installed)  
**Audience:** DevOps / IT engineer performing the installation  

---

## Overview

SiteLedger runs as two Windows Services. The React frontend is served on
**port 5173** by a lightweight Python file server. The FastAPI backend runs on
**port 8000**. PostgreSQL runs as a separate Windows Service on port 5432.
There is no IIS or Nginx.

```
Browser  →  http://localhost:5173
                    ↓
            serve_frontend.py :5173    ← Windows Service "SiteLedger-Frontend"
            (SPA file server)            serves frontend/dist/, falls back to index.html
                    ↓  API calls (/api/v1/...)
            FastAPI (uvicorn) :8000    ← Windows Service "SiteLedger-Backend"
                    ↓
            PostgreSQL :5432           ← Windows Service "postgresql-x64-16"
```

---

## Part 1 — Install Required Software

Do these steps in order. Restart the computer after all software is installed.

---

### 1.1 — Git

1. Download from **https://git-scm.com/download/win**
2. Run the installer. Accept all defaults.
3. Verify: open **Command Prompt** and run:
   ```
   git --version
   ```
   Expected output: `git version 2.x.x`

---

### 1.2 — Python 3.12

1. Download **Python 3.12.x** (64-bit) from **https://www.python.org/downloads/**
2. Run the installer:
   - ✅ Check **"Add Python to PATH"** (bottom of first screen — critical)
   - ✅ Check **"Install for all users"**
   - Click **"Install Now"**
3. Verify: open a **new** Command Prompt and run:
   ```
   python --version
   ```
   Expected output: `Python 3.12.x`

> ⚠️ If `python` is not found after installation, add it manually:  
> Control Panel → System → Advanced System Settings → Environment Variables → Path →  
> Add `C:\Program Files\Python312` and `C:\Program Files\Python312\Scripts`

---

### 1.3 — Node.js 20 LTS

1. Download **Node.js 20 LTS** from **https://nodejs.org/**
2. Run the installer. Accept all defaults.
3. Verify: open a **new** Command Prompt and run:
   ```
   node --version
   npm --version
   ```
   Expected output: `v20.x.x` and `10.x.x`

---

### 1.4 — PostgreSQL 16

1. Download **PostgreSQL 16** from **https://www.postgresql.org/download/windows/**
   - Click "Download the installer" → select version 16.x → Windows x86-64
2. Run the installer:
   - Installation directory: leave as default (`C:\Program Files\PostgreSQL\16`)
   - Components: keep all checked (PostgreSQL Server, pgAdmin 4, Command Line Tools)
   - Data directory: leave as default
   - **Password for superuser `postgres`**: set a password and write it down
   - Port: **5432** (default — do not change)
   - Locale: leave as default
3. Complete the installation. **Do not** launch Stack Builder at the end.
4. Verify: open a **new** Command Prompt and run:
   ```
   psql --version
   ```
   Expected output: `psql (PostgreSQL) 16.x`

> If `psql` is not found, add `C:\Program Files\PostgreSQL\16\bin` to PATH.

---

## Part 2 — Configure PostgreSQL

Open **Command Prompt as Administrator** and run the following commands.

### 2.1 — Connect to PostgreSQL as superuser

```
psql -U postgres
```

Enter the postgres password you set during installation.

### 2.2 — Create the application database and user

Run these SQL commands inside the psql prompt:

```sql
CREATE DATABASE siteledger_db;
CREATE USER siteledger_app WITH PASSWORD 'Thvs07';
GRANT ALL PRIVILEGES ON DATABASE siteledger_db TO siteledger_app;
ALTER DATABASE siteledger_db OWNER TO siteledger_app;
\q
```

### 2.3 — Verify the connection

```
psql -U siteledger_app -d siteledger_db -c "SELECT version();"
```

Enter password `Thvs07`. You should see the PostgreSQL version string.

---

## Part 3 — Get the Application Code

### 3.1 — Clone the repository

Open **Command Prompt** (not as Administrator) and run:

```
cd C:\
git clone https://github.com/YOUR-ORG/siteledger.git SiteLedger
cd SiteLedger
```

> Replace `https://github.com/YOUR-ORG/siteledger.git` with the actual GitHub URL.

The project will be at `C:\SiteLedger\`.

### 3.2 — Verify the folder structure

```
dir C:\SiteLedger
```

You should see: `backend\`, `frontend\`, `tools\`, `Install-SiteLedger.ps1`, `Manage-SiteLedger.ps1`, etc.

---

## Part 4 — Configure Environment Files

### 4.1 — Backend environment file

```
copy C:\SiteLedger\backend\.env.example C:\SiteLedger\backend\.env
notepad C:\SiteLedger\backend\.env
```

Set the file contents to exactly this (replace `<SECRET_KEY>` with a real value):

```env
APP_NAME=Shree Jay Ganesh Enterprises API
APP_ENV=production

DATABASE_URL=postgresql+psycopg://siteledger_app:Thvs07@localhost:5432/siteledger_db

CORS_ORIGINS=["http://localhost:5173"]

SECRET_KEY=<SECRET_KEY>

UPLOAD_DIR=uploads
```

**To generate a secure SECRET_KEY**, open Command Prompt and run:
```
python -c "import secrets; print(secrets.token_hex(32))"
```
Copy the output and paste it as the `SECRET_KEY` value.

Save and close Notepad.

### 4.2 — Frontend environment file

```
copy C:\SiteLedger\frontend\.env.example C:\SiteLedger\frontend\.env
notepad C:\SiteLedger\frontend\.env
```

Set the file contents to:

```env
VITE_API_BASE_URL=http://localhost:8000
```

Save and close Notepad.

---

## Part 5 — Run the Installer

### 5.1 — Open PowerShell as Administrator

- Press **Windows key**, type `PowerShell`
- Right-click **Windows PowerShell** → **Run as administrator**
- Click **Yes** on the UAC prompt

### 5.2 — Allow PowerShell scripts to run

```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope LocalMachine
```

Type `Y` and press Enter.

### 5.3 — Run the installer

```powershell
cd C:\SiteLedger
.\Install-SiteLedger.ps1
```

The installer will:
1. Check Python and Node.js are available
2. Create a Python virtual environment at `backend\.venv\`
3. Install all Python packages from `requirements.txt`
4. Run database migrations (creates all tables)
5. Install frontend npm packages
6. Build the React frontend into `frontend\dist\`
7. Register two Windows Services — `SiteLedger-Backend` and `SiteLedger-Frontend` (both auto-start)
8. Start both services
9. Open the browser at `http://localhost:5173`

**Expected output ends with:**
```
Installation complete.
  Backend  -> http://localhost:8000
  Frontend -> http://localhost:5173
```

> If the installer fails, see Part 9 — Troubleshooting.

---

## Part 6 — Create the Admin Account

The database is empty after migrations. You must create the first admin user.

### 6.1 — Temporarily allow admin creation

The `create_admin.py` script only runs when `APP_ENV=development`. Temporarily change this:

Open `C:\SiteLedger\backend\.env` in Notepad and change:
```
APP_ENV=production
```
to:
```
APP_ENV=development
```
Save the file.

### 6.2 — Run create_admin.py

Open **Command Prompt** (not as Administrator):

```
cd C:\SiteLedger\backend
.venv\Scripts\python.exe create_admin.py
```

Enter the admin details when prompted:
- **Admin email:** (e.g. `admin@sjge.com`)
- **Password:** (minimum 8 characters, use a strong password)
- **Confirm password:** (same again)
- **Full name:** (e.g. `Administrator`)

Expected output:
```
Admin account created: admin@sjge.com (id=1)
```

### 6.3 — Restore production mode

Open `C:\SiteLedger\backend\.env` in Notepad and change back:
```
APP_ENV=development
```
to:
```
APP_ENV=production
```
Save the file.

### 6.4 — Restart the backend service to pick up the env change

Open **PowerShell as Administrator**:

```powershell
cd C:\SiteLedger
.\Manage-SiteLedger.ps1 restart
```

---

## Part 7 — Seed Reference Data (Optional)

This loads default site types and expense categories. Requires `APP_ENV=development` temporarily.

```
# 1. Change APP_ENV=development in backend\.env
# 2. Run:
cd C:\SiteLedger\backend
.venv\Scripts\python.exe seed_reference_data.py
# 3. Change APP_ENV=production back in backend\.env
# 4. Restart: .\Manage-SiteLedger.ps1 restart
```

---

## Part 8 — Verify the Installation

Open a browser and go to **http://localhost:5173**

You should see the SiteLedger login page. Log in with the admin credentials from Part 6.

### Refresh test

Navigate to any page (e.g. `http://localhost:5173/admin`), then press **F5**.
The page should reload correctly — not show a 404 error.

### Health check

Open **http://localhost:8000/health** in the browser.

Expected response:
```json
{"status": "ok", "service": "Shree Jay Ganesh Enterprises API", "environment": "production"}
```

Open **http://localhost:8000/health/database**

Expected response:
```json
{"status": "ok", "database": "connected"}
```

### Service status

Open **PowerShell as Administrator**:

```powershell
cd C:\SiteLedger
.\Manage-SiteLedger.ps1 status
```

Expected output:
```
Name                 Status  StartType
----                 ------  ---------
SiteLedger-Backend   Running Automatic
SiteLedger-Frontend  Running Automatic
```

---

## Part 9 — Troubleshooting

### Service fails to start — check the logs first

```powershell
Get-Content C:\SiteLedger\logs\backend-stderr.log -Tail 50
Get-Content C:\SiteLedger\logs\frontend-stderr.log -Tail 50
```

### Common errors

| Error in log | Fix |
|---|---|
| `No module named 'pwdlib'` | Run: `C:\SiteLedger\backend\.venv\Scripts\pip install "pwdlib[argon2]"` then restart |
| `could not connect to server` | PostgreSQL is not running — open `services.msc` and start `postgresql-x64-16` |
| `password authentication failed` | Wrong password in `DATABASE_URL` in `backend\.env` |
| `database "siteledger_db" does not exist` | Re-run Part 2 to create the database |
| `frontend\dist not found` | Rebuild: `cd C:\SiteLedger\frontend && npm run build` |
| `ValidationError: jwt_secret_key` | `SECRET_KEY` is missing or empty in `backend\.env` |
| `Cannot find service 'SiteLedger-Backend'` | Installer was not run — run `.\Install-SiteLedger.ps1` as Administrator |

### Browser shows 404 on page refresh

The frontend service is not running or `serve_frontend.py` is outdated.

```powershell
# As Administrator:
.\Manage-SiteLedger.ps1 restart
```

If it persists, check `C:\SiteLedger\logs\frontend-stderr.log`.

### Browser shows blank page or old content

Hard-refresh: **Ctrl + Shift + R**

### Port already in use

```
netstat -ano | findstr :5173
netstat -ano | findstr :8000
```
Note the PID, then: `taskkill /PID <PID> /F`

### PostgreSQL not starting at boot

Open `services.msc` → find `postgresql-x64-16` → right-click → Properties →
Startup type → **Automatic** → click Start.

---

## Part 10 — Day-to-Day Operations

### Start / Stop / Restart

Open **PowerShell as Administrator** from `C:\SiteLedger`:

```powershell
.\Manage-SiteLedger.ps1 start
.\Manage-SiteLedger.ps1 stop
.\Manage-SiteLedger.ps1 restart
.\Manage-SiteLedger.ps1 status
.\Manage-SiteLedger.ps1 logs
```

### Auto-start on boot

Both services are set to **Automatic** start. The application starts automatically
when Windows boots — no manual action needed.

### View live logs

```powershell
Get-Content C:\SiteLedger\logs\backend-stdout.log -Tail 50 -Wait
Get-Content C:\SiteLedger\logs\backend-stderr.log -Tail 50 -Wait
```

Press **Ctrl+C** to stop following.

---

## Part 11 — Updating the Application

When a new version is available on GitHub:

```powershell
# Open PowerShell as Administrator
cd C:\SiteLedger

.\Manage-SiteLedger.ps1 stop

git pull origin main

backend\.venv\Scripts\pip install -r backend\requirements.txt --quiet

cd backend
.\.venv\Scripts\python.exe -m alembic upgrade head
cd ..

cd frontend
npm ci --silent
npm run build
cd ..

.\Manage-SiteLedger.ps1 start
.\Manage-SiteLedger.ps1 status
```

---

## Part 12 — File Locations Reference

| Item | Path |
|---|---|
| Application root | `C:\SiteLedger\` |
| Backend source | `C:\SiteLedger\backend\app\` |
| Backend config | `C:\SiteLedger\backend\.env` |
| Python virtual env | `C:\SiteLedger\backend\.venv\` |
| Uploaded invoices | `C:\SiteLedger\backend\uploads\` |
| React build output | `C:\SiteLedger\frontend\dist\` |
| Frontend SPA server | `C:\SiteLedger\tools\serve_frontend.py` |
| Application logs | `C:\SiteLedger\logs\` |
| NSSM executable | `C:\SiteLedger\tools\nssm\nssm.exe` |

---

## Part 13 — Security Checklist

Before handing over to the client:

- [ ] `SECRET_KEY` in `backend\.env` is a random 64-character hex string (not the example value)
- [ ] Admin password is strong (not `Admin@123` or similar)
- [ ] `backend\.env` is not committed to Git (`git status` should not show it)
- [ ] PostgreSQL `postgres` superuser password is recorded securely
- [ ] `siteledger_app` database password is recorded securely
- [ ] The computer has Windows Update set to automatic
- [ ] The computer has antivirus enabled

---

## Quick Reference

| What | Command / URL |
|---|---|
| Open application | http://localhost:5173 |
| Backend health check | http://localhost:8000/health |
| Database health check | http://localhost:8000/health/database |
| Start services | `.\Manage-SiteLedger.ps1 start` (Admin PS) |
| Stop services | `.\Manage-SiteLedger.ps1 stop` (Admin PS) |
| View logs | `.\Manage-SiteLedger.ps1 logs` (Admin PS) |
| Service status | `.\Manage-SiteLedger.ps1 status` (Admin PS) |
| PostgreSQL service | `services.msc` → `postgresql-x64-16` |
