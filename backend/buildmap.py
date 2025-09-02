# build_maps.py
import os, re
import pandas as pd
import plotly.graph_objects as go
from datetime import datetime

CSV_PATH = "cyclist_crashes.csv"
OUTPUT_HTML = "single_map.html"

MAPBOX_TOKEN = os.getenv(
    "MAPBOX_TOKEN") or "pk.eyJ1Ijoic2N5MDQyNSIsImEiOiJjbWVzZjZqaHIwMGNkMmlxMWh0bGkxbjF4In0.wcAX8jlBRiZUmVDBVjR6HA"

VIEW_VIC = dict(lat=-37.0, lon=144.0, zoom=6)
VIEW_MEL = dict(lat=-37.8136, lon=144.9631, zoom=11)

SEV_COLORS = {
    "Fatal accident": "#e74c3c",  # Red - Fatal accident
    "Serious injury accident": "#f39c12",  # Orange - Serious injury accident  
    "Other injury accident": "#3498db",  # Blue - Other injury accident
    "Property damage only": "#95a5a6",  # Gray - Property damage
    "Unknown": "#7f8c8d",  # Dark gray - Unknown
}

# ---------------- Read CSV ----------------
df = pd.read_csv(CSV_PATH)


# ---------------- Calculate Date Range ----------------
def calculate_date_range(df, date_col):
    """Calculate date range from data"""
    if not date_col or date_col not in df.columns:
        return None, None

    try:
        # Try to parse date column
        valid_dates = pd.to_datetime(df[date_col], errors='coerce')
        valid_dates = valid_dates.dropna()

        if len(valid_dates) == 0:
            return None, None

        min_date = valid_dates.min().date()
        max_date = valid_dates.max().date()

        # Set user-defined default range
        user_defined_start = datetime(2012, 1, 1).date()  # Not earlier than 2012-01-01
        user_defined_end = datetime(2024, 12, 31).date()  # Not later than 2024-12-31

        # Ensure final start_date is not earlier than user_defined_start, and not earlier than min_date in data
        start_date = max(min_date, user_defined_start)
        # Ensure final end_date is not later than user_defined_end, and not later than max_date in data
        end_date = min(max_date, user_defined_end)

        print(f"[INFO] Data date range: {min_date} to {max_date}")
        print(f"[INFO] Filter default date range: {start_date} to {end_date}")
        return start_date.isoformat(), end_date.isoformat()
    except Exception as e:
        print(f"[WARN] Cannot calculate date range: {e}")
        return None, None


# ---------------- Column Name Mapping ----------------
# Directly use uppercase column names since CSV file is already uppercase
df.columns = [c.strip().upper() for c in df.columns]
print(f"[DEBUG] Standardized column names: {list(df.columns)}")

LAT_CANDS = ["LATITUDE", "LAT", "Y"]
LON_CANDS = ["LONGITUDE", "LON", "X"]
lat_col = next((c for c in LAT_CANDS if c in df.columns), None)
lon_col = next((c for c in LON_CANDS if c in df.columns), None)
if not lat_col or not lon_col:
    raise ValueError("Latitude/Longitude columns not found")

SEV_COL = "SEVERITY" if "SEVERITY" in df.columns else next((c for c in df.columns if "SEVER" in c), None)
if not SEV_COL:
    raise ValueError("SEVERITY column not found")

TYPE_CANDS = ["ACCIDENT_TYPE", "CRASH_TYPE", "TYPE", "ACCIDENT DESCRIPTION", "ACCIDENT_DESC", "CRASH CATEGORY",
              "ACCIDENT KIND"]
ACC_TYPE_COL = next((c for c in TYPE_CANDS if c in df.columns), None)
CATEGORY_LABEL = "Accident Type"
if ACC_TYPE_COL is None:
    # If no independent accident type column, use severity column as category
    ACC_TYPE_COL = SEV_COL
    CATEGORY_LABEL = "Accident Category (by Severity)"

ROAD_CANDS = ["ROAD_NAME", "STREET_NAME", "ON_ROAD_NAME", "ROAD", "STREET", "LOCATION"]
road_col = next((c for c in ROAD_CANDS if c in df.columns), None)

DATE_CANDS = ["ACCIDENT_DATE", "CRASH_DATE", "DATE", "ACCIDENT_DT", "ACCIDENT_DATETIME", "ACCIDENT_DATE_TIME",
              "DATE TIME", "DATE/TIME"]
TIME_CANDS = ["ACCIDENT_TIME", "CRASH_TIME", "TIME", "ACCIDENT DATE TIME", "ACCIDENT DATE/TIME", "ACCIDENT_DATETIME",
              "ACCIDENT_DATE_TIME", "ACCIDENT TIME"]
date_col = next((c for c in DATE_CANDS if c in df.columns), None)
time_col = next((c for c in TIME_CANDS if c in df.columns), None)

# Calculate date range from data
min_date, max_date = calculate_date_range(df, date_col)

# ---------- Debug info: Print found column names ----------
# print(f"[DEBUG] Found column names: {list(df.columns)}")
# print(f"[DEBUG] Latitude/Longitude columns: lat={lat_col}, lon={lon_col}")
# print(f"[DEBUG] Severity column: {SEV_COL}")
# print(f"[DEBUG] Road name column: {road_col}")
# print(f"[DEBUG] Date column: {date_col}")
# print(f"[DEBUG] Time column: {time_col}")
# print(f"[DEBUG] Data row count: {len(df)}")
# print(f"[DEBUG] Severity values: {sorted(df[SEV_COL].dropna().astype(str).unique())}")

# ---------- Fix point 1: Standardize category column, avoid 'nan' / None etc. entering frontend ----------
if ACC_TYPE_COL:
    df[ACC_TYPE_COL] = (
        df[ACC_TYPE_COL]
        .astype(str)
        .str.strip()
        .replace({"nan": "N/A", "None": "N/A"})
    )


# ---------------- Time Parsing ----------------
def parse_hour(row):
    # Priority: parse from time column
    if time_col and pd.notna(row.get(time_col, None)):
        s = str(row[time_col]).strip()

        # Try standard time formats
        for fmt in ("%H:%M:%S", "%H:%M", "%H%M"):
            try:
                return datetime.strptime(s, fmt).hour
            except Exception:
                pass

        # Try regex matching
        try:
            s_norm = s.replace("：", ":").replace(".", ":")
            m = re.search(r"\b([01]?\d|2[0-3])(?::\d{1,2})?", s_norm)
            if m:
                return int(m.group(1))
        except Exception:
            pass

        # Try pandas parsing
        try:
            dt = pd.to_datetime(s, errors="coerce")
            if pd.notna(dt):
                return int(dt.hour)
        except Exception:
            pass

    # If time column not available, try parsing from date column (if contains time)
    if date_col and pd.notna(row.get(date_col, None)):
        s = str(row[date_col]).strip()
        try:
            dt = pd.to_datetime(s, errors="coerce")
            if pd.notna(dt) and ((" " in s) or (":" in s)):
                return int(dt.hour)
        except Exception:
            pass

    return None


def parse_date_info(row):
    """Parse date information, return year, month, day"""
    if date_col and pd.notna(row.get(date_col, None)):
        try:
            dt = pd.to_datetime(str(row[date_col]).strip(), errors="coerce")
            if pd.notna(dt):
                return dt.year, dt.month, dt.day
        except Exception:
            pass
    return None, None, None


def pretty_date(obj):
    try:
        d = pd.to_datetime(obj, errors="coerce", dayfirst=True)
        return "N/A" if pd.isna(d) else d.date().isoformat()
    except Exception:
        return "N/A"


df["__HOUR__"] = df.apply(parse_hour, axis=1)
df["__DATE_STR__"] = df[date_col].apply(pretty_date) if date_col else "N/A"

# Add year, month, day information
date_info = df.apply(parse_date_info, axis=1)
df["__YEAR__"] = [info[0] for info in date_info]
df["__MONTH__"] = [info[1] for info in date_info]
df["__DAY__"] = [info[2] for info in date_info]

# ---------- Debug time parsing results ----------
# print(f"[DEBUG] Time column: {time_col}")
# print(f"[DEBUG] Date column: {date_col}")
# print(f"[DEBUG] First 5 rows time parsing results: {df['__HOUR__'].head().tolist()}")
# print(f"[DEBUG] Valid time count: {df['__HOUR__'].notna().sum()}")
# print(f"[DEBUG] Time range: {df['__HOUR__'].min()} - {df['__HOUR__'].max()}")

# ---------------- Draw Map ----------------
sev_values = sorted([s for s in df[SEV_COL].dropna().astype(str).unique()])
fig = go.Figure()
for sev in sev_values:
    part = df[df[SEV_COL].astype(str) == str(sev)]
    if part.empty:
        continue
    customdata = [[
        (r[road_col] if road_col and pd.notna(r[road_col]) else "N/A"),
        r["__DATE_STR__"],
        (int(r["__HOUR__"]) if pd.notna(r["__HOUR__"]) else None),
        (str(r[ACC_TYPE_COL]) if pd.notna(r[ACC_TYPE_COL]) else "N/A"),
        (int(r["__YEAR__"]) if pd.notna(r["__YEAR__"]) else None),
        (int(r["__MONTH__"]) if pd.notna(r["__MONTH__"]) else None)
    ] for _, r in part.iterrows()]

    hovertemplate = (
            "<b>%{customdata[0]}</b><br>"
            "Date: %{customdata[1]}<br>"
            "Severity: " + sev + "<extra></extra>"
    )

    fig.add_trace(go.Scattermapbox(
        lat=part[lat_col], lon=part[lon_col],
        mode="markers",
        marker=dict(
            size=8,
            color=SEV_COLORS.get(sev, "#888888"),
            opacity=0.8
        ),
        name=sev,
        text=part[SEV_COL],
        customdata=customdata,
        hovertemplate=hovertemplate,
        visible=True,
        hoverinfo="lon+lat+text+name"  # 确保悬浮信息正确显示
    ))

fig.update_layout(
    mapbox=dict(
        accesstoken=MAPBOX_TOKEN,
        style="mapbox://styles/mapbox/streets-v12",  # 彩色街道地图样式
        center=dict(lat=VIEW_VIC["lat"], lon=VIEW_VIC["lon"]),
        zoom=VIEW_VIC["zoom"]
    ),
    margin=dict(l=0, r=0, t=0, b=0),
    legend=dict(
        title=dict(text="Accident Severity", font=dict(size=14, color="#2c3e50")),
        bgcolor="rgba(255,255,255,0.95)",
        bordercolor="#ecf0f1",
        borderwidth=1,
        x=0.99, y=0.01,
        xanchor="right", yanchor="bottom",
        font=dict(size=12, color="#2c3e50")
    ),
    paper_bgcolor="rgba(0,0,0,0)",  # 透明背景
    plot_bgcolor="rgba(0,0,0,0)"
)

view_buttons = [
    dict(
        label="Victoria",
        method="relayout",
        args=[{"mapbox.center": dict(lat=VIEW_VIC["lat"], lon=VIEW_VIC["lon"]), "mapbox.zoom": VIEW_VIC["zoom"]}]
    ),
    dict(
        label="Melbourne",
        method="relayout",
        args=[{"mapbox.center": dict(lat=VIEW_MEL["lat"], lon=VIEW_MEL["lon"]), "mapbox.zoom": VIEW_MEL["zoom"]}]
    ),
    dict(
        label="Reset View",
        method="relayout",
        args=[{"mapbox.center": dict(lat=VIEW_VIC["lat"], lon=VIEW_VIC["lon"]), "mapbox.zoom": VIEW_VIC["zoom"]}]
    ),
]
fig.update_layout(
    updatemenus=[dict(
        type="buttons",
        x=0.98, y=0.98,
        xanchor="right", yanchor="top",
        direction="left",
        buttons=view_buttons,
        bgcolor="rgba(255,255,255,0.95)",
        bordercolor="#ecf0f1",
        borderwidth=1,
        font=dict(size=12, color="#2c3e50")
    )]
)

plot_html = fig.to_html(full_html=False, include_plotlyjs="inline", config={"responsive": True})

# ---------------- Filters + Data Description ----------------
controls_html = """
<div id="sidebar" style="width:320px;min-width:280px;max-width:360px;box-sizing:border-box;
    padding:16px 18px;border-left:1px solid #eee; font-family:system-ui,-apple-system,'Segoe UI',Roboto,'Helvetica Neue',Arial;">
  <div style="font-weight:700;margin-bottom:12px;font-size:18px;">Filters</div>

  <div style="margin-bottom:20px;background:#ffffff;padding:16px;border-radius:12px;box-shadow:0 2px 8px rgba(0,0,0,0.1);">
    <div style="font-weight:600;margin-bottom:10px;color:#2c3e50;">Date Range</div>
    <label style="display:flex;align-items:center;gap:8px;margin-bottom:8px;">
      <span style="color:#7f8c8d;">From</span>
      <input type="date" id="fromDate" value="__MIN_DATE__" min="2012-01-01" max="2024-12-31" style="width:140px;padding:8px;border:1px solid #bdc3c7;border-radius:6px;font-size:14px;">
    </label>
    <label style="display:flex;align-items:center;gap:8px;margin-bottom:12px;">
      <span style="color:#7f8c8d;">To</span>
      <input type="date" id="toDate" value="__MAX_DATE__" min="2012-01-01" max="2024-12-31" style="width:140px;padding:8px;border:1px solid #bdc3c7;border-radius:6px;font-size:14px;">
    </label>

    <div style="font-weight:600;margin-bottom:10px;color:#2c3e50;">Hour of Day</div>
    <label style="display:flex;align-items:center;gap:8px;margin-bottom:8px;">
      <span style="color:#7f8c8d;">From</span>
      <input type="number" id="fromHour" min="0" max="23" value="0" style="width:80px;padding:8px;border:1px solid #bdc3c7;border-radius:6px;font-size:14px;">
    </label>
    <label style="display:flex;align-items:center;gap:8px;margin-bottom:12px;">
      <span style="color:#7f8c8d;">To</span>
      <input type="number" id="toHour" min="0" max="23" value="23" style="width:80px;padding:8px;border:1px solid #bdc3c7;border-radius:6px;font-size:14px;">
    </label>
    <button id="resetHour" style="width:100%;padding:10px;border:none;border-radius:8px;background:linear-gradient(135deg, #3498db, #2980b9);color:white;font-weight:600;cursor:pointer;transition:all 0.3s ease;">Reset All Filters</button>
  </div>

  <div>
    <div style="font-weight:600;margin-bottom:8px;">__CATEGORY_LABEL__</div>
    <div id="typePanel" style="max-height:260px;overflow:auto;border:1px solid #eee;padding:8px;border-radius:8px;"></div>
    <div style="margin-top:8px;">
      <button id="typeAll"  style="padding:6px 10px;border:1px solid #ddd;border-radius:8px;background:#fafafa;cursor:pointer">All</button>
      <button id="typeNone" style="padding:6px 10px;border:1px solid #ddd;border-radius:8px;background:#fafafa;cursor:pointer;margin-left:6px;">None</button>
    </div>
  </div>

  <div style="margin-top:20px;font-weight:700;">Data Description and Insights</div>
  <div style="font-size:14px;color:#333;line-height:1.5;margin-top:6px;">
    <strong>Data Source:</strong> Victoria Road Crash Data from Transport Victoria Open Data Portal<br><br>
    <strong>Data Tables:</strong> Accident and Vehicle data from Victoria Police reports and Hospital injury information<br><br>
    <strong>Coverage:</strong> Road crashes across Victoria from 2012 onwards, including cyclist-involved incidents<br><br>
    <strong>Key Attributes:</strong> Location (lat/long), date/time, severity (fatal, serious injury, other injury), crash type, vehicle information<br><br>
    <strong>Update Frequency:</strong> Monthly updates with 7-month lag for comprehensive incident analysis<br><br>
    <strong>Data Quality:</strong> Validated and enriched data providing detailed view of road crashes and injuries<br><br>
    <strong>Geographic Focus:</strong> Melbourne shows clustering around CBD intersections and major arterial roads, with statewide coverage including regional areas
  </div>
</div>

<script>
(function () {
  function ready(fn){ if (document.readyState !== 'loading') fn(); else document.addEventListener('DOMContentLoaded', fn); }
  function waitForGD(cb){
    var tries = 0, t = setInterval(function(){
      var gd = document.querySelector('#mapwrap .plotly-graph-div');
      if (gd && gd.data && gd.data.length) { clearInterval(t); cb(gd); }
      if (++tries > 400) { clearInterval(t); console.warn('Plotly graph not found'); }
    }, 50);
  }
  ready(function(){ waitForGD(init); });

      function init(gd){
      // Add click event listener
      gd.on('plotly_click', function(data) {
        var point = data.points[0];
        if (point && point.lat && point.lon) {
          // Zoom to accident point location, zoom level 15 (street block level)
          Plotly.relayout(gd, {
            'mapbox.center': {
              lat: point.lat,
              lon: point.lon
            },
            'mapbox.zoom': 15
          });

          // Show click information
          var roadName = point.customdata ? point.customdata[0] : 'Unknown';
          var date = point.customdata ? point.customdata[1] : 'Unknown';
          var severity = point.text || 'Unknown';

          // Create temporary info box
          showClickInfo(roadName, date, severity, point.lat, point.lon);
        }
      });

      // Function to show click information
      function showClickInfo(roadName, date, severity, lat, lon) {
        // Remove previous info box
        var existingInfo = document.getElementById('clickInfo');
        if (existingInfo) {
          existingInfo.remove();
        }

        // Create new info box
        var infoBox = document.createElement('div');
        infoBox.id = 'clickInfo';
        infoBox.style.cssText = `
          position: absolute;
          top: 20px;
          left: 50%;
          transform: translateX(-50%);
          background: rgba(52, 152, 219, 0.95);
          color: white;
          padding: 15px 20px;
          border-radius: 10px;
          box-shadow: 0 4px 12px rgba(0,0,0,0.3);
          font-family: system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif;
          font-size: 14px;
          z-index: 1000;
          max-width: 400px;
          text-align: center;
          backdrop-filter: blur(10px);
        `;

        infoBox.innerHTML = `
          <div style="font-weight: 700; margin-bottom: 8px; font-size: 16px;">📍 ${roadName}</div>
          <div style="margin-bottom: 4px;"><strong>Date:</strong> ${date}</div>
          <div style="margin-bottom: 8px;"><strong>Severity:</strong> ${severity}</div>
          <div style="font-size: 12px; opacity: 0.8;">Click anywhere to close</div>
        `;

        // Add to map container
        var mapContainer = document.querySelector('#mapwrap');
        if (mapContainer) {
          mapContainer.appendChild(infoBox);

          // Click elsewhere to close info box
          setTimeout(function() {
            mapContainer.addEventListener('click', function closeInfo(e) {
              if (e.target !== infoBox && !infoBox.contains(e.target)) {
                infoBox.remove();
                mapContainer.removeEventListener('click', closeInfo);
              }
            });
          }, 100);
        }
      }

      // Initialize filters
      onHourChange();

    function inHourRange(h, h1, h2) {
      h1 = +h1; h2 = +h2;
      if (h == null) return false;  // If no time information, don't display
      h = +h;
      if (h1 <= h2) return h >= h1 && h <= h2;
      return (h >= h1 && h <= 23) || (h >= 0 && h <= h2);
    }

    function inDateRange(dateStr, fromDate, toDate) {
      if (!fromDate && !toDate) return true;  // If no date range set, display all
      if (!dateStr || dateStr === "N/A") return false;

      try {
        var date = new Date(dateStr);
        if (isNaN(date.getTime())) return false;

        if (fromDate && toDate) {
          var from = new Date(fromDate);
          var to = new Date(toDate);
          return date >= from && date <= to;
        } else if (fromDate) {
          var from = new Date(fromDate);
          return date >= from;
        } else if (toDate) {
          var to = new Date(toDate);
          return date <= to;
        }
        return true;
      } catch (e) {
        return false;
      }
    }

    function toArray(x) {
      if (!x) return [];
      if (Array.isArray(x)) return x.slice();
      try { return Array.from(x); } catch(e) { return []; }
    }

    function computeTypeCounts(h1, h2, fromDate, toDate) {
      var m = new Map();
      for (var i = 0; i < gd.data.length; i++) {
        var cd = gd.data[i].customdata || [];
        for (var k = 0; k < cd.length; k++) {
          var hour = cd[k] ? cd[k][2] : null;
          var cat  = cd[k] ? String(cd[k][3]).trim() : "N/A";
          var dateStr = cd[k] ? cd[k][1] : null;
          if (inHourRange(hour, h1, h2) && inDateRange(dateStr, fromDate, toDate)) {
            m.set(cat, (m.get(cat) || 0) + 1);
          }
        }
      }
      return m;
    }

    function renderTypePanel(counts, keepSelected) {
      var panel = document.getElementById('typePanel');
      var types = Array.from(counts.keys()).map(function(t){ return String(t).trim(); }).sort();
      // If keepSelected is provided and has values, use it; otherwise, select all types by default
      var selected = (keepSelected && keepSelected.size > 0)
        ? new Set(types.filter(function(t){ return keepSelected.has(String(t).trim()); }))
        : new Set(types); // Default to all types selected

      var html = types.map(function(t){
        var n = counts.get(t) || 0;
        var checked  = selected.has(t) ? 'checked' : '';
        var disabled = n === 0 ? 'disabled' : '';
        var cls = n === 0 ? 'color:#aaa' : '';
        var tClean = String(t).trim();
        return '<label style="display:block; '+cls+'">' +
               '<input type="checkbox" class="typeCheck" value="'+tClean+'" '+checked+' '+disabled+'> '+
               tClean+' <span style="color:#777">('+n+')</span></label>';
      }).join('\\n');
      panel.innerHTML = html;
    }

    function getSelectedTypes() {
      var boxes = document.querySelectorAll('#typePanel input.typeCheck');
      var set = new Set();
      boxes.forEach(function(b){ if (b.checked && !b.disabled) set.add(String(b.value).trim()); });
      return set;
    }

    // ---------- 修复点②：重写 applyFilters，只拼“可见点” ----------
    function applyFilters() {
      var h1 = parseInt(document.getElementById('fromHour').value, 10);
      var h2 = parseInt(document.getElementById('toHour').value, 10);
      var fromDate = document.getElementById('fromDate').value;
      var toDate = document.getElementById('toDate').value;
      var selected = getSelectedTypes();

      // If no types are selected (user clicked "None"), show nothing
      // If types are selected, only show those types
      var shouldShowAll = (selected && selected.size > 0);

      for (var i = 0; i < gd.data.length; i++) {
        var tr = gd.data[i], cd = tr.customdata || [];
        if (!tr._orig_lat) {
          tr._orig_lat = toArray(tr.lat);
          tr._orig_lon = toArray(tr.lon);
        }

        var lat0 = toArray(tr._orig_lat);
        var lon0 = toArray(tr._orig_lon);

        var latNew = [];
        var lonNew = [];
        var sizeNew = [];
        var opNew   = [];

        var baseSize = (tr.marker && typeof tr.marker.size === 'number') ? tr.marker.size : 6;

        var n = Math.min(cd.length, lat0.length, lon0.length);
        for (var k = 0; k < n; k++) {
          var hour = cd[k] ? cd[k][2] : null;
          var rawCat = cd[k] ? cd[k][3] : "N/A";
          var cat = (rawCat == null) ? "N/A" : String(rawCat).trim();
          var dateStr = cd[k] ? cd[k][1] : null;
                  // If no category filter, only filter by time
        // Show point only if it passes time/date filters AND category filter
        var show = inHourRange(hour, h1, h2) && inDateRange(dateStr, fromDate, toDate) && (shouldShowAll ? selected.has(cat) : false);
          if (show) {
            latNew.push(lat0[k]);
            lonNew.push(lon0[k]);
            sizeNew.push(baseSize);
            opNew.push(0.9);
          }
        }

        var anyVisible = latNew.length > 0;
        Plotly.restyle(gd, {
          'lat':            [anyVisible ? latNew : [null]],
          'lon':            [anyVisible ? lonNew : [null]],
          'marker.size':    [anyVisible ? sizeNew : [0]],
          'marker.opacity': [anyVisible ? opNew   : [0]],
          // Fix: Use valid values (remove 'all')
          'hoverinfo':      [anyVisible ? 'lon+lat+text+name' : 'skip']
        }, [i]);
      }
    }

    function onHourChange() {
      var h1 = parseInt(document.getElementById('fromHour').value, 10);
      var h2 = parseInt(document.getElementById('toHour').value, 10);
      var fromDate = document.getElementById('fromDate').value;
      var toDate = document.getElementById('toDate').value;
      var keep = getSelectedTypes();
      var counts = computeTypeCounts(h1, h2, fromDate, toDate);
      renderTypePanel(counts, keep);
      // Remove the problematic event listener removal/addition
      applyFilters();
    }

    (function(){
      var h1 = parseInt(document.getElementById('fromHour').value, 10);
      var h2 = parseInt(document.getElementById('toHour').value, 10);
      var fromDate = document.getElementById('fromDate').value;
      var toDate = document.getElementById('toDate').value;
      var counts = computeTypeCounts(h1, h2, fromDate, toDate);
      renderTypePanel(counts, null);
      document.getElementById('typePanel').addEventListener('change', applyFilters);
      applyFilters();
    })();

    document.getElementById('fromHour').addEventListener('input', onHourChange);
    document.getElementById('toHour').addEventListener('input', onHourChange);
    document.getElementById('fromDate').addEventListener('change', onHourChange);
    document.getElementById('toDate').addEventListener('change', onHourChange);

    // Add date range validation
    document.getElementById('fromDate').addEventListener('input', function() {
      var fromDate = this.value;
      var toDate = document.getElementById('toDate').value;

      // Ensure From Date is not earlier than 2012-01-01
      if (fromDate < '2012-01-01') {
        this.value = '2012-01-01';
      }

      // Ensure From Date is not later than To Date
      if (toDate && fromDate > toDate) {
        document.getElementById('toDate').value = fromDate;
      }

      onHourChange();
    });

    document.getElementById('toDate').addEventListener('input', function() {
      var toDate = this.value;
      var fromDate = document.getElementById('fromDate').value;

      // Ensure To Date is not later than 2024-12-31
      if (toDate > '2024-12-31') {
        this.value = '2024-12-31';
      }

      // Ensure To Date is not earlier than From Date
      if (fromDate && toDate < fromDate) {
        document.getElementById('fromDate').value = toDate;
      }

      onHourChange();
    });
    document.getElementById('resetHour').addEventListener('click', function(){
      document.getElementById('fromHour').value = 0;
      document.getElementById('toHour').value = 23;
      document.getElementById('fromDate').value = '__MIN_DATE__';
      document.getElementById('toDate').value = '__MAX_DATE__';
      onHourChange();
    });
    document.getElementById('typeAll').addEventListener('click', function(){
      document.querySelectorAll('#typePanel input.typeCheck').forEach(function(b){ if (!b.disabled) b.checked = true; });
      applyFilters();
    });
    document.getElementById('typeNone').addEventListener('click', function(){
      document.querySelectorAll('#typePanel input.typeCheck').forEach(function(b){ if (!b.disabled) b.checked = false; });
      applyFilters();
    });
  }
})();
</script>
"""

controls_html = controls_html.replace("__CATEGORY_LABEL__", CATEGORY_LABEL)
controls_html = controls_html.replace("__MIN_DATE__", min_date or "")
controls_html = controls_html.replace("__MAX_DATE__", max_date or "")

# ---------------- 写入 HTML ----------------
with open(OUTPUT_HTML, "w", encoding="utf-8") as f:
    f.write("""<!DOCTYPE html><html><head><meta charset='utf-8'><title>CycleSafe Map</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
  html, body { height:100%; margin:0; }
  #app {
    display: grid;
    grid-template-columns: 1fr minmax(320px, 360px);
    height: 100vh; width: 100vw;
  }
  #mapwrap { min-width:0; height:100vh; position:relative; }
  #mapwrap .js-plotly-plot, #mapwrap .plotly-graph-div { width:100% !important; height:100% !important; }
</style>
</head><body>
<noscript style='position:fixed;top:8px;left:8px;background:#fff;padding:6px;border:1px solid #ddd;border-radius:6px;'>This page requires JavaScript.</noscript>
<div id="app">
  <div id='mapwrap'>""")
    f.write(plot_html)
    f.write("</div>")
    f.write(controls_html)
    f.write("</div></body></html>")

print("[OK] Generated:", OUTPUT_HTML)
