"""Page 10 - Risk Intelligence."""
import base64
import io

import dash
import dash_bootstrap_components as dbc
import numpy as np
import pandas as pd
from dash import Input, Output, State, callback, dcc, html, no_update

from components import charts
from components.cards import fig_card, kpi_card, kpi_row, note, page_header, section, two_cols
from components.tables import df_grid
from components.utils import mad, num
from config.settings import DEFAULT_MC
from core import risk_engine
from core.hedging import STRATEGY_CODES, evaluate_strategy
from services.calculation_service import compute

dash.register_page(__name__, path="/risk", name="Risk Intelligence", order=10)

layout = html.Div([
    html.Div([
        html.Div([html.Label("Retard d'encaissement simulé (jours)"),
                  dcc.Slider(id="rk-delay", min=0, max=90, step=1, value=0, marks={0: "0", 15: "15", 30: "30", 60: "60", 90: "90"},
                             tooltip={"placement": "bottom", "always_visible": True})]),
        html.Div([html.Label("Volatilité annuelle USD/MAD (HYPOTHÈSE pédagogique, %)"),
                  dcc.Slider(id="rk-vol", min=1, max=20, step=0.5, value=DEFAULT_MC["vol_annual"] * 100, marks={1: "1", 6: "6", 10: "10", 20: "20"},
                             tooltip={"placement": "bottom", "always_visible": True})]),
        html.Div([html.Label("Nombre de simulations"),
                  dcc.Dropdown(id="rk-n", options=[{"label": f"{n:,}".replace(",", " "), "value": n} for n in (10000, 25000, 50000)], value=10000, clearable=False)]),
        html.Div([html.Label("Coût cible (MAD) pour la probabilité de dépassement"),
                  dbc.Input(id="rk-target", type="number", value=DEFAULT_MC["target_cost"], step=500, debounce=True)]),
        html.Div([html.Label("Stratégie de la distribution"),
                  dcc.Dropdown(id="rk-strat", options=[{"label": c, "value": c} for c in STRATEGY_CODES], value="A", clearable=False)]),
    ], className="control-row section"),
    html.Div([dcc.Upload(id="rk-upload", children=html.Div(["Option : importer une série historique USD/MAD (CSV, une colonne de cours) pour estimer la volatilité"]),
                         style={"border": "1px dashed var(--muted)", "borderRadius": "10px", "padding": "10px", "textAlign": "center", "fontSize": "12px"}),
              html.Div(id="rk-upmsg", className="mt-1")], className="section"),
    html.Div(id="pg-risk", className="page"),
])


@callback(Output("rk-vol", "value"), Output("rk-upmsg", "children"), Input("rk-upload", "contents"), prevent_initial_call=True)
def estimate_vol(contents):
    try:
        raw = base64.b64decode(contents.split(",", 1)[1])
        df = pd.read_csv(io.BytesIO(raw), sep=None, engine="python")
        col = df.select_dtypes(include="number").columns[-1]
        vol = risk_engine.estimate_volatility(df[col].values)
    except Exception as exc:  # noqa: BLE001
        return no_update, dbc.Alert(f"Estimation impossible : {exc}", color="danger", className="py-1")
    return round(vol * 100, 1), dbc.Alert(f"Volatilité historique annualisée estimée : {vol:.2%} (colonne « {col} »).", color="success", className="py-1")


@callback(Output("pg-risk", "children"), Input("store-params", "data"), Input("store-theme", "data"), Input("rk-delay", "value"),
          Input("rk-vol", "value"), Input("rk-n", "value"), Input("rk-target", "value"), Input("rk-strat", "value"))
def render(params, theme, delay, vol, n, target, strat):
    theme = theme or "dark"
    try:
        p = {**(params or {}), "delay_days": int(delay or 0)}
        b = compute(p)
    except Exception as exc:  # noqa: BLE001
        return note(f"Paramètres invalides : {str(exc)[:250]}", "bad")
    ctx, inp = b.ctx, b.inp
    reg = risk_engine.risk_matrix_points(b.risk_register)
    reg_tab = reg.assign(N=range(1, len(reg) + 1))[["N", "Risque", "Probabilité (1-5)", "Impact (1-5)", "Score", "Niveau", "Mitigation"]]
    expo = pd.DataFrame([{"Stratégie": c, "Exposition résiduelle (USD)": r.residual_exposure_usd,
                          "Exposition de l'encaissement (USD)": r.client_receipt_exposure_usd,
                          "Contrepartie": "Banque (terme/swap)" if c in ("B", "D", "E") else ("Banque (prêt)" if c == "C" else "Aucune (spot)"),
                          f"Coût avec retard {int(delay or 0)} j (MAD)": r.total_cost_mad} for c, r in b.results.items()])
    sims, dist, metrics = risk_engine.monte_carlo(ctx, float(vol) / 100.0, int(n or 10000), DEFAULT_MC["seed"], float(target or 0))
    m = metrics.reset_index(names="Stratégie")
    cards = [
        kpi_card("Retard simulé", f"{int(delay or 0)} jours", "Surcoût vs sans retard : voir tableau", "orange"),
        kpi_card("VaR 95 % de A", mad(metrics.loc["A", "VaR 95%"], 0), "Pire coût à 95 % de confiance (hypothèse de volatilité)", "red"),
        kpi_card("ES 95 % de A", mad(metrics.loc["A", "ES 95%"], 0), "Coût moyen des 5 % pires cas", "red"),
        kpi_card("P(coût de A > cible)", f"{metrics.loc['A', 'P(coût > cible)']:.1%}".replace(".", ","), f"Cible {mad(float(target or 0), 0)}", "orange"),
        kpi_card("Écart-type de D", mad(metrics.loc["D", "Écart-type"]), "Coût figé : dispersion nulle", "green"),
    ]
    return [
        page_header("Risk Intelligence", "Matrice des risques, expositions résiduelles, contrepartie, retard de paiement, stress tests et simulations."),
        kpi_row(cards, 5),
        two_cols(fig_card(charts.risk_matrix(reg, theme), "Matrice des risques (probabilité × impact)", "Les risques de change et de liquidité sont les plus critiques "
                          "(zone rouge) ; la couverture du principal et le financement externe les ramènent en zone verte ou orange.",
                          "core.cash_flow.risk_register (jugement qualitatif, modifiable)", unit="échelle 1-5"),
                 section("Registre des risques", df_grid(reg_tab, 0, height=420))),
        section("Expositions résiduelles, contrepartie et retard de paiement", [df_grid(expo, 2, height=240),
                fig_card(charts.delay_curve(inp, theme), "Impact du retard d'encaissement sur le coût (approximation de roll-over)",
                         "Un retard prolonge l'emprunt (C, D) ou impose de proroger le swap (B, E). Approximation : intérêts supplémentaires, "
                         "sans prise en compte des points de swap de report. À confirmer avec la banque.", "core.scenario_engine.sensitivity_curve", unit="MAD")]),
        section("Stress tests", fig_card(charts.stress_bars(b.shocks, theme), "Chocs de −15 % à +15 % sur le cours acheteur futur",
                "A supporte l'intégralité du choc ; C n'en subit que 0,75 % ; B, D et E sont insensibles au change.", "core.scenario_engine.shock_costs", unit="MAD")),
        section("Simulation de Monte Carlo (analyse facultative)", [
            note([html.B("Avertissement : "), f"{int(n or 10000):,} tirages d'un mouvement brownien géométrique sans dérive, volatilité annuelle {float(vol):.1f} % "
                  "= HYPOTHÈSE pédagogique (aucune série historique fiable n'est embarquée ; importez une série pour estimer la volatilité). "
                  "Horizon = durée du financement. Le modèle ignore les sauts, la bande de fluctuation du dirham et les queues épaisses : "
                  "ces résultats illustrent une dispersion, ce ne sont pas des prévisions."], "warn"),
            df_grid(m, 0, height=260),
            two_cols(fig_card(charts.box_costs(dist, theme), "Box plot des coûts simulés", "Dispersion large pour A, étroite pour C, nulle pour B, D, E.", "core.risk_engine.monte_carlo", unit="MAD"),
                     fig_card(charts.hist_costs(dist, strat, metrics, theme), f"Histogramme - stratégie {strat}", "VaR 95 % et ES 95 % repérés sur la queue de distribution.",
                              "core.risk_engine.monte_carlo", unit="MAD")),
            two_cols(fig_card(charts.cdf_costs(dist, theme, float(target or 0)), "Distribution cumulative des coûts", "Lecture : probabilité que le coût soit inférieur à une valeur donnée ; "
                              "la ligne orange est le coût cible.", "core.risk_engine.monte_carlo", unit="MAD"),
                     fig_card(charts.sims_scatter(sims, dist, strat, theme), f"Nuage cours simulé / coût - stratégie {strat} (WebGL)", "Relation linéaire coût = a + b × cours ; "
                              "rendu WebGL justifié par le volume de points.", "core.risk_engine.monte_carlo", unit="MAD")),
        ]),
    ]
