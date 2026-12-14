"""Valorisation des cours à terme par la parité couverte des taux d'intérêt (intérêts simples).

Convention du cas de référence : ACT/360, intérêts simples, base annuelle configurable.

    F_bid = S_bid * (1 + i_cotée,placement * t) / (1 + i_base,emprunt * t)
    F_ask = S_ask * (1 + i_cotée,emprunt   * t) / (1 + i_base,placement * t)

Le cours à terme acheteur (vendeur) est calculé avec les taux les plus défavorables au preneur de prix
(la banque se couvre en empruntant la devise de base au taux d'emprunt et en plaçant la devise cotée
au taux de placement, et inversement pour le vendeur).
"""
from __future__ import annotations

from dataclasses import dataclass

from models.market_data import Quote, Rate

PIP = 1e-4  # un point de terme = 0,0001 MAD


def year_fraction(days: float, basis: int = 360) -> float:
    if basis not in (360, 365):
        raise ValueError(f"Base annuelle non prise en charge : {basis}")
    if days < 0:
        raise ValueError("Nombre de jours négatif")
    return days / basis


@dataclass(frozen=True)
class Forward:
    pair: str
    days: int
    basis: int
    spot_bid: float
    spot_ask: float
    bid: float
    ask: float

    @property
    def mid(self) -> float:
        return (self.bid + self.ask) / 2.0

    @property
    def points_bid(self) -> float:
        """Points de terme acheteur en MAD (F_bid - S_bid)."""
        return self.bid - self.spot_bid

    @property
    def points_ask(self) -> float:
        return self.ask - self.spot_ask

    @property
    def pips_bid(self) -> float:
        return self.points_bid / PIP

    @property
    def pips_ask(self) -> float:
        return self.points_ask / PIP

    @property
    def status(self) -> str:
        """Report si le terme est supérieur au comptant, déport sinon."""
        return "Report" if self.mid > (self.spot_bid + self.spot_ask) / 2 else "Déport"

    @property
    def annualized_mid_pct(self) -> float:
        s = (self.spot_bid + self.spot_ask) / 2.0
        return (self.mid / s - 1.0) * self.basis / self.days * 100.0


def forward_rate(quote: Quote, quoted_ccy: Rate, base_ccy: Rate, days: int, basis: int = 360,
                 shift: float = 0.0) -> Forward:
    """Cours à terme acheteur/vendeur par parité couverte (intérêts simples).

    quote : cotation spot (ex. USD/MAD) ; quoted_ccy : taux de la devise cotée (MAD) ;
    base_ccy : taux de la devise de base (USD). `shift` décale les deux cours à terme (sensibilité).
    """
    if days <= 0:
        raise ValueError("Échéance invalide : nombre de jours strictement positif requis")
    t = year_fraction(days, basis)
    den_bid = 1.0 + base_ccy.borrow * t
    den_ask = 1.0 + base_ccy.deposit * t
    if den_bid <= 0 or den_ask <= 0:
        raise ZeroDivisionError("Facteur d'actualisation non positif : taux et durée incohérents")
    f_bid = quote.bid * (1.0 + quoted_ccy.deposit * t) / den_bid + shift
    f_ask = quote.ask * (1.0 + quoted_ccy.borrow * t) / den_ask + shift
    if f_ask < f_bid:
        raise ValueError("Cours à terme incohérents (vendeur < acheteur) après décalage")
    return Forward(quote.pair, days, basis, quote.bid, quote.ask, f_bid, f_ask)


def implied_forward_rate_differential(spot_mid: float, fwd_mid: float, days: int, basis: int = 360) -> float:
    """Écart de taux annualisé implicite (i_cotée - i_base) ≈ (F/S - 1) * basis/days."""
    return (fwd_mid / spot_mid - 1.0) * basis / days


def cip_residual(spot: float, fwd: float, i_quoted: float, i_base: float, days: int, basis: int = 360) -> float:
    """Résidu de parité couverte : F - S(1+i_q t)/(1+i_b t) (0 si la parité est respectée)."""
    t = year_fraction(days, basis)
    return fwd - spot * (1 + i_quoted * t) / (1 + i_base * t)


def forward_table(forwards: list[Forward]):
    import pandas as pd

    rows = []
    for f in forwards:
        rows.append(
            {
                "Paire": f.pair,
                "Jours": f.days,
                "Spot acheteur": f.spot_bid,
                "Spot vendeur": f.spot_ask,
                "Terme acheteur": f.bid,
                "Terme vendeur": f.ask,
                "Points acheteur (pips)": f.pips_bid,
                "Points vendeur (pips)": f.pips_ask,
                "Report / Déport": f.status,
                "Taux annualisé (%)": f.annualized_mid_pct,
            }
        )
    return pd.DataFrame(rows)
