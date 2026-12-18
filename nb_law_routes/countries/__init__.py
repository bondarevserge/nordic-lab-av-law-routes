"""Modular Nordic-Baltic country adapters (SE, LV, LT, EE) and shared stage typing."""

from . import ee, lt, lv, se
from .base import (
    LEGAL_STAGES,
    PAYMENT_STAGES,
    classify_payment_stage,
    classify_stage,
    fingerprint_passages,
    validate_payment_stage,
    validate_stage,
    verify_fingerprints,
)

ADAPTERS = {
    "se": se,
    "lv": lv,
    "lt": lt,
    "ee": ee,
}


def get_adapter(code):
    key = str(code).strip().lower()
    if key not in ADAPTERS:
        raise ValueError(f"Unsupported country adapter {code!r}; choose from {sorted(ADAPTERS)}")
    return ADAPTERS[key]


__all__ = [
    "ADAPTERS",
    "LEGAL_STAGES",
    "PAYMENT_STAGES",
    "classify_payment_stage",
    "classify_stage",
    "ee",
    "fingerprint_passages",
    "get_adapter",
    "lt",
    "lv",
    "se",
    "validate_payment_stage",
    "validate_stage",
    "verify_fingerprints",
]
