"""Page 11 - Decision Support."""
import dash
import pandas as pd
from dash import Input, Output, callback, html

from components import charts
from components.cards import badge, fig_card, kpi_card, kpi_row, note, page_header, section, two_cols
from components.tables import df_grid
from components.utils import mad, num, usd
from pages._common import safe_render

dash.register_page(__name__, path="/decision", name="Decision Support", order=11)
layout = html.Div(id="pg-decision", className="page")

PROS = {
    "A": ["Aucune commission, mise en œuvre immédiate", "Gain si le dollar monte"],
    "B": ["Recette future garantie : change neutralisé", "Produit standard (swap de change)"],
    "C": ["Aucune trésorerie MAD immobilisée", "Couverture naturelle du principal", "Produit simple (crédit en devises)"],
    "D": ["Coût final garanti, exposition résiduelle nulle", "Aucune trésorerie MAD immobilisée", "Coût le plus faible des stratégies conformes"],
    "E": ["Couverture complète sans immobiliser de trésorerie propre", "Produits standards (prêt MAD + swap)"],
}
CONS = {
    "A": ["Risque de change total sur l'encaissement", "Immobilise la trésorerie MAD"],
    "B": ["Immobilise ≈ 1 M MAD pendant 60 jours", "Coût nominal (points de swap + spread)"],
    "C": ["Intérêts USD (≈ 750 USD) restent exposés", "L'encaissement ne couvre pas les intérêts"],
    "D": ["Extension à négocier : terme sur un petit montant", "Deux contrats (prêt USD + terme) à documenter"],
    "E": ["Coût le plus élevé (taux d'emprunt MAD + points de swap)", "Consomme une ligne de crédit MAD de ≈ 1 M MAD"],
}


@callback(Output("pg-decision", "children"), Input("store-params", "data"), Input("store-theme", "data"))
@safe_render
def render(b, theme):
    d, res, tx = b.decision, b.results, b.inp.tx
    if not d.recommended:
        return [page_header("Decision Support", "Aide à la décision"), note(d.justification, "bad")]
    r = res[d.recommended]
    code = d.recommended
    cons = pd.DataFrame([{"Contrainte": k.name, "Respectée": "✔" if k.passed else "✘", "Détail": k.detail, "Nature": "Obligatoire" if k.hard else "Souple (alerte)"}
                         for k in d.checks[code]])
    excl = pd.DataFrame([{"Stratégie": f"{c} - {res[c].name}", "Motif d'exclusion": "; ".join(m)} for c, m in d.excluded.items()]) if d.excluded else None
    rank = d.table.loc[d.ranking, ["Stratégie", "Coût total (MAD)", "Liquidité J0 (MAD)", "Exposition résiduelle (USD)", "Score global"]].reset_index(names="Code")
    plan = [
        f"Obtenir de la banque une ligne de crédit USD de {usd(tx.usd_payment)} sur {tx.days} jours (taux d'emprunt {num(b.inp.snapshot.rate('USD').borrow * 100)} %) et la conditionner à une délégation de l'encaissement client.",
        f"Demander une cotation ferme de l'achat à terme de {usd(r.details.get('interest_usd', 0), 0)} à J+{tx.days} (cours à terme vendeur indicatif {num(b.ctx.fwd_usd.ask, 6)}) ; vérifier le montant minimum et les frais.",
        "Constituer le dossier d'adossement (facture fournisseur, contrat/facture client) pour l'Office des changes : la couverture doit être adossée à une opération commerciale.",
        "Régler le fournisseur à J0 avec le produit du prêt ; confirmer par écrit les conditions (date de valeur, remboursement in fine).",
        f"À J+{tx.days} : encaisser le client, rembourser le capital, acheter les intérêts au cours à terme convenu ; en cas de retard du client, demander la prorogation du prêt et du terme.",
        "Plan B si la banque refuse le terme sur petit montant : stratégie C (coût proche, exposition de 750 USD) ou stratégie E (swap financé en MAD).",
    ]
    cards = [
        kpi_card("Stratégie recommandée", f"{code} - {r.name}", r.origin, "green"),
        kpi_card("Coût total", mad(r.total_cost_mad), f"Actualisé J0 : {mad(r.pv_cost_mad)}", "blue"),
        kpi_card("Liquidité nécessaire", mad(r.liquidity_j0_mad, 0), "Trésorerie MAD immobilisée à J0", "green" if r.liquidity_j0_mad == 0 else "orange"),
        kpi_card("Exposition résiduelle", usd(r.residual_exposure_usd, 2), "Après couverture", "green" if r.residual_exposure_usd < 1e-6 else "orange"),
        kpi_card("Robustesse du classement", f"{b.robustness.get(code, 0):.0%}".replace(".", ","), "Tirages de pondérations où elle arrive première", "cyan"),
    ]
    return [
        page_header("Decision Support", "Recommandation issue du moteur de règles : contraintes d'abord, scores ensuite."),
        kpi_row(cards, 5),
        html.Div([html.H4(f"Recommandation : {r.name}", className="mb-2"), html.P(d.justification, className="mb-0")], className="reco-box mb-3"),
        two_cols(section("Contraintes de la direction", df_grid(cons, 0, height=250)),
                 section("Classement des stratégies admissibles", df_grid(rank, {"Coût total (MAD)": 2, "Liquidité J0 (MAD)": 0, "Exposition résiduelle (USD)": 2, "Score global": 1}, height=230))),
        section("Stratégies non admissibles", df_grid(excl, 0, height=130) if excl is not None else note("Toutes les stratégies sont admissibles.", "ok")),
        two_cols(section("Avantages", html.Ul([html.Li(x) for x in PROS[code]])), section("Inconvénients et limites", html.Ul([html.Li(x) for x in CONS[code]] + [html.Li(x) for x in r.risks]))),
        two_cols(section("Conditions bancaires à vérifier", html.Ul([html.Li(x) for x in d.bank_conditions])),
                 fig_card(charts.robustness_bar(b.robustness, theme), "Robustesse : stratégie première selon 2 000 jeux de pondérations aléatoires",
                          "Une stratégie recommandée dans la grande majorité des tirages n'est pas un artefact des pondérations 30/35/25/10.", "core.decision_engine.ranking_robustness", unit="% des tirages")),
        section("Plan d'action pour le directeur financier", html.Ol([html.Li(x) for x in plan])),
        note("Limites : données pédagogiques ; lignes de crédit, plafond de liquidité, tolérance et scores de simplicité = hypothèses du projet ; "
             "faisabilité d'un terme sur 750 USD et traitement réglementaire (Office des changes, Bank Al-Maghrib) non vérifiés auprès de la banque. "
             "Le statut de société en zone franche peut modifier les règles de change applicables : à confirmer.", "warn"),
    ]
