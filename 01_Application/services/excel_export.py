"""Export des résultats courants de l'application vers Excel/CSV (valeurs).

Le modèle financier à formules natives est généré séparément par `services/excel_model.py`.
"""
from __future__ import annotations

import io
from pathlib import Path

import pandas as pd

from services.calculation_service import Bundle


def strategies_frame(b: Bundle) -> pd.DataFrame:
    rows = []
    for c, r in b.results.items():
        rows.append({
            "Code": c, "Stratégie": r.name, "Origine": r.origin,
            "Coût nominal (MAD)": r.nominal_cost_mad, "Coût de financement (MAD)": r.financing_cost_mad,
            "Coût d'opportunité (MAD)": r.opportunity_cost_mad, "Frais (MAD)": r.fees_mad,
            "Coût du retard (MAD)": r.delay_cost_mad, "Coût total (MAD)": r.total_cost_mad,
            "Coût actualisé J0 (MAD)": r.pv_cost_mad, "Liquidité J0 (MAD)": r.liquidity_j0_mad,
            "Crédit MAD utilisé": r.credit_mad_used, "Crédit USD utilisé": r.credit_usd_used,
            "Exposition résiduelle (USD)": r.residual_exposure_usd,
            "Exposition encaissement (USD)": r.client_receipt_exposure_usd,
        })
    return pd.DataFrame(rows)


def synthesis_frame(b: Bundle) -> pd.DataFrame:
    d, tx, snap = b.decision, b.inp.tx, b.inp.snapshot
    best = b.best
    rows = [
        ("Mode de données", snap.mode), ("Source", snap.source), ("Date / nature", f"{snap.as_of} - {snap.nature}"),
        ("Montant de la transaction (USD)", tx.usd_payment), ("Décalage de trésorerie (jours)", tx.days),
        ("Coût du paiement USD (MAD)", b.currency["usd_cost_mad"]), ("Coût du paiement EUR (MAD)", b.currency["eur_cost_mad"]),
        ("Besoin de financement J0 (MAD)", b.funding_need_mad),
        ("Cours à terme USD/MAD acheteur", b.ctx.fwd_usd.bid), ("Cours à terme USD/MAD vendeur", b.ctx.fwd_usd.ask),
        ("Stratégie recommandée", f"{d.recommended} - {best.name}" if best else "Aucune"),
        ("Coût total recommandé (MAD)", best.total_cost_mad if best else None),
        ("Liquidité préservée (MAD)", (b.funding_need_mad - best.liquidity_j0_mad) if best else None),
        ("Exposition résiduelle (USD)", best.residual_exposure_usd if best else None),
        ("Justification", d.justification),
    ]
    return pd.DataFrame(rows, columns=["Indicateur", "Valeur"])


def export_results_workbook(b: Bundle, target: str | Path | io.BytesIO) -> None:
    with pd.ExcelWriter(target, engine="xlsxwriter") as xw:
        wb = xw.book
        hdr = wb.add_format({"bold": True, "bg_color": "#0B1120", "font_color": "#F8FAFC", "border": 1})
        synthesis_frame(b).to_excel(xw, sheet_name="Synthese", index=False)
        strategies_frame(b).to_excel(xw, sheet_name="Strategies", index=False)
        b.scen_costs.reset_index().to_excel(xw, sheet_name="Scenarios", index=False)
        b.shocks.reset_index().to_excel(xw, sheet_name="Chocs", index=False)
        b.decision.table.reset_index(names="Code").to_excel(xw, sheet_name="Decision", index=False)
        b.market_df.to_excel(xw, sheet_name="Marche", index=False)
        b.forwards_df.to_excel(xw, sheet_name="Terme", index=False)
        b.rates_df.to_excel(xw, sheet_name="Taux", index=False)
        pd.DataFrame(sorted((k, str(v)) for k, v in b.params.items() if k != "scenarios"),
                     columns=["Paramètre", "Valeur"]).to_excel(xw, sheet_name="Parametres", index=False)
        for ws in xw.sheets.values():
            ws.set_column(0, 14, 24)
            ws.freeze_panes(1, 0)


def results_workbook_bytes(b: Bundle) -> bytes:
    buf = io.BytesIO()
    export_results_workbook(b, buf)
    return buf.getvalue()


def csv_bytes(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig")

