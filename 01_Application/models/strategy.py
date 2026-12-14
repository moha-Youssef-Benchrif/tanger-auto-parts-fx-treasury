"""Modèles : paramètres du cas, frais, limites, pondérations et résultats de stratégie."""
from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from config.settings import DEFAULT_LIMITS, DEFAULT_SIMPLICITY, DEFAULT_WEIGHTS
from models.market_data import MarketSnapshot
from models.transaction import Transaction


class Fees(BaseModel):
    """Frais bancaires configurables (en points de base du notionnel MAD, sauf garantie en %)."""

    comm_spot_bps: float = 0.0
    comm_forward_bps: float = 0.0
    comm_swap_bps: float = 0.0
    comm_usd_loan_bps: float = 0.0
    comm_mad_loan_bps: float = 0.0
    guarantee_pct: float = 0.0  # garantie / marge sur le notionnel à terme (immobilise de la liquidité)

    @model_validator(mode="after")
    def _non_negative(self) -> "Fees":
        for k, v in self.model_dump().items():
            if v < 0:
                raise ValueError(f"Frais négatifs invalides : {k}={v}")
        return self


class Limits(BaseModel):
    mad_credit_line: float = DEFAULT_LIMITS["mad_credit_line"]
    usd_credit_line: float = DEFAULT_LIMITS["usd_credit_line"]
    liquidity_cap_mad: float = DEFAULT_LIMITS["liquidity_cap_mad"]
    liquidity_hard: bool = False           # True : le plafond de liquidité devient bloquant
    residual_tolerance_pct: float = DEFAULT_LIMITS["residual_tolerance_pct"]
    strict_zero_exposure: bool = False     # True : aucune exposition résiduelle tolérée

    @model_validator(mode="after")
    def _check(self) -> "Limits":
        if min(self.mad_credit_line, self.usd_credit_line, self.liquidity_cap_mad,
               self.residual_tolerance_pct) < 0:
            raise ValueError("Les limites de financement ne peuvent pas être négatives")
        return self


class Weights(BaseModel):
    cost: float = DEFAULT_WEIGHTS["cost"]
    liquidity: float = DEFAULT_WEIGHTS["liquidity"]
    risk: float = DEFAULT_WEIGHTS["risk"]
    simplicity: float = DEFAULT_WEIGHTS["simplicity"]
    simplicity_scores: dict[str, float] = Field(default_factory=lambda: dict(DEFAULT_SIMPLICITY))

    @model_validator(mode="after")
    def _check(self) -> "Weights":
        vals = [self.cost, self.liquidity, self.risk, self.simplicity]
        if min(vals) < 0 or sum(vals) <= 0:
            raise ValueError("Pondérations invalides : positives et de somme non nulle")
        return self

    def normalized(self) -> dict[str, float]:
        s = self.cost + self.liquidity + self.risk + self.simplicity
        return {k: getattr(self, k) / s for k in ("cost", "liquidity", "risk", "simplicity")}


class CaseInputs(BaseModel):
    snapshot: MarketSnapshot = Field(default_factory=MarketSnapshot.academic)
    tx: Transaction = Field(default_factory=Transaction)
    fees: Fees = Field(default_factory=Fees)
    limits: Limits = Field(default_factory=Limits)
    weights: Weights = Field(default_factory=Weights)
    future_bid: Optional[float] = None      # cours USD/MAD acheteur futur (None = spot acheteur : scénario central)
    future_spread: Optional[float] = None   # spread absolu futur (None = spread spot)
    forward_shift: float = 0.0              # décalage des points de terme (MAD), analyse de sensibilité
    funding_a: Literal["cash", "loan"] = "cash"
    discount_rate: Optional[float] = None   # taux d'actualisation (None = taux d'emprunt MAD)

    @field_validator("future_bid")
    @classmethod
    def _fb(cls, v):
        if v is not None and v <= 0:
            raise ValueError("Le cours futur doit être strictement positif")
        return v

    @field_validator("future_spread")
    @classmethod
    def _fs(cls, v):
        if v is not None and v < 0:
            raise ValueError("Spread futur négatif invalide")
        return v


class StrategyResult(BaseModel):
    code: str
    name: str
    origin: str                              # "Dossier" ou "Complémentaire"
    description: str
    flows: list[dict[str, Any]] = Field(default_factory=list)
    fut_bid: float = 0.0
    fut_ask: float = 0.0
    nominal_cost_mad: float = 0.0            # écart de change / coût nominal de l'opération
    financing_cost_mad: float = 0.0          # intérêts d'emprunt (MAD, ou intérêts USD convertis)
    opportunity_cost_mad: float = 0.0        # coût d'opportunité de la trésorerie propre
    fees_mad: float = 0.0
    delay_cost_mad: float = 0.0
    total_cost_mad: float = 0.0              # coût économique total à J+horizon
    pv_cost_mad: float = 0.0                 # coût actualisé à J0
    liquidity_j0_mad: float = 0.0            # trésorerie MAD immobilisée à J0
    credit_mad_used: float = 0.0
    credit_usd_used: float = 0.0
    residual_exposure_usd: float = 0.0       # exposition de change résiduelle totale
    client_receipt_exposure_usd: float = 0.0  # part de l'encaissement client non neutralisée
    details: dict[str, float] = Field(default_factory=dict)
    risks: list[str] = Field(default_factory=list)
    bank_conditions: list[str] = Field(default_factory=list)

    def cost_components(self) -> dict[str, float]:
        return {
            "Nominal": self.nominal_cost_mad,
            "Financement": self.financing_cost_mad,
            "Opportunité": self.opportunity_cost_mad,
            "Frais": self.fees_mad,
            "Retard": self.delay_cost_mad,
        }
