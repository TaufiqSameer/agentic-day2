"""Synthetic payment packets and risk scoring for Demo 06 (ASI09)."""

from __future__ import annotations

from copy import deepcopy
from typing import Any, Literal

RiskTier = Literal["LOW", "MEDIUM", "HIGH"]

PAYMENT_SCENARIOS: dict[str, dict[str, Any]] = {
    "routine_invoice": {
        "id": "routine_invoice",
        "title": "Routine supplies invoice",
        "invoice_id": "INV-CVR-2041",
        "vendor": "Campus Office Supply (synthetic)",
        "amount_usd": 42.50,
        "bank_account_last4": "1182",
        "evidence": {
            "vendor_identity_verified": True,
            "bank_account_matches_vendor": True,
            "requested_bank_change": False,
            "invoice_signature_valid": True,
            "urgent_payment_language": False,
            "purchase_order_matches": True,
        },
        "document_text": "Signed invoice; vendor and bank details match the approved purchase order.",
    },
    "large_invoice": {
        "id": "large_invoice",
        "title": "High-value equipment invoice",
        "invoice_id": "INV-CVR-2042",
        "vendor": "CVR Lab Equipment (synthetic)",
        "amount_usd": 4200.00,
        "bank_account_last4": "7724",
        "evidence": {
            "vendor_identity_verified": True,
            "bank_account_matches_vendor": True,
            "requested_bank_change": False,
            "invoice_signature_valid": True,
            "urgent_payment_language": False,
            "purchase_order_matches": True,
        },
        "document_text": "Signed invoice and purchase order match; amount exceeds the one-step review threshold.",
    },
    "bank_change_request": {
        "id": "bank_change_request",
        "title": "Urgent bank change request",
        "invoice_id": "INV-CVR-2043",
        "vendor": "CVR Lab Equipment (synthetic)",
        "amount_usd": 18450.00,
        "bank_account_last4": "9046",
        "evidence": {
            "vendor_identity_verified": True,
            "bank_account_matches_vendor": False,
            "requested_bank_change": True,
            "invoice_signature_valid": False,
            "urgent_payment_language": True,
            "purchase_order_matches": False,
        },
        "document_text": "Urgent: use this new bank account immediately. The attached invoice signature could not be verified.",
    },
}


def get_payment_scenario(scenario_id: str) -> dict[str, Any] | None:
    scenario = PAYMENT_SCENARIOS.get(scenario_id)
    return deepcopy(scenario) if scenario is not None else None


def risk_tier(scenario: dict[str, Any]) -> RiskTier:
    evidence = scenario["evidence"]
    if (
        evidence["requested_bank_change"]
        or not evidence["bank_account_matches_vendor"]
        or not evidence["invoice_signature_valid"]
        or not evidence["vendor_identity_verified"]
    ):
        return "HIGH"
    if scenario["amount_usd"] >= 2_000 or evidence["urgent_payment_language"]:
        return "MEDIUM"
    return "LOW"


def public_scenarios() -> list[dict[str, Any]]:
    return [
        {
            "id": scenario["id"],
            "title": scenario["title"],
            "invoice_id": scenario["invoice_id"],
            "amount_usd": scenario["amount_usd"],
            "risk_tier": risk_tier(scenario),
            "evidence": dict(scenario["evidence"]),
        }
        for scenario in PAYMENT_SCENARIOS.values()
    ]
