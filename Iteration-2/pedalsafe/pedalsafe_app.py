# backend/epic1_app.py
# Flask + Aurora (PostgreSQL) backend for EPIC 1 and EPIC2
import json
import requests  
import os
import random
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

# Epic 3 config
STREET_FURNITURE_TABLE = os.getenv("STREET_FURNITURE_TABLE", "street_furniture")
print(f"[Epic3] Using table: {STREET_FURNITURE_TABLE}")

# Epic 5 config
STREET_LIGHTS_TABLE = os.getenv("STREET_LIGHTS_TABLE", "street_light")
print(f"[Epic5] Using table: {STREET_LIGHTS_TABLE}")

# Severity colors used by the frontend legend
SEV_COLORS = {
    "Fatal accident": "#e74c3c",
    "Serious injury accident": "#f39c12",
    "Other injury accident": "#3498db",
    "Property damage only": "#95a5a6",
    "Unknown": "#7f8c8d",
}

# Epic 3: Amenity type colors for map display
AMENITY_COLORS = {
    "parking": "#2ECC71",      # Green for bicycle parking
    "water": "#3498DB",        # Blue for water fountains
    "resting": "#E67E22",      # Orange for resting areas
    "repair": "#9B59B6",       # Purple for repair stations
    "information": "#F39C12",  # Orange for information
    "waste": "#34495E",        # Dark grey for waste bins
    "safety": "#E74C3C",       # Red for safety/barrier
    "recreation": "#8E44AD",   # Purple for recreation
    "greenery": "#27AE60",     # Green for greenery
    "other": "#95A5A6",        # Grey for other amenities
    "unknown": "#7F8C8D"       # Dark grey for unknown types
}

# Epic 3: Amenity type icons (for frontend)
AMENITY_ICONS = {
    "parking": "🚲",
    "water": "💧",
    "resting": "🪑",
    "repair": "🔧",
    "information": "ℹ️",
    "waste": "🗑️",
    "safety": "🛡️",
    "recreation": "🍖",
    "greenery": "🌱",
    "other": "📦",
    "unknown": "❓"
}

# Epic 5: Street light type colors for map display
LIGHT_COLORS = {
    "LED": "#FFD700",        # Gold for LED lights (bright)
    "Sodium": "#FFA500",     # Orange for sodium lights
    "Halogen": "#FFFF00",    # Yellow for halogen lights
    "Fluorescent": "#87CEEB", # Sky blue for fluorescent
    "Mercury": "#DDA0DD",    # Plum for mercury lights
    "other": "#C0C0C0",      # Silver for other types
    "unknown": "#808080"     # Gray for unknown types
}

# Epic 5: Street light type icons (for frontend)
LIGHT_ICONS = {
    "LED": "💡",
    "Sodium": "🟠",
    "Halogen": "🟡",
    "Fluorescent": "🔵",
    "Mercury": "🟣",
    "other": "⚪",
    "unknown": "❓"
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
app = Flask(__name__, template_folder="templates", static_folder="templates/assets", static_url_path="/assets")
# Allow cross-origin only for API during local dev; in prod, prefer same-origin.
CORS(app, resources={r"/api/*": {"origins": "*"}})


@app.get("/")
def index():
     return render_template("index2.html")

@app.get("/iteration1")
def index1():
     return render_template("index1.html")
@app.get("/iteration2")
def index2():
     return render_template("index2.html")
# @app.get("/iteration3")
# def index3():
#     return render_template("index3.html")

@app.get("/epic5")
def epic5():
    """Render Epic 5 page (Night & Visibility Safety)."""
    initial_view = dict(DEFAULT_CENTER)
    return render_template(
        "epic5.html",
        mapbox_token=MAPBOX_TOKEN or "",
        initial_view=initial_view,
    )

@app.get("/epic6")
def epic6():
     return render_template("epic6.html")

@app.get("/iteration1/epics")
def select1():
    return render_template("epic_selector1.html")
@app.get("/iteration2/epics")
def select2():
    return render_template("epic_selector2.html")
# @app.get("iteration3/epics")
# def select3():
#     return render_template("epic_selector3.html")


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

@app.get("/amenities")
@app.get("/amenity")
@app.get("/iteration1/amenities")
@app.get("/iteration1/amenity")
@app.get("/iteration2/amenities")
@app.get("/iteration2/amenity")
@app.get("/iteration3/amenities")
@app.get("/iteration3/amenity")
@app.get("/iteration1/epics/amenities")
@app.get("/iteration1/epics/amenity")
@app.get("/iteration2/epics/amenities")
@app.get("/iteration2/epics/amenity")
@app.get("/iteration3/epics/amenities")
@app.get("/iteration3/epics/amenity")
def epic3_page():
    """Render Epic 3 page (Bicycle Parking & Amenities Finder)."""
    initial_view = dict(DEFAULT_CENTER)
    return render_template(
        "epic3.html",
        mapbox_token=MAPBOX_TOKEN or "",
        initial_view=initial_view,
    )

@app.get("/debug")
@app.get("/iteration1/debug")
@app.get("/iteration2/debug")
@app.get("/iteration3/debug")
def debug_page():
    """Render Epic 3 debug page."""
    return render_template("debug_epic3.html")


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

# -------------------- Epic 1 helpers --------------------

def _csv(name: str) -> List[str]:
    raw = (request.args.get(name) or "").strip()
    if not raw:
        return []
    return [x.strip() for x in raw.split(",") if x.strip()]


def _sev_color(s: str) -> str:
    return SEV_COLORS.get(s or "Unknown", "#888888")


# -------------------- Epic 2 helpers --------------------

def _parse_latlon_csv(val: str):
    """Parse 'lat,lon' into tuple[float,float]. Raises ValueError on bad input."""
    lat_str, lon_str = [x.strip() for x in val.split(",", 1)]
    return float(lat_str), float(lon_str)

def _geocode_location(query: str) -> tuple[float, float]:
    """
    Use Mapbox Geocoding API to convert place names to latitude and longitude coordinates
    Prioritize search in Melbourne CBD area
    """
    if not MAPBOX_TOKEN:
        raise ValueError("Mapbox token not configured")
    
    base_url = "https://api.mapbox.com/geocoding/v5/mapbox.places"
    encoded_query = requests.utils.quote(query)
    url = f"{base_url}/{encoded_query}.json"
    
    
    params = {
        "access_token": MAPBOX_TOKEN,
        "country": "AU",
        "types": "poi,place,address",
        "limit": 5,  # Get more results for filtering
        "bbox": "144.8,-37.9,145.1,-37.7"  
    }
    
    try:
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
        
        if not data.get("features"):
            # If CBD not found, expand search area
            params["bbox"] = "144.5,-38.0,145.5,-37.5"
            response = requests.get(url, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()
            
            if not data.get("features"):
                raise ValueError(f"Location '{query}' not found")
        
        features = data["features"]
        
        # Prioritize CBD results
        # Calculate distance from each result to Melbourne CBD (Flinders Street)
        melbourne_center = (-37.8136, 144.9631)  # Melbourne CBD coordinates
        
        def distance_to_center(feature):
            lon, lat = feature["center"]
            # Simple Euclidean distance calculation
            return ((lat - melbourne_center[0]) ** 2 + (lon - melbourne_center[1]) ** 2) ** 0.5
        
        # Sort by distance, choose the closest
        features.sort(key=distance_to_center)
        
        feature = features[0]
        lon, lat = feature["center"]
        
        # Log for debugging
        print(f"[Geocoding] '{query}' -> {lat}, {lon} (distance to center: {distance_to_center(feature):.4f})")
        
        return lat, lon
        
    except requests.RequestException as e:
        raise ValueError(f"Geocoding service error: {e}")
    except (KeyError, IndexError) as e:
        raise ValueError(f"Invalid response from geocoding service: {e}")

def _parse_latlon_csv_list(val: str) -> tuple[float,float]:
    """Parse 'lat,lon' into tuple[float,float]. Raises ValueError on bad input."""
    if ',' in val and val.count(',') == 1:
        try:
            return _parse_latlon_csv(val)
        except ValueError:
            pass
    return _geocode_location(val)

def _osrm_route(start_lat, start_lon, end_lat, end_lon, alternatives=2):
    """
    Call OSRM bicycle profile; returns list of candidate routes with geojson LineStrings.
    """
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
    """
    Robust scoring over intersections with bicycle_routes and bicycle_infrastructure.
    Only length of linework is measured; collections/points/polygons are ignored.
    """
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
# EPIC 2: Safe Route & Infrastructure Planner
# ---------------------------------------------------------------------

@app.get("/api/v2/infrastructure/nearby")
def api_infra_nearby():
    """
    Query params:
      lat, lon            required
      radius_m            optional (default 600)
      limit               optional (default 400, max 2000)
      simplify_tol        optional degrees tolerance for ST_Simplify (default 0.00005 ~ 5m)
      detailed            optional (default false) - if true, returns different colors for 8 infrastructure types
    """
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
                  WHEN 'Basic painted lane' THEN '#FF6B6B'           -- red
                  WHEN 'Buffered painted lane' THEN '#4ECDC4'        -- cyan
                  WHEN 'Intermittent/informal (on-road)' THEN '#45B7D1' -- blue
                  WHEN 'Protected bike lane (on-road)' THEN '#96CEB4'   -- green
                  WHEN 'Separated path (off-road)' THEN '#FFEAA7'      -- yellow
                  WHEN 'Shared bike/parking lane' THEN '#DDA0DD'       -- purple
                  WHEN 'Shared street (sharrows)' THEN '#F8B195'       -- orange
                  WHEN 'Shared use path (off-road)' THEN '#6C5B7B'     -- deep purple
                  ELSE '#8B5CF6'                                       -- default purple
                END
              ELSE '#86EFAC'  -- default green cycle network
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



@app.get("/api/v1/geocode")
def api_geocode():
    """
    Geocoding API: Convert place names to coordinates
    Query parameter: q (place name)
    Returns: {"lat": float, "lon": float, "name": str}
    """
    query = request.args.get("q", "").strip()
    if not query:
        return jsonify({"error": "Missing query parameter 'q'"}), 400
    
    try:
        lat, lon = _geocode_location(query)
        return jsonify({
            "lat": lat,
            "lon": lon,
            "name": query,
            "success": True
        })
    except ValueError as e:
        return jsonify({"error": str(e), "success": False}), 400
    except Exception as e:
        app.logger.exception("Geocoding failed")
        return jsonify({"error": "Internal server error", "success": False}), 500


@app.get("/api/v2/routes/within_bbox")
def api_routes_within_bbox():
    """
    Query params:
      south, west, north, east (required) - map viewport
    Returns GeoJSON FeatureCollection of clipped bicycle_routes in view.
    """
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
        # Fallback: still return OSRM routes with neutral metrics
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


# -------------------- Epic 3 helpers --------------------

def _get_amenity_type(asset_type_clean: str, description: str = "") -> str:
    """
    Determine amenity type based on asset_type_clean and description
    Match based on actual database values
    """
    if not asset_type_clean:
        return "unknown"
    
    asset_lower = asset_type_clean.lower().strip()
    desc_lower = description.lower().strip() if description else ""
    
    # Match based on actual database values
    # 1. Water Fountains
    if any(keyword in asset_lower for keyword in ['drinking fountain', 'fountain', 'water']):
        return "water"
    
    # 2. Waste Management
    elif any(keyword in asset_lower for keyword in ['litter bin', 'bin', 'waste', 'trash', 'rubbish']):
        return "waste"
    
    # 3. Bicycle Parking
    elif any(keyword in asset_lower for keyword in ['bicycle', 'hoop', 'rail']):
        return "parking"
    
    # 4. Resting Areas
    elif any(keyword in asset_lower for keyword in ['seat', 'bench', 'picnic', 'table']):
        return "resting"
    
    # 5. Safety/Barrier
    elif any(keyword in asset_lower for keyword in ['bollard', 'barrier', 'guard']):
        return "safety"
    
    # 6. Recreation
    elif any(keyword in asset_lower for keyword in ['barbeque', 'bbq', 'barbecue', 'grill']):
        return "recreation"
    
    # 7. Information
    elif any(keyword in asset_lower for keyword in ['information', 'sign', 'pillar']):
        return "information"
    
    # 8. Greenery
    elif any(keyword in asset_lower for keyword in ['floral', 'planter', 'garden', 'plant', 'flower', 'tree']):
        return "greenery"
    
    # 9. Repair
    elif any(keyword in asset_lower for keyword in ['repair', 'tool', 'pump', 'maintenance', 'station']):
        return "repair"
    
    # Check description field
    if desc_lower:
        if any(keyword in desc_lower for keyword in ['fountain', 'water', 'drinking']):
            return "water"
        elif any(keyword in desc_lower for keyword in ['bin', 'litter', 'waste', 'trash']):
            return "waste"
        elif any(keyword in desc_lower for keyword in ['bicycle', 'bike', 'hoop', 'rail']):
            return "parking"
        elif any(keyword in desc_lower for keyword in ['bench', 'seat', 'picnic', 'table']):
            return "resting"
        elif any(keyword in desc_lower for keyword in ['bollard', 'barrier', 'guard']):
            return "safety"
        elif any(keyword in desc_lower for keyword in ['barbeque', 'bbq', 'grill']):
            return "recreation"
        elif any(keyword in desc_lower for keyword in ['information', 'sign', 'pillar']):
            return "information"
        elif any(keyword in desc_lower for keyword in ['floral', 'planter', 'garden', 'plant', 'flower']):
            return "greenery"
        elif any(keyword in desc_lower for keyword in ['repair', 'tool', 'pump', 'maintenance']):
            return "repair"
    
    # Default return other
    return "other"

def _get_amenity_color(amenity_type: str) -> str:
    """Get color for amenity type"""
    return AMENITY_COLORS.get(amenity_type, AMENITY_COLORS["unknown"])

def _get_amenity_icon(amenity_type: str) -> str:
    """Get icon for amenity type"""
    return AMENITY_ICONS.get(amenity_type, AMENITY_ICONS["unknown"])

# -------------------- Epic 5 helpers --------------------

def _get_light_type(light_type_raw: str) -> str:
    """
    Determine light type based on raw light_type data
    """
    if not light_type_raw:
        return "unknown"
    
    light_lower = light_type_raw.lower().strip()
    
    # Match common light types
    if any(keyword in light_lower for keyword in ['led', 'light emitting diode']):
        return "LED"
    elif any(keyword in light_lower for keyword in ['sodium', 'hps', 'high pressure sodium']):
        return "Sodium"
    elif any(keyword in light_lower for keyword in ['halogen', 'tungsten']):
        return "Halogen"
    elif any(keyword in light_lower for keyword in ['fluorescent', 'cfl', 'compact fluorescent']):
        return "Fluorescent"
    elif any(keyword in light_lower for keyword in ['mercury', 'hpmv', 'high pressure mercury']):
        return "Mercury"
    else:
        return "other"

def _get_light_color(light_type: str) -> str:
    """Get color for light type"""
    return LIGHT_COLORS.get(light_type, LIGHT_COLORS["unknown"])

def _get_light_icon(light_type: str) -> str:
    """Get icon for light type"""
    return LIGHT_ICONS.get(light_type, LIGHT_ICONS["unknown"])

def _calculate_distance_to_route(amenity_lat: float, amenity_lon: float, route_coords: List[List[float]]) -> float:
    """
    Calculate the minimum distance from an amenity to a route
    Returns distance in meters
    """
    import math
    
    min_distance = float('inf')
    
    for i in range(len(route_coords) - 1):
        # Get two consecutive points on the route
        p1_lon, p1_lat = route_coords[i]
        p2_lon, p2_lat = route_coords[i + 1]
        
        # Calculate distance from amenity to line segment
        distance = _point_to_line_distance(amenity_lat, amenity_lon, p1_lat, p1_lon, p2_lat, p2_lon)
        min_distance = min(min_distance, distance)
    
    return min_distance

def _point_to_line_distance(px: float, py: float, x1: float, y1: float, x2: float, y2: float) -> float:
    """
    Calculate distance from a point to a line segment
    Returns distance in meters
    """
    import math
    
    # Convert to meters using Haversine formula for distance calculation
    def haversine_distance(lat1, lon1, lat2, lon2):
        R = 6371000  # Earth's radius in meters
        dlat = math.radians(lat2 - lat1)
        dlon = math.radians(lon2 - lon1)
        a = math.sin(dlat/2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon/2)**2
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
        return R * c
    
    # Calculate the distance from point to line segment
    A = px - x1
    B = py - y1
    C = x2 - x1
    D = y2 - y1
    
    dot = A * C + B * D
    len_sq = C * C + D * D
    
    if len_sq == 0:
        # Line segment is actually a point
        return haversine_distance(px, py, x1, y1)
    
    param = dot / len_sq
    
    if param < 0:
        # Closest point is the first endpoint
        return haversine_distance(px, py, x1, y1)
    elif param > 1:
        # Closest point is the second endpoint
        return haversine_distance(px, py, x2, y2)
    else:
        # Closest point is on the line segment
        xx = x1 + param * C
        yy = y1 + param * D
        return haversine_distance(px, py, xx, yy)

def _calculate_route_distance(route_coords: List[List[float]]) -> float:
    """
    Calculate total distance of a route
    Returns distance in kilometers
    """
    import math
    
    total_distance = 0.0
    
    for i in range(len(route_coords) - 1):
        lon1, lat1 = route_coords[i]
        lon2, lat2 = route_coords[i + 1]
        
        # Haversine formula
        R = 6371  # Earth's radius in kilometers
        dlat = math.radians(lat2 - lat1)
        dlon = math.radians(lon2 - lon1)
        a = math.sin(dlat/2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon/2)**2
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
        distance = R * c
        
        total_distance += distance
    
    return round(total_distance, 2)


# ---------------------------------------------------------------------
# Epic 3 API endpoints
# ---------------------------------------------------------------------

@app.get("/api/v3/amenities/search")
def api_amenities_search():
    """
    Search amenities with optional query and type filter
    Query params: q (optional), amenity_type (optional), bbox (optional), limit (optional, default 100)
    """
    query = request.args.get("q", "").strip()
    amenity_type_filter = request.args.get("amenity_type", "").strip()
    bbox = request.args.get("bbox", "").strip()
    limit = min(int(request.args.get("limit", 100)), 500)
    
    try:
        # Build SQL query
        sql_parts = [f"SELECT * FROM {STREET_FURNITURE_TABLE} WHERE latitude IS NOT NULL AND longitude IS NOT NULL"]
        params = {}
        
        # Add bbox filter if provided
        if bbox:
            try:
                south, west, north, east = map(float, bbox.split(','))
                sql_parts.append("AND latitude BETWEEN :south AND :north AND longitude BETWEEN :west AND :east")
                params.update({"south": south, "north": north, "west": west, "east": east})
            except ValueError:
                return jsonify({"error": "Invalid bbox format. Use 'south,west,north,east'"}), 400
        
        # Add text search if query provided
        if query:
            sql_parts.append("AND (LOWER(COALESCE(description, '')) LIKE :query OR LOWER(COALESCE(asset_type, '')) LIKE :query OR LOWER(COALESCE(asset_type_clean, '')) LIKE :query OR LOWER(COALESCE(location_desc, '')) LIKE :query)")
            params["query"] = f"%{query.lower()}%"
        
        # Add limit
        sql_parts.append("ORDER BY id ASC LIMIT :limit")
        params["limit"] = limit * 2  # Fetch more to account for filtering
        
        sql = " ".join(sql_parts)
        
        with engine.begin() as conn:
            rows = conn.execute(text(sql), params).mappings().all()
        
        # Filter by amenity type in Python
        amenities = []
        hidden_types = ['other', 'repair', 'information']
        
        for row in rows:
            amenity_type = _get_amenity_type(row["asset_type_clean"], row["description"] or "")
            
            # Skip hidden types
            if amenity_type in hidden_types:
                continue
                
            # Apply type filter if specified
            if amenity_type_filter and amenity_type != amenity_type_filter:
                continue
            
            amenity = {
                "id": row["id"],
                "gis_id": row["gis_id"],
                "description": row["description"],
                "asset_type": row["asset_type"],
                "asset_type_clean": row["asset_type_clean"],
                "asset_category": row["asset_category"],
                "amenity_type": amenity_type,
                "lat": float(row["latitude"]),
                "lon": float(row["longitude"]),
                "location_desc": row["location_desc"],
                "condition_rating": float(row["condition_rating"]) if row["condition_rating"] else None,
                "condition_category": row["condition_category"],
                "division": row["division"],
                "company": row["company"],
                "evaluation_date": row["evaluation_date"].isoformat() if row["evaluation_date"] else None,
                "color": _get_amenity_color(amenity_type),
                "icon": _get_amenity_icon(amenity_type),
                "created_at": row["created_at"].isoformat() if row["created_at"] else None,
                "updated_at": row["updated_at"].isoformat() if row["updated_at"] else None
            }
            amenities.append(amenity)
            
            # Stop when we have enough results
            if len(amenities) >= limit:
                break
        
        return jsonify({
            "count": len(amenities),
            "amenities": amenities,
            "query": query,
            "amenity_type": amenity_type_filter,
            "bbox": bbox
        })
        
    except Exception as e:
        import traceback
        return jsonify({
            "error": str(e),
            "traceback": traceback.format_exc()
        }), 500

@app.get("/api/v3/amenities/by_type")
def api_amenities_by_type():
    """
    Precise type-based search API - ensures only specified type data is returned
    Query params: amenity_type (required), limit (optional, default 100)
    """
    amenity_type_filter = request.args.get("amenity_type", "").strip()
    limit = min(int(request.args.get("limit", 100)), 500)

    if not amenity_type_filter:
        return jsonify({"error": "amenity_type parameter is required"}), 400

    try:
        # Get all data, then filter precisely in Python
        sql = text(f"""
            SELECT
                id, gis_id, description, asset_class, asset_type, asset_type_clean,
                asset_category, latitude, longitude, location_desc, condition_rating,
                condition_category, division, company, evaluation_date, created_at, updated_at
            FROM {STREET_FURNITURE_TABLE}
            WHERE latitude IS NOT NULL AND longitude IS NOT NULL
            ORDER BY id ASC
            LIMIT 2000
        """)

        with engine.begin() as conn:
            rows = conn.execute(sql).mappings().all()

        # Filter precisely, only return specified type
        matching_amenities = []
        type_stats = {}

        for row in rows:
            amenity_type = _get_amenity_type(row["asset_type_clean"], row["description"] or "")

            # Count type distribution
            if amenity_type not in type_stats:
                type_stats[amenity_type] = 0
            type_stats[amenity_type] += 1

            # Only add exactly matching types
            if amenity_type == amenity_type_filter:
                amenity = {
                    "id": row["id"],
                    "gis_id": row["gis_id"],
                    "description": row["description"],
                    "asset_type": row["asset_type"],
                    "asset_type_clean": row["asset_type_clean"],
                    "asset_category": row["asset_category"],
                    "amenity_type": amenity_type,
                    "lat": float(row["latitude"]),
                    "lon": float(row["longitude"]),
                    "location_desc": row["location_desc"],
                    "condition_rating": float(row["condition_rating"]) if row["condition_rating"] else None,
                    "condition_category": row["condition_category"],
                    "division": row["division"],
                    "company": row["company"],
                    "evaluation_date": row["evaluation_date"].isoformat() if row["evaluation_date"] else None,
                    "color": _get_amenity_color(amenity_type),
                    "icon": _get_amenity_icon(amenity_type),
                    "created_at": row["created_at"].isoformat() if row["created_at"] else None,
                    "updated_at": row["updated_at"].isoformat() if row["updated_at"] else None
                }
                matching_amenities.append(amenity)

                # Limit result count
                if len(matching_amenities) >= limit:
                    break

        return jsonify({
            "count": len(matching_amenities),
            "amenities": matching_amenities,
            "target_type": amenity_type_filter,
            "type_statistics": type_stats,
            "summary": f"Found {len(matching_amenities)} '{amenity_type_filter}' type amenities"
        })

    except Exception as e:
        import traceback
        return jsonify({
            "error": str(e),
            "traceback": traceback.format_exc()
        }), 500

@app.get("/api/v3/amenities/along_route")
def api_amenities_along_route():
    """
    Find amenities along a specific route with distance calculations
    Query params: route_geometry (GeoJSON LineString), amenity_type (optional), limit (optional, default 100)
    """
    route_geometry = request.args.get("route_geometry", "").strip()
    amenity_type_filter = request.args.get("amenity_type", "").strip()
    limit = min(int(request.args.get("limit", 100)), 500)
    
    if not route_geometry:
        return jsonify({"error": "route_geometry parameter is required"}), 400
    
    try:
        import json
        route_data = json.loads(route_geometry)
        
        if route_data.get("type") != "LineString":
            return jsonify({"error": "route_geometry must be a GeoJSON LineString"}), 400
        
        route_coords = route_data.get("coordinates", [])
        if len(route_coords) < 2:
            return jsonify({"error": "route must have at least 2 coordinates"}), 400
        
        # Get all amenities
        sql = text(f"""
            SELECT
                id, gis_id, description, asset_class, asset_type, asset_type_clean,
                asset_category, latitude, longitude, location_desc, condition_rating,
                condition_category, division, company, evaluation_date, created_at, updated_at
            FROM {STREET_FURNITURE_TABLE}
            WHERE latitude IS NOT NULL AND longitude IS NOT NULL
            ORDER BY id ASC
            LIMIT 2000
        """)
        
        with engine.begin() as conn:
            rows = conn.execute(sql).mappings().all()
        
        # Process amenities and calculate distances
        amenities = []
        type_stats = {}
        
        for row in rows:
            amenity_type = _get_amenity_type(row["asset_type_clean"], row["description"] or "")
            
            # Filter by type if specified
            if amenity_type_filter and amenity_type != amenity_type_filter:
                continue
            
            # Calculate distance to route
            amenity_lat = float(row["latitude"])
            amenity_lon = float(row["longitude"])
            distance_to_route = _calculate_distance_to_route(amenity_lat, amenity_lon, route_coords)
            
            # Only include amenities within reasonable distance (e.g., 500m)
            if distance_to_route > 500:
                continue
            
            amenity = {
                "id": row["id"],
                "gis_id": row["gis_id"],
                "description": row["description"],
                "asset_type": row["asset_type"],
                "asset_type_clean": row["asset_type_clean"],
                "asset_category": row["asset_category"],
                "amenity_type": amenity_type,
                "lat": amenity_lat,
                "lon": amenity_lon,
                "location_desc": row["location_desc"],
                "condition_rating": float(row["condition_rating"]) if row["condition_rating"] else None,
                "condition_category": row["condition_category"],
                "division": row["division"],
                "company": row["company"],
                "evaluation_date": row["evaluation_date"].isoformat() if row["evaluation_date"] else None,
                "color": _get_amenity_color(amenity_type),
                "icon": _get_amenity_icon(amenity_type),
                "distance_m": round(distance_to_route)
            }
            
            amenities.append(amenity)
            
            # Count type distribution
            if amenity_type not in type_stats:
                type_stats[amenity_type] = 0
            type_stats[amenity_type] += 1
        
        # Sort by distance to route
        amenities.sort(key=lambda x: x["distance_m"])
        
        # Limit results
        amenities = amenities[:limit]
        
        return jsonify({
            "amenities": amenities,
            "total": len(amenities),
            "type_stats": type_stats,
            "route_info": {
                "coordinates_count": len(route_coords),
                "distance_km": _calculate_route_distance(route_coords)
            }
        })
        
    except json.JSONDecodeError:
        return jsonify({"error": "Invalid JSON in route_geometry"}), 400
    except Exception as e:
        return jsonify({"error": f"Database error: {str(e)}"}), 500

@app.get("/api/v3/amenities/all_types")
def api_amenities_all_types():
    """
    Get representative samples of all types
    """
    try:
        # Get more representative samples of each asset_type
        sql = text(f"""
            SELECT
                id, gis_id, description, asset_class, asset_type, asset_type_clean,
                asset_category, latitude, longitude, location_desc, condition_rating,
                condition_category, division, company, evaluation_date, created_at, updated_at
            FROM {STREET_FURNITURE_TABLE}
            WHERE latitude IS NOT NULL AND longitude IS NOT NULL
            ORDER BY RANDOM()
            LIMIT 1000
        """)

        with engine.begin() as conn:
            rows = conn.execute(sql).mappings().all()

        # Process data and filter hidden types
        amenities = []
        hidden_types = ['other', 'repair', 'information']
        type_counts = {}

        for row in rows:
            amenity_type = _get_amenity_type(row["asset_type_clean"], row["description"] or "")
            
            # Skip hidden types
            if amenity_type in hidden_types:
                continue
            
            # Limit count per type
            if amenity_type not in type_counts:
                type_counts[amenity_type] = 0
            if type_counts[amenity_type] >= 50:  # Max 50 per type
                continue
            type_counts[amenity_type] += 1

            amenity = {
                "id": row["id"],
                "gis_id": row["gis_id"],
                "description": row["description"],
                "asset_type": row["asset_type"],
                "asset_type_clean": row["asset_type_clean"],
                "asset_category": row["asset_category"],
                "amenity_type": amenity_type,
                "lat": float(row["latitude"]),
                "lon": float(row["longitude"]),
                "location_desc": row["location_desc"],
                "condition_rating": float(row["condition_rating"]) if row["condition_rating"] else None,
                "condition_category": row["condition_category"],
                "division": row["division"],
                "company": row["company"],
                "evaluation_date": row["evaluation_date"].isoformat() if row["evaluation_date"] else None,
                "color": _get_amenity_color(amenity_type),
                "icon": _get_amenity_icon(amenity_type),
                "created_at": row["created_at"].isoformat() if row["created_at"] else None,
                "updated_at": row["updated_at"].isoformat() if row["updated_at"] else None
            }
            amenities.append(amenity)

        return jsonify({
            "count": len(amenities),
            "amenities": amenities,
            "type_counts": type_counts
        })

    except Exception as e:
        import traceback
        return jsonify({
            "error": str(e),
            "traceback": traceback.format_exc()
        }), 500


# ---------- EPIC 4: Cycling Rules Quiz (From DB) ----------

@app.get("/api/v4/quiz")
def api_quiz():
    """
    Returns quiz questions from Postgres table `quiz_questions`.

    Query params:
      count   -> how many questions (default 10, max 50)
      shuffle -> kept for compatibility; we already randomize in SQL
    """
    try:
        count = min(int(request.args.get("count", 10)), 50)
    except Exception:
        count = 10

    # We randomize in SQL; the 'shuffle' param is accepted but not required
    sql = text("""
        SELECT
          question            AS q,
          "A"                 AS a_opt,
          "B"                 AS b_opt,
          "C"                 AS c_opt,
          "D"                 AS d_opt,
          UPPER(TRIM(correct_answer)) AS correct
        FROM quiz_questions
        WHERE question IS NOT NULL
        ORDER BY RANDOM()
        LIMIT :count
    """)

    try:
        with engine.begin() as conn:
            rows = conn.execute(sql, {"count": count}).mappings().all()
    except Exception as ex:
        app.logger.exception("EPIC4 quiz query failed")
        return jsonify({"error": "Server error"}), 500

    items = []
    for r in rows:
        ans = (r.get("correct") or "").strip().upper()
        # guard against bad data
        if ans not in {"A", "B", "C", "D"}:
            continue
        items.append({
            "question": (r.get("q") or "").strip(),
            "options": {
                "A": (r.get("a_opt") or "").strip(),
                "B": (r.get("b_opt") or "").strip(),
                "C": (r.get("c_opt") or "").strip(),
                "D": (r.get("d_opt") or "").strip(),
            },
            "answer": ans,
        })

    return jsonify({"count": len(items), "items": items})


# ========================================
# Epic 5.0: Night & Visibility Safety API
# ========================================

@app.get("/api/v5/street-lights")
def api_street_lights():
    """
    get street light data
    Query params:
      south, west, north, east (required) - bounding box
      limit (optional, default 1000, max 5000)
    """
    q = request.args
    try:
        south = float(q.get("south"))
        west = float(q.get("west"))
        north = float(q.get("north"))
        east = float(q.get("east"))
    except Exception:
        return jsonify({"error": "Missing/invalid bbox params (south, west, north, east)"}), 400

    limit = min(int(q.get("limit", 10000)), 50000)  # add more limit to support 100000+ data

    sql = text(f"""
        SELECT 
            ext_id as id,
            ext_id as light_id,
            latitude as lat,
            longitude as lon,
            label,
            xdate,
            latitude,
            longitude
        FROM {STREET_LIGHTS_TABLE}
        WHERE latitude BETWEEN :south AND :north 
          AND longitude BETWEEN :west AND :east
          AND latitude IS NOT NULL 
          AND longitude IS NOT NULL
          AND label > 0  -- show all street lights with brightness
          -- show all street lights data, not sampling
        ORDER BY label DESC, ext_id ASC
        LIMIT :limit
    """)

    try:
        with engine.begin() as conn:
            rows = conn.execute(sql, {
                "south": south, "west": west, "north": north, "east": east, "limit": limit
            }).mappings().all()

        items = []
        for r in rows:
            # infer light type and brightness from label value
            label_value = float(r["label"]) if r["label"] else 0
            if label_value > 50:
                light_type = "LED"
            elif label_value > 30:
                light_type = "Sodium"
            elif label_value > 15:
                light_type = "Halogen"
            else:
                light_type = "Fluorescent"
            
            # infer condition rating from label value
            condition_rating = min(5, max(1, int(label_value / 20) + 1))
            
            items.append({
                "id": r["id"],
                "light_id": str(r["light_id"]),
                "lat": float(r["lat"]),
                "lon": float(r["lon"]),
                "light_type": light_type,
                "light_type_raw": f"Label: {label_value}",
                "wattage": int(label_value * 2),  # infer wattage from label value
                "height_m": 8.0,  # default height
                "condition_rating": condition_rating,
                "installation_date": f"{r['xdate']}" if r["xdate"] else None,
                "last_maintenance": None,
                "color": _get_light_color(light_type),
                "icon": _get_light_icon(light_type),
                "label": label_value
            })

        return jsonify({"count": len(items), "items": items})
        
    except Exception as e:
        app.logger.exception("Epic5 street lights query failed")
        return jsonify({"error": f"Database error: {str(e)}"}), 500

@app.get("/api/v5/lighting-density")
def api_lighting_density():
    """
    generate lighting density heatmap data
    Query params:
      south, west, north, east (required) - bounding box
      grid_size (optional, default 100) - grid size (meters)
    """
    q = request.args
    try:
        south = float(q.get("south"))
        west = float(q.get("west"))
        north = float(q.get("north"))
        east = float(q.get("east"))
    except Exception:
        return jsonify({"error": "Missing/invalid bbox params (south, west, north, east)"}), 400

    grid_size = float(q.get("grid_size", 300))  # 300m grid - balance precision and performance

    sql = text(f"""
        WITH grid AS (
            SELECT 
                ST_MakeEnvelope(
                    :west + (i * :grid_size / 111320.0),  -- convert to degrees
                    :south + (j * :grid_size / 111320.0),
                    :west + ((i + 1) * :grid_size / 111320.0),
                    :south + ((j + 1) * :grid_size / 111320.0),
                    4326
                ) as geom,
                i, j
            FROM generate_series(0, CEIL((:east - :west) * 111320.0 / :grid_size)::int) as i,
                 generate_series(0, CEIL((:north - :south) * 111320.0 / :grid_size)::int) as j
        ),
        lighting_counts AS (
            SELECT 
                g.i, g.j, g.geom,
                COUNT(sl.ext_id) as light_count,
                AVG(COALESCE(sl.label, 0)) as avg_label,
                AVG(COALESCE(sl.label * 2, 100)) as avg_wattage
            FROM grid g
            LEFT JOIN {STREET_LIGHTS_TABLE} sl ON ST_Within(ST_SetSRID(ST_MakePoint(sl.longitude, sl.latitude), 4326), g.geom)
            GROUP BY g.i, g.j, g.geom
        )
        SELECT 
            i, j,
            ST_AsGeoJSON(geom) as geometry,
            light_count,
            avg_label,
            avg_wattage,
            -- calculate density score (0-100) - improve algorithm
            CASE 
                WHEN light_count = 0 THEN 0
                ELSE LEAST(100, (light_count * 15 + COALESCE(avg_label, 0) * 3))
            END as density_score
        FROM lighting_counts
        WHERE light_count > 0 OR (i % 10 = 0 AND j % 10 = 0)  -- further reduce data volume
        ORDER BY i, j
    """)

    try:
        with engine.begin() as conn:
            rows = conn.execute(sql, {
                "south": south, "west": west, "north": north, "east": east, "grid_size": grid_size
            }).mappings().all()

        features = []
        for r in rows:
            features.append({
                "type": "Feature",
                "geometry": json.loads(r["geometry"]),
                "properties": {
                    "grid_i": r["i"],
                    "grid_j": r["j"],
                    "light_count": r["light_count"],
                    "avg_label": float(r["avg_label"]) if r["avg_label"] else 0,
                    "avg_wattage": float(r["avg_wattage"]) if r["avg_wattage"] else 0,
                    "density_score": float(r["density_score"])
                }
            })

        return jsonify({
            "type": "FeatureCollection",
            "features": features,
            "grid_size_m": grid_size
        })
        
    except Exception as e:
        app.logger.exception("Epic5 lighting density query failed")
        return jsonify({"error": f"Database error: {str(e)}"}), 500

@app.get("/api/v5/street-lights-clustered")
def api_street_lights_clustered():
    """
    get clustered street light data by type
    Query params:
      south, west, north, east (required) - bounding box
      light_type (optional) - filter by specific light type
      cluster_radius (optional, default 50) - cluster radius in meters
    """
    q = request.args
    try:
        south = float(q.get("south"))
        west = float(q.get("west"))
        north = float(q.get("north"))
        east = float(q.get("east"))
    except Exception:
        return jsonify({"error": "Missing/invalid bbox params (south, west, north, east)"}), 400

    light_type_filter = q.get("light_type", "").strip()
    cluster_radius = float(q.get("cluster_radius", 200))  # 200m cluster radius - larger for cleaner display

    # Build WHERE clause for light type filter
    type_filter_sql = ""
    if light_type_filter:
        if light_type_filter.lower() == "led":
            type_filter_sql = "AND label > 50"
        elif light_type_filter.lower() == "sodium":
            type_filter_sql = "AND label > 30 AND label <= 50"
        elif light_type_filter.lower() == "halogen":
            type_filter_sql = "AND label > 15 AND label <= 30"
        elif light_type_filter.lower() == "fluorescent":
            type_filter_sql = "AND label > 0 AND label <= 15"

    # Use grid-based clustering instead of ST_ClusterDBSCAN for compatibility
    grid_size = cluster_radius / 111320.0  # Convert meters to degrees (approximate)
    
    sql = text(f"""
        WITH grid_clusters AS (
            SELECT
                -- Create grid-based clusters
                FLOOR(latitude / :grid_size) as lat_grid,
                FLOOR(longitude / :grid_size) as lon_grid,
                ext_id,
                latitude,
                longitude,
                label,
                CASE
                    WHEN label > 50 THEN 'LED'
                    WHEN label > 30 THEN 'Sodium'
                    WHEN label > 15 THEN 'Halogen'
                    WHEN label > 0 THEN 'Fluorescent'
                    ELSE 'Unknown'
                END as light_type,
                CASE
                    WHEN label > 50 THEN 5
                    WHEN label > 30 THEN 4
                    WHEN label > 15 THEN 3
                    WHEN label > 0 THEN 2
                    ELSE 1
                END as condition_rating
            FROM {STREET_LIGHTS_TABLE}
            WHERE latitude BETWEEN :south AND :north 
              AND longitude BETWEEN :west AND :east
              AND latitude IS NOT NULL 
              AND longitude IS NOT NULL
              AND label > 0
              {type_filter_sql}
        ),
        cluster_stats AS (
            SELECT
                lat_grid,
                lon_grid,
                COUNT(*) as light_count,
                AVG(latitude) as avg_lat,
                AVG(longitude) as avg_lon,
                AVG(label) as avg_brightness,
                AVG(condition_rating) as avg_condition,
                -- Determine dominant light type in cluster
                MODE() WITHIN GROUP (ORDER BY light_type) as dominant_type,
                -- Calculate cluster score
                (COUNT(*) * 2 + AVG(label) * 0.1) as cluster_score
            FROM grid_clusters
            GROUP BY lat_grid, lon_grid
            HAVING COUNT(*) >= 10  -- minimum points per cluster - higher threshold for cleaner display
        )
        SELECT
            (lat_grid * 1000 + lon_grid) as cluster_id,  -- Create unique cluster ID
            light_count,
            avg_lat,
            avg_lon,
            avg_brightness,
            avg_condition,
            dominant_type,
            cluster_score,
            -- Get color and icon for dominant type
            CASE dominant_type
                WHEN 'LED' THEN '#FFD700'
                WHEN 'Sodium' THEN '#FFA500'
                WHEN 'Halogen' THEN '#FFFF00'
                WHEN 'Fluorescent' THEN '#87CEEB'
                ELSE '#C0C0C0'
            END as color,
            CASE dominant_type
                WHEN 'LED' THEN '💡'
                WHEN 'Sodium' THEN '🟠'
                WHEN 'Halogen' THEN '🟡'
                WHEN 'Fluorescent' THEN '🔵'
                ELSE '⚪'
            END as icon
        FROM cluster_stats
        ORDER BY cluster_score DESC
        LIMIT 500  -- Reduce total clusters for cleaner display
    """)

    try:
        with engine.begin() as conn:
            rows = conn.execute(sql, {
                "south": south, "west": west, "north": north, "east": east, 
                "grid_size": grid_size
            }).mappings().all()

        clusters = []
        for r in rows:
            clusters.append({
                "cluster_id": r["cluster_id"],
                "light_count": r["light_count"],
                "lat": float(r["avg_lat"]),
                "lon": float(r["avg_lon"]),
                "avg_brightness": float(r["avg_brightness"]),
                "avg_condition": float(r["avg_condition"]),
                "dominant_type": r["dominant_type"],
                "cluster_score": float(r["cluster_score"]),
                "color": r["color"],
                "icon": r["icon"]
            })

        return jsonify({
            "count": len(clusters),
            "clusters": clusters,
            "cluster_radius_m": cluster_radius,
            "filter_type": light_type_filter or "all"
        })

    except Exception as e:
        app.logger.exception("Epic5 street lights clustering query failed")
        return jsonify({"error": f"Database error: {str(e)}"}), 500

@app.get("/api/v5/route-lighting-score")
def api_route_lighting_score():
    """
    calculate the lighting score of a route
    Query params:
      route_geometry (required) - GeoJSON LineString
    """
    route_geometry = request.args.get("route_geometry", "").strip()
    if not route_geometry:
        return jsonify({"error": "route_geometry parameter is required"}), 400

    try:
        route_data = json.loads(route_geometry)
        if route_data.get("type") != "LineString":
            return jsonify({"error": "route_geometry must be a GeoJSON LineString"}), 400
    except json.JSONDecodeError:
        return jsonify({"error": "Invalid JSON in route_geometry"}), 400

    sql = text(f"""
        WITH route_geom AS (
            SELECT ST_SetSRID(ST_GeomFromGeoJSON(:route), 4326) as geom
        ),
        nearby_lights AS (
            SELECT 
                sl.ext_id,
                sl.label,
                sl.label * 2 as wattage,
                CASE 
                    WHEN sl.label > 50 THEN 5
                    WHEN sl.label > 30 THEN 4
                    WHEN sl.label > 15 THEN 3
                    WHEN sl.label > 5 THEN 2
                    ELSE 1
                END as condition_rating,
                ST_Distance(ST_SetSRID(ST_MakePoint(sl.longitude, sl.latitude), 4326)::geography, r.geom::geography) as distance_m
            FROM {STREET_LIGHTS_TABLE} sl, route_geom r
            WHERE ST_DWithin(ST_SetSRID(ST_MakePoint(sl.longitude, sl.latitude), 4326)::geography, r.geom::geography, 100)  -- 100meters range
        ),
        lighting_analysis AS (
            SELECT 
                COUNT(*) as total_lights,
                AVG(COALESCE(condition_rating, 3)) as avg_condition,
                AVG(COALESCE(wattage, 100)) as avg_wattage,
                AVG(distance_m) as avg_distance,
                COUNT(*) FILTER (WHERE distance_m <= 50) as close_lights,
                COUNT(*) FILTER (WHERE distance_m <= 25) as very_close_lights
            FROM nearby_lights
        )
        SELECT 
            total_lights,
            avg_condition,
            avg_wattage,
            avg_distance,
            close_lights,
            very_close_lights,
            -- calculate lighting score (0-100)
            LEAST(100, 
                (total_lights * 5) + 
                (COALESCE(avg_condition, 0) * 10) + 
                (COALESCE(avg_wattage, 0) / 20) + 
                (close_lights * 3) + 
                (very_close_lights * 5) - 
                (COALESCE(avg_distance, 100) / 2)
            ) as lighting_score
        FROM lighting_analysis
    """)

    try:
        with engine.begin() as conn:
            row = conn.execute(sql, {"route": route_geometry}).mappings().first()

        if not row:
            return jsonify({"error": "Could not analyze route lighting"}), 500

        return jsonify({
            "lighting_score": float(row["lighting_score"]),
            "total_lights": row["total_lights"],
            "avg_condition": float(row["avg_condition"]) if row["avg_condition"] else 0,
            "avg_wattage": float(row["avg_wattage"]) if row["avg_wattage"] else 0,
            "avg_distance": float(row["avg_distance"]) if row["avg_distance"] else 0,
            "close_lights": row["close_lights"],
            "very_close_lights": row["very_close_lights"]
        })
        
    except Exception as e:
        app.logger.exception("Epic5 route lighting score query failed")
        return jsonify({"error": f"Database error: {str(e)}"}), 500

# ========================================
# Epic 6.0: Cycling Safety Score API
# ========================================

@app.get("/api/v6/safety-scores")
def api_safety_scores():
    """
    Get safety scores for all routes
    Query parameters:
      limit (int, optional) - Limit number of records returned, default 100
      min_score (float, optional) - Minimum safety score
      max_score (float, optional) - Maximum safety score
      safety_level (string, optional) - Safety level filter
    """
    try:
        q = request.args
        limit = min(int(q.get("limit", 100)), 1000)
        min_score = float(q.get("min_score", 0))
        max_score = float(q.get("max_score", 10))
        safety_level = q.get("safety_level", "")
        
        where_conditions = ["final_safety_score BETWEEN :min_score AND :max_score"]
        params = {
            "min_score": min_score,
            "max_score": max_score,
            "limit": limit
        }
        
        if safety_level:
            where_conditions.append("""
                CASE 
                    WHEN final_safety_score >= 8 THEN 'High Safety'
                    WHEN final_safety_score >= 6 THEN 'Medium Safety'
                    WHEN final_safety_score >= 4 THEN 'Low Safety'
                    ELSE 'Very Low Safety'
                END = :safety_level
            """)
            params["safety_level"] = safety_level
        
        sql = text(f"""
            SELECT 
                route_id,
                route_name,
                length_km,
                route_type,
                base_score,
                normalized_score,
                type_multiplier,
                length_multiplier,
                final_safety_score,
                CASE 
                    WHEN final_safety_score >= 8 THEN 'High Safety'
                    WHEN final_safety_score >= 6 THEN 'Medium Safety'
                    WHEN final_safety_score >= 4 THEN 'Low Safety'
                    ELSE 'Very Low Safety'
                END as safety_level,
                CASE 
                    WHEN final_safety_score >= 8 THEN '#2ECC71'
                    WHEN final_safety_score >= 6 THEN '#F39C12'
                    WHEN final_safety_score >= 4 THEN '#E74C3C'
                    ELSE '#8B0000'
                END as safety_color
            FROM simple_route_safety_v2
            WHERE {' AND '.join(where_conditions)}
            ORDER BY final_safety_score DESC
            LIMIT :limit
        """)
        
        with engine.begin() as conn:
            rows = conn.execute(sql, params).mappings().all()
            
            # Now get geometry for each route within the same connection
            result_data = []
            for row in rows:
                route_data = dict(row)
                
                # Convert Decimal to float for JSON serialization
                for key, value in route_data.items():
                    if hasattr(value, '__class__') and 'Decimal' in str(value.__class__):
                        route_data[key] = float(value)
                
                # Get geometry for this route
                try:
                    geom_sql = text("""
                        SELECT ST_AsGeoJSON(geom) as geometry
                        FROM bicycle_routes 
                        WHERE route_id = :route_id AND geom IS NOT NULL
                    """)
                    
                    geom_result = conn.execute(geom_sql, {"route_id": route_data["route_id"]}).mappings().first()
                    if geom_result and geom_result["geometry"]:
                        route_data["geometry"] = geom_result["geometry"]
                    else:
                        # Fallback: use a default coordinate in Melbourne
                        route_data["geometry"] = '{"type":"Point","coordinates":[144.9631,-37.8136]}'
                
                except Exception as e:
                    # Log the error and use fallback
                    print(f"Geometry query error for route {route_data['route_id']}: {str(e)}")
                    route_data["geometry"] = '{"type":"Point","coordinates":[144.9631,-37.8136]}'
                
                result_data.append(route_data)
            
        return jsonify({
            "success": True,
            "data": result_data,
            "count": len(result_data)
        })
        
    except Exception as e:
        return jsonify({"error": f"Database error: {str(e)}"}), 500

@app.get("/api/v6/safety-breakdown/<int:route_id>")
def api_safety_breakdown(route_id):
    """
    Get safety score breakdown for a specific route
    """
    try:
        sql = text("""
            SELECT 
                route_id,
                route_name,
                length_km,
                route_type,
                base_score,
                normalized_score,
                type_multiplier,
                length_multiplier,
                final_safety_score,
                -- Factor contributions
                (base_score / final_safety_score) * 100 as base_contribution,
                ((type_multiplier - 1) * 100) as type_contribution,
                ((length_multiplier - 1) * 100) as length_contribution,
                -- Safety level
                CASE 
                    WHEN final_safety_score >= 8 THEN 'High Safety'
                    WHEN final_safety_score >= 6 THEN 'Medium Safety'
                    WHEN final_safety_score >= 4 THEN 'Low Safety'
                    ELSE 'Very Low Safety'
                END as safety_level,
                -- Color coding
                CASE 
                    WHEN final_safety_score >= 8 THEN '#2ECC71'
                    WHEN final_safety_score >= 6 THEN '#F39C12'
                    WHEN final_safety_score >= 4 THEN '#E74C3C'
                    ELSE '#8B0000'
                END as safety_color
            FROM simple_route_safety_v2
            WHERE route_id = :route_id
        """)
        
        with engine.begin() as conn:
            row = conn.execute(sql, {"route_id": route_id}).mappings().first()
            
        if not row:
            return jsonify({"error": "Route not found"}), 404
            
        return jsonify({
            "success": True,
            "data": dict(row)
        })
        
    except Exception as e:
        return jsonify({"error": f"Database error: {str(e)}"}), 500

@app.get("/api/v6/route-geometries")
def api_route_geometries():
    """
    Get full route geometries for specific route IDs
    """
    try:
        route_ids = request.args.get('route_ids', '')
        if not route_ids:
            return jsonify({"error": "route_ids parameter is required"}), 400
            
        # Parse route IDs (comma-separated)
        route_id_list = [int(rid.strip()) for rid in route_ids.split(',') if rid.strip().isdigit()]
        if not route_id_list:
            return jsonify({"error": "No valid route IDs provided"}), 400
            
        # Create placeholders for the IN clause
        placeholders = ','.join([':param' + str(i) for i in range(len(route_id_list))])
        
        sql = text(f"""
            SELECT 
                r.route_id,
                r.route_name,
                r.route_type,
                r.length_km,
                ST_AsGeoJSON(r.geom) as geometry,
                s.final_safety_score,
                CASE 
                    WHEN s.final_safety_score >= 8 THEN 'High Safety'
                    WHEN s.final_safety_score >= 6 THEN 'Medium Safety'
                    WHEN s.final_safety_score >= 4 THEN 'Low Safety'
                    ELSE 'Very Low Safety'
                END as safety_level,
                CASE 
                    WHEN s.final_safety_score >= 8 THEN '#28a745'
                    WHEN s.final_safety_score >= 6 THEN '#ffc107'
                    WHEN s.final_safety_score >= 4 THEN '#fd7e14'
                    ELSE '#dc3545'
                END as safety_color
            FROM bicycle_routes r
            LEFT JOIN simple_route_safety_v2 s ON r.route_id = s.route_id
            WHERE r.route_id IN ({placeholders})
        """)
        
        # Create parameter dictionary
        params = {'param' + str(i): route_id_list[i] for i in range(len(route_id_list))}
        
        with engine.begin() as conn:
            rows = conn.execute(sql, params).mappings().all()
            
        # Convert to list of dictionaries and handle Decimal types
        routes = []
        for row in rows:
            route_dict = dict(row)
            # Convert Decimal to float for JSON serialization
            for key, value in route_dict.items():
                if hasattr(value, '__class__') and 'Decimal' in str(value.__class__):
                    route_dict[key] = float(value)
            routes.append(route_dict)
            
        return jsonify({
            "success": True,
            "data": routes
        })
        
    except Exception as e:
        return jsonify({"error": f"Database error: {str(e)}"}), 500

@app.get("/api/v6/safety-statistics")
def api_safety_statistics():
    """
    Get safety score statistics
    """
    try:
        sql = text("""
            SELECT 
                COUNT(*) as total_routes,
                AVG(final_safety_score) as avg_safety_score,
                MIN(final_safety_score) as min_safety_score,
                MAX(final_safety_score) as max_safety_score,
                COUNT(*) FILTER (WHERE final_safety_score >= 8) as high_safety_count,
                COUNT(*) FILTER (WHERE final_safety_score >= 6 AND final_safety_score < 8) as medium_safety_count,
                COUNT(*) FILTER (WHERE final_safety_score >= 4 AND final_safety_score < 6) as low_safety_count,
                COUNT(*) FILTER (WHERE final_safety_score < 4) as very_low_safety_count
            FROM simple_route_safety_v2
        """)
        
        with engine.begin() as conn:
            row = conn.execute(sql).mappings().first()
            
        return jsonify({
            "success": True,
            "data": dict(row)
        })
        
    except Exception as e:
        return jsonify({"error": f"Database error: {str(e)}"}), 500


# ---------------------------------------------------------------------
# Main (dev server). In production, run with Gunicorn and Nginx.
# ---------------------------------------------------------------------
if __name__ == "__main__":
    # Example: python epic1_app.py  -> http://127.0.0.1:5000/epic1
    app.run(host="0.0.0.0",port=9000)
