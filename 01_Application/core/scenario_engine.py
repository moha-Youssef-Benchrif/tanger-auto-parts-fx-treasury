"""Scénarios de change, chocs, seuils de rentabilité et analyse de sensibilité (Phase 5)."""
from __future__ import annotations

from typing import Callable, Iterable, Optional

import numpy as np
import pandas as pd

from config.settings import DEFAULT_SCENARIOS, DEFAULT_SHOCKS
from core.hedging import STRATEGY_CODES, FxContext, affine_coeffs, build_context, evaluate_strategy, run_all
from models.strategy import CaseInputs

# --------------------------------------------------------------------------
# Scénarios et chocs
# --------------------------------------------------------------------------

def scenario_costs(ctx: FxContext, scenarios: Optional[dict[str, float]] = None,
                   asks: Optional[dict[str, float]] = None) -> pd.DataFrame:
    """Coût économique total (MAD, à J+horizon) de chaque stratégie, par scénario.

    `scenarios` : nom -> cours USD/MAD acheteur futur. `asks` : cours vendeur futur optionnel par scénario
    (sinon acheteur + spread futur). Retourne un DataFrame large (index = stratégie).
    """
    scenarios = scenarios or DEFAULT_SCENARIOS
    out = {}
    for name, bid in scenarios.items():
        ask = (asks or {}).get(name)
        out[name] = {c: evaluate_strategy(c, ctx, bid, ask).total_cost_mad for c in STRATEGY_CODES}
    df = pd.DataFrame(out)
    df.index.name = "Stratégie"
    return df


def scenario_details(ctx: FxContext, scenarios: Optional[dict[str, float]] = None) -> pd.DataFrame:
    """Format long : gain/perte de change, coût, impact trésorerie, exposition par stratégie et scénario."""
    scenarios = scenarios or DEFAULT_SCENARIOS
    rows = []
    s_ask = ctx.spot.ask
    for name, bid in scenarios.items():
        for c in STRATEGY_CODES:
            r = evaluate_strategy(c, ctx, bid)
            fx_gain = ctx.inp.tx.usd_receipt * bid - ctx.inp.tx.usd_payment * s_ask if c == "A" else np.nan
            rows.append(
                {
                    "Scénario": name,
                    "USD/MAD acheteur futur": bid,
                    "USD/MAD vendeur futur": r.fut_ask,
                    "Stratégie": c,
                    "Nom": r.name,
                    "Gain/perte de change (A)": fx_gain,
                    "Coût nominal": r.nominal_cost_mad,
                    "Coût total": r.total_cost_mad,
                    "Impact trésorerie J+h": -r.total_cost_mad,
                    "Exposition résiduelle (USD)": r.residual_exposure_usd,
                }
            )
    return pd.DataFrame(rows)


def shock_costs(ctx: FxContext, shocks: Iterable[float] = DEFAULT_SHOCKS) -> pd.DataFrame:
    """Coût total par stratégie pour des chocs relatifs sur le cours acheteur central (spot acheteur)."""
    base = ctx.future()[0]
    cols = {}
    for s in shocks:
        bid = base * (1.0 + s)
        cols[f"{s:+.0%}"] = {c: evaluate_strategy(c, ctx, bid).total_cost_mad for c in STRATEGY_CODES}
    df = pd.DataFrame(cols)
    df.index.name = "Stratégie"
    return df


def summary_stats(table: pd.DataFrame) -> pd.DataFrame:
    """Coût minimal / maximal / amplitude / écart au minimum par stratégie, sur un tableau de scénarios."""
    s = pd.DataFrame({"Coût min": table.min(axis=1), "Coût max": table.max(axis=1)})
    s["Amplitude"] = s["Coût max"] - s["Coût min"]
    s["Coût central"] = table.get("Central", table.iloc[:, len(table.columns) // 2])
    return s


def breakevens(ctx: FxContext) -> dict[str, float]:
    """Seuils de rentabilité (cours USD/MAD acheteur futur) entre stratégies."""
    co = {c: affine_coeffs(ctx, c) for c in STRATEGY_CODES}
    spr = ctx.inp.future_spread if ctx.inp.future_spread is not None else ctx.spot.spread_abs

    def solve(a_code: str, target: float) -> float:
        a, b = co[a_code]
        return (target - a) / b if abs(b) > 1e-12 else float("nan")

    d_cost = co["D"][0]
    b_cost = co["B"][0]
    e_cost = co["E"][0]
    x_c_d = solve("C", d_cost)
    return {
        "A = B (cours acheteur futur)": solve("A", b_cost),
        "A = D (cours acheteur futur)": solve("A", d_cost),
        "A = E (cours acheteur futur)": solve("A", e_cost),
        "C = D (cours acheteur futur)": x_c_d,
        "C = D (cours vendeur futur)": x_c_d + spr,
        "Cours à terme acheteur (référence)": ctx.fwd_usd.bid,
        "Cours à terme vendeur (référence)": ctx.fwd_usd.ask,
    }


# --------------------------------------------------------------------------
# Sensibilité
# --------------------------------------------------------------------------

def _scale_amounts(inp: CaseInputs, k: float) -> CaseInputs:
    tx = inp.tx.model_copy(update={"usd_payment": inp.tx.usd_payment * k, "usd_receipt": inp.tx.usd_receipt * k,
                                   "eur_payment_alt": inp.tx.eur_payment_alt * k})
    return inp.model_copy(update={"tx": tx})


def _tx(**kw) -> Callable[[CaseInputs, float], CaseInputs]:
    def f(inp: CaseInputs, v: float) -> CaseInputs:
        (field,) = kw.keys()
        val = int(round(v)) if field in ("days", "delay_days") else v
        return inp.model_copy(update={"tx": inp.tx.model_copy(update={field: val})})
    return f


def _spot_shift(inp: CaseInputs, rel: float) -> CaseInputs:
    q = inp.snapshot.quote("USD/MAD")
    snap = inp.snapshot.with_quote("USD/MAD", bid=q.bid * (1 + rel), ask=q.ask * (1 + rel))
    fb = inp.future_bid
    return inp.model_copy(update={"snapshot": snap, "future_bid": fb})


def _rate_shift(ccy: str, field: str) -> Callable[[CaseInputs, float], CaseInputs]:
    def f(inp: CaseInputs, delta: float) -> CaseInputs:
        r = inp.snapshot.rate(ccy)
        kw = {field: getattr(r, field) + delta}
        return inp.model_copy(update={"snapshot": inp.snapshot.with_rate(ccy, **kw)})
    return f


def _commission(inp: CaseInputs, bps_value: float) -> CaseInputs:
    fees = inp.fees.model_copy(update=dict(comm_spot_bps=bps_value, comm_forward_bps=bps_value, comm_swap_bps=bps_value,
                                           comm_usd_loan_bps=bps_value, comm_mad_loan_bps=bps_value))
    return inp.model_copy(update={"fees": fees})


def _fwd_shift(inp: CaseInputs, v: float) -> CaseInputs:
    return inp.model_copy(update={"forward_shift": v})


# clé -> (libellé, fonction d'application, valeur basse, valeur haute, valeur de base, unité)
SENSITIVITY_VARS: dict[str, tuple] = {
    "amount": ("Montant de la transaction", _scale_amounts, 0.5, 1.5, 1.0, "× montant"),
    "days": ("Durée du financement", _tx(days=0), 30, 90, 60, "jours"),
    "spot": ("Cours spot USD/MAD", _spot_shift, -0.02, 0.02, 0.0, "variation relative"),
    "mad_borrow": ("Taux d'emprunt MAD", _rate_shift("MAD", "borrow"), -0.005, 0.005, 0.0, "pp"),
    "usd_borrow": ("Taux d'emprunt USD", _rate_shift("USD", "borrow"), -0.005, 0.005, 0.0, "pp"),
    "mad_deposit": ("Taux de placement MAD", _rate_shift("MAD", "deposit"), -0.005, 0.005, 0.0, "pp"),
    "fwd_points": ("Points de terme (décalage)", _fwd_shift, -0.02, 0.02, 0.0, "MAD"),
    "commission": ("Commissions bancaires", _commission, 0.0, 20.0, 0.0, "pb"),
    "delay": ("Retard d'encaissement", _tx(delay_days=0), 0, 30, 0, "jours"),
    "hedge": ("Proportion couverte", _tx(hedge_ratio=0), 0.5, 1.0, 1.0, "ratio"),
}


def apply_variable(inp: CaseInputs, key: str, value: float) -> CaseInputs:
    label, fn, *_ = SENSITIVITY_VARS[key]
    if key == "days":
        return fn(inp, value)
    return fn(inp, value)


def _costs_for(inp: CaseInputs, fut_bid: Optional[float] = None) -> dict[str, float]:
    ctx = build_context(inp)
    return {c: evaluate_strategy(c, ctx, fut_bid).total_cost_mad for c in STRATEGY_CODES}


def tornado(inp: CaseInputs, code: str) -> pd.DataFrame:
    """Impact sur le coût total de `code` de chaque variable (valeur basse / haute), trié par amplitude."""
    base = _costs_for(inp)[code]
    rows = []
    for key, (label, fn, lo, hi, base_v, unit) in SENSITIVITY_VARS.items():
        try:
            c_lo = _costs_for(fn(inp, lo))[code]
            c_hi = _costs_for(fn(inp, hi))[code]
        except ValueError:
            continue
        rows.append({"Variable": label, "Clé": key, "Bas": lo, "Haut": hi, "Unité": unit,
                     "Coût bas": c_lo, "Coût haut": c_hi, "Δ bas": c_lo - base, "Δ haut": c_hi - base,
                     "Amplitude": abs(c_hi - c_lo)})
    df = pd.DataFrame(rows).sort_values("Amplitude", ascending=True).reset_index(drop=True)
    df.attrs["base"] = base
    return df


def sensitivity_curve(inp: CaseInputs, key: str, values: Iterable[float]) -> pd.DataFrame:
    """Coût total de chaque stratégie quand la variable `key` prend chacune des `values`."""
    rows = []
    for v in values:
        try:
            costs = _costs_for(apply_variable(inp, key, v))
        except ValueError:
            continue
        rows.append({"valeur": v, **costs})
    return pd.DataFrame(rows)


def surface_grid(inp: CaseInputs, code: str, days_values: Iterable[int], bid_values: Iterable[float]) -> np.ndarray:
    """Surface du coût total (durée x cours acheteur futur) pour la stratégie `code`."""
    z = np.zeros((len(list(days_values)), len(list(bid_values))))
    days_values, bid_values = list(days_values), list(bid_values)
    for i, d in enumerate(days_values):
        ctx = build_context(inp.model_copy(update={"tx": inp.tx.model_copy(update={"days": int(d)})}))
        a, b = affine_coeffs(ctx, code)
        z[i, :] = a + b * np.asarray(bid_values)
    return z
