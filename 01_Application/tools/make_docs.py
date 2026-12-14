"""Génère 07_Documentation/{Guide_Utilisateur,Documentation_Technique,Rapport_Validation}.pdf (HTML -> PDF via Edge headless).
Les chiffres viennent du moteur ; les captures sont les captures authentiques de 07_Documentation/captures (recadrées sur le haut de page).
"""
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PIL import Image  # noqa: E402

from services.calculation_service import compute  # noqa: E402

PROJ = Path("C:/TAP") if Path("C:/TAP").exists() else ROOT.parent
CAP = PROJ / "07_Documentation" / "captures"
PNG = PROJ / "06_Visualisations" / "PNG"
OUTD = PROJ / "07_Documentation"
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
TMP = Path(tempfile.mkdtemp(prefix="fxdocs_"))


def fr(x, d=2):
    return f"{x:,.{d}f}".replace(",", "\u202f").replace(".", ",")


CSS = """
@page { size: A4; margin: 18mm 16mm 18mm 16mm; }
body { font-family: Calibri, 'Segoe UI', sans-serif; font-size: 10.5pt; color: #1e293b; line-height: 1.45; }
h1 { font-size: 20pt; color: #0b1120; border-bottom: 3px solid #06b6d4; padding-bottom: 4px; margin-top: 26px; page-break-after: avoid; }
h2 { font-size: 13.5pt; color: #1f4e8c; margin-top: 18px; page-break-after: avoid; }
h3 { font-size: 11pt; color: #1f4e8c; margin-bottom: 2px; page-break-after: avoid; }
table { border-collapse: collapse; width: 100%; margin: 8px 0 12px; font-size: 9.5pt; page-break-inside: avoid; }
th { background: #1f4e8c; color: #fff; padding: 4px 7px; text-align: left; }
td { border: 1px solid #cbd5e1; padding: 3px 7px; vertical-align: top; }
td.r { text-align: right; } tr:nth-child(even) td { background: #f1f5f9; }
code, pre { font-family: Consolas, monospace; font-size: 9.5pt; background: #f1f5f9; border-radius: 3px; }
pre { padding: 8px 10px; border-left: 3px solid #06b6d4; white-space: pre-wrap; }
code { padding: 0 3px; }
.cover { height: 235mm; display: flex; flex-direction: column; justify-content: center; page-break-after: always; }
.cover h0 { font-size: 30pt; font-weight: 700; color: #0b1120; display: block; line-height: 1.15; }
.cover .k { color: #06b6d4; font-weight: 700; letter-spacing: 1px; font-size: 11pt; }
.cover .s { color: #475569; font-size: 13pt; margin-top: 12px; } .cover .m { color: #94a3b8; margin-top: 70px; font-size: 10pt; }
.note { background: #fef3c7; border-left: 4px solid #f59e0b; padding: 6px 10px; margin: 8px 0; page-break-inside: avoid; }
.ok { background: #d1fae5; border-left: 4px solid #10b981; padding: 6px 10px; margin: 8px 0; page-break-inside: avoid; }
figure { margin: 8px 0 12px; text-align: center; page-break-inside: avoid; } figure img { max-width: 100%; border: 1px solid #cbd5e1; }
figcaption { font-size: 8.5pt; color: #64748b; font-style: italic; }
.pb { page-break-before: always; }
.ph { color: #b45309; }
"""


def page(title, kicker, subtitle, body):
    return (f"<!DOCTYPE html><html lang='fr'><head><meta charset='utf-8'><title>{title}</title><style>{CSS}</style></head><body>"
            f"<div class='cover'><div class='k'>{kicker}</div><h0>{title}</h0><div class='s'>{subtitle}</div>"
            f"<div class='m'>Solution « FX Treasury &amp; Hedging Intelligence System » - Tanger Auto Parts, Dossier 4 - document généré le 13 décembre 2026.<br>"
            f"EMSI · 5AF · ALI SABRI, Mohamed Youssef et ABERCHAN YOUSSEF · 2026-2027</div></div>{body}</body></html>")


def crop(name, h=900):
    im = Image.open(CAP / f"app_{name}.png"); out = TMP / f"c_{name}.png"; im.crop((0, 0, im.width, min(h, im.height))).save(out); return out


def fig(path, cap):
    return f"<figure><img src='file:///{Path(path).as_posix()}'><figcaption>{cap}</figcaption></figure>"


def to_pdf(html, name):
    h = TMP / f"{name}.html"; h.write_text(html, encoding="utf-8")
    out = OUTD / f"{name}.pdf"
    subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={out}", "--virtual-time-budget=8000", h.as_uri()], check=True, timeout=180)
    print("écrit :", out, out.stat().st_size // 1024, "Ko")


# ---------------------------------------------------------------------------------------------------- 1. Guide utilisateur
def guide():
    pages = [("dashboard", "01 - Executive Dashboard", "Vue d'ensemble : indicateurs clés, stratégie recommandée, alertes et résumé financier généré automatiquement à partir des résultats du moteur."),
             ("market", "02 - Market Intelligence", "Cotations spot, spreads, cours croisés, taux, cours à terme, provenance de chaque donnée et comparaison avec le relevé réel Bank Al-Maghrib. Import CSV/Excel d'un fichier de marché."),
             ("currency", "03 - Currency Comparator", "Faut-il payer en USD (100 000) ou en EUR (92 000) ? Cours croisés, route complémentaire EUR + couverture à terme, analyse."),
             ("exposure", "04 - Cash Flow & Exposure", "Flux en devises, position par devise et par échéance, besoin de financement, registre des risques."),
             ("forward", "05 - Forward Pricing", "Cours à terme par la parité couverte (intérêts simples, ACT/360 par défaut) : formules, entrées, calculs acheteur / vendeur."),
             ("swap", "06 - FX Swap Simulator", "Les deux jambes du swap, flux en MAD et en USD ; coût nominal puis coût de financement ou d'opportunité."),
             ("financing", "07 - USD Financing Simulator", "Emprunt de 100 000 USD remboursé par l'encaissement client ; décomposition et sort des intérêts."),
             ("strategies", "08 - Strategy Comparison", "Cinq stratégies, coûts décomposés, matrice de conformité (contraintes testées avant les scores) et scores."),
             ("scenarios", "09 - Scenario Analysis", "Effet du cours USD/MAD futur sur chaque stratégie, seuils de rentabilité, chocs personnalisés, sensibilités."),
             ("risk", "10 - Risk Intelligence", "Registre et matrice des risques, expositions résiduelles, contrepartie, retard, stress tests, Monte Carlo facultatif (import possible d'une série historique)."),
             ("decision", "11 - Decision Support", "Recommandation du moteur de règles : contraintes, classement, avantages et limites, conditions bancaires à vérifier, plan d'action."),
             ("export", "12 - Export Center", "Excel de résultats, CSV, synthèse Markdown, graphiques HTML (ZIP), modèle Excel à formules, diagrammes SVG.")]
    b = "<h1>1. Objet</h1><p>Ce guide explique comment installer, lancer et utiliser l'application Dash qui compare les stratégies de paiement et de couverture de Tanger Auto Parts " \
        "(paiement fournisseur de 100 000 USD à J0, encaissement client de 100 000 USD à J+60). Il décrit uniquement des fonctions présentes dans l'application.</p>"
    b += ("<h1>2. Installation et lancement</h1><p>Prérequis : Python 3.11 et les paquets de <code>requirements.txt</code> (versions fixées).</p>"
          "<pre>cd 01_Application\npip install -r requirements.txt\npython app.py</pre>"
          "<p>L'application écoute en local sur <code>http://127.0.0.1:8050</code> (aucun accès réseau externe n'est nécessaire ; aucune donnée n'est envoyée à un service tiers). "
          "Pour arrêter : Ctrl + C dans le terminal. Les tests se lancent avec <code>python -m pytest -q</code>.</p>")
    b += ("<h1>3. Modes de données</h1><table><tr><th>Mode</th><th>Contenu</th><th>Quand l'utiliser</th></tr>"
          "<tr><td><b>Academic Case</b></td><td>Cotations et taux du Dossier 4 (non datés), spread proposé par la banque.</td><td>Reproduire les résultats du dossier (mode par défaut).</td></tr>"
          "<tr><td><b>Market Data</b></td><td>Cours de référence Bank Al-Maghrib du 11/12/2026 (relevé manuel du 13/12/2026) ; les cours sont des moyennes <u>non exécutables</u> ; "
          "bid/ask = moyen ± demi-spread hypothétique ; taux du dossier conservés.</td><td>Illustrer l'écart entre le cas académique et un niveau de marché daté.</td></tr></table>"
          "<div class='note'>Le mode marché ne remplace jamais silencieusement les données académiques : le bandeau supérieur indique en permanence le mode actif et sa provenance. "
          "Les cours de billets ne sont pas utilisés.</div>")
    b += ("<h1>4. Paramètres du modèle</h1><p>Le bouton « Paramètres » (en haut à droite) ouvre un tiroir qui s'applique à toutes les pages. Valeurs par défaut = Dossier 4. "
          "Champs : transaction (montants, durée en jours, base 360/365, retard d'encaissement, proportion couverte), cotations spot, taux annuels (en décimal), frais bancaires "
          "(commissions en points de base, garantie sur terme), limites (hypothèses du projet), pondérations du score. Deux options : plafond de liquidité bloquant, politique stricte « aucune exposition résiduelle » ; "
          "choix du financement de la stratégie A (trésorerie propre ou emprunt MAD). « Appliquer » recalcule, « Réinitialiser » revient au Dossier 4. Les erreurs de saisie (spread négatif, taux incohérent…) sont signalées par un message lisible.</p>")
    b += "<div class='note'>Les lignes de crédit, le plafond d'immobilisation, la tolérance d'exposition, les scores de simplicité, les pondérations et la volatilité sont des <b>hypothèses du projet</b>, pas des données du dossier : à valider avec la banque.</div>"
    b += "<h1 class='pb'>5. Les douze pages</h1><p>Chaque page présente des indicateurs, un ou plusieurs graphiques (exportables en SVG via l'icône appareil photo de Plotly) et une lecture financière. Les captures ci-dessous sont authentiques (mode académique, thème sombre) et recadrées sur le haut de page.</p>"
    for k, t, d in pages:
        b += f"<h2>{t}</h2><p>{d}</p>" + fig(crop(k, 780), f"Capture de l'application - {t}")
    b += ("<h1 class='pb'>6. Exports</h1><p>La page Export Center propose : Excel de résultats (valeurs), CSV des stratégies, des scénarios et de la simulation de Monte Carlo, synthèse financière Markdown, "
          "archive ZIP des graphiques HTML interactifs, et le modèle Excel à formules natives. Les diagrammes SVG vectoriels y sont aussi listés.</p>"
          "<h1>7. Classeur Excel</h1><p><code>04_Excel/FX_Treasury_Hedging_Model.xlsx</code> : 23 feuilles à formules natives. Les entrées se modifient uniquement dans la feuille <code>01_Parameters</code> (cellules jaunes) ; "
          "les autres feuilles sont protégées sans mot de passe. Les feuilles de validation et d'audit comparent les résultats aux valeurs de référence et aux valeurs de l'application.</p>"
          "<h1>8. Dépannage</h1><table><tr><th>Symptôme</th><th>Piste</th></tr>"
          "<tr><td>Message « Erreur de paramètres »</td><td>Corriger la valeur signalée (par exemple achat &gt; vente, taux non numérique) ou réinitialiser au Dossier 4.</td></tr>"
          "<tr><td>Aucune stratégie admissible</td><td>La politique est trop stricte (zéro exposition, plafond bloquant, lignes de crédit trop basses) : assouplir un paramètre.</td></tr>"
          "<tr><td>Chemin trop long sous Windows</td><td>Copier le dossier du projet près de la racine du disque (par exemple <code>C:\\TAP</code>).</td></tr></table>")
    to_pdf(page("Guide utilisateur", "DOCUMENTATION", "Installer, lancer et utiliser l'application", b), "Guide_Utilisateur")


# ---------------------------------------------------------------------------------------------------- 2. Documentation technique
def technique():
    b = ("<h1>1. Architecture</h1><p>Le moteur financier (<code>core/</code>) ne dépend pas de Dash : il est testé sans interface. Les services orchestrent les calculs, les pages ne font que présenter. "
         "Un classeur Excel à formules natives reproduit les calculs indépendamment de Python.</p>" + fig(PNG / "architecture.png", "Architecture logicielle") +
         "<table><tr><th>Dossier</th><th>Rôle</th></tr>"
         "<tr><td><code>config/</code></td><td>Paramètres par défaut du Dossier 4, hypothèses signalées, constantes.</td></tr>"
         "<tr><td><code>models/</code></td><td>Modèles Pydantic validés : transaction, marché, stratégie.</td></tr>"
         "<tr><td><code>core/</code></td><td>market_rates, fx_pricing (cours croisés et à terme), financing, cash_flow, hedging (stratégies A à E), scenario_engine, risk_engine, decision_engine.</td></tr>"
         "<tr><td><code>services/</code></td><td>calculation_service (<code>compute()</code>, point d'entrée unique, mis en cache), market_data_service, excel_export, reporting_service, génération du classeur Excel.</td></tr>"
         "<tr><td><code>components/</code>, <code>pages/</code>, <code>assets/</code></td><td>Interface : cartes, tableaux AG Grid, graphiques Plotly, barre latérale, douze pages, thème CSS.</td></tr>"
         "<tr><td><code>tools/</code></td><td>Scripts de génération : visuels, diagrammes, classeur Excel, rapport, présentation, documentation.</td></tr>"
         "<tr><td><code>tests/</code></td><td>Tests pytest (69).</td></tr></table>")
    b += fig(PNG / "sequence.png", "Diagramme de séquence d'un recalcul")
    b += ("<h1 class='pb'>2. Modèle de calcul</h1><h2>2.1 Cotations, cours croisé, cours à terme</h2>"
          "<p>Intérêts simples, <i>t</i> = jours ÷ base (ACT/360 par défaut, 365 configurable). Précision flottante complète en interne ; arrondi à l'affichage uniquement.</p>"
          "<pre>EUR/USD bid = EUR/MAD bid ÷ USD/MAD ask      EUR/USD ask = EUR/MAD ask ÷ USD/MAD bid\n"
          "F bid = S bid × (1 + i_MAD,placement × t) ÷ (1 + i_USD,emprunt × t)\n"
          "F ask = S ask × (1 + i_MAD,emprunt × t) ÷ (1 + i_USD,placement × t)</pre>"
          "<h2>2.2 Stratégies</h2><table><tr><th>Code</th><th>Stratégie</th><th>Origine</th><th>Composantes de coût à J+60</th></tr>"
          "<tr><td>A</td><td>Achat spot sans couverture</td><td>Dossier</td><td>nominal (USD × ask − USD reçus × bid futur) + opportunité (ou emprunt MAD selon option) + frais + retard</td></tr>"
          "<tr><td>B</td><td>Swap sur trésorerie propre</td><td>Dossier</td><td>nominal (USD × ask − USD reçus × F bid) + opportunité au taux de placement MAD</td></tr>"
          "<tr><td>C</td><td>Emprunt USD, intérêts non couverts</td><td>Dossier</td><td>intérêts USD × cours vendeur futur</td></tr>"
          "<tr><td>D</td><td>Emprunt USD + terme sur intérêts</td><td>Complémentaire</td><td>intérêts USD × F ask</td></tr>"
          "<tr><td>E</td><td>Swap financé par emprunt MAD</td><td>Complémentaire</td><td>nominal du swap + intérêts d'emprunt MAD</td></tr></table>"
          "<div class='note'>Contrôle automatique : le coût d'opportunité de la trésorerie propre et le coût d'un emprunt ne sont jamais additionnés sur le même montant (<code>check_no_double_counting</code>). "
          "Le coût du retard est approximé par le roll-over des intérêts : simplification assumée.</div>"
          "<p>Les coûts sont affines en cours futur acheteur (<code>coût = a + b × bid futur</code>, ask futur = bid + spread), ce qui donne directement les seuils de rentabilité.</p>"
          "<h2>2.3 Moteur de décision</h2><p>1) Contraintes obligatoires : fournisseur payé à J0, encaissement client neutralisé, limites de financement, exposition résiduelle ≤ tolérance, plafond de liquidité (souple par défaut, bloquant en option). "
          "2) Scores sur les seules stratégies admissibles : coût = coût min ÷ coût ; liquidité = 1 − liquidité ÷ décaissement ; risque = 1 − exposition ÷ tolérance ; simplicité = score fixe (A 90, B 75, C 80, D 60, E 55). "
          "3) Pondérations 30 / 35 / 25 / 10 (normalisées). Un score élevé ne peut jamais lever une contrainte violée (test dédié). "
          "4) Robustesse : 2 000 tirages de pondérations suivant une loi de Dirichlet.</p>"
          "<h2>2.4 Risque</h2><p>Scénarios et chocs de −15 % à +15 % ; tornado (une variable à la fois dans une plage éditable) ; Monte Carlo (mouvement brownien géométrique, 10 000 tirages, volatilité 6 % par défaut, estimable depuis une série importée) avec VaR 95 %, ES 95 % et probabilité de dépasser une cible.</p>")
    b += ("<h1 class='pb'>3. Classeur Excel</h1><p>23 feuilles (00_Home à 22_Data_Dictionary) ; formules natives via des noms définis ; entrées uniquement dans <code>01_Parameters</code>. "
          "Les formules de coût proviennent d'un générateur unique (<code>services/excel_expr.py</code>) qui alimente le détail, les scénarios, les chocs, le tornado et le Monte Carlo (1 000 tirages figés, graine 20261213). "
          "Construction en deux passes : les formules sont calculées par la bibliothèque <code>formulas</code>, puis les valeurs sont injectées en cache pour que le fichier affiche des résultats à l'ouverture.</p>"
          "<div class='note'>Limite : Microsoft Excel n'a pas pu être piloté dans l'environnement de génération (appel COM refusé). Le classeur a été vérifié par recalcul indépendant, pas par ouverture dans Excel ; "
          "Excel recalculera les formules à l'ouverture.</div>"
          "<h1>4. Pile technique</h1><table><tr><th>Composant</th><th>Version</th></tr>"
          "<tr><td>Python</td><td>3.11</td></tr><tr><td>Dash / dash-bootstrap-components / dash-ag-grid</td><td>4.5.2 / 2.0.4 / 35.3.0</td></tr><tr><td>Plotly</td><td>7.1.0</td></tr>"
          "<tr><td>pandas / NumPy / SciPy</td><td>3.1.0 / 2.4.6 / dernière</td></tr><tr><td>Pydantic</td><td>2.14</td></tr><tr><td>openpyxl / xlsxwriter / formulas</td><td>openpyxl ; 3.3.5 ; 1.3.4</td></tr>"
          "<tr><td>matplotlib (figures statiques)</td><td>3.11.2</td></tr><tr><td>pytest</td><td>9.1.1</td></tr></table>"
          "<h1>5. Choix et limites</h1><ul><li>Pas de simulation d'API : les données de marché proviennent d'un relevé manuel daté ou de fichiers importés.</li>"
          "<li>Graphiques interactifs en Plotly ; figures statiques (PNG/SVG) en matplotlib faute de moteur d'export Plotly installé.</li>"
          "<li>Sous Windows, un chemin de projet trop profond dépasse 260 caractères : travailler près de la racine d'un disque.</li>"
          "<li>Les hypothèses non issues du dossier sont listées dans le rapport (section 2) et modifiables dans les paramètres.</li></ul>")
    to_pdf(page("Documentation technique", "DOCUMENTATION", "Architecture, modèle de calcul, classeur Excel", b), "Documentation_Technique")


# ---------------------------------------------------------------------------------------------------- 3. Rapport de validation
def validation():
    bd = compute(); ctx, res, cc = bd.ctx, bd.results, bd.currency
    ref = [("Coût paiement USD (MAD)", 994000.00, cc["usd_cost_mad"], 2), ("Coût paiement EUR (MAD)", 997280.00, cc["eur_cost_mad"], 2), ("Économie du paiement USD (MAD)", 3280.00, cc["saving_usd_mad"], 2),
           ("EUR/USD croisé acheteur", 1.086519, ctx.cross.bid, 6), ("EUR/USD croisé vendeur", 1.094949, ctx.cross.ask, 6),
           ("USD/MAD terme acheteur", 9.867246, ctx.fwd_usd.bid, 6), ("USD/MAD terme vendeur", 9.923543, ctx.fwd_usd.ask, 6),
           ("Encaissement du swap (MAD)", 986724.57, 100000 * ctx.fwd_usd.bid, 2), ("Coût nominal du swap (MAD)", 7275.43, res["E"].nominal_cost_mad, 2),
           ("Intérêts de financement MAD (MAD)", 4970.00, res["E"].financing_cost_mad, 2), ("Swap financé par emprunt MAD (MAD)", 12245.43, res["E"].total_cost_mad, 2),
           ("Intérêts de l'emprunt USD (USD)", 750.00, res["C"].details["interest_usd"], 2), ("Emprunt USD + terme sur intérêts (MAD)", 7442.66, res["D"].total_cost_mad, 2)]
    rows = ""
    for n, r, v, d in ref:
        tol = 0.01 if d == 2 else 1e-6
        rows += f"<tr><td>{n}</td><td class='r'>{fr(r, d)}</td><td class='r'>{fr(v, d)}</td><td class='r'>{abs(v - r):.2e}</td><td>{'OK' if abs(v - r) <= tol else 'ÉCART'}</td></tr>"
    b = ("<h1>1. Périmètre et méthode</h1><p>Validation des calculs du Dossier 4 : recalcul indépendant des valeurs de référence, tests automatisés du moteur, cohérence Python - Excel, contrôle visuel de l'interface. "
         "Tolérances : 0,01 MAD pour les montants, 10<sup>-6</sup> pour les cours.</p>"
         "<h1>2. Valeurs de référence</h1><table><tr><th>Indicateur</th><th>Référence du dossier</th><th>Moteur Python</th><th>Écart absolu</th><th>Statut</th></tr>" + rows + "</table>"
         "<div class='ok'>Les écarts résiduels (&lt; 0,005) viennent de l'arrondi des valeurs du dossier à deux décimales : le moteur garde la pleine précision.</div>"
         "<h1>3. Tests automatisés (pytest)</h1><p>Exécution du 13 décembre 2026 : <b>69 tests réussis</b> (20 dans <code>test_reference_values.py</code>, 49 dans <code>test_robustness.py</code>), 0 échec. Un avertissement de dépréciation pandas (<code>ExcelFile.parse</code>) figure dans un test d'export, sans effet sur les résultats.</p>"
         "<table><tr><th>Famille</th><th>Ce qui est vérifié</th></tr>"
         "<tr><td>Référence</td><td>Recalcul indépendant de l'énoncé (devise, croisé, terme, swap, emprunt USD, emprunt + terme) ; concordance moteur et recalcul pour toutes les stratégies.</td></tr>"
         "<tr><td>Entrées invalides</td><td>Montants et durées invalides, devise ou paire non gérée, spreads négatifs, taux nuls / négatifs / incohérents, données manquantes, division par zéro, stratégie inconnue, rapport de paramètres.</td></tr>"
         "<tr><td>Mathématiques financières</td><td>Intérêts simples sans arrondi, taux nuls (terme = spot), résidu de parité couverte nul, base 360/365.</td></tr>"
         "<tr><td>Scénarios</td><td>A varie avec le cours, scénario central = défaut, bid et ask futurs séparés, propriété affine, seuils de rentabilité, tornado.</td></tr>"
         "<tr><td>Couverture partielle, retard, frais</td><td>Interpolation entre A et B, exclusion par la politique, hausse des coûts avec le retard, frais et garantie, absence de double comptage, taux négatifs.</td></tr>"
         "<tr><td>Décision</td><td>Cas de référence (D recommandée, A exclue), un score élevé ne lève pas une contrainte, politique zéro exposition, limites de crédit, plafond bloquant, aucune stratégie admissible, pondérations, robustesse.</td></tr>"
         "<tr><td>Risque et données</td><td>Positions de trésorerie, propriétés du Monte Carlo, estimation de volatilité, mesures de risque, fichier de marché réel et lacunes, mode marché, export Excel.</td></tr></table>"
         "<h1>4. Cohérence Python - Excel</h1><p>Le classeur (23 feuilles) a été recalculé par la bibliothèque indépendante <code>formulas</code> : 0 erreur de formule sur environ 12 640 valeurs calculées ; "
         "feuille de validation : 15 indicateurs de référence, statut global « VALIDÉ », écart Excel − Python nul ; feuille d'audit : 14 contrôles tous conformes ; décision identique (D recommandée, score 96,0 ; E deuxième ; A exclue).</p>"
         "<div class='note'><b>Non vérifié :</b> l'ouverture dans Microsoft Excel (l'automatisation COM d'Excel a été refusée dans l'environnement de génération). Les valeurs affichées à l'ouverture sont des valeurs en cache issues du recalcul indépendant ; Excel les recalculera.</div>"
         "<h1>5. Contrôle de l'interface</h1><p>Les douze pages s'affichent sans message d'erreur (test de fumée) ; des captures authentiques ont été prises en mode académique (dossier <code>07_Documentation/captures</code>). "
         "Deux défauts d'affichage constatés pendant les captures (graphiques écrasés, nombres non formatés dans les tableaux) ont été corrigés puis revérifiés visuellement.</p>"
         "<h1>6. Points non vérifiés ou à confirmer</h1><table><tr><th>Sujet</th><th>État</th></tr>"
         "<tr><td>Hypothèses du projet (lignes de crédit, plafond, tolérance, scores de simplicité, pondérations, volatilité 6 %)</td><td>Hypothèses pédagogiques, non issues du dossier.</td></tr>"
         "<tr><td>Données de marché réelles</td><td>Un seul relevé manuel de cours de référence BAM (11/12/2026), moyens et non exécutables ; pas d'historique.</td></tr>"
         "<tr><td>Réglementation de change marocaine</td><td>Principe vérifié sur la page « Instruments de couverture » de l'Office des changes (adossement à une opération sous-jacente, spéculation exclue) ; texte en vigueur de l'IGOC et effet de la zone franche non vérifiés.</td></tr>"
         "<tr><td>Conditions bancaires</td><td>Acceptation, marge et garanties d'un terme sur environ 750 USD non vérifiées ; aucune cotation réelle.</td></tr>"
         "<tr><td>Ouverture dans Microsoft Excel</td><td>Non réalisée (voir section 4).</td></tr></table>")
    to_pdf(page("Rapport de validation", "DOCUMENTATION", "Recalcul indépendant, tests, cohérence Python - Excel", b), "Rapport_Validation")


if __name__ == "__main__":
    guide(); technique(); validation()
