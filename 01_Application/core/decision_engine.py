"""Moteur de recommandation fondé sur des règles financières explicables (Phase 6).

Ordre d'exécution :
  1. vérification des CONTRAINTES OBLIGATOIRES (une stratégie non conforme est exclue, quel que soit son score) ;
  2. calcul des scores multicritères pour les seules stratégies admissibles ;
  3. classement, recommandation et justification.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import numpy as np
import pandas as pd

from core.hedging import STRATEGY_CODES, FxContext
from models.strategy import CaseInputs, StrategyResult

TOL = 1e-6


@dataclass
class Check:
    name: str
    passed: bool
    detail: str
    hard: bool = True


@dataclass
class DecisionResult:
    table: pd.DataFrame
    checks: dict[str, list[Check]]
    admissible: list[str]
    excluded: dict[str, list[str]]
    recommended: Optional[str]
    ranking: list[str]
    justification: str
    bank_conditions: list[str] = field(default_factory=list)
    remaining_risks: list[str] = field(default_factory=list)
    warnings: dict[str, list[str]] = field(default_factory=dict)


def check_strategy(res: StrategyResult, ctx: FxContext) -> list[Check]:
    inp = ctx.inp
    lim, tx = inp.limits, inp.tx
    N = tx.usd_payment
    checks: list[Check] = []
    paid = (res.credit_usd_used >= N - TOL) or ("initial_mad" in res.details)
    checks.append(Check("Paiement intégral du fournisseur à J0", paid,
                        "Les 100 % du paiement fournisseur sont réglés à J0" if paid else "Paiement incomplet à J0"))
    neutral = res.client_receipt_exposure_usd <= TOL
    checks.append(Check("Neutralisation du risque de change sur l'encaissement", neutral,
                        "Encaissement client entièrement neutralisé" if neutral else
                        f"{_f(res.client_receipt_exposure_usd, 0)} USD d'encaissement restent exposés au cours futur"))
    ok_mad = res.credit_mad_used <= lim.mad_credit_line + TOL
    ok_usd = res.credit_usd_used <= lim.usd_credit_line + TOL
    checks.append(Check("Respect des limites de financement", ok_mad and ok_usd,
                        f"MAD utilisé {_f(res.credit_mad_used, 0)} / {_f(lim.mad_credit_line, 0)} ; "
                        f"USD utilisé {_f(res.credit_usd_used, 0)} / {_f(lim.usd_credit_line, 0)}"))
    tol_usd = 0.0 if lim.strict_zero_exposure else lim.residual_tolerance_pct / 100.0 * N
    ok_res = res.residual_exposure_usd <= tol_usd + TOL
    checks.append(Check("Exposition résiduelle dans la tolérance de la politique", ok_res,
                        f"Exposition résiduelle {_f(res.residual_exposure_usd, 2)} USD "
                        f"(tolérance {_f(tol_usd, 2)} USD)"))
    ok_liq = res.liquidity_j0_mad <= lim.liquidity_cap_mad + TOL
    checks.append(Check("Plafond d'immobilisation de trésorerie MAD", ok_liq,
                        f"Trésorerie immobilisée {_f(res.liquidity_j0_mad, 0)} MAD "
                        f"(plafond {_f(lim.liquidity_cap_mad, 0)} MAD)", hard=lim.liquidity_hard))
    return checks


def _scores(results: dict[str, StrategyResult], codes: list[str], inp: CaseInputs, ref_mad: float) -> pd.DataFrame:
    w = inp.weights.normalized()
    costs = pd.Series({c: results[c].total_cost_mad for c in codes})
    if costs.min() > 0:
        cost_score = 100.0 * costs.min() / costs
    else:
        span = costs.max() - costs.min()
        cost_score = 100.0 * (costs.max() - costs) / span if span > 0 else pd.Series(100.0, index=costs.index)
    tol_usd = 0.0 if inp.limits.strict_zero_exposure else inp.limits.residual_tolerance_pct / 100.0 * inp.tx.usd_payment
    rows = {}
    for c in codes:
        r = results[c]
        liq = 100.0 * (1.0 - min(r.liquidity_j0_mad / ref_mad, 1.0)) if ref_mad > 0 else 100.0
        if tol_usd > 0:
            risk = 100.0 * (1.0 - min(r.residual_exposure_usd / tol_usd, 1.0))
        else:
            risk = 100.0 if r.residual_exposure_usd <= TOL else 0.0
        simp = float(inp.weights.simplicity_scores.get(c, 50.0))
        total = (w["cost"] * cost_score[c] + w["liquidity"] * liq + w["risk"] * risk + w["simplicity"] * simp)
        rows[c] = {"Score coût": cost_score[c], "Score liquidité": liq, "Score risque": risk,
                   "Score simplicité": simp, "Score global": total}
    return pd.DataFrame(rows).T


def decide(ctx: FxContext, results: dict[str, StrategyResult]) -> DecisionResult:
    inp = ctx.inp
    checks = {c: check_strategy(results[c], ctx) for c in STRATEGY_CODES}
    admissible, excluded, warnings = [], {}, {}
    for c in STRATEGY_CODES:
        hard_fail = [k for k in checks[c] if k.hard and not k.passed]
        soft_fail = [k for k in checks[c] if (not k.hard) and not k.passed]
        if hard_fail:
            excluded[c] = [f"{k.name} : {k.detail}" for k in hard_fail]
        else:
            admissible.append(c)
        if soft_fail:
            warnings[c] = [f"{k.name} : {k.detail}" for k in soft_fail]

    ref = inp.tx.usd_payment * ctx.spot.ask
    table = pd.DataFrame(index=list(STRATEGY_CODES))
    table["Stratégie"] = [results[c].name for c in table.index]
    table["Origine"] = [results[c].origin for c in table.index]
    table["Admissible"] = [c in admissible for c in table.index]
    table["Coût total (MAD)"] = [results[c].total_cost_mad for c in table.index]
    table["Liquidité J0 (MAD)"] = [results[c].liquidity_j0_mad for c in table.index]
    table["Exposition résiduelle (USD)"] = [results[c].residual_exposure_usd for c in table.index]
    ranking: list[str] = []
    if admissible:
        sc = _scores(results, admissible, inp, ref)
        table = table.join(sc)
        table["Rang"] = table["Score global"].rank(ascending=False, method="min")
        ranking = sorted(admissible, key=lambda c: (-table.loc[c, "Score global"], results[c].total_cost_mad))
    recommended = ranking[0] if ranking else None

    justification, banks, risks = _justify(ctx, results, table, recommended, ranking, excluded, warnings)
    return DecisionResult(table, checks, admissible, excluded, recommended, ranking, justification, banks, risks, warnings)


def ranking_robustness(ctx: FxContext, results: dict[str, StrategyResult], n: int = 2000, seed: int = 7) -> pd.Series:
    """Part des tirages de pondérations (Dirichlet uniforme) pour lesquels chaque stratégie arrive première."""
    base = decide(ctx, results)
    if not base.admissible:
        return pd.Series(dtype=float)
    rng = np.random.default_rng(seed)
    codes = base.admissible
    sc = base.table.loc[codes, ["Score coût", "Score liquidité", "Score risque", "Score simplicité"]].values
    w = rng.dirichlet(np.ones(4), size=n)
    winners = np.argmax(w @ sc.T, axis=1)
    return pd.Series({c: float((winners == i).mean()) for i, c in enumerate(codes)}).sort_values(ascending=False)


def _f(x: float, d: int = 2) -> str:
    """Format français : espace fine insécable pour les milliers, virgule décimale."""
    return f"{x:,.{d}f}".replace(",", "\u202f").replace(".", ",")


def _fmt(x: float) -> str:
    return _f(x, 2)


def _justify(ctx, results, table, rec, ranking, excluded, warnings):
    inp, tx = ctx.inp, ctx.inp.tx
    if rec is None:
        msg = ("Aucune stratégie ne satisfait simultanément les contraintes obligatoires de la direction. "
               "Assouplir une contrainte (tolérance, lignes de crédit) ou négocier un instrument complémentaire.")
        return msg, [], ["Aucune stratégie admissible"]
    r = results[rec]
    lines = [
        f"La stratégie recommandée est « {r.name} » (stratégie {rec}, {r.origin.lower()}).",
        f"Elle respecte toutes les contraintes obligatoires : paiement intégral du fournisseur à J0, encaissement client "
        f"neutralisé, limites de financement respectées.",
        f"Son coût économique total à J+{tx.days} ressort à {_fmt(r.total_cost_mad)} MAD pour une liquidité MAD "
        f"immobilisée à J0 de {_fmt(r.liquidity_j0_mad)} MAD et une exposition résiduelle de "
        f"{_fmt(r.residual_exposure_usd)} USD.",
    ]
    if len(ranking) > 1:
        sec = results[ranking[1]]
        s1 = f"{table.loc[rec, 'Score global']:.1f}".replace(".", ",")
        s2 = f"{table.loc[ranking[1], 'Score global']:.1f}".replace(".", ",")
        lines.append(f"Elle devance « {sec.name} » ({rec} : {s1} points contre {s2}).")
    for c, why in excluded.items():
        lines.append(f"Exclue : {results[c].name} - {why[0]}.")
    for c, w in warnings.items():
        lines.append(f"Alerte : {results[c].name} - {w[0]}.")
    return " ".join(lines), list(r.bank_conditions), list(r.risks)
