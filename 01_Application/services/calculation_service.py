"""Service de calcul : relie les paramètres de l'interface (dict JSON) au moteur financier.

Les pages Dash n'appellent jamais directement les formules : elles passent par `compute()`.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any

import pandas as pd

from config.settings import (ACADEMIC_QUOTES, ACADEMIC_RATES, DEFAULT_LIMITS, DEFAULT_MC, DEFAULT_SCENARIOS,
                             DEFAULT_SIMPLICITY, DEFAULT_WEIGHTS)
from core import cash_flow, scenario_engine
from core.decision_engine import DecisionResult, decide, ranking_robustness
from core.fx_pricing import forward_table
from core.hedging import (FxContext, build_context, check_no_double_counting, currency_choice, run_all)
from core.market_rates import market_table, rates_table
from models.market_data import MarketSnapshot, Quote, Rate
from models.strategy import CaseInputs, Fees, Limits, Weights
from models.transaction import Transaction


def default_scenarios_for(spot_bid: float) -> dict[str, float]:
    """Scénarios pédagogiques (9,00 ... 10,90) recentrés proportionnellement sur le spot acheteur courant."""
    k = spot_bid / ACADEMIC_QUOTES["USD/MAD"][0]
    return {n: round(v * k, 4) for n, v in DEFAULT_SCENARIOS.items()}


def default_params() -> dict[str, Any]:
    """Paramètres de l'Academic Case Mode (Dossier 4)."""
    p: dict[str, Any] = {
        "mode": "academic",
        "source": "Dossier 4 - données pédagogiques",
        "as_of": "Données pédagogiques du dossier (non datées)",
        "nature": "Cotations acheteur/vendeur proposées par la banque (cas d'étude)",
        "usd_payment": 100_000.0, "usd_receipt": 100_000.0, "eur_payment_alt": 92_000.0,
        "days": 60, "basis": 360, "delay_days": 0, "hedge_ratio": 1.0,
        "usd_bid": ACADEMIC_QUOTES["USD/MAD"][0], "usd_ask": ACADEMIC_QUOTES["USD/MAD"][1],
        "eur_bid": ACADEMIC_QUOTES["EUR/MAD"][0], "eur_ask": ACADEMIC_QUOTES["EUR/MAD"][1],
        "mad_dep": ACADEMIC_RATES["MAD"][0], "mad_bor": ACADEMIC_RATES["MAD"][1],
        "usd_dep": ACADEMIC_RATES["USD"][0], "usd_bor": ACADEMIC_RATES["USD"][1],
        "eur_dep": ACADEMIC_RATES["EUR"][0], "eur_bor": ACADEMIC_RATES["EUR"][1],
        "comm_spot_bps": 0.0, "comm_forward_bps": 0.0, "comm_swap_bps": 0.0,
        "comm_usd_loan_bps": 0.0, "comm_mad_loan_bps": 0.0, "guarantee_pct": 0.0,
        "mad_credit_line": DEFAULT_LIMITS["mad_credit_line"], "usd_credit_line": DEFAULT_LIMITS["usd_credit_line"],
        "liquidity_cap_mad": DEFAULT_LIMITS["liquidity_cap_mad"], "liquidity_hard": False,
        "residual_tolerance_pct": DEFAULT_LIMITS["residual_tolerance_pct"], "strict_zero_exposure": False,
        "w_cost": DEFAULT_WEIGHTS["cost"], "w_liquidity": DEFAULT_WEIGHTS["liquidity"],
        "w_risk": DEFAULT_WEIGHTS["risk"], "w_simplicity": DEFAULT_WEIGHTS["simplicity"],
        "simplicity": dict(DEFAULT_SIMPLICITY),
        "future_bid": None, "future_spread": None, "forward_shift": 0.0, "funding_a": "cash", "discount_rate": None,
        "scenarios": dict(DEFAULT_SCENARIOS),
        "vol_annual": DEFAULT_MC["vol_annual"], "n_sims": DEFAULT_MC["n_sims"], "target_cost": DEFAULT_MC["target_cost"],
    }
    return p


def inputs_from_params(p: dict[str, Any]) -> CaseInputs:
    d = {**default_params(), **(p or {})}
    quotes = {"USD/MAD": Quote(pair="USD/MAD", bid=d["usd_bid"], ask=d["usd_ask"]),
              "EUR/MAD": Quote(pair="EUR/MAD", bid=d["eur_bid"], ask=d["eur_ask"])}
    rates = {c: Rate(ccy=c, deposit=d[f"{c.lower()}_dep"], borrow=d[f"{c.lower()}_bor"]) for c in ("MAD", "USD", "EUR")}
    snap = MarketSnapshot(mode=d["mode"], source=d["source"], as_of=d["as_of"], nature=d["nature"],
                          quotes=quotes, rates=rates,
                          notes=[] if d["mode"] == "academic" else
                          ["Mode marché : cours moyens de référence + spread hypothétique ; taux pédagogiques."])
    tx = Transaction(usd_payment=d["usd_payment"], usd_receipt=d["usd_receipt"], eur_payment_alt=d["eur_payment_alt"],
                     days=int(d["days"]), basis=int(d["basis"]), delay_days=int(d["delay_days"]),
                     hedge_ratio=d["hedge_ratio"])
    fees = Fees(**{k: d[k] for k in ("comm_spot_bps", "comm_forward_bps", "comm_swap_bps", "comm_usd_loan_bps",
                                      "comm_mad_loan_bps", "guarantee_pct")})
    limits = Limits(mad_credit_line=d["mad_credit_line"], usd_credit_line=d["usd_credit_line"],
                    liquidity_cap_mad=d["liquidity_cap_mad"], liquidity_hard=bool(d["liquidity_hard"]),
                    residual_tolerance_pct=d["residual_tolerance_pct"],
                    strict_zero_exposure=bool(d["strict_zero_exposure"]))
    weights = Weights(cost=d["w_cost"], liquidity=d["w_liquidity"], risk=d["w_risk"], simplicity=d["w_simplicity"],
                      simplicity_scores=dict(d["simplicity"]))
    return CaseInputs(snapshot=snap, tx=tx, fees=fees, limits=limits, weights=weights, future_bid=d["future_bid"],
                      future_spread=d["future_spread"], forward_shift=d["forward_shift"], funding_a=d["funding_a"],
                      discount_rate=d["discount_rate"])


@dataclass
class Bundle:
    params: dict[str, Any]
    inp: CaseInputs
    ctx: FxContext
    results: dict
    decision: DecisionResult
    currency: dict
    scen_costs: pd.DataFrame
    scen_details: pd.DataFrame
    shocks: pd.DataFrame
    breakevens: dict
    flows: list
    positions: pd.DataFrame
    mismatch: dict
    market_df: pd.DataFrame
    rates_df: pd.DataFrame
    forwards_df: pd.DataFrame
    risk_register: pd.DataFrame
    robustness: pd.Series
    funding_need_mad: float
    double_counting_ok: bool = True
    messages: list[str] = field(default_factory=list)

    @property
    def best(self):
        return self.results[self.decision.recommended] if self.decision.recommended else None


def compute_from_inputs(inp: CaseInputs, params: dict[str, Any] | None = None) -> Bundle:
    params = params or default_params()
    ctx = build_context(inp)
    results = run_all(ctx)
    decision = decide(ctx, results)
    scen = {**DEFAULT_SCENARIOS, **(params.get("scenarios") or {})}
    flows = cash_flow.base_flows(inp.tx)
    return Bundle(
        params=params, inp=inp, ctx=ctx, results=results, decision=decision, currency=currency_choice(ctx),
        scen_costs=scenario_engine.scenario_costs(ctx, scen), scen_details=scenario_engine.scenario_details(ctx, scen),
        shocks=scenario_engine.shock_costs(ctx), breakevens=scenario_engine.breakevens(ctx), flows=flows,
        positions=cash_flow.position_by_maturity(flows), mismatch=cash_flow.timing_mismatch(inp.tx, inp.snapshot),
        market_df=market_table(inp.snapshot), rates_df=rates_table(inp.snapshot),
        forwards_df=forward_table([ctx.fwd_usd, ctx.fwd_eur]),
        risk_register=cash_flow.risk_register(inp.tx, inp.snapshot), robustness=ranking_robustness(ctx, results),
        funding_need_mad=cash_flow.funding_need_mad(flows, inp.snapshot),
        double_counting_ok=all(check_no_double_counting(r) for r in results.values()),
    )


@lru_cache(maxsize=64)
def _compute_cached(key: str) -> Bundle:
    p = json.loads(key)
    return compute_from_inputs(inputs_from_params(p), p)


def compute(params: dict[str, Any] | None = None) -> Bundle:
    """Point d'entrée unique. Les erreurs de validation remontent sous forme de ValueError lisible."""
    p = {**default_params(), **(params or {})}
    return _compute_cached(json.dumps(p, sort_keys=True, default=str))


def validate_params(params: dict[str, Any]) -> list[str]:
    """Retourne la liste des erreurs de saisie (vide si les paramètres sont valides)."""
    try:
        compute(params)
        return []
    except Exception as exc:  # noqa: BLE001
        msg = str(exc).replace("\n", " ")
        return [msg]
