# PulseWatch

A website uptime monitor that checks sites on a schedule and records downtime.

**Live demo:** https://pulsewatch-4fap.onrender.com/ (may take about a minute to wake)

## Features
- Accounts with hashed passwords and JWT; users see only their own websites
- Scheduled checks with uptime percentage and response time
- Incidents opened after two failures in a row and closed on recovery
- Blocks private network addresses to reduce SSRF risk

## Tech stack
Python, FastAPI, SQLAlchemy, SQLite (local), MySQL-compatible TiDB (hosted), HTML, CSS, JavaScript

## Screenshot
![Dashboard](docs/dashboard.png)

## Run locally (Windows)
    python -m venv .venv
    .venv\Scripts\python -m pip install -r requirements-dev.txt
    copy .env.example .env
    .venv\Scripts\python -m uvicorn app.main:app --reload

Set `JWT_SECRET` in `.env` before starting. Dashboard: http://127.0.0.1:8000, API docs: `/docs`.

## Tests
    .venv\Scripts\python -m pytest

## Limitations
Alerts show on the dashboard only. Checks run one after another inside the web server.
