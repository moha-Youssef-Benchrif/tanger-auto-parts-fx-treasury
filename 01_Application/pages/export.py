"""Page 12 - Export Center."""
import io
import zipfile
from pathlib import Path

import dash
import dash_bootstrap_components as dbc
from dash import Input, Output, State, callback, dcc, html, no_update

from components import charts
from components.cards import note, page_header, section
from core import risk_engine
from services import excel_export as xe
from services.calculation_service import compute
from services.reporting_service import summary_text

dash.register_page(__name__, path="/export", name="Export Center", order=12)

ASSETS = Path(__file__).resolve().parent.parent / "assets" / "diagrams"
MODEL = Path(__file__).resolve().parents[2] / "04_Excel" / "FX_Treasury_Hedging_Model.xlsx"

layout = html.Div([
    html.Div(id="pg-export-head"),
    html.Div([
        dbc.Button("Excel - résultats (valeurs)", id="ex-xlsx", color="primary", className="me-2 mb-2"),
        dbc.Button("CSV - stratégies", id="ex-csv-strat", color="secondary", outline=True, className="me-2 mb-2"),
        dbc.Button("CSV - scénarios", id="ex-csv-scen", color="secondary", outline=True, className="me-2 mb-2"),
        dbc.Button("CSV - simulation Monte Carlo", id="ex-csv-mc", color="secondary", outline=True, className="me-2 mb-2"),
        dbc.Button("Synthèse financière (Markdown)", id="ex-md", color="info", outline=True, className="me-2 mb-2"),
        dbc.Button("Graphiques interactifs (ZIP HTML)", id="ex-zip", color="info", outline=True, className="me-2 mb-2"),
        dbc.Button("Modèle Excel à formules", id="ex-model", color="success", outline=True, className="mb-2"),
        dcc.Download(id="ex-dl"),
        html.Div(id="ex-msg"),
    ], className="section"),
    html.Div(id="pg-export-diagrams"),
])


@callback(Output("pg-export-head", "children"), Input("store-theme", "data"))
def head(_):
    return [page_header("Export Center", "Exports Excel / CSV, synthèse financière, graphiques et résultats de simulation."),
            note("Les graphiques s'exportent aussi un par un en SVG via l'icône appareil photo de chaque figure. L'export PNG/SVG côté serveur "
                 "n'est pas proposé (moteur d'image non installé) ; l'archive ZIP contient les figures interactives en HTML autonome.", "info")]


@callback(Output("ex-dl", "data"), Output("ex-msg", "children"),
          Input("ex-xlsx", "n_clicks"), Input("ex-csv-strat", "n_clicks"), Input("ex-csv-scen", "n_clicks"), Input("ex-csv-mc", "n_clicks"),
          Input("ex-md", "n_clicks"), Input("ex-zip", "n_clicks"), Input("ex-model", "n_clicks"),
          State("store-params", "data"), State("store-theme", "data"), prevent_initial_call=True)
def do_export(*args):
    params, theme = args[-2], args[-1] or "dark"
    trig = dash.ctx.triggered_id
    try:
        b = compute(params)
        if trig == "ex-xlsx":
            return dcc.send_bytes(xe.results_workbook_bytes(b), "FX_Treasury_Resultats.xlsx"), ""
        if trig == "ex-csv-strat":
            return dcc.send_bytes(xe.csv_bytes(xe.strategies_frame(b)), "strategies.csv"), ""
        if trig == "ex-csv-scen":
            return dcc.send_bytes(xe.csv_bytes(b.scen_costs.reset_index()), "scenarios.csv"), ""
        if trig == "ex-csv-mc":
            _, dist, metrics = risk_engine.monte_carlo(b.ctx)
            return dcc.send_bytes(xe.csv_bytes(dist.assign(simulation=range(1, len(dist) + 1))), "monte_carlo.csv"), ""
        if trig == "ex-md":
            return dcc.send_string("# Synthèse financière - Tanger Auto Parts\n\n" + summary_text(b), "synthese_financiere.md"), ""
        if trig == "ex-zip":
            buf = io.BytesIO()
            figs = {"cout_par_strategie": charts.cost_stack(b.results, theme), "payoff": charts.payoff(b.ctx, theme),
                    "heatmap_devise": charts.currency_heatmap(b.ctx, theme), "sankey_couts": charts.sankey_costs(b.results, theme),
                    "radar_scores": charts.radar(b.decision.table, theme), "risk_matrix": charts.risk_matrix(b.risk_register, theme),
                    "surface_3d": charts.surface3d(b.inp, "B", theme)}
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
                for name, f in figs.items():
                    z.writestr(f"{name}.html", f.to_html(include_plotlyjs="cdn", full_html=True))
            return dcc.send_bytes(buf.getvalue(), "graphiques_interactifs.zip"), ""
        if trig == "ex-model":
            if MODEL.exists():
                return dcc.send_file(str(MODEL)), ""
            return no_update, dbc.Alert("Le modèle Excel n'est pas encore généré (voir 04_Excel).", color="warning")
    except Exception as exc:  # noqa: BLE001
        return no_update, dbc.Alert(f"Export impossible : {exc}", color="danger")
    return no_update, ""


@callback(Output("pg-export-diagrams", "children"), Input("store-theme", "data"))
def diagrams(_):
    files = [("flux_financiers", "Financial Flow Diagram"), ("mind_map", "Mind Map"), ("architecture", "Diagramme d'architecture"),
             ("sequence", "Diagramme de séquence"), ("roadmap", "Roadmap de mise en œuvre")]
    kids = [html.Div([html.Div(t, className="card-title"), html.Img(src=f"/assets/diagrams/{f}.svg", className="diagram")], className="fig-card mb-3")
            for f, t in files if (ASSETS / f"{f}.svg").exists()]
    return section("Diagrammes (SVG vectoriels)", kids or note("Diagrammes non générés.", "warn"))
