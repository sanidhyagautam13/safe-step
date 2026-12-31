# SAFE STEP — Full-stack starter MVP

A fresh full-stack project for the SAFE STEP idea. It includes a browser frontend, FastAPI backend, SQLite database, accounts, emergency contacts, community reports with transparent keyword-based AI-assisted classification, indicative safety score, route lookup, and SOS alert records.

## Run on Windows (VS Code)
1. Install Python 3.10 or newer.
2. Extract this ZIP to a normal folder.
3. Open that folder in VS Code.
4. Open **Terminal → New Terminal**.
5. Run `run_windows.bat` (or run the commands below manually).
6. Open `http://127.0.0.1:8000` in Chrome.
7. API documentation: `http://127.0.0.1:8000/docs`.

Manual Windows commands:
```powershell
py -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
$env:SAFE_STEP_SECRET = "replace-with-a-long-random-secret"
python -m uvicorn backend.main:app --reload
```

## Run on macOS/Linux
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export SAFE_STEP_SECRET='replace-with-a-long-random-secret'
python -m uvicorn backend.main:app --reload
```

## Included features
- Registration and login; password hashing with PBKDF2; signed session tokens.
- User-owned emergency contact management (family, security, friend).
- Community safety report submission and AI-assisted text classification.
- Indicative safety score using nearby submitted reports.
- OpenStreetMap map, destination lookup and OSRM route display.
- SOS event recording, location link, click-to-call 112 and prepared SMS links for manual confirmation.
- Personal SOS history.

## Important limitations — read before real-world use
This is a learning/demo MVP, **not a production emergency-response service**. It does not automatically send SMS or dispatch police. SOS records are saved to the local database; the page offers SMS composer links that the user must review and send, plus a direct 112 call link. To send automatic alerts, integrate a legitimate SMS provider (for example MSG91) on the server, configure its credentials and approved templates, and test delivery end-to-end. Never expose provider secrets in frontend JavaScript.

The current feedback classifier is a transparent keyword-based baseline, not a trained ML model. Reports are unverified. The score is illustrative and must not be represented as a guarantee of safety. Route score labels in this starter are placeholders, not street-level risk predictions. OpenStreetMap, Nominatim and the public OSRM demo service have usage policies and availability limits; use an appropriate commercial/hosted service before public deployment.

Before real deployment, add HTTPS, secure secret management, rate limiting, email/phone verification, stronger abuse moderation, audit logging, database migrations, automated tests, privacy/retention controls, consent flows, provider delivery callbacks, background location support in a native mobile app, and an official approved emergency-services integration if available. Do not use the default development secret in production.

## Project structure
```
safe-step/
  backend/main.py       FastAPI API and SQLite models
  frontend/index.html   App screens
  frontend/style.css    Responsive styles
  frontend/app.js       Frontend logic
  requirements.txt
  run_windows.bat
  run_mac_linux.sh
```
