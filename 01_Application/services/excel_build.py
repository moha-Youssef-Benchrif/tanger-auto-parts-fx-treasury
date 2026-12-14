"""Assemblage du classeur Excel : enchaîne les 23 feuilles dans l'ordre 00 à 22."""
from __future__ import annotations

from core.cash_flow import risk_register
from services import excel_model as m
from services import excel_model_b as b
from services.calculation_service import Bundle, compute


def texts_from_bundle(bundle: Bundle) -> dict:
    clean = lambda s: s.replace('"', "'")
    return {c: {"bank": clean(" ; ".join(r.bank_conditions)), "risk": clean(" ; ".join(r.risks))} for c, r in bundle.results.items()}


def python_reference_values(bundle: Bundle) -> dict[str, float]:
    """Valeurs de la feuille 19 calculées par le MOTEUR PYTHON (et non recopiées depuis Excel)."""
    from core.hedging import currency_choice
    ctx, res, tx = bundle.ctx, bundle.results, bundle.inp.tx
    cc = currency_choice(ctx)
    t = tx.days / tx.basis
    init = tx.usd_payment * ctx.spot.ask
    swap_recu = tx.usd_receipt * ctx.fwd_usd.bid
    return {
        "Cout_USD_MAD": cc["usd_cost_mad"], "Cout_EUR_MAD": cc["eur_cost_mad"], "Eco_USD": cc["saving_usd_mad"],
        "Cross_Bid": ctx.cross.bid, "Cross_Ask": ctx.cross.ask, "Fwd_USD_Bid": ctx.fwd_usd.bid, "Fwd_USD_Ask": ctx.fwd_usd.ask,
        "Swap_Recu": swap_recu, "Swap_Nominal": init - swap_recu,
        "Swap_Int_MAD": res["E"].financing_cost_mad, "Swap_E_Total": res["E"].total_cost_mad,
        "Int_USD": res["C"].details["interest_usd"], "Remb_USD": res["C"].details["total_due_usd"],
        "Manquant_USD": res["C"].details["shortfall_usd"], "Cout_D_Ref": res["D"].total_cost_mad,
    }


def build(path: str, cache: dict | None = None, bundle: Bundle | None = None) -> m.XL:
    bundle = bundle or compute()
    x = m.XL(path, cache)
    m.sheet_00(x); m.sheet_01(x); m.sheet_02(x); m.sheet_03(x); m.sheet_04(x); m.sheet_05(x); m.sheet_06(x); m.sheet_07(x); m.sheet_08(x)
    R = m.sheet_09(x); m.sheet_10(x, R)
    b.sheet_11(x); b.sheet_12(x); b.sheet_13(x); b.sheet_14(x)
    b.sheet_15(x, risk_register(bundle.inp.tx, bundle.inp.snapshot))
    robust = None
    try:
        from core.decision_engine import ranking_robustness
        robust = ranking_robustness(bundle.ctx, bundle.results).to_dict()
    except Exception:       # la robustesse est un complément : son absence ne doit pas bloquer la génération
        pass
    b.sheet_16(x, robust)
    b.sheet_17(x, texts_from_bundle(bundle))
    b.sheet_18(x)
    b.sheet_19(x, python_reference_values(bundle))
    b.sheet_20(x, R)
    b.sheet_21(x); b.sheet_22(x)
    for ws in x.sheets.values():
        ws.protect("", {"select_locked_cells": True, "select_unlocked_cells": True, "format_columns": True, "format_rows": True, "autofilter": True, "sort": True})
        ws.set_landscape(); ws.fit_to_pages(1, 0); ws.set_paper(9)
    x.sheets["00_Home"].activate()
    x.wb.close()
    return x
