"""Navigation latérale."""
from __future__ import annotations

import dash
from dash import dcc, html

from config.settings import APP_NAME

ORDER = [
    ("/", "01", "Executive Dashboard"),
    ("/market", "02", "Market Intelligence"),
    ("/currency", "03", "Currency Comparator"),
    ("/exposure", "04", "Cash Flow & Exposure"),
    ("/forward", "05", "Forward Pricing"),
    ("/swap", "06", "FX Swap Simulator"),
    ("/financing", "07", "USD Financing Simulator"),
    ("/strategies", "08", "Strategy Comparison"),
    ("/scenarios", "09", "Scenario Analysis"),
    ("/risk", "10", "Risk Intelligence"),
    ("/decision", "11", "Decision Support"),
    ("/export", "12", "Export Center"),
]


def sidebar() -> html.Div:
    links = [
        dcc.Link([html.Span(num, className="nav-num"), html.Span(label, className="nav-label")], href=path,
                 id={"type": "nav", "path": path}, className="nav-item")
        for path, num, label in ORDER
    ]
    return html.Div(
        [html.Div([html.Div("FX", className="logo-mark"),
                   html.Div([html.Div("Treasury & Hedging", className="logo-t1"),
                             html.Div("Intelligence System", className="logo-t2")])], className="logo"),
         html.Div("Tanger Auto Parts · Dossier 4", className="side-case"),
         html.Nav(links, className="nav-list"),
         html.Div("v1.0 · Python · Plotly Dash", className="side-foot")],
        className="sidebar", id="sidebar")
