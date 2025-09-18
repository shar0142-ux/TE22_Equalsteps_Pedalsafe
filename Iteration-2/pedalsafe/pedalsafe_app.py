# backend/epic1_app.py
# Flask + Aurora (PostgreSQL) backend for EPIC 1 and EPIC2
import json
import requests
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

# --- Epic 2 config ---
OSRM_BASE_URL = os.getenv("OSRM_BASE_URL", "https://router.project-osrm.org")
EPIC2_SEARCH_RADIUS_DEFAULT_M = int(os.getenv("EPIC2_SEARCH_RADIUS_DEFAULT_M", "600"))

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

# Amenity colors for grouped amenity filters (frontend hint)
AMENITY_COLORS = {
    "Bike parking": "#7C6EE6",
    "Drinking fountain": "#10b981",
    "Public toilet": "#0ea5e9",
    "Repair station": "#f59e0b",
    "Rest area": "#9ca3af",
    "Other": "#9ca3af",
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
app = Flask(__name__, template_folder="templates", static_folder="assets", static_url_path="/assets")
# Allow cross-origin only for API during local dev; in prod, prefer same-origin.
CORS(app, resources={r"/api/*": {"origins": "*"}})

# ---------- Landing page -> Route Planner ----------
@app.get("/")
def index():
    # Navigation doesn’t require manual URL change
    return redirect(url_for("epic2_page"))

@app.get("/iteration1")
def index1():
    return render_template("index1.html")

@app.get("/iteration2")
def index2():
    return render_template("index2.html")

@app.get("/iteration1/epics")
def select1():
    return render_template("epic_selector1.html")

@app.get("/iteration2/epics")
def select2():
    return render_template("epic_selector2.html")

@app.get("/healthz")
def healthz():
    return {"ok": True}

@app.get("/hazards")
@app.get("/iteration1/hazards")
@app.get("/iteration2/hazards")
@app.get("/iteration3/hazards")
@app.get("/iteration1/epics/hazards")
@app.get("/iteration2/epics/hazards")
@app.get("/iteration3/epics/hazards")
def epic1_page():
    """Render Epic 1 UI page."""
    initial_view = dict(DEFAULT_CENTER)  # copy
    return render_template(
        "epic1.html",
        mapbox_token=MAPBOX_TOKEN or "",
        initial_view=initial_view,
    )

@app.get("/routes")
@app.get("/iteration1/routes")
@app.get("/iteration2/routes")
@app.get("/iteration3/routes")
@app.get("/iteration1/epics/routes")
@app.get("/iteration2/epics/routes")
@app.get("/iteration3/epics/routes")
def epic2_page():
    """Render Epic 2 demo page (Safe Route & Infrastructure Planner)."""
    initial_view = dict(DEFAULT_CENTER)  # reuse Melbourne defaults
    return render_template(
        "epic2.html",
        mapbox_token=MAPBOX_TOKEN or "",
        initial_view=initial_view,
    )

@app.get("/quiz")
@app.get("/iteration2/quiz")
@app.get("/iteration3/quiz")
@app.get("/iteration2/epics/quiz")
@app.get("/iteration3/epics/quiz")
def epic4_page():
    """Render Epic 4 UI (Cycling Rules Quiz)."""
    return render_template("epic4.html")

@app.errorhandler(404)
def _404(e):
    return (jsonify({"error":"Not Found","path":request.path}), 404) if request.path.startswith("/api/") else e

@app.errorhandler(500)
def _500(e):
    return (jsonify({"error":"Server error"}), 500) if request.path.startswith("/api/") else e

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

# -------------------- Epic 2 helpers --------------------

def _parse_latlon_csv(val: str):
    lat_str, lon_str = [x.strip() for x in val.split(",", 1)]
    return float(lat_str), float(lon_str)

def _geocode_location(query: str) -> tuple[float, float]:
    if not MAPBOX_TOKEN:
        raise ValueError("Mapbox token not configured")

    base_url = "https://api.mapbox.com/geocoding/v5/mapbox.places"
    encoded_query = requests.utils.quote(query)
    url = f"{base_url}/{encoded_query}.json"
    params = {
        "access_token": MAPBOX_TOKEN,
        "country": "AU",
        "types": "poi,place,address",
        "limit": 5,
        "bbox": "144.8,-37.9,145.1,-37.7"
    }

    try:
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()

        if not data.get("features"):
            params["bbox"] = "144.5,-38.0,145.5,-37.5"
            response = requests.get(url, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()
            if not data.get("features"):
                raise ValueError(f"Location '{query}' not found")

        features = data["features"]
        melbourne_center = (-37.8136, 144.9631)

        def distance_to_center(feature):
            lon, lat = feature["center"]
            return ((lat - melbourne_center[0]) ** 2 + (lon - melbourne_center[1]) ** 2) ** 0.5

        features.sort(key=distance_to_center)
        feature = features[0]
        lon, lat = feature["center"]
        print(f"[Geocoding] '{query}' -> {lat}, {lon} (distance to center: {distance_to_center(feature):.4f})")
        return lat, lon

    except requests.RequestException as e:
        raise ValueError(f"Geocoding service error: {e}")
    except (KeyError, IndexError) as e:
        raise ValueError(f"Invalid response from geocoding service: {e}")

def _parse_latlon_csv_list(val: str) -> tuple[float,float]:
    if ',' in val and val.count(',') == 1:
        try:
            return _parse_latlon_csv(val)
        except ValueError:
            pass
    return _geocode_location(val)

def _osrm_route(start_lat, start_lon, end_lat, end_lon, alternatives=2):
    slon, slat = start_lon, start_lat
    elon, elat = end_lon, end_lat
    url = f"{OSRM_BASE_URL.rstrip('/')}/route/v1/bicycle/{slon},{slat};{elon},{elat}"
    params = {
        "overview": "full",
        "geometries": "geojson",
        "alternatives": str(alternatives),
        "annotations": "distance",
        "steps": "false",
    }
    r = requests.get(url, params=params, timeout=6)
    r.raise_for_status()
    data = r.json()
    return data.get("routes", [])

from sqlalchemy import text, bindparam, String

def _score_route_geojson(conn, route_geojson: dict) -> dict:
    sql = text("""
    WITH input AS (
      SELECT ST_SetSRID(ST_GeomFromGeoJSON(:route), 4326) AS g
    ),
    r AS (
      SELECT
        SUM(
          CASE
            WHEN GeometryType(ix) IN ('LINESTRING','MULTILINESTRING')
            THEN ST_Length(ix::geography)
            ELSE 0
          END
        ) AS overlap_m,
        SUM(
          CASE
            WHEN GeometryType(ix) IN ('LINESTRING','MULTILINESTRING')
            THEN ST_Length(ix::geography) * COALESCE(br.safety_score,60)::float
            ELSE 0
          END
        ) AS wscore
      FROM bicycle_routes br, input i,
           LATERAL ST_Intersection(ST_MakeValid(br.geom), i.g) AS ix
      WHERE br.geom IS NOT NULL
        AND ST_DWithin(br.geom, i.g, 50)
    ),
    inf AS (
      SELECT
        SUM(
          CASE
            WHEN GeometryType(ix) IN ('LINESTRING','MULTILINESTRING')
            THEN ST_Length(ix::geography)
            ELSE 0
          END
        ) AS overlap_m,
        SUM(
          CASE
            WHEN GeometryType(ix) IN ('LINESTRING','MULTILINESTRING')
            THEN ST_Length(ix::geography) * COALESCE(bi.safety_score,60)::float
            ELSE 0
          END
        ) AS wscore,
        SUM(
          CASE WHEN COALESCE(bi.hazards,'') ILIKE '%parking%' THEN 200.0 ELSE 0 END
        ) AS hazard_penalty
      FROM bicycle_infrastructure bi, input i,
           LATERAL ST_Intersection(ST_MakeValid(bi.geom), i.g) AS ix
      WHERE bi.geom IS NOT NULL
        AND ST_DWithin(bi.geom, i.g, 50)
    )
    SELECT
      COALESCE(r.overlap_m,0)  AS routes_overlap_m,
      COALESCE(inf.overlap_m,0) AS infra_overlap_m,
      CASE
        WHEN (COALESCE(r.overlap_m,0)+COALESCE(inf.overlap_m,0)) > 0
          THEN (COALESCE(r.wscore,0)+COALESCE(inf.wscore,0)) /
               (COALESCE(r.overlap_m,0)+COALESCE(inf.overlap_m,0))
        ELSE 60.0
      END AS avg_safety_score,
      COALESCE(inf.hazard_penalty,0) AS hazard_penalty
    FROM r CROSS JOIN inf;
    """).bindparams(bindparam("route", type_=String()))

    row = conn.execute(sql, {"route": json.dumps(route_geojson)}).mappings().one()

    overlap_km = (row["routes_overlap_m"] + row["infra_overlap_m"]) / 1000.0
    score = overlap_km * 5.0 + (float(row["avg_safety_score"]) - (float(row["hazard_penalty"]) / 100.0))
    return {
        "overlap_km": round(overlap_km, 3),
        "avg_safety_score": round(float(row["avg_safety_score"]), 2),
        "hazard_penalty": round(float(row["hazard_penalty"]), 2),
        "score": round(float(score), 3),
    }

# ---------------------------------------------------------------------
# API: /api/v1/incidents  (bbox + filters; cyclist-only)
# ---------------------------------------------------------------------
@app.get("/api/v1/incidents")
def api_incidents():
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
        "(COALESCE(CAST(bicyclist AS TEXT), '') IN ('1','Y','y','true','t','yes'))"
    ]

    params = {"south": south, "west": west, "north": north, "east": east, "h1": h1, "h2": h2, "limit": limit}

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

    items = []
    for r in rows:
        if r["lat"] is None or r["lon"] is None:
            continue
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
# EPIC 2: Safe Route & Infrastructure Planner
# ---------------------------------------------------------------------
@app.get("/api/v2/infrastructure/nearby")
def api_infra_nearby():
    try:
        lat = float(request.args.get("lat"))
        lon = float(request.args.get("lon"))
    except Exception:
        return jsonify({"error": "Missing/invalid lat/lon"}), 400

    radius_m = float(request.args.get("radius_m", EPIC2_SEARCH_RADIUS_DEFAULT_M))
    limit = min(int(request.args.get("limit", 400)), 2000)
    tol = float(request.args.get("simplify_tol", 0.00005))  # ~5m
    detailed = request.args.get("detailed", "false").lower() == "true"

    sql = text("""
      WITH pt AS (
        SELECT ST_SetSRID(ST_MakePoint(:lon,:lat), 4326) AS g
      )
      SELECT jsonb_build_object(
        'type','Feature',
        'geometry', ST_AsGeoJSON(
            ST_Simplify(
              ST_SnapToGrid(bi.geom, :tol), :tol
            )
        )::jsonb,
        'properties', jsonb_build_object(
            'infra_id', bi.infra_id,
            'infra_type', bi.infra_type,
            'road_name', bi.road_name,
            'safety_score', bi.safety_score,
            'length_km', bi.length_km,
            'color', CASE 
              WHEN :detailed THEN
                CASE bi.infra_type
                  WHEN 'Basic painted lane' THEN '#FF6B6B'
                  WHEN 'Buffered painted lane' THEN '#4ECDC4'
                  WHEN 'Intermittent/informal (on-road)' THEN '#45B7D1'
                  WHEN 'Protected bike lane (on-road)' THEN '#96CEB4'
                  WHEN 'Separated path (off-road)' THEN '#FFEAA7'
                  WHEN 'Shared bike/parking lane' THEN '#DDA0DD'
                  WHEN 'Shared street (sharrows)' THEN '#F8B195'
                  WHEN 'Shared use path (off-road)' THEN '#6C5B7B'
                  ELSE '#8B5CF6'
                END
              ELSE '#86EFAC'
            END
        )
      ) AS feat
      FROM bicycle_infrastructure bi, pt
      WHERE bi.geom IS NOT NULL
        AND ST_DWithin(bi.geom::geography, pt.g::geography, :r)
      ORDER BY ST_Distance(bi.geom::geography, pt.g::geography) ASC
      LIMIT :lim;
    """)
    try:
        with engine.begin() as conn:
            rows = conn.execute(sql, {"lat": lat, "lon": lon, "r": radius_m, "lim": limit, "tol": tol, "detailed": detailed}).all()
            feats = [row[0] for row in rows]
        return jsonify({"type": "FeatureCollection", "features": feats, "count": len(feats), "truncated": len(feats) >= limit})
    except Exception as ex:
        app.logger.exception("infra_nearby failed")
        return jsonify({"error": f"DB error: {type(ex).__name__}"}), 500

# -------- NEW: amenities nearby (grouped) --------
@app.get("/api/v2/amenities/nearby")
def api_amenities_nearby():
    """
    Nearby amenities for grouped filters.

    Query params:
      lat, lon (required)
      radius_m (optional)
      limit (optional)
      types (optional CSV of the grouped names)
    """
    try:
        lat = float(request.args.get("lat"))
        lon = float(request.args.get("lon"))
    except Exception:
        return jsonify({"error": "Missing/invalid lat/lon"}), 400

    radius_m = float(request.args.get("radius_m", EPIC2_SEARCH_RADIUS_DEFAULT_M))
    limit = min(int(request.args.get("limit", 500)), 2000)
    want_types = set(_csv("types"))

    sql = text("""
      WITH pt AS (
        SELECT ST_SetSRID(ST_MakePoint(:lon,:lat), 4326) AS g
      ),
      cand AS (
        SELECT
          ST_PointOnSurface(ST_Force2D(sf.geom)) AS pnt,
          CASE
            WHEN row_to_json(sf)::text ILIKE '%bike%park%' OR row_to_json(sf)::text ILIKE '%bicycle%rack%'
                 OR row_to_json(sf)::text ILIKE '%bike%rack%' THEN 'Bike parking'
            WHEN row_to_json(sf)::text ILIKE '%drink%' OR row_to_json(sf)::text ILIKE '%water%'
                 OR row_to_json(sf)::text ILIKE '%fountain%' THEN 'Drinking fountain'
            WHEN row_to_json(sf)::text ILIKE '%toilet%' OR row_to_json(sf)::text ILIKE '%restroom%'
                 OR row_to_json(sf)::text ILIKE '%wc%' THEN 'Public toilet'
            WHEN row_to_json(sf)::text ILIKE '%repair%' OR row_to_json(sf)::text ILIKE '%pump%'
                 OR row_to_json(sf)::text ILIKE '%fixit%' THEN 'Repair station'
            WHEN row_to_json(sf)::text ILIKE '%bench%' OR row_to_json(sf)::text ILIKE '%shelter%'
                 OR row_to_json(sf)::text ILIKE '%rest area%' THEN 'Rest area'
            ELSE 'Other'
          END AS atype
        FROM street_furniture sf, pt
        WHERE sf.geom IS NOT NULL
          AND ST_DWithin(sf.geom::geography, pt.g::geography, :r)
        ORDER BY ST_Distance(sf.geom::geography, pt.g::geography) ASC
        LIMIT :lim
      )
      SELECT jsonb_build_object(
        'type','Feature',
        'geometry', ST_AsGeoJSON(pnt)::jsonb,
        'properties', jsonb_build_object(
          'amenity_type', atype
        )
      ) AS feat
      FROM cand;
    """)

    try:
        with engine.begin() as conn:
            rows = conn.execute(sql, {"lat": lat, "lon": lon, "r": radius_m, "lim": limit}).all()
            feats = [row[0] for row in rows]
    except Exception as ex:
        app.logger.exception("amenities_nearby failed")
        return jsonify({"error": f"DB error: {type(ex).__name__}"}), 500

    if want_types:
        feats = [f for f in feats if f.get("properties", {}).get("amenity_type") in want_types]

    for f in feats:
        t = f.get("properties", {}).get("amenity_type", "Other")
        f["properties"]["color"] = AMENITY_COLORS.get(t, AMENITY_COLORS["Other"])

    return jsonify({"type": "FeatureCollection", "features": feats, "count": len(feats)})

# ----------------- Geo helpers -----------------
@app.get("/api/v1/geocode")
def api_geocode():
    query = request.args.get("q", "").strip()
    if not query:
        return jsonify({"error": "Missing query parameter 'q'"}), 400

    try:
        lat, lon = _geocode_location(query)
        return jsonify({"lat": lat, "lon": lon, "name": query, "success": True})
    except ValueError as e:
        return jsonify({"error": str(e), "success": False}), 400
    except Exception:
        app.logger.exception("Geocoding failed")
        return jsonify({"error": "Internal server error", "success": False}), 500

@app.get("/api/v2/routes/within_bbox")
def api_routes_within_bbox():
    q = request.args
    try:
        south = float(q.get("south")); west = float(q.get("west"))
        north = float(q.get("north")); east = float(q.get("east"))
    except Exception:
        return jsonify({"error": "Missing/invalid bbox params (south, west, north, east)"}), 400

    sql = text("""
      WITH box AS (
        SELECT ST_MakeEnvelope(:west,:south,:east,:north,4326) AS e
      )
      SELECT jsonb_build_object(
        'type','Feature',
        'geometry', ST_AsGeoJSON(ST_Intersection(br.geom, e))::jsonb,
        'properties', jsonb_build_object(
            'route_id', br.route_id,
            'route_name', br.route_name,
            'type_clean', br.type_clean,
            'safety_score', br.safety_score,
            'length_km', br.length_km
        )
      ) AS feat
      FROM bicycle_routes br, box
      WHERE ST_Intersects(br.geom, e);
    """)
    with engine.begin() as conn:
        feats = [row[0] for row in conn.execute(sql, {"south": south, "west": west, "north": north, "east": east}).all()]
    return jsonify({"type": "FeatureCollection", "features": feats, "count": len(feats)})

@app.get("/api/v2/plan")
def api_plan_route():
    try:
        s_lat, s_lon = _parse_latlon_csv_list(request.args.get("start",""))
        e_lat, e_lon = _parse_latlon_csv_list(request.args.get("end",""))
    except Exception:
        return jsonify({"error": "start/end must be 'lat,lon' or location name"}), 400

    alts = int(request.args.get("alternatives", 2))
    try:
        routes = _osrm_route(s_lat, s_lon, e_lat, e_lon, alts)
    except requests.HTTPError as e:
        return jsonify({"error": f"OSRM error: {e}"}), 502
    except requests.RequestException:
        return jsonify({"error": "OSRM unreachable"}), 502
    if not routes:
        return jsonify({"error": "No routes found"}), 404

    scored = []
    try:
        with engine.begin() as conn:
            for r in routes:
                geo = r.get("geometry")
                s = _score_route_geojson(conn, geo)
                scored.append({
                    "distance_km": round(r.get("distance", 0)/1000.0, 2),
                    "duration_min": round(r.get("duration", 0)/60.0, 1),
                    "geometry": geo,
                    "score": s["score"],
                    "overlap_km": s["overlap_km"],
                    "avg_safety_score": s["avg_safety_score"],
                    "hazard_penalty": s["hazard_penalty"],
                })
    except Exception as ex:
        app.logger.exception("Epic2 scoring failed")
        if request.args.get("debug") == "1":
            return jsonify({"error": "DB/scoring error", "detail": str(ex)}), 500
        for r in routes:
            scored.append({
                "distance_km": round(r.get("distance", 0)/1000.0, 2),
                "duration_min": round(r.get("duration", 0)/60.0, 1),
                "geometry": r.get("geometry"),
                "score": 60.0, "overlap_km": 0.0, "avg_safety_score": 60.0, "hazard_penalty": 0.0
            })

    best = max(scored, key=lambda x: x["score"])
    return jsonify({
        "start": {"lat": s_lat, "lon": s_lon},
        "end": {"lat": e_lat, "lon": e_lon},
        "chosen": best,
        "alternatives": scored,
        "count": len(scored),
    })

# ---------- EPIC 4: Cycling Rules Quiz ----------
from csv import DictReader
import random

@app.get("/api/v4/quiz")
def api_quiz():
    try:
        count = min(int(request.args.get("count", 10)), 50)
    except Exception:
        count = 10
    shuffle = (request.args.get("shuffle", "1") == "1")

    data_path = Path(app.static_folder) / "data" / "Cyclist_Safety_Quiz.csv"
    if not data_path.exists():
        return jsonify({"count": 0, "items": [], "error": f"CSV not found at {data_path}"}), 200

    items = []
    with data_path.open("r", encoding="utf-8") as f:
        rdr = DictReader(f, skipinitialspace=True)
        for row in rdr:
            norm = {}
            for k, v in row.items():
                k = (k or "").strip().lstrip("\ufeff")
                v = (v or "").strip()
                norm[k] = v

            qtext = norm.get("Question", "")
            if not qtext:
                continue

            ans = (norm.get("Correct Answer") or norm.get("Correct Answer ") or norm.get("Correct") or "").strip().upper()
            if ans and ans not in {"A", "B", "C", "D"}:
                continue

            items.append({
                "question": qtext,
                "options": {"A": norm.get("A", ""), "B": norm.get("B", ""), "C": norm.get("C", ""), "D": norm.get("D", "")},
                "answer": ans or "A",
            })

    if shuffle:
        random.shuffle(items)
    items = items[:count]

    if not items:
        return jsonify({
            "count": 0,
            "items": [],
            "error": "CSV loaded but no rows parsed. Check headers are exactly: Question,A,B,C,D,Correct Answer",
        }), 200

    return jsonify({"count": len(items), "items": items})

# ---------------------------------------------------------------------
# Main (dev server). In production, run with Gunicorn and Nginx.
# ---------------------------------------------------------------------
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=9000)
