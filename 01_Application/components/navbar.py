"""En-tête : informations de marché datées, mode de données, thème et paramètres + tiroir de paramètres."""
from __future__ import annotations

import dash_bootstrap_components as dbc
from dash import dcc, html

from services.calculation_service import default_params

# (clé, libellé, groupe, pas, unité)
FIELDS = [
    ("usd_payment", "Paiement fournisseur (USD)", "Transaction", 1000, "USD"),
    ("usd_receipt", "Encaissement client (USD)", "Transaction", 1000, "USD"),
    ("eur_payment_alt", "Alternative fournisseur (EUR)", "Transaction", 1000, "EUR"),
    ("days", "Décalage (jours)", "Transaction", 1, "j"),
    ("basis", "Base annuelle (360/365)", "Transaction", 5, ""),
    ("delay_days", "Retard d'encaissement (jours)", "Transaction", 1, "j"),
    ("hedge_ratio", "Proportion couverte (0-1)", "Transaction", 0.05, ""),
    ("usd_bid", "USD/MAD acheteur", "Cotations spot", 0.01, "MAD"),
    ("usd_ask", "USD/MAD vendeur", "Cotations spot", 0.01, "MAD"),
    ("eur_bid", "EUR/MAD acheteur", "Cotations spot", 0.01, "MAD"),
    ("eur_ask", "EUR/MAD vendeur", "Cotations spot", 0.01, "MAD"),
    ("mad_dep", "MAD placement", "Taux annuels (décimal)", 0.0025, ""),
    ("mad_bor", "MAD emprunt", "Taux annuels (décimal)", 0.0025, ""),
    ("usd_dep", "USD placement", "Taux annuels (décimal)", 0.0025, ""),
    ("usd_bor", "USD emprunt", "Taux annuels (décimal)", 0.0025, ""),
    ("eur_dep", "EUR placement", "Taux annuels (décimal)", 0.0025, ""),
    ("eur_bor", "EUR emprunt", "Taux annuels (décimal)", 0.0025, ""),
    ("comm_spot_bps", "Commission spot (pb)", "Frais bancaires", 1, "pb"),
    ("comm_swap_bps", "Commission swap (pb)", "Frais bancaires", 1, "pb"),
    ("comm_forward_bps", "Commission terme (pb)", "Frais bancaires", 1, "pb"),
    ("comm_usd_loan_bps", "Commission emprunt USD (pb)", "Frais bancaires", 1, "pb"),
    ("comm_mad_loan_bps", "Commission emprunt MAD (pb)", "Frais bancaires", 1, "pb"),
    ("guarantee_pct", "Garantie sur terme (%)", "Frais bancaires", 1, "%"),
    ("mad_credit_line", "Ligne de crédit MAD", "Limites (hypothèses)", 50000, "MAD"),
    ("usd_credit_line", "Ligne de crédit USD", "Limites (hypothèses)", 5000, "USD"),
    ("liquidity_cap_mad", "Plafond d'immobilisation MAD", "Limites (hypothèses)", 10000, "MAD"),
    ("residual_tolerance_pct", "Tolérance d'exposition résiduelle (%)", "Limites (hypothèses)", 0.25, "%"),
    ("w_cost", "Poids coût total", "Pondérations", 0.05, ""),
    ("w_liquidity", "Poids liquidité", "Pondérations", 0.05, ""),
    ("w_risk", "Poids risque résiduel", "Pondérations", 0.05, ""),
    ("w_simplicity", "Poids simplicité", "Pondérations", 0.05, ""),
]

KEYS = [f[0] for f in FIELDS]


def _field(key, label, step, unit, value):
    return html.Div([
        html.Label(f"{label}", className="par-label"),
        dbc.InputGroup([dbc.Input(id={"type": "par", "key": key}, type="number", value=value, step=step, debounce=True,
                                  size="sm"), dbc.InputGroupText(unit)] if unit else
                       [dbc.Input(id={"type": "par", "key": key}, type="number", value=value, step=step, debounce=True,
                                  size="sm")], size="sm"),
    ], className="par-field")


def params_drawer() -> dbc.Offcanvas:
    d = default_params()
    groups: dict[str, list] = {}
    for key, label, grp, step, unit in FIELDS:
        groups.setdefault(grp, []).append(_field(key, label, step, unit, d[key]))
    body = [
        html.Div("Les paramètres s'appliquent à toutes les pages. Valeurs par défaut = Dossier 4. "
                 "Les lignes « hypothèses » sont des hypothèses du projet à valider avec la banque.", className="par-help"),
        dbc.Checklist(id="par-flags", options=[{"label": "Plafond de liquidité bloquant", "value": "liquidity_hard"},
                                              {"label": "Politique stricte : aucune exposition résiduelle", "value": "strict_zero_exposure"}],
                      value=[], switch=True, className="mb-3"),
        html.Label("Financement de la stratégie A", className="par-label"),
        dbc.RadioItems(id="par-funding-a", options=[{"label": "Trésorerie propre (coût d'opportunité)", "value": "cash"},
                                                   {"label": "Emprunt MAD (coût de financement)", "value": "loan"}],
                       value="cash", className="mb-3"),
        dbc.Accordion([dbc.AccordionItem(v, title=k) for k, v in groups.items()], start_collapsed=False, always_open=True),
        html.Div(id="par-msg", className="mt-3"),
        html.Div([dbc.Button("Appliquer", id="par-apply", color="primary", className="me-2"),
                  dbc.Button("Réinitialiser (Dossier 4)", id="par-reset", color="secondary", outline=True)], className="mt-3"),
    ]
    return dbc.Offcanvas(body, id="params-drawer", title="Paramètres du modèle", placement="end", is_open=False,
                         scrollable=True, style={"width": "420px"})


def header() -> html.Div:
    return html.Div([
        html.Div([html.Div(id="hdr-mode", className="hdr-mode"),
                  html.Div(id="hdr-market", className="hdr-market")], className="hdr-left"),
        html.Div([
            dbc.RadioItems(id="mode-select", options=[{"label": "Academic Case", "value": "academic"},
                                                      {"label": "Market Data", "value": "market"}],
                           value="academic", inline=True, className="mode-select", inputClassName="btn-check",
                           labelClassName="btn btn-outline-info btn-sm", labelCheckedClassName="active"),
            dbc.Button("☀ / ☾", id="theme-btn", color="secondary", outline=True, size="sm", className="ms-2",
                       title="Basculer mode clair / sombre"),
            dbc.Button("⚙ Paramètres", id="params-btn", color="primary", size="sm", className="ms-2"),
        ], className="hdr-right"),
    ], className="header")
