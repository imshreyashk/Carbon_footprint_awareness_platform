"""
test_engine.py — Carbon Footprint Awareness Platform  v3.0
Unit Test Suite

Coverage:
  TestValidateValue       — numeric casting, negatives, zeros, edge cases
  TestValidateToken       — field validation, case-insensitivity, compatibility
  TestCalculateCarbon     — arithmetic accuracy against all 6 emission factors
  TestAnomalyAudit        — below-threshold pass, above-threshold ANOMALY_WARNING
  TestParseSingleToken    — well-formed tokens, malformed, missing fields
  TestParseMultiToken     — semicolon batches, partial errors, single token
  TestLedgerManager       — JSON read/write, history queries, weekly totals
  TestGracefulFallbacks   — blank/None/corrupt inputs never raise unhandled errors
  TestUIIntegration       — verifies ui.py engine contract (no Streamlit runtime)
  TestLiveElectricity     — fetch_live_electricity_factor fallback behaviour
  TestPerformanceBenchmark— microsecond execution timer for batch processing

Run: python -m unittest test_engine.py -v
"""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import app
import config
from app import (
    ValidationError,
    audit_anomaly,
    calculate_carbon,
    get_total_co2,
    get_user_history,
    get_weekly_totals,
    parse_multi_token,
    parse_single_token,
    parse_token,
    validate_token,
    validate_value,
    write_entry,
    _load_ledger,
    _save_ledger,
)


# ─────────────────────────────────────────────────────────────────────────────
# HELPER — Temporary ledger file for I/O tests
# ─────────────────────────────────────────────────────────────────────────────
class LedgerTestCase(unittest.TestCase):
    """Base class that redirects LEDGER_PATH to a temp file for each test."""

    def setUp(self):
        self._tmp = tempfile.NamedTemporaryFile(
            suffix=".json", delete=False, mode="w", encoding="utf-8"
        )
        self._tmp.write("[]")
        self._tmp.close()
        self._orig_path = app.LEDGER_PATH
        app.LEDGER_PATH = Path(self._tmp.name)
        
        # Mock threading to execute synchronously
        self.original_thread_start = __import__("threading").Thread.start
        def mock_start(thread_self):
            thread_self._target(*thread_self._args, **thread_self._kwargs)
        self.thread_patch = patch("threading.Thread.start", mock_start)
        self.thread_patch.start()

    def tearDown(self):
        self.thread_patch.stop()
        app.LEDGER_PATH = self._orig_path
        try:
            os.unlink(self._tmp.name)
        except FileNotFoundError:
            pass


# ─────────────────────────────────────────────────────────────────────────────
# 1. VALUE VALIDATION
# ─────────────────────────────────────────────────────────────────────────────
class TestValidateValue(unittest.TestCase):

    def test_valid_integer_string(self):
        self.assertEqual(validate_value("45"), 45.0)

    def test_valid_float_string(self):
        self.assertAlmostEqual(validate_value("12.75"), 12.75)

    def test_valid_small_positive(self):
        self.assertAlmostEqual(validate_value("0.001"), 0.001)

    def test_negative_rejected(self):
        with self.assertRaises(ValidationError):
            validate_value("-10")

    def test_zero_rejected(self):
        with self.assertRaises(ValidationError):
            validate_value("0")

    def test_non_numeric_rejected(self):
        with self.assertRaises(ValidationError):
            validate_value("abc")

    def test_empty_string_rejected(self):
        with self.assertRaises(ValidationError):
            validate_value("")

    def test_none_rejected(self):
        with self.assertRaises(ValidationError):
            validate_value(None)

    def test_whitespace_only_rejected(self):
        with self.assertRaises(ValidationError):
            validate_value("   ")


# ─────────────────────────────────────────────────────────────────────────────
# 2. TOKEN FIELD VALIDATION
# ─────────────────────────────────────────────────────────────────────────────
class TestValidateToken(unittest.TestCase):

    def test_valid_km_gas_car(self):
        cat, sub, val = validate_token("km", "gas_car", "30")
        self.assertEqual(cat, "km")
        self.assertEqual(sub, "gas_car")
        self.assertEqual(val, 30.0)

    def test_valid_kwh_electricity(self):
        cat, sub, val = validate_token("kwh", "electricity", "8.5")
        self.assertAlmostEqual(val, 8.5)

    def test_valid_meal_veggie(self):
        cat, sub, val = validate_token("meal", "veggie_meal", "1")
        self.assertEqual(val, 1.0)

    def test_case_insensitive(self):
        cat, sub, val = validate_token("KM", "GAS_CAR", "20")
        self.assertEqual(cat, "km")
        self.assertEqual(sub, "gas_car")

    def test_invalid_category(self):
        with self.assertRaises(ValidationError):
            validate_token("miles", "gas_car", "30")

    def test_invalid_subtype(self):
        with self.assertRaises(ValidationError):
            validate_token("km", "horse_cart", "10")

    def test_incompatible_kwh_gas(self):
        with self.assertRaises(ValidationError):
            validate_token("kwh", "gas_car", "50")

    def test_incompatible_meal_km(self):
        with self.assertRaises(ValidationError):
            validate_token("meal", "gas_car", "1")

    def test_incompatible_km_electricity(self):
        with self.assertRaises(ValidationError):
            validate_token("km", "electricity", "10")


# ─────────────────────────────────────────────────────────────────────────────
# 3. ARITHMETIC ACCURACY
# ─────────────────────────────────────────────────────────────────────────────
class TestCalculateCarbon(unittest.TestCase):

    def test_gas_car(self):
        self.assertAlmostEqual(calculate_carbon("km", "gas_car", 45.0), 5.445, places=4)

    def test_ev_car(self):
        self.assertAlmostEqual(calculate_carbon("km", "ev_car", 15.0), 0.375, places=4)

    def test_transit(self):
        self.assertAlmostEqual(calculate_carbon("km", "transit", 30.0), 1.35, places=4)

    def test_electricity(self):
        self.assertAlmostEqual(calculate_carbon("kwh", "electricity", 10.0), 3.85, places=4)

    def test_meat_meal(self):
        self.assertAlmostEqual(calculate_carbon("meal", "meat_meal", 1.0), 2.5, places=4)

    def test_veggie_meal(self):
        self.assertAlmostEqual(calculate_carbon("meal", "veggie_meal", 1.0), 0.6, places=4)

    def test_fractional_quantity(self):
        self.assertAlmostEqual(calculate_carbon("meal", "meat_meal", 2.5), 6.25, places=4)

    def test_emission_factors_spec(self):
        """Emission factor matrix must exactly match the specification."""
        self.assertEqual(config.EMISSION_FACTORS["gas_car_km"],      0.121)
        self.assertEqual(config.EMISSION_FACTORS["ev_car_km"],       0.025)
        self.assertEqual(config.EMISSION_FACTORS["transit_km"],      0.045)
        self.assertEqual(config.EMISSION_FACTORS["electricity_kwh"], 0.385)
        self.assertEqual(config.EMISSION_FACTORS["meat_meal"],       2.5)
        self.assertEqual(config.EMISSION_FACTORS["veggie_meal"],     0.6)


# ─────────────────────────────────────────────────────────────────────────────
# 4. ANOMALY AUDIT LAYER
# ─────────────────────────────────────────────────────────────────────────────
class TestAnomalyAudit(unittest.TestCase):

    # ── below threshold — no warning ─────────────────────────────────────────
    def test_gas_car_normal(self):
        self.assertIsNone(audit_anomaly("gas_car", 100.0))

    def test_ev_car_normal(self):
        self.assertIsNone(audit_anomaly("ev_car", 499.9))

    def test_electricity_normal(self):
        self.assertIsNone(audit_anomaly("electricity", 50.0))

    def test_meat_meal_normal(self):
        self.assertIsNone(audit_anomaly("meat_meal", 4.0))

    def test_veggie_meal_normal(self):
        self.assertIsNone(audit_anomaly("veggie_meal", 5.0))

    def test_transit_normal(self):
        self.assertIsNone(audit_anomaly("transit", 299.9))

    # ── above threshold — ANOMALY_WARNING ────────────────────────────────────
    def test_gas_car_anomaly(self):
        self.assertEqual(audit_anomaly("gas_car", 501.0), "ANOMALY_WARNING")

    def test_ev_car_anomaly(self):
        self.assertEqual(audit_anomaly("ev_car", 600.0), "ANOMALY_WARNING")

    def test_electricity_anomaly(self):
        self.assertEqual(audit_anomaly("electricity", 101.0), "ANOMALY_WARNING")

    def test_meat_meal_anomaly(self):
        self.assertEqual(audit_anomaly("meat_meal", 6.0), "ANOMALY_WARNING")

    def test_veggie_meal_anomaly(self):
        self.assertEqual(audit_anomaly("veggie_meal", 11.0), "ANOMALY_WARNING")

    def test_transit_anomaly(self):
        self.assertEqual(audit_anomaly("transit", 300.1), "ANOMALY_WARNING")

    def test_exact_threshold_no_warning(self):
        """Exactly at threshold → no anomaly (threshold is strictly exceeded)."""
        self.assertIsNone(audit_anomaly("gas_car", 500.0))

    def test_unknown_subtype_no_crash(self):
        """Unknown sub-type has no threshold — should return None, not crash."""
        self.assertIsNone(audit_anomaly("unknown_type", 9999.0))


# ─────────────────────────────────────────────────────────────────────────────
# 5. SINGLE-TOKEN PARSER
# ─────────────────────────────────────────────────────────────────────────────
class TestParseSingleToken(unittest.TestCase):

    def test_gas_car_token(self):
        r = parse_single_token("CAT=km|TYPE=gas_car|VAL=45")
        self.assertAlmostEqual(r["carbon_kg"], 5.445, places=4)
        self.assertIsNone(r["anomaly_flag"])

    def test_ev_car_token(self):
        r = parse_single_token("CAT=km|TYPE=ev_car|VAL=15")
        self.assertAlmostEqual(r["carbon_kg"], 0.375, places=4)

    def test_veggie_meal_token(self):
        r = parse_single_token("CAT=meal|TYPE=veggie_meal|VAL=1")
        self.assertAlmostEqual(r["carbon_kg"], 0.6, places=4)

    def test_electricity_token(self):
        r = parse_single_token("CAT=kwh|TYPE=electricity|VAL=10")
        self.assertAlmostEqual(r["carbon_kg"], 3.85, places=4)

    def test_whitespace_tolerant(self):
        r = parse_single_token("  CAT=km|TYPE=transit|VAL=20  ")
        self.assertAlmostEqual(r["carbon_kg"], 0.9, places=4)

    def test_anomaly_flag_set_on_high_km(self):
        r = parse_single_token("CAT=km|TYPE=gas_car|VAL=600")
        self.assertEqual(r["anomaly_flag"], "ANOMALY_WARNING")

    def test_anomaly_flag_set_on_many_meat_meals(self):
        r = parse_single_token("CAT=meal|TYPE=meat_meal|VAL=6")
        self.assertEqual(r["anomaly_flag"], "ANOMALY_WARNING")

    def test_anomaly_flag_none_for_normal(self):
        r = parse_single_token("CAT=meal|TYPE=meat_meal|VAL=2")
        self.assertIsNone(r["anomaly_flag"])

    def test_missing_pipe_raises(self):
        with self.assertRaises(ValidationError):
            parse_single_token("CAT=km TYPE=gas_car VAL=30")

    def test_missing_val_field_raises(self):
        with self.assertRaises(ValidationError):
            parse_single_token("CAT=km|TYPE=gas_car")

    def test_no_equals_sign_raises(self):
        with self.assertRaises(ValidationError):
            parse_single_token("km|gas_car|30")

    def test_negative_val_raises(self):
        with self.assertRaises(ValidationError):
            parse_single_token("CAT=km|TYPE=gas_car|VAL=-5")

    def test_alpha_val_raises(self):
        with self.assertRaises(ValidationError):
            parse_single_token("CAT=km|TYPE=gas_car|VAL=fast")

    def test_empty_string_raises(self):
        with self.assertRaises(ValidationError):
            parse_single_token("")

    def test_result_keys_complete(self):
        r = parse_single_token("CAT=km|TYPE=gas_car|VAL=10")
        for k in ("cat", "sub_type", "value", "carbon_kg",
                  "factor_key", "factor", "anomaly_flag"):
            self.assertIn(k, r)

    def test_parse_token_alias(self):
        """parse_token() must behave identically to parse_single_token()."""
        r1 = parse_single_token("CAT=km|TYPE=ev_car|VAL=20")
        r2 = parse_token("CAT=km|TYPE=ev_car|VAL=20")
        self.assertEqual(r1["carbon_kg"], r2["carbon_kg"])


# ─────────────────────────────────────────────────────────────────────────────
# 6. MULTI-TOKEN PARSER
# ─────────────────────────────────────────────────────────────────────────────
class TestParseMultiToken(unittest.TestCase):

    def test_single_via_multi(self):
        """A single token without semicolons works through parse_multi_token."""
        results = parse_multi_token("CAT=km|TYPE=gas_car|VAL=40")
        self.assertEqual(len(results), 1)
        self.assertAlmostEqual(results[0]["carbon_kg"], 4.84, places=4)

    def test_two_token_batch(self):
        raw = "CAT=km|TYPE=gas_car|VAL=40;CAT=meal|TYPE=meat_meal|VAL=2"
        results = parse_multi_token(raw)
        self.assertEqual(len(results), 2)
        self.assertAlmostEqual(results[0]["carbon_kg"], 4.84,  places=4)
        self.assertAlmostEqual(results[1]["carbon_kg"], 5.0,   places=4)

    def test_three_token_batch(self):
        raw = (
            "CAT=km|TYPE=ev_car|VAL=15;"
            "CAT=kwh|TYPE=electricity|VAL=10;"
            "CAT=meal|TYPE=veggie_meal|VAL=1"
        )
        results = parse_multi_token(raw)
        self.assertEqual(len(results), 3)
        self.assertAlmostEqual(results[0]["carbon_kg"], 0.375, places=4)
        self.assertAlmostEqual(results[1]["carbon_kg"], 3.85,  places=4)
        self.assertAlmostEqual(results[2]["carbon_kg"], 0.6,   places=4)

    def test_partial_error_does_not_abort(self):
        """A bad token in a batch should produce an error-dict, not abort."""
        raw = "CAT=km|TYPE=gas_car|VAL=10;BADTOKEN;CAT=meal|TYPE=veggie_meal|VAL=1"
        results = parse_multi_token(raw)
        self.assertEqual(len(results), 3)
        self.assertIn("carbon_kg", results[0])  # good
        self.assertIn("error",     results[1])  # bad
        self.assertIn("carbon_kg", results[2])  # good

    def test_anomaly_propagates_in_batch(self):
        """High-value tokens in a batch correctly carry anomaly flag."""
        raw = "CAT=km|TYPE=gas_car|VAL=600;CAT=meal|TYPE=meat_meal|VAL=1"
        results = parse_multi_token(raw)
        self.assertEqual(results[0]["anomaly_flag"], "ANOMALY_WARNING")
        self.assertIsNone(results[1]["anomaly_flag"])

    def test_empty_input_raises(self):
        with self.assertRaises(ValidationError):
            parse_multi_token("")

    def test_whitespace_only_raises(self):
        with self.assertRaises(ValidationError):
            parse_multi_token("   ")

    def test_batch_total_carbon(self):
        raw = "CAT=km|TYPE=gas_car|VAL=10;CAT=meal|TYPE=meat_meal|VAL=1"
        results = parse_multi_token(raw)
        total = sum(r.get("carbon_kg", 0.0) for r in results if "error" not in r)
        # 10*0.121 + 1*2.5 = 1.21 + 2.5 = 3.71
        self.assertAlmostEqual(total, 3.71, places=4)


# ─────────────────────────────────────────────────────────────────────────────
# 7. LEDGER MANAGER — File I/O Safety
# ─────────────────────────────────────────────────────────────────────────────
class TestLedgerManager(LedgerTestCase):

    def _make_result(self, sub_type="gas_car", cat="km", value=10.0,
                     carbon_kg=1.21, anomaly=None):
        return {
            "cat":          cat,
            "sub_type":     sub_type,
            "value":        value,
            "carbon_kg":    carbon_kg,
            "factor_key":   "gas_car_km",
            "factor":       0.121,
            "anomaly_flag": anomaly,
        }

    def test_write_creates_entry(self):
        result = self._make_result()
        entry  = write_entry(result, user_id="u1")
        self.assertIn("entry_id",       entry)
        self.assertIn("timestamp",      entry)
        self.assertEqual(entry["user_id"],        "u1")
        self.assertEqual(entry["sub_type"],       "gas_car")
        self.assertAlmostEqual(entry["calculated_co2"], 1.21, places=4)

    def test_multiple_writes_accumulate(self):
        for _ in range(3):
            write_entry(self._make_result(), user_id="u2")
        self.assertEqual(len(get_user_history("u2")), 3)

    def test_data_persists_across_loads(self):
        write_entry(self._make_result(carbon_kg=2.5), user_id="persist_test")
        # re-read from disk
        reloaded = _load_ledger()
        user_entries = [e for e in reloaded if e["user_id"] == "persist_test"]
        self.assertEqual(len(user_entries), 1)
        self.assertAlmostEqual(user_entries[0]["calculated_co2"], 2.5, places=4)

    def test_user_isolation(self):
        write_entry(self._make_result(), user_id="alice")
        write_entry(self._make_result(), user_id="bob")
        self.assertEqual(len(get_user_history("alice")), 1)
        self.assertEqual(len(get_user_history("bob")),   1)

    def test_total_co2_accumulates(self):
        write_entry(self._make_result(carbon_kg=1.0), user_id="total_test")
        write_entry(self._make_result(carbon_kg=2.0), user_id="total_test")
        self.assertAlmostEqual(get_total_co2("total_test"), 3.0, places=4)

    def test_weekly_totals_structure(self):
        write_entry(self._make_result(carbon_kg=1.5), user_id="weekly_test")
        totals = get_weekly_totals("weekly_test")
        self.assertIsInstance(totals, dict)
        self.assertEqual(len(totals), 1)
        # Each value must be a positive float
        for val in totals.values():
            self.assertGreater(val, 0)

    def test_ledger_created_if_missing(self):
        """If ledger file is absent, _load_ledger must initialise it cleanly."""
        app.LEDGER_PATH.unlink()                # remove it
        entries = _load_ledger()                # should recreate
        self.assertEqual(entries, [])
        self.assertTrue(app.LEDGER_PATH.exists())

    def test_corrupt_json_handled_gracefully(self):
        """Corrupted ledger JSON must not raise — should return empty list."""
        app.LEDGER_PATH.write_text("NOT_VALID_JSON", encoding="utf-8")
        result = _load_ledger()
        self.assertEqual(result, [])

    def test_anomaly_flag_persisted(self):
        result = self._make_result(anomaly="ANOMALY_WARNING")
        entry  = write_entry(result, user_id="anom_user")
        self.assertEqual(entry["anomaly_flag"], "ANOMALY_WARNING")

    def test_entry_schema_complete(self):
        """Every written entry must contain all required schema fields."""
        result = self._make_result()
        entry  = write_entry(result, user_id="schema_test")
        required = {
            "entry_id", "user_id", "timestamp",
            "category", "sub_type", "metric",
            "calculated_co2", "anomaly_flag",
        }
        self.assertEqual(required, required & entry.keys())


# ─────────────────────────────────────────────────────────────────────────────
# 8. GRACEFUL FALLBACK — No unhandled exceptions on bad inputs
# ─────────────────────────────────────────────────────────────────────────────
class TestGracefulFallbacks(unittest.TestCase):

    def test_blank_multi_token_raises_validation_not_crash(self):
        with self.assertRaises(ValidationError):
            parse_multi_token("")

    def test_all_bad_tokens_in_batch_returns_errors(self):
        results = parse_multi_token("GARBAGE1;GARBAGE2")
        self.assertTrue(all("error" in r for r in results))

    def test_none_val_in_parse_single_raises_validation(self):
        with self.assertRaises((ValidationError, AttributeError)):
            parse_single_token(None)

    def test_very_large_value_accepted(self):
        """Extreme but valid values must parse without error."""
        r = parse_single_token("CAT=km|TYPE=gas_car|VAL=999999")
        self.assertIn("carbon_kg", r)
        self.assertEqual(r["anomaly_flag"], "ANOMALY_WARNING")

    def test_float_val_in_token(self):
        r = parse_single_token("CAT=kwh|TYPE=electricity|VAL=7.25")
        self.assertAlmostEqual(r["carbon_kg"], 7.25 * 0.385, places=4)


# ─────────────────────────────────────────────────────────────────────────────
# 9. UI INTEGRATION — verifies the engine contract ui.py depends on
# ─────────────────────────────────────────────────────────────────────────────
class TestUIIntegration(unittest.TestCase):
    """
    Validates the engine API surface that ui.py imports.
    Does NOT import Streamlit (avoids runtime context requirement).
    """

    def test_emission_factors_dict_present(self):
        """EMISSION_FACTORS must be a non-empty dict with float values."""
        self.assertIsInstance(config.EMISSION_FACTORS, dict)
        self.assertGreater(len(config.EMISSION_FACTORS), 0)
        for v in config.EMISSION_FACTORS.values():
            self.assertIsInstance(v, float)

    def test_anomaly_thresholds_dict_present(self):
        """ANOMALY_THRESHOLDS must cover all 6 sub-types."""
        self.assertIsInstance(config.ANOMALY_THRESHOLDS, dict)
        expected_keys = {
            "gas_car", "ev_car", "transit",
            "electricity", "meat_meal", "veggie_meal",
        }
        self.assertEqual(expected_keys, set(config.ANOMALY_THRESHOLDS.keys()))

    def test_parse_multi_token_callable(self):
        """parse_multi_token must be importable and callable."""
        self.assertTrue(callable(app.parse_multi_token))

    def test_write_entry_callable(self):
        self.assertTrue(callable(app.write_entry))

    def test_get_user_history_callable(self):
        self.assertTrue(callable(app.get_user_history))

    def test_get_weekly_totals_callable(self):
        self.assertTrue(callable(app.get_weekly_totals))

    def test_get_total_co2_callable(self):
        self.assertTrue(callable(app.get_total_co2))

    def test_get_electricity_factor_callable(self):
        self.assertTrue(callable(app.get_electricity_factor))

    def test_validation_error_is_value_error(self):
        """ValidationError must subclass ValueError for except chaining."""
        self.assertTrue(issubclass(app.ValidationError, ValueError))

    def test_ui_parse_returns_correct_schema(self):
        """A valid token parsed through parse_multi_token yields expected keys."""
        results = app.parse_multi_token("CAT=km|TYPE=ev_car|VAL=20")
        self.assertEqual(len(results), 1)
        r = results[0]
        for key in ("cat", "sub_type", "value", "carbon_kg", "anomaly_flag"):
            self.assertIn(key, r)

    def test_ui_anomaly_propagated(self):
        """Anomaly flag visible in parse_multi_token result for ui.py banner logic."""
        results = app.parse_multi_token("CAT=km|TYPE=gas_car|VAL=501")
        self.assertEqual(results[0]["anomaly_flag"], "ANOMALY_WARNING")

    def test_ui_multi_batch_count(self):
        """Multi-token batch returns one result per token."""
        raw = "CAT=km|TYPE=gas_car|VAL=10;CAT=meal|TYPE=veggie_meal|VAL=1"
        results = app.parse_multi_token(raw)
        self.assertEqual(len(results), 2)


# ─────────────────────────────────────────────────────────────────────────────
# 10. LIVE ELECTRICITY FACTOR
# ─────────────────────────────────────────────────────────────────────────────
class TestLiveElectricity(unittest.TestCase):

    def test_fallback_when_no_api_key(self):
        """
        With no CO2_SIGNAL_API_KEY set, fetch_live_electricity_factor
        must return the static EMISSION_FACTORS['electricity_kwh'] value.
        """
        import os
        with patch.dict(os.environ, {"CO2_SIGNAL_API_KEY": ""}):
            result = app.fetch_live_electricity_factor()
        self.assertAlmostEqual(result, config.EMISSION_FACTORS["electricity_kwh"], places=6)

    def test_get_electricity_factor_positive_float(self):
        """
        get_electricity_factor() must always return a strictly positive float
        regardless of API availability.
        """
        with patch.dict(__import__('os').environ, {"CO2_SIGNAL_API_KEY": ""}):
            factor = app.get_electricity_factor()
        self.assertIsInstance(factor, float)
        self.assertGreater(factor, 0)

    def test_fallback_on_requests_error(self):
        """
        If requests raises an exception during the API call,
        the function must return the static factor without crashing.
        """
        import os
        import unittest.mock as mock

        fake_requests = mock.MagicMock()
        fake_requests.get.side_effect = Exception("Network unreachable")

        with patch.dict(os.environ, {"CO2_SIGNAL_API_KEY": "fake_key_123"}):
            with patch.dict(__import__('sys').modules, {"requests": fake_requests}):
                # Re-run the fetch with our mocked requests
                result = app.fetch_live_electricity_factor()
        self.assertAlmostEqual(result, config.EMISSION_FACTORS["electricity_kwh"], places=6)

    def test_static_factor_value_unchanged(self):
        """Static electricity_kwh factor must still equal specification (0.385)."""
        self.assertEqual(config.EMISSION_FACTORS["electricity_kwh"], 0.385)


# ─────────────────────────────────────────────────────────────────────────────
# 11. PERFORMANCE BENCHMARK
# ─────────────────────────────────────────────────────────────────────────────
class TestPerformanceBenchmark(unittest.TestCase):

    def test_batch_processing_speed(self):
        """
        Microsecond execution timer benchmark.
        Batch processing of 5 tokens must take less than 5 milliseconds.
        """
        import time
        raw = "CAT=km|TYPE=gas_car|VAL=10;CAT=meal|TYPE=veggie_meal|VAL=1;CAT=kwh|TYPE=electricity|VAL=20;CAT=km|TYPE=ev_car|VAL=50;CAT=meal|TYPE=meat_meal|VAL=2"
        
        start_time = time.perf_counter()
        results = app.parse_multi_token(raw)
        end_time = time.perf_counter()
        
        duration_ms = (end_time - start_time) * 1000
        
        self.assertEqual(len(results), 5)
        self.assertLess(duration_ms, 5.0, f"Batch processing took {duration_ms:.3f} ms, which is > 5 ms limit")


# ─────────────────────────────────────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    unittest.main(verbosity=2)
