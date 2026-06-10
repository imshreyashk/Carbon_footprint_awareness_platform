"""
app.py — Carbon Footprint Awareness Platform
Core Engine: Parses structured emission tokens, validates inputs,
and computes carbon output using a local emission factor matrix.

Token Format:  CAT=[category]|TYPE=[sub_type]|VAL=[metric]
"""

# ─────────────────────────────────────────────────────────────────────────────
# EMISSION FACTOR MATRIX  (kg CO₂e per unit)
# Source: IPCC / UK BEIS / EPA publicly available averages
# ─────────────────────────────────────────────────────────────────────────────
EMISSION_FACTORS: dict[str, float] = {
    "gas_car_km":   0.121,   # kg CO₂e per km — petrol/gasoline vehicle
    "ev_car_km":    0.025,   # kg CO₂e per km — battery electric vehicle
    "transit_km":   0.045,   # kg CO₂e per km — public transit (bus/rail avg)
    "electricity_kwh": 0.385,# kg CO₂e per kWh — average grid electricity
    "meat_meal":    2.500,   # kg CO₂e per meal — meat-based meal
    "veggie_meal":  0.600,   # kg CO₂e per meal — plant-based meal
}

# Valid token options — used for validation
VALID_CATEGORIES: set[str] = {"km", "kwh", "meal"}
VALID_TYPES: set[str]       = {
    "gas_car", "ev_car", "transit",
    "electricity", "meat_meal", "veggie_meal",
}

# Maps CAT+TYPE → emission factor key
FACTOR_KEY_MAP: dict[tuple[str, str], str] = {
    ("km",   "gas_car"):     "gas_car_km",
    ("km",   "ev_car"):      "ev_car_km",
    ("km",   "transit"):     "transit_km",
    ("kwh",  "electricity"): "electricity_kwh",
    ("meal", "meat_meal"):   "meat_meal",
    ("meal", "veggie_meal"): "veggie_meal",
}


# ─────────────────────────────────────────────────────────────────────────────
# INPUT VALIDATION
# ─────────────────────────────────────────────────────────────────────────────
class ValidationError(ValueError):
    """Raised when a token fails validation checks."""


def validate_value(raw_val: str) -> float:
    """
    Safely cast a raw string metric to a positive float.

    Args:
        raw_val: The raw string extracted from the token (e.g. '45').

    Returns:
        A valid positive float.

    Raises:
        ValidationError: If the value is non-numeric or negative/zero.
    """
    try:
        value = float(raw_val)
    except (ValueError, TypeError):
        raise ValidationError(
            f"Invalid value '{raw_val}': must be a numeric (int or float)."
        )
    if value <= 0:
        raise ValidationError(
            f"Invalid value '{value}': must be a positive number greater than zero."
        )
    return value


def validate_token(cat: str, sub_type: str, raw_val: str) -> tuple[str, str, float]:
    """
    Full token validation: checks category, sub_type, value, and compatibility.

    Args:
        cat:     The CAT field string (e.g. 'km').
        sub_type: The TYPE field string (e.g. 'gas_car').
        raw_val: The VAL field string (e.g. '45').

    Returns:
        Tuple of (cat, sub_type, validated_float_value).

    Raises:
        ValidationError: On any invalid field.
    """
    cat      = cat.strip().lower()
    sub_type = sub_type.strip().lower()

    if cat not in VALID_CATEGORIES:
        raise ValidationError(
            f"Unknown category '{cat}'. Valid options: {sorted(VALID_CATEGORIES)}"
        )
    if sub_type not in VALID_TYPES:
        raise ValidationError(
            f"Unknown sub-type '{sub_type}'. Valid options: {sorted(VALID_TYPES)}"
        )
    if (cat, sub_type) not in FACTOR_KEY_MAP:
        raise ValidationError(
            f"Incompatible combination: CAT='{cat}' with TYPE='{sub_type}'."
        )

    value = validate_value(raw_val)
    return cat, sub_type, value


# ─────────────────────────────────────────────────────────────────────────────
# CARBON CALCULATOR
# ─────────────────────────────────────────────────────────────────────────────
def calculate_carbon(cat: str, sub_type: str, value: float) -> float:
    """
    Compute total carbon output for a single activity.

    Args:
        cat:      Validated category string.
        sub_type: Validated sub-type string.
        value:    Validated positive float metric.

    Returns:
        Carbon emission in kg CO₂e (rounded to 4 decimal places).
    """
    factor_key = FACTOR_KEY_MAP[(cat, sub_type)]
    factor     = EMISSION_FACTORS[factor_key]
    return round(value * factor, 4)


# ─────────────────────────────────────────────────────────────────────────────
# TOKEN PARSER
# ─────────────────────────────────────────────────────────────────────────────
def parse_token(token_string: str) -> dict:
    """
    Parse a structured emission token string into its component fields.

    Expected format: CAT=[category]|TYPE=[sub_type]|VAL=[metric]

    Args:
        token_string: Raw token string from the extraction engine.

    Returns:
        Dictionary with keys: cat, sub_type, value, carbon_kg, factor_key.

    Raises:
        ValidationError: If the token is malformed or fields are invalid.
    """
    token_string = token_string.strip()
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

    required = {"CAT", "TYPE", "VAL"}
    missing  = required - fields.keys()
    if missing:
        raise ValidationError(
            f"Token missing required fields: {missing}"
        )

    cat, sub_type, value = validate_token(
        fields["CAT"], fields["TYPE"], fields["VAL"]
    )
    carbon_kg  = calculate_carbon(cat, sub_type, value)
    factor_key = FACTOR_KEY_MAP[(cat, sub_type)]

    return {
        "cat":        cat,
        "sub_type":   sub_type,
        "value":      value,
        "carbon_kg":  carbon_kg,
        "factor_key": factor_key,
        "factor":     EMISSION_FACTORS[factor_key],
    }


# ─────────────────────────────────────────────────────────────────────────────
# CLI EXECUTION BLOCK
# ─────────────────────────────────────────────────────────────────────────────
def main() -> None:
    """
    Interactive CLI loop. Reads structured tokens from stdin and prints
    carbon results. Type 'quit' or 'exit' to stop.
    """
    print("=" * 60)
    print("  Carbon Footprint Awareness Platform — Core Engine v1.0")
    print("=" * 60)
    print("  Token format: CAT=[category]|TYPE=[sub_type]|VAL=[value]")
    print("  Type 'quit' to exit.\n")

    while True:
        try:
            raw_input = input("Enter token > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nSession ended.")
            break

        if raw_input.lower() in {"quit", "exit", "q"}:
            print("Goodbye.")
            break
        if not raw_input:
            continue

        try:
            result = parse_token(raw_input)
            print(f"\n  ✔  Activity   : {result['sub_type'].replace('_', ' ').title()}")
            print(f"     Quantity   : {result['value']} {result['cat']}")
            print(f"     EF         : {result['factor']} kg CO₂e / {result['cat']}")
            print(f"     Carbon Out : {result['carbon_kg']} kg CO₂e\n")
        except ValidationError as err:
            print(f"\n  ✘  Validation Error: {err}\n")
        except Exception as err:
            print(f"\n  ✘  Unexpected Error: {err}\n")


if __name__ == "__main__":
    main()
