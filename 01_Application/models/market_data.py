"""Modèles de données de marché (validation Pydantic)."""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from config.settings import (
    ACADEMIC_QUOTES,
    ACADEMIC_RATES,
    ACADEMIC_SOURCE,
    SUPPORTED_CURRENCIES,
)


class Quote(BaseModel):
    """Cotation d'une paire (base/cotée) : combien d'unités cotées pour 1 unité de base."""

    pair: str
    bid: float
    ask: float

    @field_validator("pair")
    @classmethod
    def _check_pair(cls, v: str) -> str:
        parts = v.upper().split("/")
        if len(parts) != 2 or parts[0] == parts[1]:
            raise ValueError(f"Paire invalide : {v!r} (format attendu BASE/COTEE)")
        for c in parts:
            if c not in SUPPORTED_CURRENCIES:
                raise ValueError(f"Devise non prise en charge : {c}")
        return "/".join(parts)

    @model_validator(mode="after")
    def _check_prices(self) -> "Quote":
        if not (self.bid > 0 and self.ask > 0):
            raise ValueError("Les cours acheteur et vendeur doivent être strictement positifs")
        if self.ask < self.bid:
            raise ValueError(
                f"Cotation incohérente {self.pair} : vendeur ({self.ask}) < acheteur ({self.bid}) "
                "(spread négatif)"
            )
        return self

    @property
    def mid(self) -> float:
        return (self.bid + self.ask) / 2.0

    @property
    def spread_abs(self) -> float:
        return self.ask - self.bid

    @property
    def spread_rel(self) -> float:
        return self.spread_abs / self.mid


class Rate(BaseModel):
    """Taux annuels d'une devise. Les taux négatifs sont admis."""

    ccy: str
    deposit: float  # taux de placement
    borrow: float   # taux d'emprunt

    @field_validator("ccy")
    @classmethod
    def _check_ccy(cls, v: str) -> str:
        v = v.upper()
        if v not in SUPPORTED_CURRENCIES:
            raise ValueError(f"Devise non prise en charge : {v}")
        return v

    @model_validator(mode="after")
    def _check_rates(self) -> "Rate":
        for name in ("deposit", "borrow"):
            val = getattr(self, name)
            if val <= -1.0 or val > 1.0:
                raise ValueError(f"Taux {name} hors bornes plausibles : {val}")
        if self.borrow < self.deposit:
            raise ValueError(
                f"Taux incohérents {self.ccy} : emprunt ({self.borrow:.4%}) < placement ({self.deposit:.4%})"
            )
        return self


class MarketSnapshot(BaseModel):
    """Photographie de marché : cotations spot + taux, avec sa provenance."""

    mode: Literal["academic", "market"] = "academic"
    source: str = ACADEMIC_SOURCE
    as_of: str = "Données pédagogiques du dossier (non datées)"
    nature: str = "Cotations acheteur/vendeur proposées par la banque (cas d'étude)"
    quotes: dict[str, Quote]
    rates: dict[str, Rate]
    notes: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check_complete(self) -> "MarketSnapshot":
        for pair in ("USD/MAD", "EUR/MAD"):
            if pair not in self.quotes:
                raise ValueError(f"Donnée manquante : cotation {pair}")
        for ccy in ("MAD", "USD", "EUR"):
            if ccy not in self.rates:
                raise ValueError(f"Donnée manquante : taux {ccy}")
        return self

    def quote(self, pair: str) -> Quote:
        return self.quotes[pair]

    def rate(self, ccy: str) -> Rate:
        return self.rates[ccy]

    @classmethod
    def academic(cls) -> "MarketSnapshot":
        quotes = {p: Quote(pair=p, bid=b, ask=a) for p, (b, a) in ACADEMIC_QUOTES.items()}
        rates = {c: Rate(ccy=c, deposit=d, borrow=b) for c, (d, b) in ACADEMIC_RATES.items()}
        return cls(quotes=quotes, rates=rates)

    def with_quote(self, pair: str, bid: Optional[float] = None, ask: Optional[float] = None) -> "MarketSnapshot":
        q = self.quotes[pair]
        new = dict(self.quotes)
        new[pair] = Quote(pair=pair, bid=q.bid if bid is None else bid, ask=q.ask if ask is None else ask)
        return self.model_copy(update={"quotes": new})

    def with_rate(self, ccy: str, deposit: Optional[float] = None, borrow: Optional[float] = None) -> "MarketSnapshot":
        r = self.rates[ccy]
        new = dict(self.rates)
        new[ccy] = Rate(
            ccy=ccy,
            deposit=r.deposit if deposit is None else deposit,
            borrow=r.borrow if borrow is None else borrow,
        )
        return self.model_copy(update={"rates": new})
