"""Lecture du marché : spreads, cours moyens, cours croisés, comparaison de jeux de données.

Aucune dépendance à Dash. Précision complète conservée : l'arrondi n'est appliqué qu'à l'affichage.
"""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from models.market_data import MarketSnapshot, Quote


def mid_price(bid: float, ask: float) -> float:
    return (bid + ask) / 2.0


def spread_abs(bid: float, ask: float) -> float:
    if ask < bid:
        raise ValueError("Spread négatif : le cours vendeur est inférieur au cours acheteur")
    return ask - bid


def spread_rel(bid: float, ask: float) -> float:
    """Spread relatif rapporté au cours moyen."""
    m = mid_price(bid, ask)
    if m == 0:
        raise ZeroDivisionError("Cours moyen nul : spread relatif indéfini")
    return spread_abs(bid, ask) / m


def invert_quote(bid: float, ask: float) -> tuple[float, float]:
    """Cotation inverse (indirecte) : acheteur' = 1/vendeur, vendeur' = 1/acheteur."""
    if bid <= 0 or ask <= 0:
        raise ValueError("Cours strictement positifs requis pour l'inversion")
    return 1.0 / ask, 1.0 / bid


@dataclass(frozen=True)
class CrossRate:
    pair: str
    bid: float
    ask: float

    @property
    def mid(self) -> float:
        return mid_price(self.bid, self.ask)


def cross_eur_usd(eur_mad: Quote, usd_mad: Quote) -> CrossRate:
    """Cours croisé EUR/USD.

    Acheteur (la banque achète des EUR contre des USD) : EUR/MAD bid / USD/MAD ask
    Vendeur  (la banque vend des EUR contre des USD)   : EUR/MAD ask / USD/MAD bid
    """
    return CrossRate("EUR/USD", eur_mad.bid / usd_mad.ask, eur_mad.ask / usd_mad.bid)


def market_table(snap: MarketSnapshot) -> pd.DataFrame:
    rows = []
    for pair, q in snap.quotes.items():
        rows.append(
            {
                "Paire": pair,
                "Acheteur (bid)": q.bid,
                "Vendeur (ask)": q.ask,
                "Cours moyen": q.mid,
                "Spread absolu": q.spread_abs,
                "Spread relatif (%)": q.spread_rel * 100,
            }
        )
    cr = cross_eur_usd(snap.quote("EUR/MAD"), snap.quote("USD/MAD"))
    rows.append(
        {
            "Paire": "EUR/USD (croisé)",
            "Acheteur (bid)": cr.bid,
            "Vendeur (ask)": cr.ask,
            "Cours moyen": cr.mid,
            "Spread absolu": cr.ask - cr.bid,
            "Spread relatif (%)": (cr.ask - cr.bid) / cr.mid * 100,
        }
    )
    return pd.DataFrame(rows)


def rates_table(snap: MarketSnapshot) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "Devise": c,
                "Taux de placement (%)": r.deposit * 100,
                "Taux d'emprunt (%)": r.borrow * 100,
                "Spread de taux (pb)": (r.borrow - r.deposit) * 1e4,
            }
            for c, r in snap.rates.items()
        ]
    )


def compare_snapshots(academic: MarketSnapshot, market: MarketSnapshot) -> pd.DataFrame:
    """Écarts entre données pédagogiques (dossier) et données de marché saisies/importées.

    Les cours de référence BAM sont des cours moyens : la comparaison se fait donc sur le cours moyen.
    """
    rows = []
    for pair in ("USD/MAD", "EUR/MAD"):
        a, m = academic.quote(pair), market.quote(pair)
        rows.append(
            {
                "Paire": pair,
                "Dossier (moyen)": a.mid,
                "Marché (moyen)": m.mid,
                "Écart absolu": m.mid - a.mid,
                "Écart relatif (%)": (m.mid / a.mid - 1) * 100,
            }
        )
    ca = cross_eur_usd(academic.quote("EUR/MAD"), academic.quote("USD/MAD"))
    cm = cross_eur_usd(market.quote("EUR/MAD"), market.quote("USD/MAD"))
    rows.append(
        {
            "Paire": "EUR/USD (croisé)",
            "Dossier (moyen)": ca.mid,
            "Marché (moyen)": cm.mid,
            "Écart absolu": cm.mid - ca.mid,
            "Écart relatif (%)": (cm.mid / ca.mid - 1) * 100,
        }
    )
    return pd.DataFrame(rows)
