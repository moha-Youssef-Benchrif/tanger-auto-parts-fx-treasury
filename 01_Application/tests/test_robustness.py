"""Tests de robustesse : saisies invalides, cas limites, couverture partielle, retards, contraintes, exports."""
import io
import math

import numpy as np
import pandas as pd
import pytest
from pydantic import ValidationError

from core import cash_flow, scenario_engine
from core.decision_engine import decide, ranking_robustness
from core.financing import discount_factor, mad_funding_cost, simple_interest
from core.fx_pricing import cip_residual, forward_rate, year_fraction
from core.hedging import (STRATEGY_CODES, affine_coeffs, build_context, check_no_double_counting, evaluate_strategy,
                          run_all)
from core.market_rates import cross_eur_usd, mid_price, spread_abs, spread_rel
from core.risk_engine import estimate_volatility, monte_carlo, risk_metrics, simulate_future_bid
from models.market_data import MarketSnapshot, Quote, Rate
from models.strategy import CaseInputs, Fees, Limits, Weights
from models.transaction import Transaction
from services.calculation_service import compute, default_params, inputs_from_params, validate_params
from services.market_data_service import (load_real_market_file, manual_snapshot, market_snapshot_from_file,
                                          real_data_gap_table)


# ----------------------------------------------------------------- saisies invalides
@pytest.mark.parametrize("field,val", [("usd_payment", 0), ("usd_payment", -5), ("usd_receipt", 0),
                                       ("eur_payment_alt", -1), ("days", 0), ("days", -3), ("days", 5000),
                                       ("basis", 366), ("delay_days", -1), ("hedge_ratio", 1.2), ("hedge_ratio", -0.1)])
def test_transaction_invalid_inputs(field, val):
    with pytest.raises(ValidationError):
        Transaction(**{field: val})


def test_unsupported_currency_and_pair():
    with pytest.raises(ValidationError):
        Quote(pair="GBP/MAD", bid=1, ask=1.1)
    with pytest.raises(ValidationError):
        Rate(ccy="JPY", deposit=0.01, borrow=0.02)
    with pytest.raises(ValidationError):
        Quote(pair="USD-MAD", bid=9, ask=9.1)


def test_inconsistent_quotes_negative_spread():
    with pytest.raises(ValidationError, match="spread négatif"):
        Quote(pair="USD/MAD", bid=9.95, ask=9.90)
    with pytest.raises(ValueError):
        spread_abs(9.95, 9.90)
    with pytest.raises(ValidationError):
        Quote(pair="USD/MAD", bid=0, ask=9.9)


def test_rates_zero_negative_and_inconsistent():
    r0 = Rate(ccy="MAD", deposit=0.0, borrow=0.0)           # taux nuls admis
    rn = Rate(ccy="EUR", deposit=-0.005, borrow=-0.001)     # taux négatifs admis
    assert r0.borrow == 0 and rn.deposit < 0
    with pytest.raises(ValidationError):
        Rate(ccy="MAD", deposit=0.04, borrow=0.02)          # emprunt < placement


def test_missing_data():
    with pytest.raises(ValidationError, match="manquante"):
        MarketSnapshot(quotes={"USD/MAD": Quote(pair="USD/MAD", bid=9.9, ask=9.94)}, rates={})
    with pytest.raises(FileNotFoundError):
        load_real_market_file("fichier_inexistant.csv")


def test_zero_rates_forward_equals_spot():
    snap = MarketSnapshot.academic()
    snap = snap.with_rate("MAD", 0.0, 0.0).with_rate("USD", 0.0, 0.0)
    f = forward_rate(snap.quote("USD/MAD"), snap.rate("MAD"), snap.rate("USD"), 60, 360)
    assert f.bid == pytest.approx(9.90) and f.ask == pytest.approx(9.94)


def test_division_by_zero_and_invalid_maturity():
    with pytest.raises(ZeroDivisionError):
        spread_rel(0.0, 0.0)
    snap = MarketSnapshot.academic()
    with pytest.raises(ValueError):
        forward_rate(snap.quote("USD/MAD"), snap.rate("MAD"), snap.rate("USD"), 0)
    with pytest.raises(ValueError):
        year_fraction(10, 364)
    crazy = Rate(ccy="USD", deposit=-0.9, borrow=-0.9)
    with pytest.raises(ZeroDivisionError):
        forward_rate(snap.quote("USD/MAD"), snap.rate("MAD"), crazy, 3650, 360)
    with pytest.raises(ZeroDivisionError):
        discount_factor(-0.9, 3650, 360)


def test_unknown_strategy_and_funding_mode(ctx):
    with pytest.raises(ValueError):
        evaluate_strategy("Z", ctx)
    with pytest.raises(ValueError):
        mad_funding_cost(1000, "gift", 0.01, 0.02, 10)


def test_validate_params_reports_errors():
    assert validate_params(default_params()) == []
    bad = {**default_params(), "usd_bid": 9.95, "usd_ask": 9.90}
    assert validate_params(bad)
    assert validate_params({**default_params(), "days": 0})


# ----------------------------------------------------------------- conventions de marché
def test_mid_spreads_and_cross():
    assert mid_price(9.9, 9.94) == pytest.approx(9.92)
    assert spread_abs(9.9, 9.94) == pytest.approx(0.04)
    assert spread_rel(9.9, 9.94) == pytest.approx(0.04 / 9.92)
    snap = MarketSnapshot.academic()
    cr = cross_eur_usd(snap.quote("EUR/MAD"), snap.quote("USD/MAD"))
    assert cr.bid < cr.ask


def test_cip_residual_zero_and_basis_configurable(ctx):
    f = ctx.fwd_usd
    assert cip_residual(9.90, f.bid, 0.025, 0.045, 60, 360) == pytest.approx(0.0, abs=1e-12)
    inp365 = CaseInputs(tx=Transaction(basis=365))
    c365 = build_context(inp365)
    assert c365.fwd_usd.bid != pytest.approx(ctx.fwd_usd.bid, abs=1e-9)
    assert year_fraction(60, 365) == pytest.approx(60 / 365)


def test_simple_interest_and_no_rounding():
    assert simple_interest(994_000, 0.03, 60, 360) == pytest.approx(4970.0)
    # précision complète : pas d'arrondi intermédiaire
    assert build_context(CaseInputs()).fwd_usd.bid == pytest.approx(9.867245657568239, abs=1e-12)


# ----------------------------------------------------------------- scénarios
def test_scenario_changes_move_strategy_a_not_hedged(ctx):
    tbl = scenario_engine.scenario_costs(ctx)
    assert tbl.loc["A", "Très défavorable"] > tbl.loc["A", "Central"] > tbl.loc["A", "Très favorable"]
    for c in ("B", "D", "E"):
        assert tbl.loc[c].nunique() == 1 or np.ptp(tbl.loc[c].values) < 1e-6   # coûts figés
    assert tbl.loc["C"].is_monotonic_increasing                                 # C : vendeur futur plus élevé = plus cher


def test_central_scenario_equals_default(ctx):
    r_default = run_all(ctx)
    r_central = {c: evaluate_strategy(c, ctx, 9.90) for c in STRATEGY_CODES}
    for c in STRATEGY_CODES:
        assert r_central[c].total_cost_mad == pytest.approx(r_default[c].total_cost_mad)


def test_separate_future_bid_and_ask(ctx):
    r1 = evaluate_strategy("C", ctx, 9.90, 9.94)
    r2 = evaluate_strategy("C", ctx, 9.90, 10.50)
    assert r2.total_cost_mad == pytest.approx(750 * 10.50)
    assert r1.total_cost_mad < r2.total_cost_mad
    with pytest.raises(ValueError):
        evaluate_strategy("C", ctx, 9.90, 9.50)


def test_affine_property(ctx):
    for c in STRATEGY_CODES:
        a, b = affine_coeffs(ctx, c)
        for x in (9.0, 9.9, 10.9):
            spr = ctx.spot.spread_abs
            assert evaluate_strategy(c, ctx, x, x + spr).total_cost_mad == pytest.approx(a + b * x, abs=1e-6)


def test_shocks_and_breakevens(ctx):
    shocks = scenario_engine.shock_costs(ctx)
    assert list(shocks.columns)[0] == "-15%" and list(shocks.columns)[-1] == "+15%"
    be = scenario_engine.breakevens(ctx)
    assert be["A = B (cours acheteur futur)"] == pytest.approx(ctx.fwd_usd.bid, abs=1e-9)  # A = B exactement au terme acheteur
    x = be["C = D (cours vendeur futur)"]
    assert evaluate_strategy("C", ctx, x - ctx.spot.spread_abs, x).total_cost_mad == pytest.approx(
        evaluate_strategy("D", ctx).total_cost_mad, abs=1e-6)


def test_tornado_and_sensitivity_curve(inp):
    tor = scenario_engine.tornado(inp, "B")
    assert {"Montant de la transaction", "Durée du financement", "Retard d'encaissement"} <= set(tor["Variable"])
    curve = scenario_engine.sensitivity_curve(inp, "days", [30, 60, 90])
    assert curve["E"].is_monotonic_increasing


# ----------------------------------------------------------------- couverture partielle, retards, frais
def test_partial_hedge_interpolates_between_A_and_B(inp):
    base = build_context(inp)
    def cost(h, x=9.40):
        i = inp.model_copy(update={"tx": inp.tx.model_copy(update={"hedge_ratio": h})})
        return evaluate_strategy("B", build_context(i), x).total_cost_mad
    c0, c5, c1 = cost(0.0), cost(0.5), cost(1.0)
    assert c5 == pytest.approx((c0 + c1) / 2, abs=1e-6)
    assert c0 == pytest.approx(evaluate_strategy("A", base, 9.40).total_cost_mad, abs=1e-6)  # h=0 -> A
    r = evaluate_strategy("B", build_context(inp.model_copy(update={"tx": inp.tx.model_copy(update={"hedge_ratio": 0.6})})))
    assert r.client_receipt_exposure_usd == pytest.approx(40_000)


def test_partial_hedge_excluded_by_policy(inp):
    i = inp.model_copy(update={"tx": inp.tx.model_copy(update={"hedge_ratio": 0.5})})
    c = build_context(i)
    d = decide(c, run_all(c))
    assert "B" in d.excluded and "E" in d.excluded


def test_payment_delay_increases_costs(inp):
    c0 = build_context(inp)
    i = inp.model_copy(update={"tx": inp.tx.model_copy(update={"delay_days": 30})})
    c30 = build_context(i)
    for code in ("A", "C", "D"):
        assert evaluate_strategy(code, c30).total_cost_mad > evaluate_strategy(code, c0).total_cost_mad
    assert evaluate_strategy("C", c30).details["delay_interest_usd"] == pytest.approx(100_000 * 0.045 * 30 / 360)


def test_fees_and_guarantee(inp):
    i = inp.model_copy(update={"fees": Fees(comm_swap_bps=10, comm_usd_loan_bps=5, comm_forward_bps=20, guarantee_pct=10)})
    c = build_context(i)
    assert evaluate_strategy("B", c).fees_mad == pytest.approx(994_000 * 10 / 1e4)
    d = evaluate_strategy("D", c)
    assert d.fees_mad > 0 and d.liquidity_j0_mad == pytest.approx(0.10 * d.details["forward_cost_mad"])
    with pytest.raises(ValidationError):
        Fees(comm_swap_bps=-1)


def test_no_double_counting(ctx):
    for r in run_all(ctx).values():
        assert check_no_double_counting(r)
    # B (cash) : opportunité seule ; E (prêt) : financement seul
    b, e = evaluate_strategy("B", ctx), evaluate_strategy("E", ctx)
    assert b.financing_cost_mad == 0 and b.opportunity_cost_mad > 0
    assert e.opportunity_cost_mad == 0 and e.financing_cost_mad > 0


def test_negative_rates_admissible_pipeline():
    p = {**default_params(), "eur_dep": -0.005, "eur_bor": -0.001, "usd_dep": -0.001, "usd_bor": 0.0}
    b = compute(p)
    assert b.ctx.fwd_usd.bid > 0


# ----------------------------------------------------------------- décision et contraintes
def test_decision_reference_case(ctx):
    d = decide(ctx, run_all(ctx))
    assert d.excluded.keys() == {"A"}
    assert d.recommended == "D"
    assert d.ranking[0] == "D" and set(d.ranking) == {"B", "C", "D", "E"}
    assert "neutralisation" in d.excluded["A"][0].lower()


def test_high_score_cannot_override_constraint(inp):
    """Une stratégie non conforme n'est jamais recommandée, même avec une pondération 100 % coût."""
    i = inp.model_copy(update={"weights": Weights(cost=1, liquidity=0, risk=0, simplicity=0)})
    c = build_context(i)
    res = run_all(c)
    assert res["A"].total_cost_mad < res["B"].total_cost_mad     # A a un coût central plus faible que B...
    d = decide(c, res)
    assert d.recommended != "A" and "A" in d.excluded


def test_strict_zero_exposure_excludes_c(inp):
    i = inp.model_copy(update={"limits": Limits(strict_zero_exposure=True)})
    c = build_context(i)
    d = decide(c, run_all(c))
    assert "C" in d.excluded


def test_funding_limits_exclude_strategies(inp):
    i = inp.model_copy(update={"limits": Limits(mad_credit_line=500_000, usd_credit_line=50_000)})
    c = build_context(i)
    d = decide(c, run_all(c))
    assert "E" in d.excluded and "C" in d.excluded and "D" in d.excluded
    assert d.recommended == "B"


def test_hard_liquidity_cap_excludes_cash_strategies(inp):
    i = inp.model_copy(update={"limits": Limits(liquidity_hard=True)})
    c = build_context(i)
    d = decide(c, run_all(c))
    assert "B" in d.excluded and "A" in d.excluded


def test_no_admissible_strategy(inp):
    i = inp.model_copy(update={"limits": Limits(mad_credit_line=0, usd_credit_line=0, liquidity_cap_mad=0, liquidity_hard=True)})
    c = build_context(i)
    d = decide(c, run_all(c))
    assert d.recommended is None and "Aucune" in d.justification


def test_weights_validation_and_normalisation():
    w = Weights(cost=3, liquidity=3.5, risk=2.5, simplicity=1)
    assert sum(w.normalized().values()) == pytest.approx(1.0)
    with pytest.raises(ValidationError):
        Weights(cost=0, liquidity=0, risk=0, simplicity=0)
    with pytest.raises(ValidationError):
        Weights(cost=-1)


def test_ranking_robustness_sums_to_one(ctx):
    rob = ranking_robustness(ctx, run_all(ctx))
    assert rob.sum() == pytest.approx(1.0) and rob.index[0] == "D"


# ----------------------------------------------------------------- flux, exposition
def test_cash_flow_positions(inp):
    flows = cash_flow.base_flows(inp.tx)
    assert cash_flow.net_position(flows)["USD"] == 0.0
    pos = cash_flow.position_by_maturity(flows)
    assert list(pos["Jour"]) == [0, 60] and pos["Cumul USD"].iloc[0] == -100_000
    assert cash_flow.funding_need_mad(flows, inp.snapshot) == pytest.approx(994_000)
    mm = cash_flow.timing_mismatch(inp.tx, inp.snapshot)
    assert mm["nominal_net_usd"] == 0 and mm["time_value_gap_usd"] < 0


# ----------------------------------------------------------------- risque probabiliste
def test_monte_carlo_properties(ctx):
    sims, dist, metrics = monte_carlo(ctx, vol_annual=0.06, n=10_000, seed=1)
    assert len(sims) == 10_000 and (sims > 0).all()
    assert dist["D"].std() == pytest.approx(0.0, abs=1e-6)       # coût garanti
    assert metrics.loc["A", "ES 95%"] >= metrics.loc["A", "VaR 95%"]
    assert metrics.loc["A", "Écart-type"] > metrics.loc["C", "Écart-type"] > 0
    s0 = ctx.future()[0]
    assert sims.mean() == pytest.approx(s0, rel=0.01)            # absence de dérive
    again = simulate_future_bid(s0, 0.06, 60, 360, 10_000, 1)
    assert np.allclose(sims, again)                              # reproductible
    with pytest.raises(ValueError):
        simulate_future_bid(-1, 0.06, 60)


def test_volatility_estimation():
    rng = np.random.default_rng(0)
    series = 10 * np.exp(np.cumsum(rng.normal(0, 0.06 / np.sqrt(252), 2000)))
    assert estimate_volatility(series) == pytest.approx(0.06, rel=0.1)
    with pytest.raises(ValueError):
        estimate_volatility([1, 2, 3])
    with pytest.raises(ValueError):
        estimate_volatility([1.0] * 10 + [-1.0] * 20)


def test_risk_metrics_target():
    m = risk_metrics(np.arange(1, 101), 0.95, target=90)
    assert m["P(coût > cible)"] == pytest.approx(0.10)


# ----------------------------------------------------------------- données de marché
def test_real_market_file_and_gaps():
    from config.settings import REAL_MARKET_FILE
    path = REAL_MARKET_FILE if REAL_MARKET_FILE.exists() else None
    df = load_real_market_file(path)
    gap = real_data_gap_table(df)
    assert (gap["Écart relatif (%)"] > 0).all()
    snap = market_snapshot_from_file()
    assert snap.mode == "market" and "MOYEN" in snap.nature
    assert snap.quote("USD/MAD").mid == pytest.approx(10.176)


def test_manual_snapshot_and_market_mode_pipeline():
    snap = manual_snapshot(10.15, 10.20, 11.00, 11.05, "2026-12-13")
    assert snap.quote("USD/MAD").spread_abs == pytest.approx(0.05)
    p = {**default_params(), "mode": "market", "usd_bid": 10.15, "usd_ask": 10.20, "eur_bid": 11.0, "eur_ask": 11.05}
    b = compute(p)
    assert b.inp.snapshot.mode == "market" and b.decision.recommended is not None


# ----------------------------------------------------------------- exports Excel (valeurs)
def test_excel_results_export(tmp_path):
    from services.excel_export import export_results_workbook
    out = tmp_path / "res.xlsx"
    export_results_workbook(compute(), out)
    xl = pd.ExcelFile(out)
    assert {"Synthese", "Strategies", "Scenarios", "Decision"} <= set(xl.sheet_names)
    strat = xl.parse("Strategies")
    assert strat["Coût total (MAD)"].iloc[3] == pytest.approx(7442.66, abs=0.01)
