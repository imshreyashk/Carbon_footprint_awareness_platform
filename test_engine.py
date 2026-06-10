"""
test_engine.py — Carbon Footprint Awareness Platform
Unit Test Suite for app.py

Tests cover:
  - Input validation (valid values, negatives, zero, non-numeric)
  - Token parsing (well-formed, malformed, missing fields)
  - Category / sub-type compatibility matrix
  - Arithmetic accuracy against known emission factors
  - Edge cases (float inputs, whitespace tolerance)

Run with:  python -m unittest test_engine.py -v
"""

import unittest
from app import (
    validate_value,
    validate_token,
    calculate_carbon,
    parse_token,
    EMISSION_FACTORS,
    ValidationError,
)


# ─────────────────────────────────────────────────────────────────────────────
# 1. VALUE VALIDATION TESTS
# ─────────────────────────────────────────────────────────────────────────────
class TestValidateValue(unittest.TestCase):

    def test_valid_integer_string(self):
        """Integer string returns correct float."""
        self.assertEqual(validate_value("45"), 45.0)

    def test_valid_float_string(self):
        """Float string returns correct float."""
        self.assertAlmostEqual(validate_value("12.75"), 12.75)

    def test_valid_small_positive(self):
        """Very small positive float is accepted."""
        self.assertAlmostEqual(validate_value("0.001"), 0.001)

    def test_negative_value_rejected(self):
        """Negative values must raise ValidationError."""
        with self.assertRaises(ValidationError):
            validate_value("-10")

    def test_zero_value_rejected(self):
        """Zero must raise ValidationError."""
        with self.assertRaises(ValidationError):
            validate_value("0")

    def test_non_numeric_string_rejected(self):
        """Non-numeric strings must raise ValidationError."""
        with self.assertRaises(ValidationError):
            validate_value("abc")

    def test_empty_string_rejected(self):
        """Empty string must raise ValidationError."""
        with self.assertRaises(ValidationError):
            validate_value("")

    def test_none_rejected(self):
        """None must raise ValidationError."""
        with self.assertRaises(ValidationError):
            validate_value(None)


# ─────────────────────────────────────────────────────────────────────────────
# 2. TOKEN FIELD VALIDATION TESTS
# ─────────────────────────────────────────────────────────────────────────────
class TestValidateToken(unittest.TestCase):

    def test_valid_km_gas_car(self):
        cat, sub, val = validate_token("km", "gas_car", "30")
        self.assertEqual(cat, "km")
        self.assertEqual(sub, "gas_car")
        self.assertEqual(val, 30.0)

    def test_valid_kwh_electricity(self):
        cat, sub, val = validate_token("kwh", "electricity", "8.5")
        self.assertEqual(cat, "kwh")
        self.assertEqual(sub, "electricity")
        self.assertAlmostEqual(val, 8.5)

    def test_valid_meal_veggie(self):
        cat, sub, val = validate_token("meal", "veggie_meal", "1")
        self.assertEqual(cat, "meal")
        self.assertEqual(sub, "veggie_meal")
        self.assertEqual(val, 1.0)

    def test_case_insensitive_fields(self):
        """Validation should be case-insensitive for CAT and TYPE."""
        cat, sub, val = validate_token("KM", "GAS_CAR", "20")
        self.assertEqual(cat, "km")
        self.assertEqual(sub, "gas_car")

    def test_invalid_category(self):
        """Unknown category must raise ValidationError."""
        with self.assertRaises(ValidationError):
            validate_token("miles", "gas_car", "30")

    def test_invalid_subtype(self):
        """Unknown sub-type must raise ValidationError."""
        with self.assertRaises(ValidationError):
            validate_token("km", "horse_cart", "10")

    def test_incompatible_cat_type(self):
        """Incompatible CAT+TYPE combo must raise ValidationError."""
        with self.assertRaises(ValidationError):
            validate_token("kwh", "gas_car", "50")

    def test_incompatible_meal_km(self):
        """meal + gas_car must raise ValidationError."""
        with self.assertRaises(ValidationError):
            validate_token("meal", "gas_car", "1")


# ─────────────────────────────────────────────────────────────────────────────
# 3. ARITHMETIC ACCURACY TESTS
# ─────────────────────────────────────────────────────────────────────────────
class TestCalculateCarbon(unittest.TestCase):

    def test_gas_car_emission(self):
        """45 km gas car → 45 × 0.121 = 5.445 kg CO₂e"""
        result = calculate_carbon("km", "gas_car", 45.0)
        self.assertAlmostEqual(result, 5.445, places=4)

    def test_ev_car_emission(self):
        """15 km EV → 15 × 0.025 = 0.375 kg CO₂e"""
        result = calculate_carbon("km", "ev_car", 15.0)
        self.assertAlmostEqual(result, 0.375, places=4)

    def test_transit_emission(self):
        """30 km transit → 30 × 0.045 = 1.35 kg CO₂e"""
        result = calculate_carbon("km", "transit", 30.0)
        self.assertAlmostEqual(result, 1.35, places=4)

    def test_electricity_emission(self):
        """10 kWh electricity → 10 × 0.385 = 3.85 kg CO₂e"""
        result = calculate_carbon("kwh", "electricity", 10.0)
        self.assertAlmostEqual(result, 3.85, places=4)

    def test_meat_meal_emission(self):
        """1 meat meal → 1 × 2.5 = 2.5 kg CO₂e"""
        result = calculate_carbon("meal", "meat_meal", 1.0)
        self.assertAlmostEqual(result, 2.5, places=4)

    def test_veggie_meal_emission(self):
        """1 veggie meal → 1 × 0.6 = 0.6 kg CO₂e"""
        result = calculate_carbon("meal", "veggie_meal", 1.0)
        self.assertAlmostEqual(result, 0.6, places=4)

    def test_fractional_value(self):
        """2.5 meat meals → 2.5 × 2.5 = 6.25 kg CO₂e"""
        result = calculate_carbon("meal", "meat_meal", 2.5)
        self.assertAlmostEqual(result, 6.25, places=4)

    def test_emission_factors_unchanged(self):
        """Emission factor matrix must match specification exactly."""
        self.assertEqual(EMISSION_FACTORS["gas_car_km"],    0.121)
        self.assertEqual(EMISSION_FACTORS["ev_car_km"],     0.025)
        self.assertEqual(EMISSION_FACTORS["transit_km"],    0.045)
        self.assertEqual(EMISSION_FACTORS["electricity_kwh"], 0.385)
        self.assertEqual(EMISSION_FACTORS["meat_meal"],     2.5)
        self.assertEqual(EMISSION_FACTORS["veggie_meal"],   0.6)


# ─────────────────────────────────────────────────────────────────────────────
# 4. END-TO-END TOKEN PARSER TESTS
# ─────────────────────────────────────────────────────────────────────────────
class TestParseToken(unittest.TestCase):

    def test_parse_gas_car(self):
        """Full parse: gas car 45 km."""
        result = parse_token("CAT=km|TYPE=gas_car|VAL=45")
        self.assertEqual(result["cat"],       "km")
        self.assertEqual(result["sub_type"],  "gas_car")
        self.assertEqual(result["value"],     45.0)
        self.assertAlmostEqual(result["carbon_kg"], 5.445, places=4)

    def test_parse_ev_car(self):
        """Full parse: EV car 15 km."""
        result = parse_token("CAT=km|TYPE=ev_car|VAL=15")
        self.assertAlmostEqual(result["carbon_kg"], 0.375, places=4)

    def test_parse_veggie_meal(self):
        """Full parse: vegetarian meal."""
        result = parse_token("CAT=meal|TYPE=veggie_meal|VAL=1")
        self.assertAlmostEqual(result["carbon_kg"], 0.6, places=4)

    def test_parse_electricity(self):
        """Full parse: electricity usage."""
        result = parse_token("CAT=kwh|TYPE=electricity|VAL=10")
        self.assertAlmostEqual(result["carbon_kg"], 3.85, places=4)

    def test_parse_with_whitespace(self):
        """Token with surrounding whitespace should parse correctly."""
        result = parse_token("  CAT=km|TYPE=transit|VAL=20  ")
        self.assertAlmostEqual(result["carbon_kg"], 0.9, places=4)

    def test_malformed_missing_pipe(self):
        """Token without pipe separators must raise ValidationError."""
        with self.assertRaises(ValidationError):
            parse_token("CAT=km TYPE=gas_car VAL=30")

    def test_malformed_missing_field(self):
        """Token missing VAL field must raise ValidationError."""
        with self.assertRaises(ValidationError):
            parse_token("CAT=km|TYPE=gas_car")

    def test_malformed_no_equals(self):
        """Token with missing '=' must raise ValidationError."""
        with self.assertRaises(ValidationError):
            parse_token("km|gas_car|30")

    def test_malformed_negative_val(self):
        """Token with negative VAL must raise ValidationError."""
        with self.assertRaises(ValidationError):
            parse_token("CAT=km|TYPE=gas_car|VAL=-5")

    def test_malformed_alpha_val(self):
        """Token with alphabetic VAL must raise ValidationError."""
        with self.assertRaises(ValidationError):
            parse_token("CAT=km|TYPE=gas_car|VAL=fast")

    def test_result_has_all_keys(self):
        """Parsed result dict must contain all expected keys."""
        result = parse_token("CAT=km|TYPE=gas_car|VAL=10")
        for key in ("cat", "sub_type", "value", "carbon_kg", "factor_key", "factor"):
            self.assertIn(key, result)


# ─────────────────────────────────────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    unittest.main(verbosity=2)
