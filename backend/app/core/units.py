"""Exact measurement validation and conversion for physical dimensions."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import TypeAlias

DecimalInput: TypeAlias = Decimal | int | float | str

CANONICAL_UNIT = "mm"
SUPPORTED_UNITS = frozenset({"mm", "cm", "m", "in"})
_MILLIMETERS_PER_UNIT = {
    "mm": Decimal("1"),
    "cm": Decimal("10"),
    "m": Decimal("1000"),
    "in": Decimal("25.4"),
}
_STORAGE_SCALE = Decimal("0.001")
_MAX_NUMERIC_12_3 = Decimal("999999999.999")


def _as_decimal(value: DecimalInput) -> Decimal:
    if isinstance(value, bool):
        raise ValueError("A finite decimal value is required.")
    try:
        result = value if isinstance(value, Decimal) else Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as error:
        raise ValueError("A finite decimal value is required.") from error
    if not result.is_finite():
        raise ValueError("The value must be finite.")
    return result


def validate_stored_measurement(value: DecimalInput) -> Decimal:
    """Validate a positive value without rounding for Numeric(12, 3) storage."""
    result = _as_decimal(value)
    if result <= 0:
        raise ValueError("The value must be greater than zero.")
    if result > _MAX_NUMERIC_12_3:
        raise ValueError("The value exceeds the supported Numeric(12, 3) range.")
    try:
        at_storage_scale = result.quantize(_STORAGE_SCALE)
    except InvalidOperation as error:
        raise ValueError("The value exceeds the supported Numeric(12, 3) range.") from error
    if result != at_storage_scale:
        raise ValueError("The value may have at most three fractional decimal places.")
    return result


def to_millimeters(value: DecimalInput, unit: str) -> Decimal:
    """Convert a source dimension exactly to canonical millimeters."""
    if unit not in SUPPORTED_UNITS:
        raise ValueError("Unit must be one of: mm, cm, m, in.")
    source = validate_stored_measurement(value)
    result = source * _MILLIMETERS_PER_UNIT[unit]
    if not result.is_finite() or result <= 0:
        raise ValueError("The converted dimension must be finite and positive.")
    return result


def dimensions_to_millimeters(
    length: DecimalInput,
    width: DecimalInput,
    height: DecimalInput,
    unit: str,
) -> dict[str, Decimal]:
    """Normalize one dimension triple while leaving its source values untouched."""
    return {
        "length": to_millimeters(length, unit),
        "width": to_millimeters(width, unit),
        "height": to_millimeters(height, unit),
    }
