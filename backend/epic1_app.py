# backend/epic1_app.py
# Flask + Aurora (PostgreSQL) backend for EPIC 1: Danger-Zone Awareness

import os
from datetime import datetime
from pathlib import Path
from typing import List

from dotenv import load_dotenv
from flask import Flask, jsonify, request, render_template, redirect, url_for
from flask_cors import CORS
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

# ---------------------------------------------------------------------
# Load environment (.env for local dev). override=True so .env wins if
# you've left stale env vars in your shell.
# ---------------------------------------------------------------------
load_dotenv(dotenv_path=Path(__file__).with_name(".env"), override=True)

# Public Mapbox token (pk_...), safe to embed on client
MAPBOX_TOKEN = os.getenv("MAPBOX_TOKEN", "")

# Default map center (Melbourne)
DEFAULT_CENTER = {"lat": -37.8136, "lon": 144.9631, "zoom": 11}

# Your Aurora table name 
TABLE = os.getenv("CRASH_TABLE", "cyclist_crashes")
print(f"[PedalSafe] Using table: {TABLE}")

# Severity colors used by the frontend legend
SEV_COLORS = {
    "Fatal accident": "#e74c3c",
    "Serious injury accident": "#f39c12",
    "Other injury accident": "#3498db",
    "Property damage only": "#95a5a6",
    "Unknown": "#7f8c8d",
}


# ---------------------------------------------------------------------
# DB URL builder
# Either set a full DATABASE_URL, or provide discrete DB_* variables.
# No manual URL-encoding is needed when using the discrete variables.
# ---------------------------------------------------------------------
def build_db_url_from_env():
    full = os.getenv("DATABASE_URL")
    if full:  # already percent-encoded if needed
        return full

    required = ["DB_HOST", "DB_NAME", "DB_USER", "DB_PASSWORD"]
    missing = [k for k in required if not os.getenv(k)]
    if missing:
        raise RuntimeError(
            "Missing DB env vars: "
            + ", ".join(missing)
            + ". Set DATABASE_URL or DB_HOST/DB_NAME/DB_USER/DB_PASSWORD in backend/.env"
        )

    return URL.create(
        "postgresql+psycopg2",
        username=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),  # raw password; SQLAlchemy encodes safely
        host=os.getenv("DB_HOST"),
        port=int(os.getenv("DB_PORT", "5432")),
        database=os.getenv("DB_NAME"),
        query={"sslmode": os.getenv("DB_SSLMODE", "require")},
    )


# ---------------------------------------------------------------------
# SQLAlchemy engine
# ---------------------------------------------------------------------
engine = create_engine(
    build_db_url_from_env(),
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=10,
    future=True,
)


# ---------------------------------------------------------------------
# Flask app
# ---------------------------------------------------------------------
app = Flask(__name__, template_folder="templates", static_folder="assets",static_url_path="/assets")
# Allow cross-origin only for API during local dev; in prod, prefer same-origin.
CORS(app, resources={r"/api/*": {"origins": "*"}})


@app.get("/")
def index():
    return render_template("index.html")

@app.get("/epics")
def select():
    return render_template("epic_selector.html")

@app.get("/healthz")
def healthz():
    return {"ok": True}


@app.get("/hazards")
def epic1_page():
    """Render Epic 1 UI page."""
    initial_view = dict(DEFAULT_CENTER)  # copy
    return render_template(
        "epic1.html",
        mapbox_token=MAPBOX_TOKEN or "",
        initial_view=initial_view,
    )

# ---------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------
def _csv(name: str) -> List[str]:
    raw = (request.args.get(name) or "").strip()
    if not raw:
        return []
    return [x.strip() for x in raw.split(",") if x.strip()]


def _sev_color(s: str) -> str:
    return SEV_COLORS.get(s or "Unknown", "#888888")


# ---------------------------------------------------------------------
# API: /api/v1/incidents  (bbox + filters; cyclist-only)
# ---------------------------------------------------------------------
@app.get("/api/v1/incidents")
def api_incidents():
    """
    Query params (kept):
      south, west, north, east   (float, required) - bounding box
      hour_from, hour_to         (0..23)
      limit                      (int, optional; default 20000, max 50000)
    """
    q = request.args
    try:
        south = float(q.get("south"))
        west = float(q.get("west"))
        north = float(q.get("north"))
        east = float(q.get("east"))
    except Exception:
        return jsonify({"error": "Missing/invalid bbox params (south, west, north, east)"}), 400

    h1 = int(q.get("hour_from", 0))
    h2 = int(q.get("hour_to", 23))
    limit = min(int(q.get("limit", 20000)), 50000)

    where = [
    "(latitude BETWEEN :south AND :north AND longitude BETWEEN :west AND :east)",
    "(COALESCE(CAST(bicyclist AS TEXT), '') IN ('1','Y','y','true','t','yes'))"  # cyclist only
]

    params = {
        "south": south, "west": west, "north": north, "east": east,
        "h1": h1, "h2": h2, "limit": limit,
    }

    # Hour filter (wrap-around supported: e.g., 20..02)
    if 0 <= h1 <= 23 and 0 <= h2 <= 23:
        if h1 <= h2:
            where.append("EXTRACT(HOUR FROM accident_time) BETWEEN :h1 AND :h2")
        else:
            where.append("(EXTRACT(HOUR FROM accident_time) >= :h1 OR EXTRACT(HOUR FROM accident_time) <= :h2)")

    sql = text(
        f"""
        SELECT
          accident_no,
          accident_date,
          accident_time,
          severity,
          road_name,
          lga_name,
          latitude  AS lat,
          longitude AS lon
        FROM {TABLE}
        WHERE {" AND ".join(where)}
        ORDER BY accident_date DESC, accident_time DESC NULLS LAST
        LIMIT :limit
        """
    )

    with engine.begin() as conn:
        rows = conn.execute(sql, params).mappings().all()

    # shape response
    items = []
    for r in rows:
        if r["lat"] is None or r["lon"] is None:
            continue
        # stringify date/time safely
        date_str = getattr(r["accident_date"], "isoformat", lambda: str(r["accident_date"]))()
        t = r["accident_time"]
        time_str = t.strftime("%H:%M:%S") if hasattr(t, "strftime") else (str(t) if t is not None else None)

        items.append({
            "id": r["accident_no"],
            "lat": float(r["lat"]),
            "lon": float(r["lon"]),
            "severity": r["severity"],
            "severity_color": _sev_color(r["severity"]),
            "road_name": r["road_name"],
            "lga_name": r["lga_name"],
            "accident_date": date_str if isinstance(date_str, str) else str(date_str),
            "accident_time": time_str,
        })

    return jsonify({"count": len(items), "items": items})



# ---------------------------------------------------------------------
# Main (dev server). In production, run with Gunicorn and Nginx.
# ---------------------------------------------------------------------
if __name__ == "__main__":
    # Example: python epic1_app.py  -> http://127.0.0.1:5000/epic1
    app.run(host="0.0.0.0",port=9000)
