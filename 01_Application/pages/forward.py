"""Page 5 - Forward Pricing."""
import dash
import dash_bootstrap_components as dbc
import pandas as pd
from dash import Input, Output, callback, dcc, html

from components import charts
from components.cards import fig_card, formula_block, kpi_card, kpi_row, note, page_header, section, two_cols
from components.tables import df_grid
from components.utils import num
from core.fx_pricing import cip_residual, forward_rate
from pages._common import safe_render

dash.register_page(__name__, path="/forward", name="Forward Pricing", order=5)

layout = html.Div([
    html.Div([html.Label("Échéance simulée (jours) - la valeur du dossier est conservée dans le reste de l'application"),
              dcc.Slider(id="fw-days", min=7, max=365, step=1, value=60, marks={7: "7", 30: "30", 60: "60", 90: "90", 180: "180", 365: "365"},
                         tooltip={"placement": "bottom", "always_visible": True})], className="section"),
    html.Div(id="pg-forward", className="page"),
])


@callback(Output("pg-forward", "children"), Input("store-params", "data"), Input("store-theme", "data"), Input("fw-days", "value"))
@safe_render
def render(b, theme, days):
    days = int(days or 60)
    tx, snap, ctx = b.inp.tx, b.inp.snapshot, b.ctx
    mad_r, usd_r, eur_r = snap.rate("MAD"), snap.rate("USD"), snap.rate("EUR")
    fu = forward_rate(ctx.spot, mad_r, usd_r, days, tx.basis, shift=b.inp.forward_shift)
    fe = forward_rate(ctx.eur, mad_r, eur_r, days, tx.basis)
    t = days / tx.basis
    inputs = pd.DataFrame([
        ("Spot USD/MAD acheteur / vendeur", f"{num(ctx.spot.bid, 4)} / {num(ctx.spot.ask, 4)}"),
        ("Spot EUR/MAD acheteur / vendeur", f"{num(ctx.eur.bid, 4)} / {num(ctx.eur.ask, 4)}"),
        ("MAD placement / emprunt", f"{num(mad_r.deposit * 100)} % / {num(mad_r.borrow * 100)} %"),
        ("USD placement / emprunt", f"{num(usd_r.deposit * 100)} % / {num(usd_r.borrow * 100)} %"),
        ("EUR placement / emprunt", f"{num(eur_r.deposit * 100)} % / {num(eur_r.borrow * 100)} %"),
        ("Durée / base / t", f"{days} j / {tx.basis} / {num(t, 6)}"),
    ], columns=["Paramètre d'entrée", "Valeur"])
    calc = pd.DataFrame([
        {"Paire": f.pair, "Sens": s, "Spot": sp, "Terme": fw, "Points (MAD)": fw - sp, "Points (pips)": (fw - sp) / 1e-4,
         "Report/Déport": "Report" if fw > sp else "Déport", "Écart annualisé (%)": (fw / sp - 1) * tx.basis / days * 100}
        for f in (fu, fe) for s, sp, fw in (("Acheteur", f.spot_bid, f.bid), ("Vendeur", f.spot_ask, f.ask))
    ])
    res = cip_residual(ctx.spot.bid, fu.bid, mad_r.deposit, usd_r.borrow, days, tx.basis)
    cards = [
        kpi_card("Terme USD/MAD acheteur", num(fu.bid, 6), "Vente à terme de USD par l'entreprise", "cyan", "Cours auquel la banque achète des USD à terme"),
        kpi_card("Terme USD/MAD vendeur", num(fu.ask, 6), "Achat à terme de USD par l'entreprise", "blue"),
        kpi_card("Points de terme (acheteur)", f"{num(fu.pips_bid, 2)} pips", fu.status, "orange", "F_bid − S_bid, en points de 0,0001 MAD"),
        kpi_card("Terme EUR/MAD acheteur / vendeur", f"{num(fe.bid, 4)} / {num(fe.ask, 4)}", fe.status, "cyan"),
        kpi_card("Contrôle parité couverte", f"{res:.1e}", "Résidu F − S(1+i t)/(1+i t) ≈ 0", "green"),
    ]
    spot_fwd = fig_card(charts.forward_vs_spot(ctx, theme), "Comparaison spot / terme (échéance du dossier)",
                        "Terme inférieur au spot pour le USD (déport) : la banque rémunère l'écart de taux USD−MAD ; "
                        "pour l'EUR le terme est supérieur au spot (report) car le taux MAD dépasse le taux EUR.",
                        "core.fx_pricing.forward_rate", unit="MAD pour 1 unité")
    return [
        page_header("Forward Pricing", "Cours à terme par la parité couverte des taux d'intérêt - intérêts simples, ACT/360 par défaut (base configurable)."),
        kpi_row(cards, 5),
        two_cols(formula_block([
            "F_bid = S_bid × (1 + i_cotée,placement × t) / (1 + i_base,emprunt × t)",
            "F_ask = S_ask × (1 + i_cotée,emprunt × t) / (1 + i_base,placement × t)",
            "t = jours / base annuelle",
            "Points de terme = F − S   (en pips : ÷ 0,0001)",
            "F > S : report (prime de terme)  ·  F < S : déport (décote)",
            "",
            f"USD/MAD acheteur : {num(ctx.spot.bid, 4)} × (1+{mad_r.deposit:.4f}×{num(t, 6)}) / (1+{usd_r.borrow:.4f}×{num(t, 6)}) = {num(fu.bid, 6)}",
            f"USD/MAD vendeur  : {num(ctx.spot.ask, 4)} × (1+{mad_r.borrow:.4f}×{num(t, 6)}) / (1+{usd_r.deposit:.4f}×{num(t, 6)}) = {num(fu.ask, 6)}",
        ], "Formules financières"), section("Paramètres d'entrée", df_grid(inputs, 2, height=290))),
        section("Calculs acheteur / vendeur", df_grid(calc, {"Spot": 4, "Terme": 6, "Points (MAD)": 6, "Points (pips)": 2, "Écart annualisé (%)": 3}, height=260)),
        two_cols(spot_fwd, fig_card(charts.forward_curve(ctx, theme), "Courbe du terme USD/MAD selon l'échéance",
                                    "Le déport croît presque linéairement avec la durée ; la ligne verte repère l'échéance du dossier.",
                                    "core.fx_pricing.forward_rate", unit="USD/MAD")),
        note("Le terme acheteur utilise le taux d'emprunt USD et le taux de placement MAD ; le terme vendeur utilise les taux inverses : "
             "la fourchette du terme est donc plus large que celle du spot (elle intègre les spreads de taux).", "info"),
    ]
