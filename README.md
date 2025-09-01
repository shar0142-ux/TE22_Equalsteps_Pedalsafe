# TE22_Equalsteps_Pedalsafe

# PedalSafe — Iteration 1 (Epics 1 & 2)

PedalSafe is a web app that helps cyclists plan safer rides by visualising crash hotspots and bicycle infrastructure, and (in scope for Iteration-1) demonstrating basic routing with external data.

## Iteration-1 scope
- **Epic 1 — Crash History & Danger Zones:** show crash hotspots filtered by viewport/area.
- **Epic 2 — Safe Route & Infrastructure Planner:** overlay bike infrastructure; fetch a sample route via an external routing API (demo level).

> Out of scope (I1): user accounts, full analytics, advanced geospatial processing.

## Team members
* Surya Krishna Harikrishnan (CS): shar0142@student.monash.edu
* William Babu Bonasi (DS): wbon0002@student.monash.edu
* Chunyu Shi (DS): cshi0039@student.monash.edu
* Ao Shen (BIS): ashe0083@student.monash.edu

## Repository layout
- `/frontend` — UI assets (HTML/CSS/JS) for I1 (no code here yet).
- `/backend` — server/API placeholder for I1 deliverables.
- `/data` — `raw/` (originals), `processed/` (cleaned), plus README.
- `/docs` — diagrams, ADRs, meeting notes, scope & DoD.
- `/infra` — deploy & ops runbooks (no scripts/binaries).
- `/scripts` — step-by-step run/pentest checklists (no executables).

## Getting started
### 1. Run the app locally (demo mode)

> **Note:** Iteration-1 is a prototype. It uses sample data and an external routing API.

1. **Clone the repo**
   ```bash
   git clone <repo-url> pedalsafe
   cd pedalsafe
   ```
2. **Backend setup (Flask)**
   ```bash
   cd backend
   python -m venv .venv && source .venv/bin/activate
   pip install -r requirements.txt
   export FLASK_APP=wsgi.py
   flask run
   ```
The server runs at: http://127.0.0.1:5000
