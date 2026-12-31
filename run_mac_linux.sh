#!/usr/bin/env bash
cd "$(dirname "$0")"
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export SAFE_STEP_SECRET='replace-this-with-a-long-random-secret'
python -m uvicorn backend.main:app --reload
