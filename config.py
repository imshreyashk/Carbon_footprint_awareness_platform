"""
config.py — Centralized configuration for Carbon Footprint Awareness Platform.
"""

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
