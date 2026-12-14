"""Validation financière : résultats de référence du cahier des charges (intérêts simples, ACT/360, sans commissions).

Chaque valeur est RECALCULÉE ici indépendamment des fonctions du moteur (formules écrites en clair),
puis comparée (a) au résultat attendu de l'énoncé de validation et (b) au résultat du moteur.
"""
import pytest

from core.hedging import currency_choice, evaluate_strategy, run_all

TOL_MAD = 0.01
TOL_RATE = 1e-6

# --- recalcul indépendant (aucun import du moteur) ---------------------------------------
S_USD_BID, S_USD_ASK = 9.90, 9.94
S_EUR_BID, S_EUR_ASK = 10.80, 10.84
MAD_DEP, MAD_BOR = 0.025, 0.03
USD_DEP, USD_BOR = 0.04, 0.045
T = 60 / 360
N = 100_000

IND = {
    "pay_usd": N * S_USD_ASK,
    "pay_eur": 92_000 * S_EUR_ASK,
    "cross_bid": S_EUR_BID / S_USD_ASK,
    "cross_ask": S_EUR_ASK / S_USD_BID,
    "f_bid": S_USD_BID * (1 + MAD_DEP * T) / (1 + USD_BOR * T),
    "f_ask": S_USD_ASK * (1 + MAD_BOR * T) / (1 + USD_DEP * T),
}
IND["saving_usd"] = IND["pay_eur"] - IND["pay_usd"]
IND["swap_receipt"] = N * IND["f_bid"]
IND["swap_cost"] = IND["pay_usd"] - IND["swap_receipt"]
IND["mad_interest"] = IND["pay_usd"] * MAD_BOR * T
IND["swap_mad_loan"] = IND["swap_cost"] + IND["mad_interest"]
IND["usd_interest"] = N * USD_BOR * T
IND["loan_fwd"] = IND["usd_interest"] * IND["f_ask"]

EXPECTED = {  # énoncé de validation (Phase 11)
    "pay_usd": 994_000.00, "pay_eur": 997_280.00, "saving_usd": 3_280.00,
    "cross_bid": 1.086519, "cross_ask": 1.094949, "f_bid": 9.867246, "f_ask": 9.923543,
    "swap_receipt": 986_724.57, "swap_cost": 7_275.43, "mad_interest": 4_970.00,
    "swap_mad_loan": 12_245.43, "usd_interest": 750.0, "loan_fwd": 7_442.66,
}


@pytest.mark.parametrize("key", list(EXPECTED))
def test_independent_recalculation_matches_statement(key):
    tol = TOL_RATE if key in ("cross_bid", "cross_ask", "f_bid", "f_ask") else TOL_MAD
    assert IND[key] == pytest.approx(EXPECTED[key], abs=tol)


def test_engine_currency_choice(ctx):
    cc = currency_choice(ctx)
    assert cc["usd_cost_mad"] == pytest.approx(EXPECTED["pay_usd"], abs=TOL_MAD)
    assert cc["eur_cost_mad"] == pytest.approx(EXPECTED["pay_eur"], abs=TOL_MAD)
    assert cc["saving_usd_mad"] == pytest.approx(EXPECTED["saving_usd"], abs=TOL_MAD)
    assert cc["preferred"] == "USD"
    assert cc["breakeven_eur_ask"] == pytest.approx(10.804348, abs=TOL_RATE)


def test_engine_cross_and_forward(ctx):
    assert ctx.cross.bid == pytest.approx(EXPECTED["cross_bid"], abs=TOL_RATE)
    assert ctx.cross.ask == pytest.approx(EXPECTED["cross_ask"], abs=TOL_RATE)
    assert ctx.fwd_usd.bid == pytest.approx(EXPECTED["f_bid"], abs=TOL_RATE)
    assert ctx.fwd_usd.ask == pytest.approx(EXPECTED["f_ask"], abs=TOL_RATE)
    assert ctx.fwd_usd.status == "Déport"          # le USD est moins cher à terme (taux USD > taux MAD)
    assert ctx.fwd_usd.pips_bid == pytest.approx((IND["f_bid"] - S_USD_BID) / 1e-4)


def test_engine_swap(ctx):
    b = evaluate_strategy("B", ctx)
    assert b.details["forward_receipt_mad"] == pytest.approx(EXPECTED["swap_receipt"], abs=TOL_MAD)
    assert b.nominal_cost_mad == pytest.approx(EXPECTED["swap_cost"], abs=TOL_MAD)
    assert b.details["swap_points"] == pytest.approx(S_USD_ASK - IND["f_bid"], abs=1e-9)


def test_engine_swap_mad_loan(ctx):
    e = evaluate_strategy("E", ctx)
    assert e.financing_cost_mad == pytest.approx(EXPECTED["mad_interest"], abs=TOL_MAD)
    assert e.total_cost_mad == pytest.approx(EXPECTED["swap_mad_loan"], abs=TOL_MAD)
    assert e.liquidity_j0_mad == 0.0


def test_engine_usd_loan(ctx):
    c = evaluate_strategy("C", ctx)
    assert c.details["interest_usd"] == pytest.approx(750.0)
    assert c.details["total_due_usd"] == pytest.approx(100_750.0)
    assert c.residual_exposure_usd == pytest.approx(750.0)        # l'encaissement ne couvre pas les intérêts
    assert c.total_cost_mad == pytest.approx(750.0 * S_USD_ASK, abs=TOL_MAD)  # central : vendeur futur = vendeur spot


def test_engine_usd_loan_forward_interest(ctx):
    d = evaluate_strategy("D", ctx)
    assert d.total_cost_mad == pytest.approx(EXPECTED["loan_fwd"], abs=TOL_MAD)
    assert d.residual_exposure_usd == pytest.approx(0.0)
    assert d.liquidity_j0_mad == 0.0


def test_engine_matches_independent_for_all(ctx):
    r = run_all(ctx)
    assert r["B"].total_cost_mad == pytest.approx(IND["swap_cost"] + N * S_USD_ASK * MAD_DEP * T, abs=TOL_MAD)
    assert r["A"].nominal_cost_mad == pytest.approx(N * S_USD_ASK - N * S_USD_BID, abs=TOL_MAD)
