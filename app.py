"""
app.py — Carbon Footprint Awareness Platform  v4.0
====================================================
Enterprise-grade emission tracking engine.

Modules:
  1. Emission Factor Matrix & Anomaly Audit Layer
  2. Session Ledger Manager  (persistent JSON storage + analytics)
  3. Multi-token Interactive Prompt Parser
  4. Graceful Fallback Shell  (global error containment)
  5. Live Grid Carbon Intensity  (CO2Signal API with static fallback)

Single-token format : CAT=[category]|TYPE=[sub_type]|VAL=[metric]
Multi-token format  : <token1>;<token2>;<token3>
"""

import json
import logging
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

try:
    import streamlit as st
    HAS_STREAMLIT = True
except ImportError:
    HAS_STREAMLIT = False

# Native Logger Implementation
logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# MODULE 1 — EMISSION FACTOR MATRIX & ANOMALY AUDIT LAYER
# ─────────────────────────────────────────────────────────────────────────────

# Emission factors (kg CO₂e per unit). Source: IPCC / UK BEIS / US EPA.
EMISSION_FACTORS: dict[str, float] = {
    "gas_car_km":      0.121,
    "ev_car_km":       0.025,
    "transit_km":      0.045,
    "electricity_kwh": 0.385,
    "meat_meal":       2.500,
    "veggie_meal":     0.600,
}

# Healthy daily-use baselines — values above these trigger ANOMALY_WARNING.
ANOMALY_THRESHOLDS: dict[str, float] = {
    "gas_car":     500.0,   # km  — daily driving >500 km flagged
    "ev_car":      500.0,   # km  — same distance threshold
    "transit":     300.0,   # km  — public transit >300 km/day
    "electricity": 100.0,   # kWh — residential >100 kWh/day
    "meat_meal":     5.0,   # meals — >5 meat meals/day
    "veggie_meal":  10.0,   # meals — >10 veggie meals/day
}

VALID_CATEGORIES: set[str] = {"km", "kwh", "meal"}
VALID_TYPES: set[str] = {
    "gas_car", "ev_car", "transit",
    "electricity", "meat_meal", "veggie_meal",
}

FACTOR_KEY_MAP: dict[tuple[str, str], str] = {
    ("km",   "gas_car"):     "gas_car_km",
    ("km",   "ev_car"):      "ev_car_km",
    ("km",   "transit"):     "transit_km",
    ("kwh",  "electricity"): "electricity_kwh",
    ("meal", "meat_meal"):   "meat_meal",
    ("meal", "veggie_meal"): "veggie_meal",
}

# ── Ledger path (runtime file — gitignored) ──────────────────────────────────
LEDGER_PATH = Path(__file__).parent / "carbon_ledger.json"


# ─────────────────────────────────────────────────────────────────────────────
# MODULE 5 — LIVE GRID CARBON INTENSITY
# ─────────────────────────────────────────────────────────────────────────────

def fetch_live_electricity_factor() -> float:
    """
    Fetch real-time grid carbon intensity from the CO2Signal API.
    Converts g CO₂eq/kWh  →  kg CO₂e/kWh to match the emission matrix unit.

    Required env vars (set in .env / .env.template):
        CO2_SIGNAL_API_KEY    — your CO2Signal auth token
        ELECTRICITY_GRID_ZONE — ISO country/zone code  (default: 'IN')

    Args:
        None

    Returns:
        float: Live carbon intensity as a float (kg CO₂e/kWh), or the static
               fallback value EMISSION_FACTORS['electricity_kwh'] on any failure.

    Raises:
        None: All exceptions are caught and fallback is used.
    """
    try:
        import requests  # optional dependency
    except ImportError:
        logger.warning("[LIVE GRID] 'requests' not installed. Using static factor.")
        return EMISSION_FACTORS["electricity_kwh"]

    api_key = os.getenv("CO2_SIGNAL_API_KEY", "").strip()
    zone    = os.getenv("ELECTRICITY_GRID_ZONE", "IN").strip()

    if not api_key:
        # No key configured — silently use static value
        return EMISSION_FACTORS["electricity_kwh"]

    try:
        resp = requests.get(
            "https://api.co2signal.com/v1/latest",
            params  ={"countryCode": zone},
            headers ={"auth-token": api_key},
            timeout =5,
        )
        resp.raise_for_status()
        data = resp.json()
        # carbonIntensity is in g CO₂eq/kWh — convert to kg
        intensity_g = float(data["data"]["carbonIntensity"])
        live_factor = round(intensity_g / 1000.0, 6)
        logger.info(
            f"[LIVE GRID] Zone={zone}  intensity={intensity_g:.1f} gCO2/kWh "
            f"→ factor={live_factor} kg CO₂e/kWh"
        )
        return live_factor
    except Exception as exc:
        logger.warning(
            f"[LIVE GRID] API fetch failed ({exc}). Using static factor {EMISSION_FACTORS['electricity_kwh']}."
        )
        return EMISSION_FACTORS["electricity_kwh"]

# Apply caching selectively so unit tests run cleanly without Streamlit context
if HAS_STREAMLIT:
    fetch_live_electricity_factor = st.cache_data(ttl=3600)(fetch_live_electricity_factor)


def get_electricity_factor() -> float:
    """
    Return the best available electricity emission factor.
    Uses live API data if CO2_SIGNAL_API_KEY is set; otherwise returns
    the static EMISSION_FACTORS['electricity_kwh'] constant.

    Args:
        None

    Returns:
        float: The electricity carbon emission factor in kg CO₂e/kWh.

    Raises:
        None: Fallbacks ensure a float is always returned.
    """
    return fetch_live_electricity_factor()


class ValidationError(ValueError):
    """Raised when a token fails schema or value validation."""


# ─────────────────────────────────────────────────────────────────────────────
# VALIDATION HELPERS
# ─────────────────────────────────────────────────────────────────────────────

def validate_value(raw_val: str) -> float:
    """
    Safely cast raw string to a strictly positive float.

    Args:
        raw_val (str): The raw string extracted from the token.

    Returns:
        float: A valid strictly positive float.

    Raises:
        ValidationError: If the value is non-numeric, zero, or negative.
    """
    try:
        value = float(raw_val)
    except (ValueError, TypeError):
        raise ValidationError(
            f"Invalid value '{raw_val}': must be numeric (int or float)."
        )
    if value <= 0:
        raise ValidationError(
            f"Invalid value '{value}': must be strictly positive (> 0)."
        )
    return value


def validate_token(cat: str, sub_type: str, raw_val: str) -> tuple[str, str, float]:
    """
    Validate all three token fields and their cross-field compatibility.

    Args:
        cat (str): The category field string.
        sub_type (str): The sub-type field string.
        raw_val (str): The raw value field string.

    Returns:
        tuple[str, str, float]: Tuple (cat, sub_type, value) — all normalised and verified.

    Raises:
        ValidationError: On any invalid or incompatible field.
    """
    cat      = cat.strip().lower()
    sub_type = sub_type.strip().lower()

    if cat not in VALID_CATEGORIES:
        raise ValidationError(
            f"Unknown category '{cat}'. Valid: {sorted(VALID_CATEGORIES)}"
        )
    if sub_type not in VALID_TYPES:
        raise ValidationError(
            f"Unknown sub-type '{sub_type}'. Valid: {sorted(VALID_TYPES)}"
        )
    if (cat, sub_type) not in FACTOR_KEY_MAP:
        raise ValidationError(
            f"Incompatible combination CAT='{cat}' with TYPE='{sub_type}'."
        )

    value = validate_value(raw_val)
    return cat, sub_type, value


# ─────────────────────────────────────────────────────────────────────────────
# CARBON CALCULATOR
# ─────────────────────────────────────────────────────────────────────────────

def calculate_carbon(cat: str, sub_type: str, value: float) -> float:
    """
    Compute total carbon emission for one activity entry.

    Args:
        cat (str): Validated category string.
        sub_type (str): Validated sub-type string.
        value (float): Validated positive float metric.

    Returns:
        float: Carbon emission in kg CO₂e, rounded to 4 decimal places.

    Raises:
        KeyError: If the cat/sub_type combination is not in FACTOR_KEY_MAP.
    """
    factor_key = FACTOR_KEY_MAP[(cat, sub_type)]
    return round(value * EMISSION_FACTORS[factor_key], 4)


# ─────────────────────────────────────────────────────────────────────────────
# ANOMALY AUDIT LAYER
# ─────────────────────────────────────────────────────────────────────────────

def audit_anomaly(sub_type: str, value: float) -> str | None:
    """
    Compare a metric value against its healthy daily baseline.

    Args:
        sub_type (str): Validated sub-type string.
        value (float): The tracked value.

    Returns:
        str | None: "ANOMALY_WARNING" string if threshold exceeded, else None.

    Raises:
        None
    """
    threshold = ANOMALY_THRESHOLDS.get(sub_type)
    if threshold is not None and value > threshold:
        return "ANOMALY_WARNING"
    return None


# ─────────────────────────────────────────────────────────────────────────────
# MODULE 3 — MULTI-TOKEN PROMPT PARSER
# ─────────────────────────────────────────────────────────────────────────────

def parse_single_token(token_string: str) -> dict:
    """
    Parse one structured emission token (CAT=...|TYPE=...|VAL=...).

    Args:
        token_string (str): Raw token string.

    Returns:
        dict: Dictionary with keys: cat, sub_type, value, carbon_kg,
              factor_key, factor, anomaly_flag.

    Raises:
        ValidationError: On malformed or invalid token.
    """
    token_string = token_string.strip()
    if not token_string:
        raise ValidationError("Empty token string received.")

    parts = token_string.split("|")
    if len(parts) != 3:
        raise ValidationError(
            f"Malformed token '{token_string}': expected exactly 3 pipe-separated fields."
        )

    fields: dict[str, str] = {}
    for part in parts:
        if "=" not in part:
            raise ValidationError(
                f"Malformed field '{part}': missing '=' separator."
            )
        key, _, val = part.partition("=")
        fields[key.strip().upper()] = val.strip()

    missing = {"CAT", "TYPE", "VAL"} - fields.keys()
    if missing:
        raise ValidationError(f"Token missing required fields: {missing}")

    cat, sub_type, value = validate_token(
        fields["CAT"], fields["TYPE"], fields["VAL"]
    )
    carbon_kg  = calculate_carbon(cat, sub_type, value)
    factor_key = FACTOR_KEY_MAP[(cat, sub_type)]
    anomaly    = audit_anomaly(sub_type, value)

    return {
        "cat":         cat,
        "sub_type":    sub_type,
        "value":       value,
        "carbon_kg":   carbon_kg,
        "factor_key":  factor_key,
        "factor":      EMISSION_FACTORS[factor_key],
        "anomaly_flag": anomaly,
    }


def parse_token(token_string: str) -> dict:
    """
    Alias kept for backward-compatibility with v1 test suite.
    Delegates to parse_single_token.

    Args:
        token_string (str): Raw token string.

    Returns:
        dict: Parsed token dictionary.

    Raises:
        ValidationError: On malformed or invalid token.
    """
    return parse_single_token(token_string)


def parse_multi_token(raw_input: str) -> list[dict]:
    """
    Parse a semicolon-delimited string of emission tokens.

    Format: CAT=km|TYPE=gas_car|VAL=40;CAT=meal|TYPE=meat_meal|VAL=2

    Args:
        raw_input (str): The raw multi-token string.

    Returns:
        list[dict]: List of parsed result dicts. Individual token errors are caught
                    and returned inline as error-dicts rather than aborting the batch.

    Raises:
        ValidationError: If the input is entirely empty or only whitespace.
    """
    raw_input = raw_input.strip()
    if not raw_input:
        raise ValidationError("Empty multi-token input.")

    token_strings = [t.strip() for t in raw_input.split(";") if t.strip()]
    results: list[dict] = []

    for token_str in token_strings:
        try:
            results.append(parse_single_token(token_str))
        except ValidationError as exc:
            logger.error(f"[PARSE ERROR] Token '{token_str}': {exc}")
            results.append({"error": str(exc), "raw_token": token_str})

    return results


# ─────────────────────────────────────────────────────────────────────────────
# MODULE 2 — SESSION LEDGER MANAGER
# ─────────────────────────────────────────────────────────────────────────────

def _load_ledger() -> list[dict]:
    """
    Read and return the full ledger list from disk. Creates file if absent.

    Args:
        None

    Returns:
        list[dict]: List of all ledger entries.

    Raises:
        None: Exceptions are caught and it returns an empty list.
    """
    if not LEDGER_PATH.exists():
        _save_ledger([])
        return []
    try:
        with LEDGER_PATH.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
        if not isinstance(data, list):
            logger.warning("[LEDGER WARNING] Unexpected root type — resetting ledger.")
            return []
        return data
    except json.JSONDecodeError as exc:
        logger.error(f"[LEDGER ERROR] JSON decode failed: {exc} — resetting.")
        return []


def _save_ledger(entries: list[dict]) -> None:
    """
    Persist the entries list to disk atomically via a temp file.

    Args:
        entries (list[dict]): The list of entry dictionaries to save.

    Returns:
        None

    Raises:
        OSError: If writing to the temporary file or replacing the target file fails.
    """
    tmp_path = LEDGER_PATH.with_suffix(".tmp")
    try:
        with tmp_path.open("w", encoding="utf-8") as fh:
            json.dump(entries, fh, indent=2, ensure_ascii=False)
        tmp_path.replace(LEDGER_PATH)
    except OSError as exc:
        logger.error(f"[LEDGER ERROR] Write failed: {exc}")
        raise


def write_entry(
    parsed_result: dict,
    user_id: str = "anonymous",
) -> dict:
    """
    Persist a single parsed emission result to the JSON ledger.

    Args:
        parsed_result (dict): Output dict from parse_single_token().
        user_id (str, optional): Identifier for the session user. Defaults to "anonymous".

    Returns:
        dict: The full ledger entry that was written (including entry_id).

    Raises:
        OSError: If saving the ledger to disk fails.
    """
    entries = _load_ledger()

    entry: dict = {
        "entry_id":    str(uuid.uuid4()),
        "user_id":     user_id,
        "timestamp":   datetime.now(timezone.utc).isoformat(),
        "category":    parsed_result["cat"],
        "sub_type":    parsed_result["sub_type"],
        "metric":      parsed_result["value"],
        "calculated_co2": parsed_result["carbon_kg"],
        "anomaly_flag":   parsed_result.get("anomaly_flag"),
    }

    entries.append(entry)
    _save_ledger(entries)
    return entry


def get_user_history(user_id: str) -> list[dict]:
    """
    Retrieve all ledger entries for a given user_id.

    Args:
        user_id (str): Identifier for the session user.

    Returns:
        list[dict]: Filtered list of entry dicts, oldest first.

    Raises:
        None
    """
    return [e for e in _load_ledger() if e.get("user_id") == user_id]


def get_weekly_totals(user_id: str) -> dict[str, float]:
    """
    Aggregate a user's carbon output by ISO-week number.

    Args:
        user_id (str): Identifier for the session user.

    Returns:
        dict[str, float]: Dict mapping "YYYY-Www" → total kg CO₂e for that week.

    Raises:
        None
    """
    history = get_user_history(user_id)
    weekly: dict[str, float] = {}

    for entry in history:
        try:
            dt = datetime.fromisoformat(entry["timestamp"])
        except (ValueError, KeyError):
            continue
        week_key = f"{dt.isocalendar().year}-W{dt.isocalendar().week:02d}"
        weekly[week_key] = round(
            weekly.get(week_key, 0.0) + entry.get("calculated_co2", 0.0), 4
        )

    return weekly


def get_total_co2(user_id: str) -> float:
    """
    Return the cumulative lifetime CO₂e for a user (kg).

    Args:
        user_id (str): Identifier for the session user.

    Returns:
        float: The total accumulated carbon output.

    Raises:
        None
    """
    return round(
        sum(e.get("calculated_co2", 0.0) for e in get_user_history(user_id)), 4
    )


# ─────────────────────────────────────────────────────────────────────────────
# MODULE 4 — GRACEFUL FALLBACK SHELL (CLI)
# ─────────────────────────────────────────────────────────────────────────────

def _print_result(result: dict) -> None:
    """
    Pretty-print a single parsed emission result to stdout.

    Args:
        result (dict): The output dict from the parser.

    Returns:
        None

    Raises:
        None
    """
    if "error" in result:
        print(f"  ✘  Parse Error : {result['error']}")
        return
    flag = f"  ⚠  {result['anomaly_flag']}" if result.get("anomaly_flag") else ""
    print(f"  ✔  {result['sub_type'].replace('_', ' ').title():20s}"
          f"  {result['value']:>8.2f} {result['cat']:<4s}"
          f"  →  {result['carbon_kg']:>7.4f} kg CO₂e"
          f"{flag}")


def main() -> None:
    """
    Interactive multi-token CLI loop with graceful error handling.
    Reads semicolon-delimited token strings from stdin and persists results.

    Args:
        None

    Returns:
        None

    Raises:
        None: Exceptions are gracefully caught to prevent unhandled aborts.
    """
    logger.info("=" * 70)
    logger.info("  Carbon Footprint Awareness Platform — Engine v5.0")
    logger.info("=" * 70)
    logger.info("  Single : CAT=km|TYPE=gas_car|VAL=40")
    logger.info("  Multi  : CAT=km|TYPE=gas_car|VAL=40;CAT=meal|TYPE=meat_meal|VAL=2")
    logger.info("  Type 'history <user_id>' to view ledger totals.")
    logger.info("  Type 'quit' to exit.\n")

    current_user = "cli_user"

    while True:
        try:
            raw = input("Token > ").strip()
        except (EOFError, KeyboardInterrupt):
            logger.info("\nSession ended.")
            break

        if not raw:
            continue

        if raw.lower() in {"quit", "exit", "q"}:
            logger.info("Goodbye.")
            break

        # ── history command ───────────────────────────────────────────────────
        if raw.lower().startswith("history"):
            parts = raw.split()
            uid   = parts[1] if len(parts) > 1 else current_user
            try:
                totals = get_weekly_totals(uid)
                total  = get_total_co2(uid)
                logger.info(f"\n  User: {uid}")
                if totals:
                    for week, kg in sorted(totals.items()):
                        logger.info(f"    {week}  →  {kg:.4f} kg CO₂e")
                else:
                    logger.info("    No ledger entries found.")
                logger.info(f"  Lifetime total: {total:.4f} kg CO₂e\n")
            except Exception as exc:
                logger.error(f"[HISTORY ERROR] {exc}")
            continue

        # ── token parsing ─────────────────────────────────────────────────────
        try:
            results = parse_multi_token(raw)
            print()
            for r in results:
                _print_result(r)
                if "error" not in r:
                    try:
                        write_entry(r, user_id=current_user)
                    except Exception as exc:
                        logger.error(f"[LEDGER WRITE ERROR] {exc}")
            batch_co2 = sum(
                r.get("carbon_kg", 0.0) for r in results if "error" not in r
            )
            logger.info(f"\n  Batch Total : {batch_co2:.4f} kg CO₂e\n")

        except ValidationError as exc:
            logger.error(f"[VALIDATION ERROR] {exc}")
        except Exception as exc:
            logger.error(f"[FATAL ERROR] Unexpected: {exc}")


if __name__ == "__main__":
    main()
