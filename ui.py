"""
ui.py — Carbon Footprint Awareness Platform  v5.0
Streamlit Web Dashboard

Run: streamlit run ui.py
"""

import logging
import pandas as pd
import streamlit as st
import threading
import uuid
from datetime import datetime, timezone

from app import (
    ANOMALY_THRESHOLDS,
    EMISSION_FACTORS,
    ValidationError,
    get_electricity_factor,
    get_total_co2,
    get_user_history,
    get_weekly_totals,
    parse_multi_token,
    write_entry,
)



logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# PAGE CONFIG
# ─────────────────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Carbon Footprint Tracker",
    page_icon="🌍",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─────────────────────────────────────────────────────────────────────────────
# GLOBAL CSS
# ─────────────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap');

/* ── Base ── */
html, body, [class*="css"] { font-family: 'Inter', sans-serif !important; }

.stApp {
    background: radial-gradient(ellipse at top left, #071a0e 0%, #050d07 60%, #030a05 100%) !important;
}

/* ── Sidebar ── */
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #071a0e 0%, #050d07 100%) !important;
    border-right: 1px solid rgba(34,197,94,0.18) !important;
}
[data-testid="stSidebar"] .block-container { padding-top: 1.5rem !important; }

/* ── Sidebar inputs ── */
[data-testid="stSidebar"] label { color: #86efac !important; font-size: 0.78rem !important; font-weight: 600 !important; letter-spacing: 0.08em !important; text-transform: uppercase !important; }
[data-testid="stSidebar"] .stSelectbox > div > div,
[data-testid="stSidebar"] .stNumberInput > div > div > input,
[data-testid="stSidebar"] .stTextInput > div > div > input {
    background: rgba(34,197,94,0.07) !important;
    border: 1px solid rgba(34,197,94,0.3) !important;
    border-radius: 8px !important;
    color: #e2f5ea !important;
}
[data-testid="stSidebar"] .stSelectbox > div > div:hover,
[data-testid="stSidebar"] .stNumberInput > div > div > input:focus,
[data-testid="stSidebar"] .stTextInput > div > div > input:focus {
    border-color: #22c55e !important;
    box-shadow: 0 0 0 2px rgba(34,197,94,0.2) !important;
}

/* ── Submit button ── */
[data-testid="stSidebar"] .stButton > button {
    background: linear-gradient(135deg, #22c55e 0%, #16a34a 100%) !important;
    color: #fff !important;
    border: none !important;
    border-radius: 10px !important;
    font-weight: 700 !important;
    font-size: 0.95rem !important;
    width: 100% !important;
    padding: 0.7rem 1rem !important;
    letter-spacing: 0.04em !important;
    transition: all 0.25s ease !important;
    box-shadow: 0 4px 15px rgba(34,197,94,0.3) !important;
    margin-top: 0.5rem !important;
}
[data-testid="stSidebar"] .stButton > button:hover {
    transform: translateY(-2px) !important;
    box-shadow: 0 8px 28px rgba(34,197,94,0.5) !important;
}
[data-testid="stSidebar"] .stButton > button:active {
    transform: translateY(0) !important;
}

/* ── Metric cards ── */
[data-testid="metric-container"] {
    background: linear-gradient(135deg, rgba(34,197,94,0.09) 0%, rgba(34,197,94,0.04) 100%) !important;
    border: 1px solid rgba(34,197,94,0.22) !important;
    border-radius: 14px !important;
    padding: 1.1rem 1.3rem !important;
    backdrop-filter: blur(8px) !important;
}
[data-testid="metric-container"] [data-testid="stMetricLabel"] {
    color: #86efac !important;
    font-size: 0.72rem !important;
    font-weight: 700 !important;
    letter-spacing: 0.1em !important;
    text-transform: uppercase !important;
}
[data-testid="metric-container"] [data-testid="stMetricValue"] {
    color: #4ade80 !important;
    font-size: 2rem !important;
    font-weight: 800 !important;
}
[data-testid="metric-container"] [data-testid="stMetricDelta"] { color: #86efac !important; }

/* ── Section headers ── */
h1 { color: #4ade80 !important; font-weight: 800 !important; letter-spacing: -0.02em !important; }
h2 { color: #22c55e !important; font-weight: 700 !important; border-bottom: 1px solid rgba(34,197,94,0.2) !important; padding-bottom: 0.4rem !important; }
h3 { color: #86efac !important; font-weight: 600 !important; }

/* ── Dataframe ── */
[data-testid="stDataFrameResizable"] {
    border: 1px solid rgba(34,197,94,0.2) !important;
    border-radius: 12px !important;
    overflow: hidden !important;
}

/* ── Expander ── */
.streamlit-expanderHeader {
    background: rgba(34,197,94,0.08) !important;
    border: 1px solid rgba(34,197,94,0.2) !important;
    border-radius: 8px !important;
    color: #86efac !important;
    font-weight: 600 !important;
}

/* ── Alerts ── */
.anomaly-banner {
    background: linear-gradient(135deg, rgba(239,68,68,0.18) 0%, rgba(239,68,68,0.08) 100%);
    border: 1px solid rgba(239,68,68,0.55);
    border-left: 4px solid #ef4444;
    border-radius: 12px;
    padding: 1rem 1.4rem;
    margin: 1rem 0;
    animation: pulseRed 2s infinite;
}
.anomaly-banner h4 { color: #fca5a5 !important; margin: 0 0 0.3rem 0; font-size: 1rem; }
.anomaly-banner p  { color: #fca5a5; margin: 0; font-size: 0.88rem; opacity: 0.9; }

@keyframes pulseRed {
    0%,100% { box-shadow: 0 0 0 0 rgba(239,68,68,0); }
    50%      { box-shadow: 0 0 0 6px rgba(239,68,68,0.12); }
}

.success-banner {
    background: linear-gradient(135deg, rgba(34,197,94,0.15) 0%, rgba(34,197,94,0.06) 100%);
    border: 1px solid rgba(34,197,94,0.4);
    border-left: 4px solid #22c55e;
    border-radius: 12px;
    padding: 0.9rem 1.4rem;
    margin: 0.8rem 0;
}
.success-banner p { color: #86efac; margin: 0; font-size: 0.9rem; }

.info-chip {
    display: inline-block;
    background: rgba(34,197,94,0.12);
    border: 1px solid rgba(34,197,94,0.3);
    border-radius: 20px;
    padding: 0.25rem 0.75rem;
    font-size: 0.78rem;
    color: #86efac;
    font-weight: 600;
    margin: 0.15rem;
}

/* ── Dividers ── */
hr { border-color: rgba(34,197,94,0.15) !important; }

/* ── Scrollbar ── */
::-webkit-scrollbar { width: 6px; height: 6px; }
::-webkit-scrollbar-track { background: #050d07; }
::-webkit-scrollbar-thumb { background: rgba(34,197,94,0.35); border-radius: 3px; }
::-webkit-scrollbar-thumb:hover { background: rgba(34,197,94,0.6); }
</style>
""", unsafe_allow_html=True)

# ─────────────────────────────────────────────────────────────────────────────
# CONSTANTS & HELPERS
# ─────────────────────────────────────────────────────────────────────────────
CATEGORY_SUBTYPES: dict[str, dict[str, str]] = {
    "km": {
        "gas_car":  "🚗  Petrol / Gasoline Car",
        "ev_car":   "⚡  Electric Vehicle",
        "transit":  "🚌  Public Transit (Bus / Rail)",
    },
    "kwh": {
        "electricity": "💡  Home / Office Electricity",
    },
    "meal": {
        "meat_meal":  "🥩  Meat-Based Meal",
        "veggie_meal":"🥗  Vegetarian / Vegan Meal",
    },
}

CATEGORY_ICONS = {"km": "🚗", "kwh": "⚡", "meal": "🍽️"}
UNIT_LABELS    = {"km": "km", "kwh": "kWh", "meal": "meal(s)"}

def _subtype_key(label: str, subtype_map: dict) -> str:
    """Reverse-lookup: label → key."""
    return next((k for k, v in subtype_map.items() if v == label), label)


def _build_history_df(entries: list[dict]) -> pd.DataFrame:
    """Convert raw ledger entries to a display-ready DataFrame."""
    if not entries:
        return pd.DataFrame()
    rows = []
    for e in reversed(entries):          # newest first
        ts = e.get("timestamp", "")
        try:
            dt = datetime.fromisoformat(ts)
            ts_fmt = dt.strftime("%d %b %Y  %H:%M UTC")
        except ValueError:
            ts_fmt = ts
        rows.append({
            "Timestamp":    ts_fmt,
            "Activity":     e.get("sub_type", "").replace("_", " ").title(),
            "Category":     e.get("category", "").upper(),
            "Quantity":     f"{e.get('metric', 0):.2f} {UNIT_LABELS.get(e.get('category',''), '')}",
            "CO₂e (kg)":   f"{e.get('calculated_co2', 0):.4f}",
            "⚠ Anomaly":   "⚠ WARNING" if e.get("anomaly_flag") == "ANOMALY_WARNING" else "✔ Normal",
        })
    return pd.DataFrame(rows)


def _build_weekly_df(weekly: dict[str, float]) -> pd.DataFrame:
    if not weekly:
        return pd.DataFrame(columns=["Week", "CO₂e (kg)"])
    rows = [{"Week": k, "CO₂e (kg)": v} for k, v in sorted(weekly.items())]
    return pd.DataFrame(rows)


def get_memory_weekly_totals(history: list[dict]) -> dict[str, float]:
    """Calculate weekly totals from memory state instead of disk."""
    weekly: dict[str, float] = {}
    for entry in history:
        try:
            dt = datetime.fromisoformat(entry["timestamp"])
        except (ValueError, KeyError):
            continue
        week_key = f"{dt.isocalendar().year}-W{dt.isocalendar().week:02d}"
        weekly[week_key] = round(weekly.get(week_key, 0.0) + entry.get("calculated_co2", 0.0), 4)
    return weekly


def get_memory_total_co2(history: list[dict]) -> float:
    """Calculate total CO2 from memory state instead of disk."""
    return round(sum(e.get("calculated_co2", 0.0) for e in history), 4)


# ─────────────────────────────────────────────────────────────────────────────
# SESSION STATE INIT
# ─────────────────────────────────────────────────────────────────────────────
if "last_result" not in st.session_state:
    st.session_state["last_result"] = None
if "last_anomaly" not in st.session_state:
    st.session_state["last_anomaly"] = None
if "submission_count" not in st.session_state:
    st.session_state["submission_count"] = 0

# ─────────────────────────────────────────────────────────────────────────────
# SIDEBAR — INPUT FORM
# ─────────────────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("""
    <div style='text-align:center; padding: 0.5rem 0 1.5rem 0;'>
        <div style='font-size:2.8rem;'>🌍</div>
        <div style='font-size:1.1rem; font-weight:800; color:#4ade80; letter-spacing:-0.02em;'>
            Carbon Tracker
        </div>
        <div style='font-size:0.72rem; color:#64748b; letter-spacing:0.15em; text-transform:uppercase;'>
            v5.0 — Awareness Platform
        </div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("---")
    st.subheader("👤 Session")
    user_id = st.text_input(
        label="Session User Identifier",
        value="user_001",
        key="user_id_input",
        help="Your unique session identifier. Data is stored per user.",
    )

    if "current_user_id" not in st.session_state or st.session_state["current_user_id"] != user_id:
        st.session_state["current_user_id"] = user_id
        st.session_state["ledger_history"] = get_user_history(user_id)
        logger.info(f"Loaded memory state for user: {user_id}")

    st.markdown("---")
    st.subheader("📊 Log an Activity")

    category = st.selectbox(
        label="Select Activity Category",
        options=list(CATEGORY_SUBTYPES.keys()),
        format_func=lambda c: f"{CATEGORY_ICONS[c]}  {c.upper()}  —  {UNIT_LABELS[c]}",
        key="category_select",
    )

    subtype_map   = CATEGORY_SUBTYPES[category]
    subtype_label = st.selectbox(
        label="Select Specific Activity Type",
        options=list(subtype_map.values()),
        key="subtype_select",
    )
    sub_type = _subtype_key(subtype_label, subtype_map)

    value = st.number_input(
        label=f"Measurement Value ({UNIT_LABELS[category]})",
        min_value=0.01,
        max_value=100000.0,
        value=10.0,
        step=0.5,
        format="%.2f",
        key="value_input",
    )

    # ── Live electricity factor indicator ────────────────────────────────────
    if category == "kwh":
        live_ef = get_electricity_factor()
        static_ef = EMISSION_FACTORS["electricity_kwh"]
        is_live = abs(live_ef - static_ef) > 1e-9
        mode_label = "🔴 Live API" if is_live else "📌 Static"
        st.markdown(
            f"<span class='info-chip'>{mode_label} · {live_ef} kg CO₂e/kWh</span>",
            unsafe_allow_html=True,
        )

    # ── Anomaly threshold hint ────────────────────────────────────────────────
    threshold = ANOMALY_THRESHOLDS.get(sub_type)
    if threshold:
        st.markdown(
            f"<span class='info-chip'>⚠ Anomaly if > {threshold} {UNIT_LABELS[category]}</span>",
            unsafe_allow_html=True,
        )

    st.markdown("")
    submit = st.button("⚡  Ingest Metrics", key="submit_btn", type="primary")

    st.markdown("---")
    # ── Advanced: multi-token batch input ────────────────────────────────────
    with st.expander("🔧 Advanced: Multi-Token Batch"):
        st.caption("Semicolon-separated tokens:")
        st.code("CAT=km|TYPE=gas_car|VAL=40;CAT=meal|TYPE=meat_meal|VAL=2", language="text")
        batch_input = st.text_area(label="Enter Batch Token String", height=100, key="batch_input")
        batch_submit = st.button("⚡ Ingest Batch", key="batch_btn")

# ─────────────────────────────────────────────────────────────────────────────
# PROCESS FORM SUBMISSION
# ─────────────────────────────────────────────────────────────────────────────
def _bg_flush(r: dict, uid: str) -> None:
    try:
        write_entry(r, user_id=uid)
    except Exception as exc:
        logger.error(f"Background write failed: {exc}")


def _ingest_results(results: list[dict]) -> None:
    """Persist all valid results; update session anomaly state."""
    has_anomaly = False
    for r in results:
        if "error" not in r:
            entry = {
                "entry_id": str(uuid.uuid4()),
                "user_id": user_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "category": r["cat"],
                "sub_type": r["sub_type"],
                "metric": r["value"],
                "calculated_co2": r["carbon_kg"],
                "anomaly_flag": r.get("anomaly_flag"),
            }
            st.session_state["ledger_history"].append(entry)
            threading.Thread(target=_bg_flush, args=(r, user_id)).start()
            
            if r.get("anomaly_flag") == "ANOMALY_WARNING":
                has_anomaly = True
                st.session_state["last_anomaly"] = r

    if not has_anomaly:
        st.session_state["last_anomaly"] = None
    st.session_state["last_result"] = results
    st.session_state["submission_count"] += 1


if submit:
    token = f"CAT={category}|TYPE={sub_type}|VAL={value}"
    try:
        results = parse_multi_token(token)
        _ingest_results(results)
    except ValidationError as exc:
        st.sidebar.error(str(exc))

if batch_submit and batch_input.strip():
    try:
        results = parse_multi_token(batch_input.strip())
        _ingest_results(results)
    except ValidationError as exc:
        st.sidebar.error(str(exc))

# ─────────────────────────────────────────────────────────────────────────────
# MAIN PANEL
# ─────────────────────────────────────────────────────────────────────────────
st.title("🌍  Carbon Footprint Dashboard")
st.caption("Real-time emission tracking · Anomaly detection · Weekly analytics")

# ─── Load live data from Memory ───────────────────────────────────────────────
history = st.session_state.get("ledger_history", [])
weekly  = get_memory_weekly_totals(history)
total   = get_memory_total_co2(history)

now          = datetime.utcnow()
this_week_k  = f"{now.isocalendar().year}-W{now.isocalendar().week:02d}"
this_week_kg = weekly.get(this_week_k, 0.0)
entry_count  = len(history)

# ── Metric strip ─────────────────────────────────────────────────────────────
m1, m2, m3, m4 = st.columns(4)
m1.metric("🌍  Lifetime CO₂e",  f"{total:.3f} kg")
m2.metric("📅  This Week",      f"{this_week_kg:.3f} kg")
m3.metric("📋  Total Entries",  entry_count)
m4.metric("🗓️  Weeks Tracked",  len(weekly))

st.markdown("")

# ── Anomaly Alert Banner ─────────────────────────────────────────────────────
anomaly = st.session_state.get("last_anomaly")
if anomaly:
    threshold_val = ANOMALY_THRESHOLDS.get(anomaly["sub_type"], "?")
    st.markdown(f"""
    <div class="anomaly-banner">
        <h4>⚠  ANOMALY WARNING — Behavioral Intervention Triggered</h4>
        <p>
            <strong>{anomaly['sub_type'].replace('_',' ').title()}</strong>:
            recorded <strong>{anomaly['value']:.2f} {anomaly['cat']}</strong>
            &nbsp;→&nbsp; <strong>{anomaly['carbon_kg']:.4f} kg CO₂e</strong>
            &nbsp;·&nbsp; Daily threshold: {threshold_val} {anomaly['cat']}.
            Consider reducing this activity to lower your carbon impact.
        </p>
    </div>
    """, unsafe_allow_html=True)

# ── Submission feedback ───────────────────────────────────────────────────────
last = st.session_state.get("last_result")
if last and not anomaly:
    valid = [r for r in last if "error" not in r]
    if valid:
        total_batch = sum(r["carbon_kg"] for r in valid)
        st.markdown(f"""
        <div class="success-banner">
            <p>✔ &nbsp;{len(valid)} entr{"y" if len(valid)==1 else "ies"} logged &nbsp;·&nbsp;
            Batch CO₂e: <strong>{total_batch:.4f} kg</strong></p>
        </div>
        """, unsafe_allow_html=True)

st.markdown("---")

# ── Two-column analytics layout ───────────────────────────────────────────────
left_col, right_col = st.columns([1.4, 1], gap="large")

with left_col:
    st.header("📋 Recent Activity Ledger")
    history_df = _build_history_df(history)
    if history_df.empty:
        st.caption("No entries yet. Log your first activity in the sidebar.")
    else:
        st.dataframe(
            history_df,
            use_container_width=True,
            height=min(400, 60 + len(history_df) * 38),
            hide_index=True,
        )

with right_col:
    st.header("📈 Weekly CO₂e Trend")
    weekly_df = _build_weekly_df(weekly)
    if weekly_df.empty:
        st.caption("No weekly data yet.")
    else:
        chart_df = weekly_df.set_index("Week")
        st.bar_chart(chart_df, color="#22c55e", use_container_width=True)

        st.subheader("Week-over-Week Summary")
        st.dataframe(weekly_df, use_container_width=True, hide_index=True)

st.markdown("---")

# ── Emission Factor Reference ─────────────────────────────────────────────────
with st.expander("📊 Emission Factor Reference Table"):
    ef_rows = [
        {"Activity":       "Petrol Car",
         "Factor Key":     "gas_car_km",
         "Unit":           "km",
         "kg CO₂e / unit": EMISSION_FACTORS["gas_car_km"],
         "Anomaly @ >":    f"{ANOMALY_THRESHOLDS['gas_car']} km"},
        {"Activity":       "Electric Vehicle",
         "Factor Key":     "ev_car_km",
         "Unit":           "km",
         "kg CO₂e / unit": EMISSION_FACTORS["ev_car_km"],
         "Anomaly @ >":    f"{ANOMALY_THRESHOLDS['ev_car']} km"},
        {"Activity":       "Public Transit",
         "Factor Key":     "transit_km",
         "Unit":           "km",
         "kg CO₂e / unit": EMISSION_FACTORS["transit_km"],
         "Anomaly @ >":    f"{ANOMALY_THRESHOLDS['transit']} km"},
        {"Activity":       "Grid Electricity",
         "Factor Key":     "electricity_kwh",
         "Unit":           "kWh",
         "kg CO₂e / unit": get_electricity_factor(),
         "Anomaly @ >":    f"{ANOMALY_THRESHOLDS['electricity']} kWh"},
        {"Activity":       "Meat Meal",
         "Factor Key":     "meat_meal",
         "Unit":           "meal",
         "kg CO₂e / unit": EMISSION_FACTORS["meat_meal"],
         "Anomaly @ >":    f"{ANOMALY_THRESHOLDS['meat_meal']} meals"},
        {"Activity":       "Vegetarian Meal",
         "Factor Key":     "veggie_meal",
         "Unit":           "meal",
         "kg CO₂e / unit": EMISSION_FACTORS["veggie_meal"],
         "Anomaly @ >":    f"{ANOMALY_THRESHOLDS['veggie_meal']} meals"},
    ]
    st.dataframe(pd.DataFrame(ef_rows), use_container_width=True, hide_index=True)

# ── Footer ─────────────────────────────────────────────────────────────────────
st.markdown(
    "<p style='text-align:center; color:#374151; font-size:0.75rem; margin-top:2rem;'>"
    "Carbon Footprint Awareness Platform · v5.0 · "
    "Data: IPCC AR6 · UK BEIS · US EPA"
    "</p>",
    unsafe_allow_html=True,
)
