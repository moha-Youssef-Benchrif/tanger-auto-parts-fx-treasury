"""Page 1 - Executive Dashboard."""
import dash
from dash import Input, Output, callback, html

from components import charts
from components.cards import badge, fig_card, kpi_card, kpi_row, note, page_header, section, two_cols
from components.utils import mad, num, usd
from pages._common import safe_render
from services.reporting_service import financial_summary

dash.register_page(__name__, path="/", name="Executive Dashboard", order=1)

layout = html.Div(id="pg-dashboard", className="page")


@callback(Output("pg-dashboard", "children"), Input("store-params", "data"), Input("store-theme", "data"))
@safe_render
def render(b, theme):
    tx, ctx, d, cc = b.inp.tx, b.ctx, b.decision, b.currency
    best = b.best
    n_adm = len(d.admissible)
    compliant = best is not None
    cards = [
        kpi_card("Montant de la transaction", usd(tx.usd_payment), f"≈ {mad(cc['usd_cost_mad'], 0)} au cours vendeur", "blue",
                 "Paiement immédiat au fournisseur américain (J0)"),
        kpi_card("Décalage de trésorerie", f"{tx.days} jours", f"Encaissement client à J+{tx.days + tx.delay_days}", "cyan",
                 "Durée entre le décaissement et l'encaissement"),
        kpi_card("Coût du paiement", mad(cc["usd_cost_mad"], 0), f"EUR : {mad(cc['eur_cost_mad'], 0)} (+{num(cc['saving_usd_mad'], 0)})",
                 "blue", "Contre-valeur MAD au cours vendeur : USD vs alternative EUR"),
        kpi_card("Besoin de financement", mad(b.funding_need_mad, 0), "Position courte USD à J0", "orange",
                 "Montant MAD à financer à J0 pour payer le fournisseur"),
        kpi_card("Coût de financement recommandé", mad(best.total_cost_mad) if best else "-", best.name if best else "Aucune stratégie admissible",
                 "green", "Coût économique total à J+60 de la stratégie recommandée"),
        kpi_card("Liquidité préservée", mad(b.funding_need_mad - best.liquidity_j0_mad, 0) if best else "-",
                 "Trésorerie MAD non immobilisée à J0", "green", "Besoin de financement − trésorerie immobilisée par la stratégie"),
        kpi_card("Exposition résiduelle", usd(best.residual_exposure_usd) if best else "-",
                 "Après couverture de la stratégie recommandée", "green" if best and best.residual_exposure_usd < 1e-6 else "orange"),
        kpi_card("Cours à terme USD/MAD", f"{num(ctx.fwd_usd.bid, 4)} / {num(ctx.fwd_usd.ask, 4)}",
                 f"{ctx.fwd_usd.status} · {num(ctx.fwd_usd.pips_bid, 1)} pips (acheteur)", "cyan",
                 "Parité couverte, intérêts simples, ACT/" + str(tx.basis)),
        kpi_card("Statut de conformité", "CONFORME" if compliant else "NON CONFORME",
                 f"{n_adm}/5 stratégies admissibles", "green" if compliant else "red",
                 "Contraintes : paiement J0, neutralisation du risque sur l'encaissement, limites de financement"),
        kpi_card("Stratégie optimale", f"{d.recommended} - " + {"A": "Achat spot", "B": "Swap (trésorerie)", "C": "Emprunt USD", "D": "Emprunt USD + terme", "E": "Swap + emprunt MAD"}.get(d.recommended, best.name) if best else "-",
                 f"Score {d.table.loc[d.recommended, 'Score global']:.1f}".replace('.', ',') + "/100" if best else "", "green"),
    ]
    summary = html.Div([html.P(p, className="mb-2") for p in financial_summary(b)], className="summary-box")
    fig = charts.cost_stack(b.results, theme)
    adm = [html.Span([badge(c, "ok" if c in d.admissible else "bad")]) for c in b.results]
    return [
        page_header("Executive Dashboard", f"Tanger Auto Parts - financer un décalage de trésorerie de {tx.days} jours en dollars "
                    "tout en protégeant la liquidité en dirhams et en neutralisant le risque de change."),
        kpi_row(cards, 5),
        section("Résumé financier automatique", summary, "Texte généré à partir des résultats du moteur de calcul (aucun chiffre saisi à la main)."),
        two_cols(
            fig_card(fig, "Coût économique total par stratégie (décomposition)",
                     "Les stratégies D et C sont les moins coûteuses ; A paraît bon marché au cours central mais laisse l'encaissement "
                     "entièrement exposé (exclue). B et E paient le coût du swap (points de terme + spread).",
                     "core.hedging.run_all · scénario central", unit="MAD à J+60"),
            fig_card(charts.scatter_cost_liquidity(b.results, d.admissible, theme), "Coût vs liquidité immobilisée",
                     "Plus un point est à gauche et en bas, meilleur il est ; la taille reflète l'exposition résiduelle. "
                     "Les points translucides sont exclus par les contraintes.", "core.decision_engine", unit="MAD"), (7, 5)),
        html.Div(["Admissibilité : ", *adm], className="mb-3"),
        note(b.inp.snapshot.nature + " - " + b.inp.snapshot.as_of, "info"),
    ]
