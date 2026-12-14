"""Page 9 - Scenario Analysis."""
import dash
import dash_bootstrap_components as dbc
import pandas as pd
from dash import ALL, Input, Output, State, callback, dcc, html, no_update

from components import charts
from components.cards import fig_card, kpi_card, kpi_row, note, page_header, section, two_cols
from components.tables import df_grid
from components.utils import mad, num
from config.settings import DEFAULT_SCENARIOS
from core import scenario_engine
from core.hedging import STRATEGY_CODES, evaluate_strategy
from pages._common import safe_render
from services.calculation_service import compute, default_params, validate_params

dash.register_page(__name__, path="/scenarios", name="Scenario Analysis", order=9)

SENS_OPTS = [{"label": v[0], "value": k} for k, v in scenario_engine.SENSITIVITY_VARS.items()]
NAMES = list(DEFAULT_SCENARIOS)

layout = html.Div([
    html.Div([
        html.Div([html.Label("Cours USD/MAD acheteur futur (curseur)"),
                  dcc.Slider(id="sc-bid", min=8.5, max=11.5, step=0.01, value=9.90, marks={8.5: "8,5", 9: "9", 9.9: "9,9", 10.5: "10,5", 11.5: "11,5"},
                             tooltip={"placement": "bottom", "always_visible": True})]),
        html.Div([html.Label("Spread futur (vendeur − acheteur, MAD)"),
                  dcc.Slider(id="sc-spread", min=0, max=0.3, step=0.005, value=0.04, marks={0: "0", 0.04: "0,04", 0.1: "0,1", 0.3: "0,3"},
                             tooltip={"placement": "bottom", "always_visible": True})]),
        html.Div([html.Label("Stratégie analysée (tornado, surface 3D)"),
                  dcc.Dropdown(id="sc-strat", options=[{"label": c, "value": c} for c in STRATEGY_CODES], value="B", clearable=False)]),
        html.Div([html.Label("Variable de la courbe de sensibilité"),
                  dcc.Dropdown(id="sc-var", options=SENS_OPTS, value="days", clearable=False)]),
    ], className="control-row section"),
    html.Div([html.Label("Scénarios USD/MAD acheteur futur (modifiables)", className="par-label"),
              html.Div([dbc.InputGroup([dbc.InputGroupText(n), dbc.Input(id={"type": "sc-val", "name": n}, type="number", step=0.01, value=v, debounce=True)],
                                       size="sm", className="me-2") for n, v in DEFAULT_SCENARIOS.items()], className="control-row"),
              dbc.Button("Appliquer les scénarios", id="sc-apply", size="sm", color="primary", outline=True), html.Span(id="sc-msg", className="ms-3")],
             className="section"),
    html.Div(id="pg-scenarios", className="page"),
])


@callback(Output("store-params", "data", allow_duplicate=True), Output("sc-msg", "children"),
          Input("sc-apply", "n_clicks"), State({"type": "sc-val", "name": ALL}, "value"), State({"type": "sc-val", "name": ALL}, "id"),
          State("store-params", "data"), prevent_initial_call=True)
def apply_scenarios(_, vals, ids, current):
    p = {**default_params(), **(current or {})}
    p["scenarios"] = {i["name"]: float(v) for v, i in zip(vals, ids) if v is not None}
    if any(v <= 0 for v in p["scenarios"].values()):
        return no_update, "Cours futurs strictement positifs requis"
    return p, "Scénarios appliqués"


@callback(Output({"type": "sc-val", "name": ALL}, "value"), Input("store-params", "data"), State({"type": "sc-val", "name": ALL}, "id"))
def fill_scen(p, ids):
    sc = {**DEFAULT_SCENARIOS, **((p or {}).get("scenarios") or {})}
    return [sc.get(i["name"]) for i in ids]


@callback(Output("pg-scenarios", "children"), Input("store-params", "data"), Input("store-theme", "data"), Input("sc-bid", "value"),
          Input("sc-spread", "value"), Input("sc-strat", "value"), Input("sc-var", "value"))
def render(params, theme, bid, spread, strat, var):
    theme = theme or "dark"
    try:
        b = compute(params)
    except Exception as exc:  # noqa: BLE001
        return note(f"Paramètres invalides : {str(exc)[:250]}", "bad")
    ctx, inp = b.ctx, b.inp
    bid, spread = float(bid or ctx.spot.bid), float(spread if spread is not None else ctx.spot.spread_abs)
    ask = bid + spread
    pick = {c: evaluate_strategy(c, ctx, bid, ask) for c in STRATEGY_CODES}
    fxres = inp.tx.usd_receipt * bid - inp.tx.usd_payment * ctx.spot.ask
    sc_costs = b.scen_costs
    stats = scenario_engine.summary_stats(sc_costs).reset_index()
    pick_df = pd.DataFrame([{"Stratégie": c, "Nom": r.name, "Coût total (MAD)": r.total_cost_mad,
                             "Impact trésorerie J+h (MAD)": -r.total_cost_mad,
                             "Exposition résiduelle (USD)": r.residual_exposure_usd,
                             "Écart vs meilleure (MAD)": r.total_cost_mad - min(x.total_cost_mad for x in pick.values())}
                            for c, r in pick.items()])
    be = pd.DataFrame([{"Seuil": k, "Cours USD/MAD": v} for k, v in b.breakevens.items()])
    shocks = b.shocks.reset_index()
    det = b.scen_details[["Scénario", "USD/MAD acheteur futur", "USD/MAD vendeur futur", "Stratégie", "Coût total", "Impact trésorerie J+h", "Exposition résiduelle (USD)"]]
    tor = scenario_engine.tornado(inp, strat)
    curve = scenario_engine.sensitivity_curve(inp, var, _grid(var))
    max_cost = sc_costs.max(axis=1)
    cards = [
        kpi_card("Cours acheteur / vendeur futur", f"{num(bid, 4)} / {num(ask, 4)}", "Valeurs du curseur", "blue"),
        kpi_card("Résultat de change (A)", mad(fxres), "Encaissement − coût d'achat spot", "green" if fxres >= 0 else "red"),
        kpi_card("Coût maximal des scénarios", mad(sc_costs.max().max()), f"Stratégie {sc_costs.max(axis=1).idxmax()}", "red"),
        kpi_card("Coût max de D", mad(max_cost['D']), "Coût figé : indépendant du cours futur", "green"),
        kpi_card("Seuil A = B (acheteur futur)", num(b.breakevens['A = B (cours acheteur futur)'], 6), "= cours à terme acheteur", "orange",
                 "En dessous de ce cours, ne pas se couvrir coûte plus cher que le swap"),
    ]
    return [
        page_header("Scenario Analysis", "Effet de l'évolution du cours USD/MAD sur chaque stratégie, seuils de rentabilité et sensibilités."),
        kpi_row(cards, 5),
        two_cols(section("Résultat au cours choisi (curseur)", df_grid(pick_df, 2, height=270)),
                 fig_card(charts.payoff(ctx, theme, marker_bid=bid), "Diagramme de payoff : coût selon le cours futur",
                          "A est une droite de pente −100 000 (gain si le dollar monte, perte s'il baisse) ; B, D et E sont horizontales (coût figé) ; "
                          "C pivote légèrement (intérêts seuls exposés). Le croisement A = B se situe au cours à terme acheteur.",
                          "core.hedging.evaluate_strategy", unit="MAD")),
        section("Scénarios", [df_grid(sc_costs.reset_index(), 0, height=260),
                              fig_card(charts.scenario_bars(sc_costs, theme), "Coût total par scénario", "Seule la stratégie A varie de façon marquée ; "
                                       "son coût maximal dépasse 90 000 MAD en scénario très défavorable.", "core.scenario_engine.scenario_costs", unit="MAD")]),
        two_cols(section("Synthèse : coût min / max / amplitude", df_grid(stats, 0, height=260)),
                 section("Seuils de rentabilité", df_grid(be, {"Cours USD/MAD": 6}, height=290))),
        section("Chocs personnalisés (±1 % à ±15 % sur le cours acheteur)", [df_grid(shocks, 0, height=240),
                fig_card(charts.stress_bars(b.shocks, theme), "Stress test par chocs relatifs", "Les chocs de −10 % et −15 % portent le coût de A à plus de "
                         "100 000 MAD : c'est le risque que la politique de la direction interdit.", "core.scenario_engine.shock_costs", unit="MAD")]),
        section("Détail par scénario (gain/perte, impact trésorerie, exposition)", df_grid(det, {"USD/MAD acheteur futur": 4, "USD/MAD vendeur futur": 4, "Coût total": 2,
                "Impact trésorerie J+h": 2, "Exposition résiduelle (USD)": 0}, height=420)),
        section("Analyse de sensibilité", [
            two_cols(fig_card(charts.tornado(tor, strat, theme), f"Tornado - stratégie {strat}", "Les barres montrent la variation du coût total quand chaque "
                              "variable passe de sa valeur basse à sa valeur haute (ceteris paribus).", "core.scenario_engine.tornado", unit="MAD"),
                     fig_card(charts.sensitivity_lines(curve, scenario_engine.SENSITIVITY_VARS[var][0] + " (" + scenario_engine.SENSITIVITY_VARS[var][5] + ")", theme),
                              "Courbe de sensibilité", "Coût total de chaque stratégie en fonction de la variable choisie.", "core.scenario_engine.sensitivity_curve",
                              unit="MAD")),
            fig_card(charts.surface3d(inp, strat, theme), f"Surface 3D - coût de la stratégie {strat} selon la durée et le cours futur",
                     "Surface de sensibilité conjointe durée × cours futur.", "core.scenario_engine.surface_grid", unit="MAD")]),
    ]


def _grid(var):
    return {"amount": [0.25, 0.5, 0.75, 1, 1.25, 1.5, 2], "days": [15, 30, 45, 60, 90, 120, 180], "spot": [-0.05, -0.03, -0.01, 0, 0.01, 0.03, 0.05],
            "mad_borrow": [-0.01, -0.005, 0, 0.005, 0.01, 0.02], "usd_borrow": [-0.02, -0.01, 0, 0.01, 0.02, 0.03],
            "mad_deposit": [-0.01, -0.005, 0, 0.005, 0.01], "fwd_points": [-0.05, -0.025, 0, 0.025, 0.05], "commission": [0, 5, 10, 20, 30, 50],
            "delay": [0, 5, 10, 20, 30, 45, 60, 90], "hedge": [0, 0.25, 0.5, 0.75, 1.0]}[var]
