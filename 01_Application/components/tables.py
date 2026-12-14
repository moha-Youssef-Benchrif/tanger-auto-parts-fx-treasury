"""Tableaux interactifs (Dash AG Grid Community)."""
from __future__ import annotations

import itertools

import dash_ag_grid as dag
import pandas as pd
from dash import html

_ids = itertools.count(1)


def _fmt_js(dec: int) -> dict:
    # L'évaluateur de dash-ag-grid n'accepte que des expressions simples ; d3 est fourni dans sa portée.
    # Séparateurs français : espace fine insécable pour les milliers, virgule pour les décimales.
    return {"function": (f"d3.formatLocale({{decimal: ',', thousands: '\\u202f', grouping: [3], currency: ['', '']}})"
                         f".format(',.{dec}f')(params.value)")}


def df_grid(df: pd.DataFrame, decimals: dict[str, int] | int = 2, height: int | None = None, grid_id: str | None = None,
            pinned_first: bool = True, highlight_col: str | None = None, class_rules: dict | None = None) -> html.Div:
    """Tableau AG Grid triable/filtrable. `decimals` : décimales globales ou par colonne."""
    df = df.copy()
    cols = []
    for i, c in enumerate(df.columns):
        col = {"field": str(c), "headerName": str(c), "sortable": True, "filter": True, "resizable": True,
               "minWidth": 110, "tooltipField": str(c)}
        if pd.api.types.is_numeric_dtype(df[c]) and not pd.api.types.is_bool_dtype(df[c]):
            dec = decimals.get(c, 2) if isinstance(decimals, dict) else decimals
            col.update({"valueFormatter": _fmt_js(dec), "type": "rightAligned", "cellClass": "num-cell"})
        if i == 0 and pinned_first:
            col["pinned"] = "left"
        if class_rules and c in class_rules:
            col["cellClassRules"] = class_rules[c]
        cols.append(col)
    for c in df.columns:
        if pd.api.types.is_bool_dtype(df[c]):
            df[c] = df[c].map({True: "Oui", False: "Non"})
    df.columns = [str(c) for c in df.columns]
    n = len(df)
    h = height or min(60 + 42 * n, 520)
    return html.Div(
        dag.AgGrid(
            id=grid_id or f"grid-{next(_ids)}",
            rowData=df.to_dict("records"),
            columnDefs=cols,
            defaultColDef={"flex": 1},
            dashGridOptions={"animateRows": True, "suppressCellFocus": True, "tooltipShowDelay": 300,
                             "domLayout": "normal"},
            # Les chaînes JS (formateurs, règles de style) sont écrites par l'application, jamais saisies par l'utilisateur.
            dangerously_allow_code=True,
            className="ag-theme-alpine-dark fx-grid",
            style={"height": f"{h}px", "width": "100%"},
        ),
        className="grid-wrap",
    )


PASS_FAIL_RULES = {
    "Admissible": {"cell-good": "params.value == 'Oui'", "cell-bad": "params.value == 'Non'"},
}
