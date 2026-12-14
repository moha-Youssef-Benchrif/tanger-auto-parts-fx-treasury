"""Page 3 - Currency Comparator (USD vs EUR)."""
import dash
import pandas as pd
from dash import Input, Output, callback, html

from components import charts
from components.cards import fig_card, formula_block, kpi_card, kpi_row, note, page_header, section, two_cols
from components.tables import df_grid
from components.utils import mad, num
from pages._common import safe_render

dash.register_page(__name__, path="/currency", name="Currency Comparator", order=3)
layout = html.Div(id="pg-currency", className="page")


@callback(Output("pg-currency", "children"), Input("store-params", "data"), Input("store-theme", "data"))
@safe_render
def render(b, theme):
    cc, tx, ctx = b.currency, b.inp.tx, b.ctx
    pref = cc["preferred"]
    cards = [
        kpi_card("Coût du paiement USD", mad(cc["usd_cost_mad"]), f"{num(tx.usd_payment, 0)} USD × {num(ctx.spot.ask, 4)}", "blue"),
        kpi_card("Coût du paiement EUR", mad(cc["eur_cost_mad"]), f"{num(tx.eur_payment_alt, 0)} EUR × {num(ctx.eur.ask, 4)}", "cyan"),
        kpi_card("Économie potentielle", mad(abs(cc["saving_usd_mad"])), f"En payant en {pref}", "green"),
        kpi_card("Seuil d'équivalence EUR/MAD", num(cc["breakeven_eur_ask"], 6), f"EUR préférable si EUR/MAD vendeur < ce seuil (actuel {num(ctx.eur.ask, 4)})", "orange"),
        kpi_card("Devise recommandée", pref, "Paiement immédiat du fournisseur", "green"),
    ]
    rows = pd.DataFrame([
        ("Cours EUR/USD implicite du fournisseur (100 000 / 92 000)", cc["implied_eur_usd"]),
        ("Cours croisé EUR/USD acheteur (marché)", cc["cross_bid"]),
        ("Cours croisé EUR/USD vendeur (marché)", cc["cross_ask"]),
        ("92 000 EUR convertis en USD au croisé vendeur", cc["eur_in_usd_at_cross_ask"]),
    ], columns=["Indicateur", "Valeur"])
    comp = pd.DataFrame([
        ("USD + swap (stratégie B)", cc["usd_route_swap_cost_mad"]),
        ("EUR + vente à terme de l'encaissement USD", cc["eur_route_forward_cost_mad"]),
        ("Surcoût de la route EUR", cc["eur_route_extra_cost_mad"]),
    ], columns=["Route (coût nominal, hors coût de financement)", "MAD"])
    return [
        page_header("Currency Comparator", "Faut-il régler le fournisseur en dollars (100 000 USD) ou en euros (92 000 EUR) ?"),
        kpi_row(cards, 5),
        two_cols(fig_card(charts.currency_heatmap(ctx, theme), "Heatmap de décision EUR/MAD × USD/MAD",
                          "La ligne blanche est le seuil d'équivalence : au-dessus/à gauche, payer en EUR devient préférable. "
                          f"À la cotation actuelle (point orange), payer en {pref} est moins cher de {mad(abs(cc['saving_usd_mad']), 0)}.",
                          "core.hedging.currency_decision_grid", unit="Économie du paiement USD en MAD (EUR − USD)"),
                 [section("Cours croisés", df_grid(rows, {"Valeur": 6}, height=210)),
                  section("Route complémentaire : EUR + couverture à terme", df_grid(comp, 2, height=170)),
                  formula_block([f"Équivalence : 100 000 × USD/MAD vendeur = 92 000 × EUR/MAD vendeur",
                                 f"EUR/MAD* = {num(tx.usd_payment, 0)} × {num(ctx.spot.ask, 4)} / {num(tx.eur_payment_alt, 0)} = {num(cc['breakeven_eur_ask'], 6)}",
                                 f"USD/MAD* = {num(tx.eur_payment_alt, 0)} × {num(ctx.eur.ask, 4)} / {num(tx.usd_payment, 0)} = {num(cc['breakeven_usd_ask'], 6)}"], "Seuils d'équivalence")],
                 (7, 5)),
        section("Analyse", [
            note(f"Coût immédiat : {mad(cc['usd_cost_mad'], 2)} en USD contre {mad(cc['eur_cost_mad'], 2)} en EUR. "
                 f"Le fournisseur propose un cours implicite EUR/USD de {num(cc['implied_eur_usd'], 6)}, inférieur au croisé vendeur du marché "
                 f"({num(cc['cross_ask'], 6)}) : 92 000 EUR « valent » {num(cc['eur_in_usd_at_cross_ask'], 0)} USD au prix de marché. "
                 "L'offre en euros est donc moins avantageuse.", "info"),
            note("Cohérence devise de paiement / devise d'encaissement : l'encaissement du client est en USD. Payer en USD maintient une "
                 "couverture naturelle du principal ; payer en EUR créerait une position EUR/USD supplémentaire (risque de change croisé) "
                 "et obligerait à vendre l'encaissement USD à terme pour rester neutre - ce qui reste possible (route complémentaire ci-dessus) mais "
                 "plus coûteux.", "warn"),
        ]),
    ]
