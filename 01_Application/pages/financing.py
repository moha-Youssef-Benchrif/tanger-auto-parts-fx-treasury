"""Page 7 - USD Financing Simulator."""
import dash
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from dash import Input, Output, callback, dcc, html

from components import charts
from components.cards import fig_card, kpi_card, kpi_row, note, page_header, section, two_cols
from components.tables import df_grid
from components.utils import mad, num, usd
from core.hedging import build_context, evaluate_strategy
from pages._common import safe_render
from services.calculation_service import compute, inputs_from_params

dash.register_page(__name__, path="/financing", name="USD Financing Simulator", order=7)

layout = html.Div([
    html.Div([
        html.Div([html.Label("Taux d'emprunt USD (%)"),
                  dcc.Slider(id="fin-rate", min=0, max=10, step=0.05, value=4.5, marks={0: "0", 2.5: "2,5", 4.5: "4,5", 7: "7", 10: "10"},
                             tooltip={"placement": "bottom", "always_visible": True})]),
        html.Div([html.Label("Durée de l'emprunt (jours)"),
                  dcc.Slider(id="fin-days", min=15, max=180, step=1, value=60, marks={15: "15", 60: "60", 120: "120", 180: "180"},
                             tooltip={"placement": "bottom", "always_visible": True})]),
    ], className="control-row section"),
    html.Div(id="pg-financing", className="page"),
])


@callback(Output("pg-financing", "children"), Input("store-params", "data"), Input("store-theme", "data"),
          Input("fin-rate", "value"), Input("fin-days", "value"))
def render(params, theme, rate, days):
    theme = theme or "dark"
    try:
        p = {**(params or {}), "usd_bor": float(rate) / 100.0, "days": int(days)}
        p["usd_dep"] = min(p.get("usd_dep", 0.04), p["usd_bor"])
        b = compute(p)
    except Exception as exc:  # noqa: BLE001
        return note(f"Paramètres invalides : {str(exc)[:250]}", "bad")
    tx, ctx = b.inp.tx, b.ctx
    c, d = b.results["C"], b.results["D"]
    cd = c.details
    cards = [
        kpi_card("Capital emprunté", usd(tx.usd_payment), "Paiement direct du fournisseur", "blue"),
        kpi_card("Taux / durée", f"{num(float(rate), 2)} % / {days} j", f"Intérêts simples ACT/{tx.basis}", "cyan"),
        kpi_card("Intérêts", usd(cd["interest_usd"], 2), "Capital × taux × jours / base", "orange"),
        kpi_card("Remboursement total", usd(cd["total_due_usd"], 2), "Capital + intérêts", "red"),
        kpi_card("Encaissement client", usd(tx.usd_receipt), "Rembourse le capital", "green"),
        kpi_card("Exposition résiduelle (C)", usd(c.residual_exposure_usd, 2), "Intérêts à acheter à J+h", "orange",
                 "L'encaissement de 100 000 USD ne couvre pas automatiquement les intérêts"),
        kpi_card("Coût de C (central)", mad(c.total_cost_mad), "Achat au comptant des intérêts (cours vendeur futur)", "orange"),
        kpi_card("Coût de D (couvert)", mad(d.total_cost_mad), "Achat à terme des intérêts : coût garanti", "green"),
    ]
    xs = np.linspace(ctx.spot.ask * 0.9, ctx.spot.ask * 1.1, 41)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=xs, y=[evaluate_strategy("C", ctx, x - ctx.spot.spread_abs, x).total_cost_mad for x in xs],
                             name="C - intérêts achetés au comptant", line=dict(color="#F59E0B", width=3)))
    fig.add_trace(go.Scatter(x=xs, y=[d.total_cost_mad] * len(xs), name="D - intérêts achetés à terme", line=dict(color="#10B981", width=3)))
    fig.add_vline(x=ctx.fwd_usd.ask, line_dash="dash", line_color="#06B6D4", annotation_text="Terme vendeur")
    fig.update_xaxes(title="Cours USD/MAD vendeur futur"); fig.update_yaxes(title="Coût de la stratégie (MAD)")
    charts.style(fig, theme, height=380)
    table = pd.DataFrame([
        ("Capital emprunté (USD)", tx.usd_payment), ("Intérêts (USD)", cd["interest_usd"]), ("Total dû à J+h (USD)", cd["total_due_usd"]),
        ("Encaissement client (USD)", tx.usd_receipt), ("Besoin résiduel en USD", cd["shortfall_usd"]),
        ("Coût de l'achat au comptant (MAD, vendeur futur)", c.total_cost_mad), ("Coût de l'achat à terme (MAD)", d.total_cost_mad),
        ("Frais et garanties éventuels D (MAD)", d.fees_mad + d.details["guarantee_mad"]),
    ], columns=["Poste", "Montant"])
    return [
        page_header("USD Financing Simulator", "Emprunt de 100 000 USD remboursé par l'encaissement du client - et le sort des intérêts."),
        kpi_row(cards, 4),
        two_cols(section("Décomposition", df_grid(table, 2, height=360)),
                 fig_card(fig, "Coût des intérêts : comptant (C) vs terme (D)",
                          "C est moins cher si le dollar baisse sous le terme vendeur, plus cher s'il monte ; D est fixe. "
                          f"L'écart au cours central est minime ({mad(abs(c.total_cost_mad - d.total_cost_mad))}) car le montant exposé est de {usd(c.residual_exposure_usd)}.",
                          "core.hedging.evaluate_strategy", unit="MAD")),
        note("D est une extension à négocier avec la banque (non prévue par le dossier) : le terme sur un montant aussi faible (≈ 750 USD) "
             "peut être refusé ou soumis à un minimum ; des frais et une marge de garantie sont possibles (paramétrables).", "warn"),
    ]
