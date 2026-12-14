"""Modélisation des stratégies de financement/couverture (Phase 3 et 4).

Toutes les stratégies sont valorisées en MAD à la même date de référence (J+horizon), avec les mêmes
conventions (intérêts simples, ACT/base configurable) et le même jeu de cours futurs.

A  Achat au comptant sans couverture                         (dossier)
B  Swap de change : achat spot + vente à terme, trésorerie propre (dossier)
C  Emprunt USD, intérêts non couverts                         (dossier)
D  Emprunt USD + achat à terme des intérêts                   (complémentaire)
E  Swap financé par un emprunt MAD                            (complémentaire)
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import numpy as np

from config.settings import STRATEGY_META
from core.financing import bps, mad_funding_cost, present_value, simple_interest
from core.fx_pricing import Forward, forward_rate
from core.market_rates import CrossRate, cross_eur_usd
from models.market_data import Quote
from models.strategy import CaseInputs, StrategyResult

STRATEGY_CODES = ("A", "B", "C", "D", "E")


@dataclass
class FxContext:
    inp: CaseInputs
    spot: Quote          # USD/MAD
    eur: Quote           # EUR/MAD
    cross: CrossRate     # EUR/USD
    fwd_usd: Forward
    fwd_eur: Forward

    def future(self, fut_bid: Optional[float] = None, fut_ask: Optional[float] = None) -> tuple[float, float]:
        """Cours USD/MAD futurs (acheteur, vendeur). Par défaut : scénario central = spot acheteur."""
        bid = fut_bid if fut_bid is not None else (self.inp.future_bid if self.inp.future_bid is not None else self.spot.bid)
        if fut_ask is not None:
            ask = fut_ask
        else:
            spr = self.inp.future_spread if self.inp.future_spread is not None else self.spot.spread_abs
            ask = bid + spr
        if bid <= 0 or ask < bid:
            raise ValueError("Cours futurs incohérents (acheteur ≤ 0 ou vendeur < acheteur)")
        return bid, ask


def build_context(inp: CaseInputs) -> FxContext:
    snap, tx = inp.snapshot, inp.tx
    spot, eur = snap.quote("USD/MAD"), snap.quote("EUR/MAD")
    mad = snap.rate("MAD")
    fwd_usd = forward_rate(spot, mad, snap.rate("USD"), tx.days, tx.basis, shift=inp.forward_shift)
    fwd_eur = forward_rate(eur, mad, snap.rate("EUR"), tx.days, tx.basis)
    return FxContext(inp, spot, eur, cross_eur_usd(eur, spot), fwd_usd, fwd_eur)


def _disc_rate(inp: CaseInputs) -> float:
    return inp.discount_rate if inp.discount_rate is not None else inp.snapshot.rate("MAD").borrow


def evaluate_strategy(code: str, ctx: FxContext, fut_bid: Optional[float] = None,
                      fut_ask: Optional[float] = None) -> StrategyResult:
    if code not in STRATEGY_CODES:
        raise ValueError(f"Stratégie inconnue : {code}")
    inp, tx, snap, fees = ctx.inp, ctx.inp.tx, ctx.inp.snapshot, ctx.inp.fees
    fb, fa = ctx.future(fut_bid, fut_ask)
    mad, usd = snap.rate("MAD"), snap.rate("USD")
    N, R, d, h = tx.usd_payment, tx.usd_receipt, tx.delay_days, tx.hedge_ratio
    days, basis = tx.days, tx.basis
    s_ask, f_bid, f_ask = ctx.spot.ask, ctx.fwd_usd.bid, ctx.fwd_usd.ask
    name, origin = STRATEGY_META[code]
    day_r = days + d
    res = StrategyResult(code=code, name=name, origin=origin, description="", fut_bid=fb, fut_ask=fa)
    det = res.details

    if code == "A":
        initial = N * s_ask
        receipt = R * fb
        mode = inp.funding_a
        f = mad_funding_cost(initial, mode, mad.deposit, mad.borrow, days, basis)
        rate_used = mad.deposit if mode == "cash" else mad.borrow
        res.description = ("Achat de 100 000 USD au comptant à J0 (cours vendeur) puis revente au comptant "
                           "à J+60 (cours acheteur futur), sans aucune couverture.")
        res.nominal_cost_mad = initial - receipt
        res.opportunity_cost_mad, res.financing_cost_mad = f["opportunity"], f["financing"]
        res.delay_cost_mad = simple_interest(initial, rate_used, d, basis)
        res.fees_mad = bps(initial, fees.comm_spot_bps) + bps(receipt, fees.comm_spot_bps)
        res.liquidity_j0_mad = initial if mode == "cash" else 0.0
        res.credit_mad_used = initial if mode == "loan" else 0.0
        res.residual_exposure_usd = R
        res.client_receipt_exposure_usd = R
        det.update(initial_mad=initial, future_receipt_mad=receipt, fx_result_mad=receipt - initial)
        res.flows = [
            dict(day=0, ccy="MAD", amount=-initial, label="Achat spot de USD (cours vendeur)"),
            dict(day=0, ccy="USD", amount=0.0, label="Paiement du fournisseur (USD acquis)"),
            dict(day=day_r, ccy="MAD", amount=receipt, label="Vente spot des USD encaissés (cours acheteur futur)"),
        ]
        res.risks = ["Risque de change total sur l'encaissement (position longue USD)",
                     "Immobilisation de la trésorerie MAD pendant la période"]
        res.bank_conditions = ["Aucune convention spécifique (opérations au comptant)"]

    elif code in ("B", "E"):
        initial = N * s_ask
        hedged = h * R
        rec_fwd = hedged * f_bid
        rec_spot = (R - hedged) * fb
        funding = "cash" if code == "B" else "loan"
        f = mad_funding_cost(initial, funding, mad.deposit, mad.borrow, days, basis)
        guarantee = fees.guarantee_pct / 100.0 * rec_fwd
        res.description = (
            "Swap de change : achat spot de 100 000 USD à J0 (cours vendeur) et vente à terme à J+60 "
            "(cours à terme acheteur). " +
            ("Le décaissement MAD est financé par la trésorerie propre (coût d'opportunité)."
             if code == "B" else
             "Le décaissement MAD est financé par un emprunt MAD (coût de financement), puis remboursé à J+60.")
        )
        res.nominal_cost_mad = initial - rec_fwd - rec_spot
        res.opportunity_cost_mad, res.financing_cost_mad = f["opportunity"], f["financing"]
        # retard d'encaissement : le client paie après l'échéance du terme -> prêt de USD à rouler + gain/perte de portage MAD
        usd_gap_cost = hedged * usd.borrow * d / basis * fa
        carry_rate = mad.deposit if code == "B" else mad.borrow
        res.delay_cost_mad = usd_gap_cost - simple_interest(rec_fwd, carry_rate, d, basis)
        res.fees_mad = bps(initial, fees.comm_swap_bps) + bps(rec_spot, fees.comm_spot_bps) + (
            bps(initial, fees.comm_mad_loan_bps) if code == "E" else 0.0)
        res.liquidity_j0_mad = (initial if code == "B" else 0.0) + guarantee
        res.credit_mad_used = initial if code == "E" else 0.0
        res.residual_exposure_usd = R - hedged
        res.client_receipt_exposure_usd = R - hedged
        det.update(initial_mad=initial, future_receipt_mad=rec_fwd + rec_spot, forward_receipt_mad=rec_fwd,
                   swap_points=s_ask - f_bid, swap_cost_mad=initial - rec_fwd - rec_spot,
                   guarantee_mad=guarantee)
        if code == "E":
            det.update(loan_repayment_mad=initial + res.financing_cost_mad,
                       net_cash_j60_mad=rec_fwd + rec_spot - initial - res.financing_cost_mad)
        res.flows = [
            dict(day=0, ccy="MAD", amount=-initial, label="Swap - jambe spot : achat de USD (cours vendeur)"),
            dict(day=0, ccy="MAD", amount=initial if code == "E" else 0.0, label="Déblocage de l'emprunt MAD"),
            dict(day=days, ccy="MAD", amount=rec_fwd + rec_spot, label="Swap - jambe terme : vente de USD (cours à terme acheteur)"),
            dict(day=days, ccy="MAD", amount=-(initial + res.financing_cost_mad) if code == "E" else 0.0,
                 label="Remboursement de l'emprunt MAD + intérêts"),
        ]
        res.risks = (["Risque de contrepartie sur la banque (swap)", "Risque de retard de paiement du client (roll-over)"]
                     + (["Besoin de ligne de crédit MAD (≈ 994 000 MAD)"] if code == "E" else
                        ["Immobilisation de ≈ 994 000 MAD de trésorerie propre pendant 60 jours"]))
        res.bank_conditions = ["Convention-cadre de change à terme / swap (ISDA ou équivalent local)",
                               "Justificatifs d'adossement à l'opération commerciale (Office des changes)",
                               "Garantie ou marge éventuelle sur la jambe à terme"] + (
            ["Ligne de crédit court terme MAD confirmée"] if code == "E" else [])

    else:  # C ou D : emprunt USD
        L = N
        interest = simple_interest(L, usd.borrow, days, basis)
        interest_delay = simple_interest(L, usd.borrow, d, basis)
        due = L + interest + interest_delay
        short = due - R
        conv = fa if short >= 0 else fb
        hedged_int = min(h * interest, max(short, 0.0)) if code == "D" else 0.0
        fwd_cost = hedged_int * f_ask
        rest = short - hedged_int
        res.nominal_cost_mad = (L - R) * conv
        res.financing_cost_mad = hedged_int * f_ask + (interest - hedged_int) * conv
        res.delay_cost_mad = interest_delay * conv
        res.fees_mad = bps(L * s_ask, fees.comm_usd_loan_bps) + (bps(fwd_cost, fees.comm_forward_bps) if code == "D" else 0.0)
        guarantee = fees.guarantee_pct / 100.0 * fwd_cost if code == "D" else 0.0
        res.liquidity_j0_mad = guarantee
        res.credit_usd_used = L
        res.residual_exposure_usd = abs(rest)
        res.client_receipt_exposure_usd = abs(R - L)
        res.description = (
            "Emprunt de 100 000 USD à J0 au taux d'emprunt USD pour payer le fournisseur ; l'encaissement client "
            "de 100 000 USD rembourse le principal à J+60 (couverture naturelle). Les intérêts "
            + ("restent à acheter au comptant à J+60 (exposition résiduelle)." if code == "C" else
               "sont achetés à terme à J0 au cours à terme vendeur (coût final garanti) : extension à négocier avec la banque."))
        det.update(interest_usd=interest, total_due_usd=due, shortfall_usd=short, hedged_interest_usd=hedged_int,
                   forward_cost_mad=fwd_cost, guarantee_mad=guarantee, delay_interest_usd=interest_delay,
                   converted_rate=conv)
        res.flows = [
            dict(day=0, ccy="USD", amount=L, label="Déblocage de l'emprunt USD"),
            dict(day=0, ccy="USD", amount=-N, label="Paiement du fournisseur"),
            dict(day=day_r, ccy="USD", amount=R, label="Encaissement du client"),
            dict(day=days, ccy="USD", amount=-(L + interest), label="Remboursement du capital et des intérêts"),
            dict(day=days, ccy="MAD", amount=-short * (f_ask if code == "D" and hedged_int > 0 else conv),
                 label="Achat des USD manquants (intérêts)" + (" à terme" if code == "D" else " au comptant")),
        ]
        res.risks = (["Intérêts USD (≈ 750 USD) non couverts : exposition résiduelle au cours vendeur futur",
                      "Encaissement client insuffisant pour couvrir les intérêts"] if code == "C" else
                     ["Risque de contrepartie sur la banque (terme sur intérêts)",
                      "Produit non standard : montant faible, acceptation de la banque à négocier"])
        res.bank_conditions = ["Ligne de crédit USD de 100 000 USD sur 60 jours",
                               "Remboursement in fine adossé à l'encaissement client (délégation / nantissement de créance)"] + (
            ["Achat à terme de 750 USD (seuil minimum de la banque à vérifier)", "Marge / garantie éventuelle"] if code == "D" else [])
        if code == "C":
            res.nominal_cost_mad, res.financing_cost_mad = res.nominal_cost_mad, res.financing_cost_mad

    res.total_cost_mad = (res.nominal_cost_mad + res.financing_cost_mad + res.opportunity_cost_mad
                          + res.fees_mad + res.delay_cost_mad)
    res.pv_cost_mad = present_value(res.total_cost_mad, _disc_rate(inp), days, basis)
    return res


def run_all(ctx: FxContext, fut_bid: Optional[float] = None, fut_ask: Optional[float] = None) -> dict[str, StrategyResult]:
    return {c: evaluate_strategy(c, ctx, fut_bid, fut_ask) for c in STRATEGY_CODES}


def affine_coeffs(ctx: FxContext, code: str) -> tuple[float, float]:
    """Coût total = a + b * cours_acheteur_futur (le vendeur futur suit à spread constant)."""
    spr = ctx.inp.future_spread if ctx.inp.future_spread is not None else ctx.spot.spread_abs
    c0 = evaluate_strategy(code, ctx, 1.0, 1.0 + spr).total_cost_mad
    c1 = evaluate_strategy(code, ctx, 2.0, 2.0 + spr).total_cost_mad
    b = c1 - c0
    return c0 - b * 1.0, b


def check_no_double_counting(res: StrategyResult) -> bool:
    """Coût d'opportunité et coût d'emprunt ne doivent pas porter simultanément sur le même montant."""
    if res.code in ("A", "B", "E"):
        return not (res.opportunity_cost_mad > 1e-9 and res.financing_cost_mad > 1e-9)
    return res.opportunity_cost_mad <= 1e-9


# --------------------------------------------------------------------------
# Phase 3 : choix de la devise de paiement
# --------------------------------------------------------------------------
def currency_choice(ctx: FxContext) -> dict[str, float | str]:
    tx = ctx.inp.tx
    usd_cost = tx.usd_payment * ctx.spot.ask
    eur_cost = tx.eur_payment_alt * ctx.eur.ask
    saving = eur_cost - usd_cost  # > 0 : le paiement en USD est moins cher
    implied_eur_usd = tx.usd_payment / tx.eur_payment_alt
    # variante complémentaire : paiement EUR + vente à terme de l'encaissement USD
    fwd_receipt = tx.usd_receipt * ctx.fwd_usd.bid
    eur_hedged_cost = eur_cost - fwd_receipt
    usd_swap_cost = usd_cost - fwd_receipt
    return {
        "usd_cost_mad": usd_cost,
        "eur_cost_mad": eur_cost,
        "saving_usd_mad": saving,
        "preferred": "USD" if saving > 0 else ("EUR" if saving < 0 else "Indifférent"),
        "breakeven_eur_ask": usd_cost / tx.eur_payment_alt,
        "breakeven_usd_ask": eur_cost / tx.usd_payment,
        "implied_eur_usd": implied_eur_usd,
        "cross_bid": ctx.cross.bid,
        "cross_ask": ctx.cross.ask,
        "eur_in_usd_at_cross_ask": tx.eur_payment_alt * ctx.cross.ask,
        "eur_route_forward_cost_mad": eur_hedged_cost,
        "usd_route_swap_cost_mad": usd_swap_cost,
        "eur_route_extra_cost_mad": eur_hedged_cost - usd_swap_cost,
    }


def currency_decision_grid(ctx: FxContext, eur_asks: np.ndarray, usd_asks: np.ndarray) -> np.ndarray:
    """Matrice (lignes = USD/MAD vendeur, colonnes = EUR/MAD vendeur) de l'économie du paiement USD.

    Valeur > 0 : payer en USD est moins cher ; < 0 : payer en EUR est préférable.
    """
    tx = ctx.inp.tx
    eur_cost = tx.eur_payment_alt * np.asarray(eur_asks)[None, :]
    usd_cost = tx.usd_payment * np.asarray(usd_asks)[:, None]
    return eur_cost - usd_cost
