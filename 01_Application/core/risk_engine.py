"""Risque : simulation Monte Carlo, VaR, Expected Shortfall, matrice des risques.

AVERTISSEMENT MÉTHODOLOGIQUE : aucune série historique fiable n'est embarquée dans le projet.
La volatilité utilisée par défaut est une HYPOTHÈSE pédagogique (paramètre modifiable) ou est estimée à
partir d'une série importée par l'utilisateur. Les simulations illustrent la dispersion des coûts ;
elles ne constituent pas une prévision.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from config.settings import DEFAULT_MC
from core.hedging import STRATEGY_CODES, FxContext, affine_coeffs


def estimate_volatility(prices, periods_per_year: int = 252) -> float:
    """Volatilité annualisée des rendements logarithmiques d'une série de cours (import utilisateur)."""
    p = np.asarray(prices, dtype=float)
    p = p[~np.isnan(p)]
    if p.size < 20:
        raise ValueError("Série historique insuffisante (au moins 20 observations requises)")
    if (p <= 0).any():
        raise ValueError("Série historique invalide : cours non positifs")
    r = np.diff(np.log(p))
    return float(np.std(r, ddof=1) * np.sqrt(periods_per_year))


def simulate_future_bid(s0: float, vol_annual: float, days: int, basis: int = 360,
                        n: int = DEFAULT_MC["n_sims"], seed: int = DEFAULT_MC["seed"], drift: float = 0.0) -> np.ndarray:
    """Cours acheteur futur simulé : mouvement brownien géométrique, loi log-normale (sans dérive par défaut)."""
    if s0 <= 0 or vol_annual < 0 or n < 1:
        raise ValueError("Paramètres de simulation invalides")
    t = days / basis
    rng = np.random.default_rng(seed)
    z = rng.standard_normal(n)
    return s0 * np.exp((drift - 0.5 * vol_annual ** 2) * t + vol_annual * np.sqrt(t) * z)


def cost_distribution(ctx: FxContext, fut_bids: np.ndarray, codes=STRATEGY_CODES) -> pd.DataFrame:
    """Coût total simulé par stratégie (exact : coûts affines en le cours acheteur futur)."""
    return pd.DataFrame({c: (lambda ab: ab[0] + ab[1] * fut_bids)(affine_coeffs(ctx, c)) for c in codes})


def risk_metrics(costs: np.ndarray, alpha: float = 0.95, target: float | None = None) -> dict[str, float]:
    """Moyenne, écart-type, VaR (quantile alpha du coût), Expected Shortfall, probabilité de dépassement."""
    c = np.asarray(costs, dtype=float)
    var = float(np.quantile(c, alpha))
    tail = c[c >= var]
    out = {
        "Coût moyen": float(c.mean()),
        "Écart-type": float(c.std(ddof=1)) if c.size > 1 else 0.0,
        "Médiane": float(np.median(c)),
        "Minimum": float(c.min()),
        "Maximum": float(c.max()),
        f"VaR {alpha:.0%}": var,
        f"ES {alpha:.0%}": float(tail.mean()) if tail.size else var,
    }
    if target is not None:
        out["P(coût > cible)"] = float((c > target).mean())
    return out


def monte_carlo(ctx: FxContext, vol_annual: float = DEFAULT_MC["vol_annual"], n: int = DEFAULT_MC["n_sims"],
                seed: int = DEFAULT_MC["seed"], target: float = DEFAULT_MC["target_cost"], alpha: float = 0.95):
    """Retourne (cours simulés, distribution des coûts, tableau de métriques de risque)."""
    tx = ctx.inp.tx
    s0 = ctx.future()[0]
    sims = simulate_future_bid(s0, vol_annual, tx.days + tx.delay_days, tx.basis, n, seed)
    dist = cost_distribution(ctx, sims)
    metrics = pd.DataFrame({c: risk_metrics(dist[c].values, alpha, target) for c in dist.columns}).T
    return sims, dist, metrics


def risk_matrix_points(register: pd.DataFrame) -> pd.DataFrame:
    """Niveau de criticité par risque (score = probabilité x impact)."""
    df = register.copy()
    df["Niveau"] = pd.cut(df["Score"], bins=[0, 6, 12, 25], labels=["Faible", "Modéré", "Élevé"], include_lowest=True)
    return df
