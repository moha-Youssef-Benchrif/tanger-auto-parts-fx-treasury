"""FX Treasury & Hedging Intelligence System - Tanger Auto Parts (Dossier 4).

Lancement :  python app.py   puis http://127.0.0.1:8050
"""
from __future__ import annotations

import dash
import dash_bootstrap_components as dbc
from dash import ALL, Input, Output, State, callback, ctx, dcc, html, no_update

from components.navbar import FIELDS, KEYS, header, params_drawer
from components.sidebar import sidebar
from config.settings import APP_NAME
from services.calculation_service import (compute, default_params, default_scenarios_for, validate_params)
from services.market_data_service import market_snapshot_from_file

app = dash.Dash(__name__, use_pages=True, suppress_callback_exceptions=True, title=APP_NAME,
                external_stylesheets=[dbc.themes.DARKLY], meta_tags=[{"name": "viewport", "content": "width=device-width, initial-scale=1"}])
server = app.server

app.layout = html.Div([
    dcc.Location(id="url"),
    dcc.Store(id="store-params", storage_type="session", data=default_params()),
    dcc.Store(id="store-theme", storage_type="local", data="dark"),
    html.Div(id="theme-dummy", style={"display": "none"}),
    sidebar(),
    html.Div([header(), html.Div(dash.page_container, className="content")], className="main"),
    params_drawer(),
])

# ------------------------------------------------------------------ thème
@callback(Output("store-theme", "data"), Input("theme-btn", "n_clicks"), State("store-theme", "data"), prevent_initial_call=True)
def toggle_theme(_, theme):
    return "light" if theme != "light" else "dark"


app.clientside_callback(
    """function(theme){
        const t = theme || 'dark';
        document.documentElement.setAttribute('data-theme', t);
        document.documentElement.setAttribute('data-bs-theme', t);
        return '';
    }""",
    Output("theme-dummy", "children"), Input("store-theme", "data"))

# ------------------------------------------------------------------ navigation
@callback(Output({"type": "nav", "path": ALL}, "className"), Input("url", "pathname"), State({"type": "nav", "path": ALL}, "id"))
def highlight_nav(path, ids):
    path = path or "/"
    return ["nav-item active" if i["path"] == path else "nav-item" for i in ids]


# ------------------------------------------------------------------ tiroir de paramètres
@callback(Output("params-drawer", "is_open"), Input("params-btn", "n_clicks"), State("params-drawer", "is_open"), prevent_initial_call=True)
def open_drawer(_, is_open):
    return not is_open


@callback(
    Output({"type": "par", "key": ALL}, "value"), Output("par-flags", "value"), Output("par-funding-a", "value"),
    Output("mode-select", "value"),
    Input("store-params", "data"), State({"type": "par", "key": ALL}, "id"))
def fill_fields(p, ids):
    p = {**default_params(), **(p or {})}
    flags = [k for k in ("liquidity_hard", "strict_zero_exposure") if p.get(k)]
    return [p.get(i["key"]) for i in ids], flags, p.get("funding_a", "cash"), p.get("mode", "academic")


@callback(
    Output("store-params", "data", allow_duplicate=True), Output("par-msg", "children"),
    Input("par-apply", "n_clicks"),
    State({"type": "par", "key": ALL}, "value"), State({"type": "par", "key": ALL}, "id"),
    State("par-flags", "value"), State("par-funding-a", "value"), State("store-params", "data"), prevent_initial_call=True)
def apply_params(_, values, ids, flags, funding, current):
    p = {**default_params(), **(current or {})}
    for v, i in zip(values, ids):
        if v is not None:
            p[i["key"]] = v
    p["liquidity_hard"] = "liquidity_hard" in (flags or [])
    p["strict_zero_exposure"] = "strict_zero_exposure" in (flags or [])
    p["funding_a"] = funding or "cash"
    p["days"], p["basis"], p["delay_days"] = int(p["days"]), int(p["basis"]), int(p["delay_days"])
    errs = validate_params(p)
    if errs:
        return no_update, dbc.Alert(f"Saisie invalide : {errs[0]}", color="danger")
    return p, dbc.Alert("Paramètres appliqués.", color="success", duration=2500)


@callback(Output("store-params", "data", allow_duplicate=True), Input("par-reset", "n_clicks"), prevent_initial_call=True)
def reset_params(_):
    return default_params()


@callback(Output("store-params", "data", allow_duplicate=True), Output("hdr-mode", "title"),
          Input("mode-select", "value"), State("store-params", "data"), prevent_initial_call=True)
def switch_mode(mode, current):
    p = {**default_params(), **(current or {})}
    if mode == p.get("mode"):
        return no_update, no_update
    if mode == "market":
        try:
            snap = market_snapshot_from_file()
        except Exception as exc:  # noqa: BLE001
            return no_update, f"Données de marché indisponibles : {exc}"
        q = snap.quotes
        p.update(mode="market", source=snap.source, as_of=snap.as_of, nature=snap.nature,
                 usd_bid=q["USD/MAD"].bid, usd_ask=q["USD/MAD"].ask, eur_bid=q["EUR/MAD"].bid, eur_ask=q["EUR/MAD"].ask,
                 scenarios=default_scenarios_for(q["USD/MAD"].bid), future_bid=None)
    else:
        d = default_params()
        for k in ("mode", "source", "as_of", "nature", "usd_bid", "usd_ask", "eur_bid", "eur_ask", "scenarios", "future_bid"):
            p[k] = d[k]
    return p, ""


# ------------------------------------------------------------------ en-tête
@callback(Output("hdr-mode", "children"), Output("hdr-market", "children"), Input("store-params", "data"))
def update_header(p):
    try:
        b = compute(p)
    except Exception as exc:  # noqa: BLE001
        return "Paramètres invalides", str(exc)[:200]
    s = b.inp.snapshot
    label = "ACADEMIC CASE MODE" if s.mode == "academic" else "MARKET DATA MODE"
    f = b.ctx.fwd_usd
    def c(x):  # virgule décimale française
        return f"{x:.4f}".replace(".", ",")
    mkt = (f"{s.as_of} · {s.nature} · USD/MAD {c(s.quotes['USD/MAD'].bid)} / {c(s.quotes['USD/MAD'].ask)} · "
           f"EUR/MAD {c(s.quotes['EUR/MAD'].bid)} / {c(s.quotes['EUR/MAD'].ask)} · Terme {b.inp.tx.days} j USD/MAD "
           f"{c(f.bid)} / {c(f.ask)}")
    return f"● {label} - {s.source}", mkt


if __name__ == "__main__":
    app.run(debug=False, host="127.0.0.1", port=8050)
