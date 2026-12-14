"""Page 4 - Cash Flow & Exposure."""
from pathlib import Path

import dash
from dash import Input, Output, callback, html

from components import charts
from components.cards import fig_card, kpi_card, kpi_row, note, page_header, section, two_cols
from components.tables import df_grid
from components.utils import mad, num, usd
from core import cash_flow
from pages._common import safe_render

dash.register_page(__name__, path="/exposure", name="Cash Flow & Exposure", order=4)
layout = html.Div(id="pg-exposure", className="page")
DIAGRAM = Path(__file__).resolve().parent.parent / "assets" / "diagrams" / "flux_financiers.svg"


@callback(Output("pg-exposure", "children"), Input("store-params", "data"), Input("store-theme", "data"))
@safe_render
def render(b, theme):
    tx, mm = b.inp.tx, b.mismatch
    flows_df = cash_flow.flows_table(b.flows)
    pos = b.positions
    cards = [
        kpi_card("Flux sortant J0", usd(tx.usd_payment), "Fournisseur américain", "red"),
        kpi_card(f"Flux entrant J+{tx.days + tx.delay_days}", usd(tx.usd_receipt), "Constructeur (client)", "green"),
        kpi_card("Position nette nominale", usd(mm["nominal_net_usd"]), "Nulle en nominal… mais pas dans le temps", "cyan"),
        kpi_card("Besoin de financement J0", mad(b.funding_need_mad, 0), "Position courte USD à J0", "orange"),
        kpi_card("Écart de valeur temps", usd(mm["time_value_gap_usd"], 2), f"≈ {mad(mm['time_value_gap_mad'], 0)} (VA de l'encaissement)", "red",
                 "Valeur actuelle de l'encaissement − décaissement, au taux de placement USD"),
    ]
    show = flows_df.drop(columns=["Jour"])
    pos_show = pos.drop(columns=["Jour"])
    img = html.Img(src="/assets/diagrams/flux_financiers.svg", className="diagram") if DIAGRAM.exists() else None
    return [
        page_header("Cash Flow & Exposure", "Cartographie des flux en devises, position de change par échéance et besoin de financement."),
        kpi_row(cards, 5),
        two_cols(fig_card(charts.cashflow_timeline(b.flows, theme), "Timeline J0 / J+" + str(tx.days + tx.delay_days),
                          "Un décaissement de 100 000 USD à J0 et un encaissement de 100 000 USD deux mois plus tard : la position nette "
                          "globale est nulle, mais l'entreprise est courte à J0 et longue à J+60.", "core.cash_flow.base_flows", unit="USD"),
                 fig_card(charts.position_bars(pos, theme), "Position par échéance et position cumulée",
                          "La position cumulée est de −100 000 USD à J0 (à financer) puis revient à 0 à J+60 : tant que l'encaissement n'est pas "
                          "reçu, la trésorerie porte le risque.", "core.cash_flow.position_by_maturity", unit="USD")),
        two_cols(section("Flux", df_grid(show, {"Montant": 0}, height=170)), section("Position par devise et par échéance", df_grid(pos_show, 0, height=170))),
        section("Pourquoi deux flux de 100 000 USD ne se couvrent pas", [
            note("1) Décalage temporel : 100 000 USD reçus dans 60 jours ne permettent pas de payer aujourd'hui ; il faut financer 60 jours "
                 f"(≈ {mad(b.funding_need_mad, 0)}). 2) Valeur temps : au taux de placement USD, l'encaissement ne vaut aujourd'hui que "
                 f"{usd(mm['pv_receipt_usd'], 0)}. 3) Risque de change : à J+60 l'entreprise détient une créance de 100 000 USD qu'elle vendra au "
                 "cours acheteur de l'époque, inconnu à J0. 4) Spread : acheter au vendeur et vendre à l'acheteur coûte déjà le spread "
                 f"({num(b.ctx.spot.spread_abs, 4)} MAD par USD, soit {mad(b.ctx.spot.spread_abs * tx.usd_payment, 0)}).", "info")]),
        section("Risques identifiés", df_grid(b.risk_register[["Risque", "Probabilité (1-5)", "Impact (1-5)", "Score", "Mitigation"]], 0, height=380)),
        section("Financial Flow Diagram", img) if img else html.Div(),
    ]
