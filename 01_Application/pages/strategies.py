"""Page 8 - Strategy Comparison."""
import dash
import pandas as pd
from dash import Input, Output, callback, html

from components import charts
from components.cards import fig_card, kpi_card, kpi_row, note, page_header, section, two_cols
from components.tables import df_grid
from components.utils import mad, num
from pages._common import safe_render
from services.excel_export import strategies_frame

dash.register_page(__name__, path="/strategies", name="Strategy Comparison", order=8)
layout = html.Div(id="pg-strategies", className="page")

GOOD = {"cell-good": "params.value == '✔'", "cell-bad": "params.value == '✘'"}


@callback(Output("pg-strategies", "children"), Input("store-params", "data"), Input("store-theme", "data"))
@safe_render
def render(b, theme):
    d, res = b.decision, b.results
    tab = strategies_frame(b)[["Code", "Stratégie", "Origine", "Coût nominal (MAD)", "Coût de financement (MAD)", "Coût d'opportunité (MAD)",
                              "Frais (MAD)", "Coût total (MAD)", "Coût actualisé J0 (MAD)", "Liquidité J0 (MAD)", "Exposition résiduelle (USD)"]]
    # matrice de conformité
    mat = []
    for c in res:
        row = {"Code": c, "Stratégie": res[c].name}
        for k in d.checks[c]:
            row[k.name + ("" if k.hard else " (souple)")] = "✔" if k.passed else "✘"
        row["Admissible"] = "✔" if c in d.admissible else "✘"
        mat.append(row)
    mat = pd.DataFrame(mat)
    rules = {col: GOOD for col in mat.columns if col not in ("Code", "Stratégie")}
    score = d.table.reset_index(names="Code")
    cols = ["Code", "Stratégie", "Admissible", "Score coût", "Score liquidité", "Score risque", "Score simplicité", "Score global", "Rang"]
    sc = score[cols].copy()
    sc["Admissible"] = sc["Admissible"].map({True: "✔", False: "✘"})
    ranking = " > ".join(d.ranking) if d.ranking else "-"
    w = b.inp.weights.normalized()
    cards = [kpi_card("Classement des admissibles", ranking, "Du meilleur au moins bon (score global)", "green"),
             kpi_card("Coût minimal", mad(min(r.total_cost_mad for r in res.values() if r.code in d.admissible)) if d.admissible else "-", "Parmi les stratégies admissibles", "blue"),
             kpi_card("Stratégies exclues", ", ".join(d.excluded) or "aucune", "Contrainte obligatoire violée", "red"),
             kpi_card("Pondérations", f"{w['cost']:.0%} / {w['liquidity']:.0%} / {w['risk']:.0%} / {w['simplicity']:.0%}", "Coût / Liquidité / Risque / Simplicité", "cyan")]
    return [
        page_header("Strategy Comparison", "Cinq stratégies, mêmes hypothèses, même date de référence (J+horizon), même devise (MAD)."),
        kpi_row(cards, 4),
        section("Comparaison des coûts, liquidité et expositions", df_grid(tab, {"Coût nominal (MAD)": 2, "Coût de financement (MAD)": 2, "Coût d'opportunité (MAD)": 2,
                "Frais (MAD)": 2, "Coût total (MAD)": 2, "Coût actualisé J0 (MAD)": 2, "Liquidité J0 (MAD)": 0, "Exposition résiduelle (USD)": 2}, height=310),
                "Coût nominal = écart de change ; financement = intérêts d'emprunt ; opportunité = revenu de placement perdu (jamais les deux sur le même montant)."),
        two_cols(fig_card(charts.cost_stack(res, theme), "Décomposition du coût total", "Le coût du swap (B, E) est dominé par les points de swap ; "
                          "dans C et D, le seul coût est l'achat des intérêts USD.", "core.hedging.run_all", unit="MAD à J+h"),
                 fig_card(charts.sankey_costs(res, theme), "Sankey : stratégies → composantes de coût", "Épaisseur proportionnelle au montant en MAD.",
                          "core.hedging.run_all", unit="MAD")),
        section("Matrice de conformité (contraintes vérifiées AVANT le calcul des scores)", df_grid(mat, 0, height=270, class_rules=rules)),
        section("Scores multicritères et classement des stratégies admissibles", df_grid(sc, 1, height=260, class_rules={"Admissible": GOOD}),
                "Seules les stratégies admissibles sont notées. Score coût = coût minimal / coût ; liquidité = 1 − trésorerie immobilisée / montant ; "
                "risque = 1 − exposition résiduelle / tolérance ; simplicité = jugement paramétrable."),
        two_cols(fig_card(charts.radar(d.table, theme), "Radar des scores (0-100)", "Une stratégie qui domine sur tous les axes est robuste ; "
                          "D combine coût minimal, liquidité préservée et risque nul.", "core.decision_engine", unit="points"),
                 fig_card(charts.score_heatmap(d.table, theme), "Matrice multicritère", "Le vert signale les points forts, le rouge les faiblesses.",
                          "core.decision_engine", unit="points")),
        fig_card(charts.scatter_cost_liquidity(res, d.admissible, theme), "Coût vs liquidité immobilisée (taille = exposition résiduelle)",
                 "Les stratégies financées (C, D, E) libèrent la trésorerie ; A et B l'immobilisent à hauteur de la contre-valeur du paiement.",
                 "core.decision_engine", unit="MAD"),
    ]
