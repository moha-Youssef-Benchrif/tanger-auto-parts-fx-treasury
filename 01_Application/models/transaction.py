"""Modèle de la transaction commerciale de Tanger Auto Parts (Dossier 4)."""
from __future__ import annotations

from pydantic import BaseModel, field_validator, model_validator

from config.settings import DAY_COUNT_BASES, DEFAULT_BASIS


class Transaction(BaseModel):
    usd_payment: float = 100_000.0     # paiement immédiat au fournisseur américain (J0)
    usd_receipt: float = 100_000.0     # encaissement client (J+horizon)
    eur_payment_alt: float = 92_000.0  # alternative fournisseur : paiement immédiat en EUR
    days: int = 60                     # horizon (jours calendaires)
    basis: int = DEFAULT_BASIS         # base annuelle (360 = ACT/360)
    delay_days: int = 0                # retard d'encaissement du client
    hedge_ratio: float = 1.0           # proportion de l'exposition couverte (0..1)

    @field_validator("usd_payment", "usd_receipt", "eur_payment_alt")
    @classmethod
    def _positive_amount(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("Le montant doit être strictement positif (montant nul ou négatif invalide)")
        return v

    @field_validator("days")
    @classmethod
    def _valid_days(cls, v: int) -> int:
        if v < 1 or v > 1095:
            raise ValueError("Échéance invalide : la durée doit être comprise entre 1 et 1095 jours")
        return v

    @field_validator("delay_days")
    @classmethod
    def _valid_delay(cls, v: int) -> int:
        if v < 0 or v > 365:
            raise ValueError("Retard d'encaissement invalide : entre 0 et 365 jours")
        return v

    @field_validator("basis")
    @classmethod
    def _valid_basis(cls, v: int) -> int:
        if v not in DAY_COUNT_BASES:
            raise ValueError(f"Base annuelle non prise en charge : {v} (attendu {DAY_COUNT_BASES})")
        return v

    @field_validator("hedge_ratio")
    @classmethod
    def _valid_ratio(cls, v: float) -> float:
        if not 0.0 <= v <= 1.0:
            raise ValueError("La proportion couverte doit être comprise entre 0 et 1")
        return v

    @model_validator(mode="after")
    def _coherence(self) -> "Transaction":
        return self

    @property
    def t(self) -> float:
        """Fraction d'année de l'horizon."""
        return self.days / self.basis
