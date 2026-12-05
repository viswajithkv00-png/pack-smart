from __future__ import annotations

import unittest
from decimal import Decimal

from app.core.units import dimensions_to_millimeters, to_millimeters, validate_stored_measurement


class UnitConversionTests(unittest.TestCase):
    def test_supported_units_convert_exactly_to_millimeters(self) -> None:
        self.assertEqual(to_millimeters(Decimal("1.250"), "mm"), Decimal("1.250"))
        self.assertEqual(to_millimeters(Decimal("10.125"), "cm"), Decimal("101.250"))
        self.assertEqual(to_millimeters(Decimal("1.125"), "m"), Decimal("1125.000"))
        self.assertEqual(to_millimeters(Decimal("1.125"), "in"), Decimal("28.5750"))

    def test_dimensions_are_converted_as_one_canonical_measure(self) -> None:
        self.assertEqual(
            dimensions_to_millimeters("100", "50", "30", "cm"),
            {"length": Decimal("1000"), "width": Decimal("500"), "height": Decimal("300")},
        )

    def test_source_precision_is_limited_without_rounding(self) -> None:
        self.assertEqual(validate_stored_measurement("1.2300"), Decimal("1.2300"))
        self.assertEqual(
            validate_stored_measurement("999999999.999"), Decimal("999999999.999")
        )
        for invalid in ("1.2345", "1000000000", "0", "-1", "NaN", "Infinity", "-Infinity"):
            with self.subTest(value=invalid), self.assertRaises(ValueError):
                validate_stored_measurement(invalid)

    def test_conversion_rejects_unknown_units_and_nonpositive_dimensions(self) -> None:
        for value, unit in (("1", "ft"), ("0", "cm"), ("-0.001", "mm"), ("NaN", "in")):
            with self.subTest(value=value, unit=unit), self.assertRaises(ValueError):
                to_millimeters(value, unit)

    def test_conversion_retains_small_exact_values(self) -> None:
        self.assertEqual(to_millimeters("0.001", "in"), Decimal("0.0254"))


if __name__ == "__main__":
    unittest.main()
