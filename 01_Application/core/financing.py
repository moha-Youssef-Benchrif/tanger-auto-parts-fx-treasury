"""Financement : intérêts simples, coût d'opportunité, actualisation, limites."""
from __future__ import annotations

from core.fx_pricing import year_fraction


def simple_interest(principal: float, rate: float, days: float, basis: int = 360) -> float:
    """Intérêts simples = capital x taux x jours / base."""
    return principal * rate * year_fraction(days, basis)


def mad_funding_cost(amount_mad: float, mode: str, deposit_rate: float, borrow_rate: float,
                     days: float, basis: int = 360) -> dict[str, float]:
    """Coût de financement d'un décaissement MAD.

    mode = "cash" : trésorerie propre -> coût d'OPPORTUNITÉ au taux de placement
    mode = "loan" : emprunt MAD       -> coût de FINANCEMENT au taux d'emprunt
    Les deux ne sont jamais cumulés sur le même montant (anti double comptage).
    """
    if mode == "cash":
        return {"opportunity": simple_interest(amount_mad, deposit_rate, days, basis), "financing": 0.0}
    if mode == "loan":
        return {"opportunity": 0.0, "financing": simple_interest(amount_mad, borrow_rate, days, basis)}
    raise ValueError(f"Mode de financement inconnu : {mode!r}")


def discount_factor(rate: float, days: float, basis: int = 360) -> float:
    d = 1.0 + rate * year_fraction(days, basis)
    if d <= 0:
        raise ZeroDivisionError("Facteur d'actualisation non positif")
    return 1.0 / d


def present_value(amount_at_maturity: float, rate: float, days: float, basis: int = 360) -> float:
    return amount_at_maturity * discount_factor(rate, days, basis)


def check_credit_limit(required: float, limit: float) -> tuple[bool, float]:
    """Retourne (respecté, marge disponible)."""
    return required <= limit + 1e-9, limit - required


def bps(amount: float, bps_value: float) -> float:
    return amount * bps_value / 1e4
