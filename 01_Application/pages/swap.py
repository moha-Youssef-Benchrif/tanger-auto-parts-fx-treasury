"""Page 6 - FX Swap Simulator."""
import dash
import pandas as pd
from dash import Input, Output, callback, html

from components import charts
from components.cards import fig_card, kpi_card, kpi_row, note, page_header, section, two_cols
from components.tables import df_grid
from components.utils import mad, num, usd
from pages._common import safe_render

dash.register_page(__name__, path="/swap", name="FX Swap Simulator", order=6)
layout = html.Div(id="pg-swap", className="page")


@callback(Output("pg-swap", "children"), Input("store-params", "data"), Input("store-theme", "data"))
@safe_render
def render(b, theme):
    tx, ctx = b.inp.tx, b.ctx
    sw, e = b.results["B"], b.results["E"]
    d = sw.details
    legs = pd.DataFrame([
        {"Jambe": "Spot (J0)", "Opération": "Achat de USD", "Cours": ctx.spot.ask, "Flux USD": tx.usd_payment, "Flux MAD": -d["initial_mad"]},
        {"Jambe": f"Terme (J+{tx.days})", "Opération": "Vente de USD", "Cours": ctx.fwd_usd.bid,
         "Flux USD": -tx.usd_receipt * tx.hedge_ratio, "Flux MAD": d["forward_receipt_mad"]},
    ])
    cards = [
        kpi_card("Montant initial", mad(d["initial_mad"]), f"{usd(tx.usd_payment)} × {num(ctx.spot.ask, 4)}", "blue"),
        kpi_card("Recette future garantie", mad(d["forward_receipt_mad"]), f"{usd(tx.usd_receipt)} × {num(ctx.fwd_usd.bid, 6)}", "green"),
        kpi_card("Coût nominal du swap", mad(sw.nominal_cost_mad), f"Points de swap {num(d['swap_points'], 6)} MAD/USD", "orange",
                 "Cours vendeur spot − cours acheteur à terme, sur 100 000 USD (inclut le spread)"),
        kpi_card("Coût d'opportunité (trésorerie propre)", mad(sw.opportunity_cost_mad), f"{mad(d['initial_mad'], 0)} × {num(b.inp.snapshot.rate('MAD').deposit * 100)} %", "cyan"),
        kpi_card("Coût économique total B", mad(sw.total_cost_mad), "Nominal + opportunité", "red"),
        kpi_card("Swap financé en MAD (E)", mad(e.total_cost_mad), f"Nominal + intérêts {mad(e.financing_cost_mad)}", "orange",
                 "Emprunt MAD de la contre-valeur : coût d'emprunt à la place du coût d'opportunité (jamais les deux)"),
        kpi_card("Liquidité nécessaire (B)", mad(sw.liquidity_j0_mad, 0), "Trésorerie immobilisée 60 jours", "red"),
        kpi_card("Risque résiduel", usd(sw.residual_exposure_usd), "Change neutralisé (reste contrepartie)", "green"),
    ]
    flows = pd.DataFrame([
        {"Date": "J0", "Flux": "Achat spot de USD", "MAD": -d["initial_mad"], "USD": tx.usd_payment},
        {"Date": "J0", "Flux": "Paiement du fournisseur", "MAD": 0.0, "USD": -tx.usd_payment},
        {"Date": f"J+{tx.days}", "Flux": "Encaissement du client", "MAD": 0.0, "USD": tx.usd_receipt},
        {"Date": f"J+{tx.days}", "Flux": "Livraison des USD à terme", "MAD": d["forward_receipt_mad"], "USD": -tx.usd_receipt * tx.hedge_ratio},
    ])
    return [
        page_header("FX Swap Simulator", "Achat spot de 100 000 USD à J0 et vente à terme à J+60 : une couverture, pas un financement."),
        kpi_row(cards, 4),
        section("Les deux jambes du swap", df_grid(legs, {"Cours": 6, "Flux USD": 0, "Flux MAD": 2}, height=140)),
        two_cols(section("Flux en MAD et en USD", df_grid(flows, {"MAD": 2, "USD": 0}, height=210)),
                 fig_card(charts.waterfall(sw, theme), "Cascade du coût - swap sur trésorerie propre (B)",
                          f"Le coût nominal ({mad(sw.nominal_cost_mad, 0)}) est le prix de la certitude ; le coût d'opportunité s'y ajoute parce que "
                          "la trésorerie est immobilisée.", "core.hedging.evaluate_strategy('B')", unit="MAD")),
        two_cols(fig_card(charts.waterfall(e, theme), "Cascade du coût - swap financé par emprunt MAD (E)",
                          f"Même couverture, mais le financement bancaire à {num(b.inp.snapshot.rate('MAD').borrow * 100)} % remplace l'opportunité à "
                          f"{num(b.inp.snapshot.rate('MAD').deposit * 100)} % : coût plus élevé "
                          f"({mad(e.total_cost_mad, 0)} contre {mad(sw.total_cost_mad, 0)}) mais aucune trésorerie propre immobilisée.",
                          "core.hedging.evaluate_strategy('E')", unit="MAD"),
                 [note([html.B("Fonction de couverture : "), f"le swap fige la recette à J+{tx.days} ({mad(d['forward_receipt_mad'])}) : le risque de change disparaît. ",
                        html.B("Besoin de financement : "), "le swap ne finance rien - l'achat spot décaisse 994 000 MAD à J0. "
                        "Ce montant doit venir de la trésorerie (B) ou d'un emprunt (E). Les deux fonctions sont indépendantes."], "info"),
                  note("Anti double comptage : B porte un coût d'opportunité, E un coût d'emprunt ; aucun des deux ne cumule les deux sur "
                       "le même montant.", "ok")]),
    ]
