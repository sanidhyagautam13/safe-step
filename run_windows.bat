@echo off
cd /d %~dp0
if not exist .venv python -m venv .venv
call .venv\Scripts\activate
python -m pip install -r requirements.txt
set SAFE_STEP_SECRET=replace-this-with-a-long-random-secret
python -m uvicorn backend.main:app --reload
