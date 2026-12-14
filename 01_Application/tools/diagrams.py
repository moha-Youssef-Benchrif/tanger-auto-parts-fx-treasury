"""Diagrammes vectoriels (matplotlib) : flux financiers, mind map, architecture, séquence, roadmap."""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

C = {"navy": "#0B1120", "surface": "#111827", "blue": "#3B82F6", "cyan": "#06B6D4", "green": "#10B981", "red": "#EF4444",
     "orange": "#F59E0B", "text": "#0F172A", "muted": "#64748B", "light": "#F1F5F9", "line": "#CBD5E1"}


def _ax(w, h):
    # Espace de coordonnées = w×10 par h×10, mais figure réduite (×0.72) : les polices restent lisibles une fois la figure
    # redimensionnée à la largeur d'une page A4 ou d'une diapositive.
    fig, ax = plt.subplots(figsize=(w * 0.72, h * 0.72))
    ax.set_xlim(0, w * 10); ax.set_ylim(0, h * 10); ax.axis("off")
    return fig, ax


def box(ax, x, y, w, h, text, fc="#FFFFFF", ec=C["blue"], tc=C["text"], fs=9, bold=False, lw=1.6, r=1.2):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0.25,rounding_size={r}", fc=fc, ec=ec, lw=lw))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, color=tc, fontweight="bold" if bold else "normal",
            linespacing=1.25, wrap=True)


def arrow(ax, p1, p2, text=None, color=C["blue"], rad=0.0, fs=8, lw=1.8, off=(0, 1.2), ls="-"):
    ax.add_patch(FancyArrowPatch(p1, p2, arrowstyle="-|>", mutation_scale=14, color=color, lw=lw,
                                 connectionstyle=f"arc3,rad={rad}", linestyle=ls))
    if text:
        ax.text((p1[0] + p2[0]) / 2 + off[0], (p1[1] + p2[1]) / 2 + off[1], text, ha="center", va="center", fontsize=fs, color=color,
                bbox=dict(fc="white", ec="none", pad=1.2, alpha=.9))


def flux_financiers():
    fig, ax = _ax(15, 8.2)
    ax.text(75, 79, "Cartographie des flux financiers - Tanger Auto Parts (stratégie recommandée D)", ha="center", fontsize=12.5, fontweight="bold", color=C["text"])
    for x0, title, col in ((3, "J0 - Décaissement et financement", C["red"]), (78, "J+60 - Encaissement, remboursement, couverture", C["green"])):
        ax.add_patch(FancyBboxPatch((x0, 6), 69, 66, boxstyle="round,pad=0.3,rounding_size=2", fc=C["light"], ec=C["line"], lw=1))
        ax.text(x0 + 34.5, 68, title, ha="center", fontsize=10, fontweight="bold", color=col)

    def lab(x, y, t, col, ha="center", fs=8):
        ax.text(x, y, t, ha=ha, va="center", fontsize=fs, color=col, linespacing=1.2)

    # --- J0
    box(ax, 25, 33, 24, 11, "Tanger Auto Parts\n(zone franche)", fc=C["blue"], ec=C["blue"], tc="white", bold=True, fs=9)
    box(ax, 5, 52, 20, 9, "Fournisseur\naméricain", ec=C["red"])
    box(ax, 5, 12, 24, 9, "Banque\n(prêt USD 4,50 %)", ec=C["cyan"])
    box(ax, 46, 12, 24, 9, "Banque\n(terme sur intérêts)", ec=C["cyan"])
    arrow(ax, (17, 22.5), (30, 33), color=C["cyan"], rad=-0.1)
    arrow(ax, (31, 44.5), (21, 52), color=C["red"])
    arrow(ax, (58, 22.5), (44, 33), color=C["orange"], ls="--", rad=0.1)
    lab(12, 29, "① Prêt\n100 000 USD", C["cyan"])
    lab(43, 50.5, "② Paiement 100 000 USD", C["red"])
    lab(62, 29, "③ Terme sur 750 USD\n(cours 9,9235)", C["orange"])
    lab(50, 63, "Aucun décaissement MAD à J0\nLiquidité préservée : 994 000 MAD", C["green"], fs=8.5)
    # --- J+60
    box(ax, 100, 33, 24, 11, "Tanger Auto Parts", fc=C["blue"], ec=C["blue"], tc="white", bold=True, fs=9)
    box(ax, 124, 52, 22, 9, "Client\n(constructeur)", ec=C["green"])
    box(ax, 80, 12, 24, 9, "Banque\n(prêt USD)", ec=C["cyan"])
    box(ax, 121, 12, 25, 9, "Banque\n(terme exécuté)", ec=C["orange"])
    arrow(ax, (131, 52), (120, 44.5), color=C["green"])
    arrow(ax, (104, 33), (95, 22.5), color=C["cyan"], rad=0.1)
    arrow(ax, (120, 33), (131, 22.5), color=C["orange"], ls="--", rad=-0.1)
    lab(105, 52, "④ Encaisse\n100 000 USD", C["green"])
    lab(87, 29, "⑤ Rembourse\n100 750 USD", C["cyan"])
    lab(139, 29, "⑥ 750 USD livrés\ncontre 7 442,66 MAD*", C["orange"])
    lab(112.5, 16, "Coût final\ngaranti :\n7 442,66 MAD", C["green"], fs=8.5)
    ax.text(75, 2, "* Calcul : 750 USD × 9,923543 (terme vendeur, ask) = 7 442,66 MAD", ha="center", fontsize=7.5, color=C["muted"], style="italic")
    return fig


def mind_map():
    fig, ax = _ax(15, 9)
    cx, cy = 75, 45
    box(ax, cx - 17, cy - 6, 34, 12, "Financer un décalage\nde trésorerie USD de 60 j\nsans risque de change", fc=C["blue"], ec=C["blue"], tc="white", bold=True, fs=10.5, r=3)
    branches = [
        ("1  Diagnostic", ["Flux J0 / J+60", "Position de change", "Besoin de financement", "Risques (liquidité, change,\ncontrepartie, retard)"], (6, 68), C["red"]),
        ("2  Marché", ["Spot bid/ask, spread", "Cours croisés EUR/USD", "Terme : parité couverte", "Report / déport"], (6, 4), C["cyan"]),
        ("3  Stratégies", ["A  Achat spot sans couverture", "B  Swap de change", "C  Emprunt USD", "D  Emprunt USD + terme intérêts", "E  Swap financé par emprunt MAD"], (112, 68), C["orange"]),
        ("4  Risque", ["Scénarios 9,00 → 10,90", "Chocs ±1 % à ±15 %", "Sensibilités / tornado", "Monte Carlo, VaR, ES"], (112, 4), C["green"]),
        ("5  Décision", ["Contraintes obligatoires", "Score multicritère 30/35/25/10", "Recommandation D", "Plan d'action DAF"], (56, 78), "#A78BFA"),
        ("6  Livrables", ["Application Dash", "Modèle Excel à formules", "Rapport Word / PDF", "Présentation PPT"], (56, 2), C["muted"]),
    ]
    for title, items, (x, y), col in branches:
        h = 5 + 4.2 * len(items)
        yy = y if y > 40 else y
        top = y - (0 if y > 40 else 0)
        box(ax, x, top, 30, 7, title, fc=col, ec=col, tc="white", bold=True, fs=10, r=2)
        if x < 56:      # branche à gauche : bord gauche du noyau -> bord droit de la boîte
            arrow(ax, (cx - 17.5, cy), (x + 30.3, top + 3.5), color=col, lw=2)
        elif x > 100:   # branche à droite : bord droit du noyau -> bord gauche de la boîte
            arrow(ax, (cx + 17.5, cy), (x - 0.3, top + 3.5), color=col, lw=2)
        else:           # branche centrale haut/bas
            arrow(ax, (cx, cy + (6.3 if top > cy else -6.3)), (x + 15, top + (0 if top > cy else 7.3)), color=col, lw=2)
        for i, it in enumerate(items):
            ty = top - 5.2 * (i + 1) if top > 40 else top + 7 + 5.2 * (i + 1)
            if ty < 1 or ty > 88:
                continue
            # branches haut/bas centrales : texte décalé à droite de la flèche pour ne pas la traverser
            tx = cx + 4 if x == 56 else x + 2
            ax.text(tx, ty, "• " + it, fontsize=8.3, color=C["text"], va="center")
    ax.set_ylim(0, 92)
    return fig


def architecture():
    fig, ax = _ax(15, 9)
    ax.text(75, 87, "Architecture logicielle - FX Treasury & Hedging Intelligence System", ha="center", fontsize=13, fontweight="bold")
    layers = [
        ("Interface (Plotly Dash + Bootstrap + AG Grid)", "pages/ (12 pages)  ·  components/ (cards, charts, tables, navbar, sidebar)  ·  assets/ (CSS thèmes)", C["blue"], 70),
        ("Services", "calculation_service  ·  market_data_service  ·  excel_export  ·  reporting_service", C["cyan"], 54),
        ("Moteur financier (sans dépendance Dash)", "market_rates · fx_pricing · cash_flow · financing · hedging\nscenario_engine · risk_engine · decision_engine", C["green"], 38),
        ("Modèles et configuration (Pydantic)", "models/ (transaction, market_data, strategy)  ·  config/settings.py", C["orange"], 22),
    ]
    for title, sub, col, y in layers:
        box(ax, 12, y, 96, 12, "", fc="white", ec=col, lw=2.4, r=2)
        ax.text(60, y + 8, title, ha="center", fontsize=10.5, fontweight="bold", color=col)
        ax.text(60, y + 3.2, sub, ha="center", va="center", fontsize=7.8, color=C["text"], linespacing=1.3)
    for y in (70, 54, 38):
        arrow(ax, (60, y), (60, y - 4), color=C["muted"], lw=1.6)
    box(ax, 116, 54, 30, 14, "Données\n05_Data/*.csv\nRelevé BAM daté", ec=C["muted"], fs=8.8)
    box(ax, 116, 34, 30, 14, "Modèle Excel\nformules natives\n(indépendant de l'app)", ec=C["muted"], fs=8.8)
    box(ax, 116, 14, 30, 14, "Tests Pytest\n69 tests, valeurs de\nréférence recalculées", ec=C["muted"], fs=8.8)
    box(ax, 2, 22, 8, 60, "", fc=C["light"], ec=C["line"])
    ax.text(6, 52, "Utilisateur\n(DAF)", rotation=90, ha="center", va="center", fontsize=9.5, fontweight="bold")
    arrow(ax, (108, 76), (116, 62), color=C["muted"], ls="--"); arrow(ax, (108, 44), (116, 41), color=C["muted"], ls="--"); arrow(ax, (108, 28), (116, 21), color=C["muted"], ls="--")
    ax.set_ylim(0, 92)
    return fig


def sequence():
    fig, ax = _ax(15, 9)
    ax.text(75, 87, "Diagramme de séquence - de la saisie à la recommandation", ha="center", fontsize=13, fontweight="bold")
    actors = [("Directeur\nfinancier", 15), ("Interface\nDash", 48), ("Service de\ncalcul", 80), ("Moteur\nfinancier", 112), ("Banque\n(hors système)", 140)]
    for name, x in actors:
        box(ax, x - 9, 74, 18, 8, name, ec=C["blue"], bold=True, fs=8.8)
        ax.plot([x, x], [6, 74], color=C["line"], lw=1.4, ls="--")
    msgs = [(0, 1, 68, "Saisie des paramètres / mode (Academic ou Market)", C["blue"]),
            (1, 2, 62, "compute(params) validé (Pydantic)", C["blue"]),
            (2, 3, 56, "build_context → cours croisés et à terme", C["cyan"]),
            (3, 3, 50, "run_all : stratégies A à E", C["cyan"]),
            (3, 3, 44, "decide : contraintes puis scores", C["green"]),
            (3, 2, 38, "Bundle de résultats", C["green"]),
            (2, 1, 32, "Graphiques, tableaux, synthèse", C["green"]),
            (1, 0, 26, "Recommandation + conditions bancaires", C["orange"]),
            (0, 4, 18, "Demande de cotation / ligne USD / terme sur intérêts (hors système)", C["red"])]
    xs = [a[1] for a in actors]
    for a, b, y, t, col in msgs:
        if a == b:
            ax.add_patch(FancyBboxPatch((xs[a] - 1.2, y - 2.2), 2.4, 4.4, boxstyle="round,pad=0.1", fc=col, ec=col, lw=0))
            ax.text(xs[a] + 3, y, "↻ " + t, fontsize=8.3, va="center", color=col)
        else:
            arrow(ax, (xs[a], y), (xs[b], y), color=col, lw=1.7)
            ax.text((xs[a] + xs[b]) / 2, y + 2, t, ha="center", fontsize=8.3, color=col)
    ax.set_ylim(0, 92)
    return fig


def roadmap():
    fig, ax = _ax(15, 7)
    ax.text(75, 66, "Roadmap de mise en œuvre - recommandation D (emprunt USD + terme sur intérêts)", ha="center", fontsize=13, fontweight="bold")
    steps = [("J-10 à J-5", "Négocier la ligne USD 100 000 USD / 60 j\net la cotation du terme sur ≈ 750 USD", C["blue"]),
             ("J-5 à J-1", "Constituer le dossier d'adossement\n(facture fournisseur, contrat client)\nValider avec la banque", C["cyan"]),
             ("J0", "Tirage du prêt USD · paiement du fournisseur\nAchat à terme des intérêts (cours convenu)", C["green"]),
             ("J+30", "Point de suivi : relance client,\nvérification de la date d'encaissement", C["orange"]),
             ("J+60", "Encaissement client → remboursement du capital\nLivraison des USD du terme → coût 7 442,66 MAD", C["red"])]
    ax.plot([8, 142], [36, 36], color=C["line"], lw=4, solid_capstyle="round")
    for i, (when, what, col) in enumerate(steps):
        x = 14 + i * 29
        ax.add_patch(plt.Circle((x, 36), 2.6, color=col, zorder=3))
        ax.text(x, 36, str(i + 1), ha="center", va="center", color="white", fontsize=9, fontweight="bold", zorder=4)
        up = i % 2 == 0
        ax.text(x, 44 if up else 28, when, ha="center", fontsize=10, fontweight="bold", color=col)
        ax.text(x, 52 if up else 19, what, ha="center", va="center", fontsize=8.2, color=C["text"],
                bbox=dict(boxstyle="round,pad=0.5", fc="white", ec=col, lw=1.4))
    ax.text(75, 5, "Plan B si la banque refuse le terme sur petit montant : stratégie C (exposition de 750 USD) ou E (swap financé par emprunt MAD).",
            ha="center", fontsize=8.8, color=C["muted"], style="italic")
    ax.set_ylim(0, 70)
    return fig


ALL = {"flux_financiers": flux_financiers, "mind_map": mind_map, "architecture": architecture, "sequence": sequence, "roadmap": roadmap}
