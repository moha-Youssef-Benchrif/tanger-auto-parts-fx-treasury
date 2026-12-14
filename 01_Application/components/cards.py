"""Cartes KPI, sections, blocs de formules et cartes de graphiques."""
from __future__ import annotations

import itertools

import dash_bootstrap_components as dbc
from dash import dcc, html

_ids = itertools.count(1)

GRAPH_CONFIG = {
    "displaylogo": False,
    "responsive": True,
    "toImageButtonOptions": {"format": "svg", "filename": "fx_treasury_graphique", "scale": 2},
}


def kpi_card(title: str, value: str, sub: str | None = None, color: str = "blue", tooltip: str | None = None,
             delay: int = 0) -> html.Div:
    uid = f"kpi-{next(_ids)}"
    kids = [html.Div(title, className="kpi-title"), html.Div(value, className="kpi-value"),
            html.Div(sub or " ", className="kpi-sub")]
    if tooltip:
        kids.append(dbc.Tooltip(tooltip, target=uid, placement="bottom"))
    return html.Div(kids, id=uid, className=f"kpi-card kpi-{color}", style={"animationDelay": f"{delay * 60}ms"})


def kpi_row(cards: list, cols: int = 5) -> html.Div:
    return html.Div(cards, className=f"kpi-grid kpi-cols-{cols}")


def section(title: str, children, subtitle: str | None = None) -> html.Div:
    head = [html.H4(title, className="section-title")]
    if subtitle:
        head.append(html.P(subtitle, className="section-sub"))
    return html.Div(head + (children if isinstance(children, list) else [children]), className="section")


def page_header(title: str, subtitle: str) -> html.Div:
    return html.Div([html.H2(title, className="page-title"), html.P(subtitle, className="page-sub")], className="page-header")


def fig_card(fig, title: str, interpretation: str | None = None, source: str | None = None, height: int | None = None,
             unit: str | None = None) -> html.Div:
    """Graphique + titre + unité + interprétation financière + traçabilité."""
    body = [html.Div(title, className="card-title"),
            dcc.Graph(figure=fig, config=GRAPH_CONFIG, style={"height": f"{height or getattr(fig.layout, 'height', None) or 420}px"})]
    if unit:
        body.append(html.Div(f"Unité : {unit}", className="card-unit"))
    if interpretation:
        body.append(html.Div([html.Span("Lecture financière : ", className="interp-label"), interpretation],
                             className="interp"))
    if source:
        body.append(html.Div(f"Source des données : {source}", className="card-source"))
    return html.Div(body, className="fig-card")


def formula_block(lines: list[str], title: str | None = None) -> html.Div:
    kids = []
    if title:
        kids.append(html.Div(title, className="card-title"))
    kids.append(html.Pre("\n".join(lines), className="formula"))
    return html.Div(kids, className="fig-card")


def note(text, kind: str = "info") -> dbc.Alert:
    color = {"info": "info", "warn": "warning", "ok": "success", "bad": "danger"}[kind]
    return dbc.Alert(text, color=color, className="note")


def badge(text: str, kind: str = "ok") -> dbc.Badge:
    color = {"ok": "success", "bad": "danger", "warn": "warning", "info": "info"}[kind]
    return dbc.Badge(text, color=color, className="me-1")


def two_cols(left, right, ratio: tuple[int, int] = (6, 6)) -> dbc.Row:
    return dbc.Row([dbc.Col(left, lg=ratio[0], className="mb-3"), dbc.Col(right, lg=ratio[1], className="mb-3")])
