"""Classeur Excel à formules natives : FX_Treasury_Hedging_Model.xlsx (indépendant de l'application web).

Principes :
* aucune macro, aucune fonction « récente » non vérifiable (pas de XLOOKUP/LET) : SI, INDEX/EQUIV, SOMMEPROD…
  (les noms sont écrits en anglais dans le fichier, Excel les affiche dans la langue de l'utilisateur) ;
* toutes les entrées sont dans `01_Parameters` (cellules jaunes, plages nommées) ; le reste est calculé ;
* le coût de chaque stratégie est généré par `excel_expr` (même logique pour détail, scénarios, tornado, Monte Carlo) ;
* second passage : les valeurs en cache sont injectées pour que le fichier s'affiche correctement même dans un
  lecteur qui ne recalcule pas (Excel recalcule de toute façon à l'ouverture).
"""
from __future__ import annotations

import datetime as dt

import xlsxwriter
from xlsxwriter.utility import xl_cell_to_rowcol, xl_col_to_name, xl_rowcol_to_cell

from config.settings import ACADEMIC_QUOTES, ACADEMIC_RATES, STRATEGY_META
from services import excel_expr as ex

NAVY, BLUE, CYAN, GREEN, ORANGE, RED = "#0B1120", "#1F4E8C", "#0891B2", "#059669", "#D97706", "#DC2626"
SC = {"A": "#EF4444", "B": "#3B82F6", "C": "#F59E0B", "D": "#10B981", "E": "#06B6D4"}
CODES = ex.CODES
COLS = {c: chr(ord("C") + i) for i, c in enumerate(CODES)}   # colonnes C..G des tableaux par stratégie
SHEETS = [
    ("00_Home", "Accueil, navigation, statut global"),
    ("01_Parameters", "Toutes les hypothèses saisissables (cellules jaunes, plages nommées)"),
    ("02_Market_Data", "Cotations académiques, relevé BAM daté, mode Académique / Marché / Manuel"),
    ("03_Cross_Rates", "Cours croisés EUR/USD (bid/ask) et comparaison avec le rapport implicite"),
    ("04_Forward_Pricing", "Cours à terme USD/MAD et EUR/MAD, points, report/déport, courbe"),
    ("05_Cash_Flow", "Flux, positions par échéance, besoin de financement, valeur temps"),
    ("06_Currency_Choice", "Payer en USD ou en EUR : coût, économie, seuils, heatmap de décision"),
    ("07_Swap", "Swap de change : jambes spot/terme, coût nominal, financement propre ou par emprunt"),
    ("08_Financing", "Emprunt USD, intérêts, exposition résiduelle, terme sur intérêts"),
    ("09_Strategies", "Détail du coût des stratégies A à E (composantes, liquidité, exposition)"),
    ("10_Comparison", "Tableau comparatif et classement par coût"),
    ("11_Scenarios", "Coûts par scénario de cours futur, sélecteur, meilleure stratégie"),
    ("12_Sensitivity", "Chocs relatifs, coefficients affines, points morts, courbes de payoff"),
    ("13_Tornado", "Sensibilité à une variable à la fois (stratégie au choix)"),
    ("14_Monte_Carlo", "Simulation (tirages normaux figés), VaR, ES, histogramme"),
    ("15_Risk", "Registre des risques, matrice probabilité × impact"),
    ("16_Decision", "Contraintes obligatoires, scores multicritères, classement"),
    ("17_Recommendation", "Recommandation rédigée par formules, conditions bancaires, plan d'action"),
    ("18_Dashboard", "Tableau de bord : indicateurs et graphiques liés"),
    ("19_Validation", "Valeurs de référence du dossier et écart Excel / Python"),
    ("20_Audit", "Contrôles de cohérence automatiques"),
    ("21_Documentation", "Méthode, formules, hypothèses, limites, points non vérifiés"),
    ("22_Data_Dictionary", "Dictionnaire des plages nommées (généré)"),
]


class XL:
    def __init__(self, path: str, cache: dict | None = None):
        self.wb = xlsxwriter.Workbook(path)
        self.cache = cache or {}
        self.names: list[tuple[str, str, str, str, str]] = []
        self.sheets: dict[str, xlsxwriter.worksheet.Worksheet] = {}
        self.wb.set_properties({"title": "FX Treasury & Hedging Intelligence System - Modèle Excel",
                                "subject": "Trésorerie internationale et risque de change - Tanger Auto Parts",
                                "author": "", "comments": "Modèle à formules natives ; voir 21_Documentation."})
        self.wb.set_calc_mode("auto")
        self._formats()

    # ---------------------------------------------------------------- formats
    def _f(self, **kw):
        base = {"font_name": "Calibri", "font_size": 10, "valign": "vcenter"}
        base.update(kw)
        return self.wb.add_format(base)

    def _formats(self):
        b = {"border": 1, "border_color": "#CBD5E1"}
        nf = {"mad": "#,##0.00", "int": "#,##0", "r4": "0.0000", "r6": "0.000000", "pct": "0.00%", "pct4": "0.0000%"}
        self.fm = {
            "title": self._f(bold=True, font_size=18, font_color=NAVY),
            "sub": self._f(italic=True, font_color="#64748B"),
            "h": self._f(bold=True, font_color="white", bg_color=BLUE, align="center", text_wrap=True, **b),
            "hl": self._f(bold=True, font_color="white", bg_color=BLUE, align="left", text_wrap=True, **b),
            "sec": self._f(bold=True, font_color=NAVY, bg_color="#E0ECF8", **b),
            "lab": self._f(**b), "labw": self._f(text_wrap=True, valign="top", **b),
            "labb": self._f(bold=True, **b),
            "txt": self._f(**b), "txtw": self._f(text_wrap=True, valign="top", **b),
            "note": self._f(italic=True, font_color="#64748B", text_wrap=True, valign="top"),
            "warn": self._f(bold=True, font_color=RED, text_wrap=True),
            "link": self._f(font_color="#0563C1", underline=1, **b),
            "ctr": self._f(align="center", **b),
        }
        for k, v in nf.items():
            self.fm["n_" + k] = self._f(num_format=v, **b)
            self.fm["k_" + k] = self._f(num_format=v, bold=True, bg_color="#DCFCE7", **b)          # résultat clé
            self.fm["i_" + k] = self._f(num_format=v, bg_color="#FFF9C4", font_color="#0000FF", locked=False, **b)  # entrée
        self.fm["i_txt"] = self._f(bg_color="#FFF9C4", font_color="#0000FF", locked=False, **b)
        self.fm["i_txtw"] = self._f(bg_color="#FFF9C4", font_color="#0000FF", locked=False, text_wrap=True, valign="top", **b)
        self.fm["k_txt"] = self._f(bold=True, bg_color="#DCFCE7", text_wrap=True, valign="top", **b)
        self.fm["ok"] = self._f(bg_color="#C6F6D5", font_color="#065F46", bold=True)
        self.fm["bad"] = self._f(bg_color="#FED7D7", font_color="#991B1B", bold=True)
        self.fm["amb"] = self._f(bg_color="#FEF3C7", font_color="#92400E", bold=True)
        self.fm["date"] = self._f(num_format="dd/mm/yyyy", **b)
        self.fm["i_date"] = self._f(num_format="dd/mm/yyyy", bg_color="#FFF9C4", font_color="#0000FF", locked=False, **b)

    # ---------------------------------------------------------------- feuilles
    def new(self, name: str, title: str, subtitle: str = "", widths: dict | None = None, color: str = BLUE):
        ws = self.wb.add_worksheet(name)
        ws.hide_gridlines(2)
        ws.set_tab_color(color)
        ws.set_column("A:A", 2)
        for col, w in (widths or {}).items():
            ws.set_column(f"{col}:{col}", w)
        ws.write("B1", title, self.fm["title"])
        ws.set_row(0, 28)
        if subtitle:
            ws.write("B2", subtitle, self.fm["sub"])
        self.sheets[name] = ws
        return ws

    def put(self, ws, cell, value, fmt="txt"):
        if value is None:
            ws.write_blank(cell, None, self.fm[fmt])
        else:
            ws.write(cell, value, self.fm[fmt])

    def F(self, ws, cell, formula, fmt="n_mad"):
        v = self.cache.get((ws.get_name(), cell), 0)
        ws.write_formula(cell, "=" + formula, self.fm[fmt], v)

    def nm(self, name, ws, cell, desc="", kind="calc"):
        r, c = xl_cell_to_rowcol(cell)
        self.wb.define_name(name, f"='{ws.get_name()}'!{xl_rowcol_to_cell(r, c, True, True)}")
        self.names.append((name, ws.get_name(), cell, desc, kind))

    def rng(self, ws, c1, c2):
        return f"='{ws.get_name()}'!{xl_rowcol_to_cell(*xl_cell_to_rowcol(c1), True, True)}:{xl_rowcol_to_cell(*xl_cell_to_rowcol(c2), True, True)}"

    def ref(self, sheet, cell):
        return f"'{sheet}'!{xl_rowcol_to_cell(*xl_cell_to_rowcol(cell), True, True)}"

    def cf_status(self, ws, rng, ok_text="OK", bad_text="ÉCART"):
        ws.conditional_format(rng, {"type": "cell", "criteria": "==", "value": f'"{ok_text}"', "format": self.fm["ok"]})
        ws.conditional_format(rng, {"type": "cell", "criteria": "==", "value": f'"{bad_text}"', "format": self.fm["bad"]})


# =============================================================================
# 00 - 10
# =============================================================================
def sheet_00(x: XL):
    ws = x.new("00_Home", "FX Treasury & Hedging Intelligence System", "Modèle Excel à formules natives - Tanger Auto Parts (Dossier 4 : marché des changes)",
               {"B": 26, "C": 62, "D": 30}, NAVY)
    ws.write("B4", "Mode de données actif", x.fm["labb"]); x.F(ws, "C4", "Mode_Donnees", "labb")
    ws.write("B5", "Validation (feuille 19)", x.fm["labb"]); x.F(ws, "C5", "Statut_Validation", "labb")
    ws.write("B6", "Contrôles d'audit (feuille 20)", x.fm["labb"]); x.F(ws, "C6", "Statut_Audit", "labb")
    ws.write("B7", "Stratégie recommandée", x.fm["labb"]); x.F(ws, "C7", "Reco_Libelle", "labb")
    for r in ("C5", "C6"):
        x.cf_status(ws, r, "VALIDÉ" if r == "C5" else "COHÉRENT", "ÉCART" if r == "C5" else "INCOHÉRENT")
    ws.write("B9", "Navigation", x.fm["hl"]); ws.write("C9", "Contenu", x.fm["hl"]); ws.write("D9", "Type", x.fm["hl"])
    kinds = {"00": "Accueil", "01": "Entrées", "21": "Texte", "22": "Généré"}
    for i, (n, d) in enumerate(SHEETS):
        r = 10 + i
        ws.write_url(f"B{r}", f"internal:'{n}'!A1", x.fm["link"], n)
        ws.write(f"C{r}", d, x.fm["txt"])
        ws.write(f"D{r}", kinds.get(n[:2], "Calcul" if int(n[:2]) < 18 else "Synthèse / contrôle"), x.fm["txt"])
    r = 10 + len(SHEETS) + 1
    ws.write(f"B{r}", "Légende", x.fm["hl"]); ws.write(f"C{r}", "", x.fm["hl"]); ws.write(f"D{r}", "", x.fm["hl"])
    ws.write(f"B{r+1}", "Cellule jaune", x.fm["i_txt"]); ws.write(f"C{r+1}", "Entrée modifiable (seules ces cellules sont déverrouillées)", x.fm["txt"])
    ws.write(f"B{r+2}", "Cellule verte", x.fm["k_txt"]); ws.write(f"C{r+2}", "Résultat clé calculé", x.fm["txt"])
    ws.write(f"B{r+3}", "Cellule blanche", x.fm["txt"]); ws.write(f"C{r+3}", "Calcul intermédiaire (formule)", x.fm["txt"])
    notes = ("Ce classeur est indépendant de l'application Dash : il contient ses propres formules et peut être utilisé seul. "
             "Les feuilles sont protégées sans mot de passe (Révision > Ôter la protection) pour éviter les écrasements accidentels de formules. "
             "Données académiques = données du dossier ; données de marché = relevé manuel BAM daté (cours de référence moyens, non exécutables). "
             "Aucune donnée n'est actualisée automatiquement ; aucune connexion externe n'est utilisée.")
    ws.merge_range(f"B{r+5}:D{r+9}", notes, x.fm["note"])


PARAMS = [
    ("sec", "Mode de données"),
    ("Mode_Donnees", "Mode de données", "Académique", "", "Académique = données du dossier ; Marché = cours de référence BAM + spread hypothétique ; Manuel = cotations saisies (feuille 02)", "txt",
     {"validate": "list", "source": ["Académique", "Marché", "Manuel"]}),
    ("sec", "Transaction (Dossier 4)"),
    ("Pay_USD", "Paiement fournisseur à J0", 100000, "USD", "Énoncé : 100 000 USD à payer immédiatement", "mad", {"validate": "decimal", "criteria": ">", "value": 0}),
    ("Recv_USD", "Encaissement client à J+période", 100000, "USD", "Énoncé : 100 000 USD à recevoir à J+60", "mad", {"validate": "decimal", "criteria": ">", "value": 0}),
    ("Alt_EUR", "Alternative fournisseur en EUR", 92000, "EUR", "Énoncé : paiement immédiat de 92 000 EUR", "mad", {"validate": "decimal", "criteria": ">", "value": 0}),
    ("Jours", "Durée du financement", 60, "jours", "Entier de 1 à 1 095", "int", {"validate": "integer", "criteria": "between", "minimum": 1, "maximum": 1095}),
    ("Base", "Base de calcul des intérêts", 360, "jours", "360 (ACT/360, convention du dossier) ou 365", "int", {"validate": "list", "source": [360, 365]}),
    ("Retard", "Retard d'encaissement client", 0, "jours", "0 dans le dossier ; stress optionnel (roll-over)", "int", {"validate": "integer", "criteria": "between", "minimum": 0, "maximum": 365}),
    ("Couverture", "Proportion couverte (swap / intérêts)", 1, "ratio", "1 = couverture totale ; entre 0 et 1", "r4", {"validate": "decimal", "criteria": "between", "minimum": 0, "maximum": 1}),
    ("Fin_A", "Financement de la stratégie A", "Trésorerie propre", "", "Trésorerie propre (coût d'opportunité) ou Emprunt MAD (coût d'emprunt) : jamais les deux", "txt",
     {"validate": "list", "source": ["Trésorerie propre", "Emprunt MAD"]}),
    ("sec", "Taux d'intérêt annuels simples (placement = acheteur / emprunt = vendeur)"),
    ("MAD_Dep", "MAD - taux de placement", ACADEMIC_RATES["MAD"][0], "taux annuel", "Énoncé : 2,50 %", "pct", {"validate": "decimal", "criteria": "between", "minimum": -0.05, "maximum": 1}),
    ("MAD_Bor", "MAD - taux d'emprunt", ACADEMIC_RATES["MAD"][1], "taux annuel", "Énoncé : 3,00 %", "pct", {"validate": "decimal", "criteria": "between", "minimum": -0.05, "maximum": 1}),
    ("EUR_Dep", "EUR - taux de placement", ACADEMIC_RATES["EUR"][0], "taux annuel", "Énoncé : 1,80 %", "pct", {"validate": "decimal", "criteria": "between", "minimum": -0.05, "maximum": 1}),
    ("EUR_Bor", "EUR - taux d'emprunt", ACADEMIC_RATES["EUR"][1], "taux annuel", "Énoncé : 2,20 %", "pct", {"validate": "decimal", "criteria": "between", "minimum": -0.05, "maximum": 1}),
    ("USD_Dep", "USD - taux de placement", ACADEMIC_RATES["USD"][0], "taux annuel", "Énoncé : 4,00 %", "pct", {"validate": "decimal", "criteria": "between", "minimum": -0.05, "maximum": 1}),
    ("USD_Bor", "USD - taux d'emprunt", ACADEMIC_RATES["USD"][1], "taux annuel", "Énoncé : 4,50 %", "pct", {"validate": "decimal", "criteria": "between", "minimum": -0.05, "maximum": 1}),
    ("sec", "Mode Marché : spread hypothétique appliqué aux cours de référence moyens (HYPOTHÈSE)"),
    ("Spr_USD_Mkt", "Spread USD/MAD hypothétique", round(ACADEMIC_QUOTES["USD/MAD"][1] - ACADEMIC_QUOTES["USD/MAD"][0], 6), "MAD", "Par défaut : spread du dossier (0,04). Un cours de référence n'est pas une cotation exécutable.", "r4", {"validate": "decimal", "criteria": ">=", "value": 0}),
    ("Spr_EUR_Mkt", "Spread EUR/MAD hypothétique", round(ACADEMIC_QUOTES["EUR/MAD"][1] - ACADEMIC_QUOTES["EUR/MAD"][0], 6), "MAD", "Par défaut : spread du dossier (0,04)", "r4", {"validate": "decimal", "criteria": ">=", "value": 0}),
    ("sec", "Cours futur et ajustements"),
    ("Fut_Bid_In", "Cours USD/MAD acheteur futur (vide = spot acheteur)", None, "MAD", "Vide : scénario central (le cours reste inchangé). Les scénarios sont en feuille 11.", "r4", {"validate": "decimal", "criteria": ">", "value": 0, "ignore_blank": True}),
    ("Fut_Spr_In", "Spread futur (vide = spread du spot)", None, "MAD", "Vide : spread du spot", "r4", {"validate": "decimal", "criteria": ">=", "value": 0, "ignore_blank": True}),
    ("Decal_Terme", "Décalage des points de terme (sensibilité)", 0, "MAD", "0 = cours à terme théoriques ; ± pour tester un autre cours à terme", "r4", {"validate": "decimal", "criteria": "between", "minimum": -2, "maximum": 2}),
    ("Disc_In", "Taux d'actualisation (vide = taux d'emprunt MAD)", None, "taux annuel", "Sert uniquement au coût actualisé", "pct", {"validate": "decimal", "criteria": "between", "minimum": -0.05, "maximum": 1, "ignore_blank": True}),
    ("sec", "Frais bancaires (points de base du notionnel MAD) - 0 par défaut : le dossier n'en fournit pas"),
    ("Fee_Spot", "Commission change comptant", 0, "pb", "", "r4", {"validate": "decimal", "criteria": ">=", "value": 0}),
    ("Fee_Fwd", "Commission change à terme", 0, "pb", "", "r4", {"validate": "decimal", "criteria": ">=", "value": 0}),
    ("Fee_Swap", "Commission swap", 0, "pb", "", "r4", {"validate": "decimal", "criteria": ">=", "value": 0}),
    ("Fee_USDLoan", "Commission prêt USD", 0, "pb", "", "r4", {"validate": "decimal", "criteria": ">=", "value": 0}),
    ("Fee_MADLoan", "Commission prêt MAD", 0, "pb", "", "r4", {"validate": "decimal", "criteria": ">=", "value": 0}),
    ("Garantie_pct", "Garantie / marge sur le notionnel à terme", 0, "%", "Immobilise de la liquidité (compte dans la contrainte de liquidité)", "r4", {"validate": "decimal", "criteria": ">=", "value": 0}),
    ("sec", "Limites et politique de couverture (HYPOTHÈSES : non fournies par le dossier)"),
    ("Ligne_MAD", "Ligne de crédit MAD disponible", 1500000, "MAD", "Hypothèse pédagogique", "mad", {"validate": "decimal", "criteria": ">=", "value": 0}),
    ("Ligne_USD", "Ligne de crédit USD disponible", 150000, "USD", "Hypothèse pédagogique", "mad", {"validate": "decimal", "criteria": ">=", "value": 0}),
    ("Plafond_Liq", "Plafond d'immobilisation de trésorerie MAD", 100000, "MAD", "Hypothèse : la direction veut éviter d'immobiliser ≈ 1 M MAD", "mad", {"validate": "decimal", "criteria": ">=", "value": 0}),
    ("Liq_Bloquant", "Plafond de liquidité bloquant ?", "Non", "", "Non : simple alerte (par défaut) ; Oui : exclut la stratégie", "txt", {"validate": "list", "source": ["Oui", "Non"]}),
    ("Tol_pct", "Tolérance d'exposition résiduelle", 1, "% du notionnel", "Hypothèse : 1 % de 100 000 USD = 1 000 USD", "r4", {"validate": "decimal", "criteria": ">=", "value": 0}),
    ("Zero_Strict", "Exposition résiduelle strictement nulle ?", "Non", "", "Oui : aucune exposition tolérée", "txt", {"validate": "list", "source": ["Oui", "Non"]}),
    ("sec", "Pondérations du score multicritère (normalisées automatiquement) et simplicité opérationnelle (0-100)"),
    ("W_Cout", "Poids coût", 0.30, "", "", "r4", {"validate": "decimal", "criteria": ">=", "value": 0}),
    ("W_Liq", "Poids liquidité", 0.35, "", "", "r4", {"validate": "decimal", "criteria": ">=", "value": 0}),
    ("W_Risque", "Poids risque résiduel", 0.25, "", "", "r4", {"validate": "decimal", "criteria": ">=", "value": 0}),
    ("W_Simpl", "Poids simplicité", 0.10, "", "", "r4", {"validate": "decimal", "criteria": ">=", "value": 0}),
    ("Simp_A", "Simplicité A (jugement)", 90, "0-100", "Jugement subjectif, modifiable", "int", {"validate": "decimal", "criteria": "between", "minimum": 0, "maximum": 100}),
    ("Simp_B", "Simplicité B (jugement)", 75, "0-100", "", "int", {"validate": "decimal", "criteria": "between", "minimum": 0, "maximum": 100}),
    ("Simp_C", "Simplicité C (jugement)", 80, "0-100", "", "int", {"validate": "decimal", "criteria": "between", "minimum": 0, "maximum": 100}),
    ("Simp_D", "Simplicité D (jugement)", 60, "0-100", "Produit non standard (montant faible)", "int", {"validate": "decimal", "criteria": "between", "minimum": 0, "maximum": 100}),
    ("Simp_E", "Simplicité E (jugement)", 55, "0-100", "", "int", {"validate": "decimal", "criteria": "between", "minimum": 0, "maximum": 100}),
    ("sec", "Simulation (feuille 14)"),
    ("Vol_Ann", "Volatilité annuelle USD/MAD", 0.06, "annuelle", "HYPOTHÈSE pédagogique (aucune série historique intégrée)", "pct", {"validate": "decimal", "criteria": "between", "minimum": 0, "maximum": 2}),
    ("Cible_Cout", "Coût cible (probabilité de dépassement)", 10000, "MAD", "Seuil de tolérance de la direction (hypothèse)", "mad", {"validate": "decimal", "criteria": ">=", "value": 0}),
]


def sheet_01(x: XL):
    ws = x.new("01_Parameters", "Paramètres et hypothèses", "Seules les cellules jaunes sont modifiables. Chaque paramètre est une plage nommée utilisée par toutes les feuilles.",
               {"B": 50, "C": 20, "D": 16, "E": 90})
    for j, h in enumerate(("Paramètre", "Valeur", "Unité", "Source / remarque")):
        ws.write(3, 1 + j, h, x.fm["hl"])
    r = 5
    for item in PARAMS:
        if item[0] == "sec":
            ws.merge_range(f"B{r}:E{r}", item[1], x.fm["sec"]); r += 1; continue
        name, label, val, unit, note, fmt, val_rule = item
        ws.write(f"B{r}", label, x.fm["lab"])
        fm = "i_" + ("txt" if fmt == "txt" else fmt)
        x.put(ws, f"C{r}", val, fm)
        ws.write(f"D{r}", unit, x.fm["lab"]); ws.write(f"E{r}", note, x.fm["labw"])
        rule = dict(val_rule); rule.setdefault("input_title", label[:32]); rule.setdefault("input_message", note[:250] or label)
        rule.setdefault("error_title", "Valeur invalide"); rule.setdefault("error_message", "Valeur hors du domaine autorisé.")
        ws.data_validation(f"C{r}", rule)
        x.nm(name, ws, f"C{r}", label + (f" ({unit})" if unit else ""), "entrée")
        r += 1
    ws.merge_range(f"B{r+1}:E{r+1}", "Valeurs dérivées (calculées)", x.fm["sec"])
    r += 2
    derived = [
        ("T_Fwd", "Fraction d'année (Jours / Base)", "Jours/Base", "r6"),
        ("Fut_Bid", "Cours USD/MAD acheteur futur retenu", "IF(ISNUMBER(Fut_Bid_In),Fut_Bid_In,USD_Bid)", "r6"),
        ("Fut_Spr", "Spread futur retenu", "IF(ISNUMBER(Fut_Spr_In),Fut_Spr_In,USD_Ask-USD_Bid)", "r6"),
        ("Fut_Ask", "Cours USD/MAD vendeur futur retenu", "Fut_Bid+Fut_Spr", "r6"),
        ("Disc_Rate", "Taux d'actualisation retenu", "IF(ISNUMBER(Disc_In),Disc_In,MAD_Bor)", "pct"),
        ("Tol_USD", "Tolérance d'exposition résiduelle (USD)", 'IF(Zero_Strict="Oui",0,Tol_pct/100*Pay_USD)', "mad"),
        ("W_Somme", "Somme des pondérations", "W_Cout+W_Liq+W_Risque+W_Simpl", "r4"),
    ]
    for name, label, f, fmt in derived:
        ws.write(f"B{r}", label, x.fm["lab"]); x.F(ws, f"C{r}", f, "n_" + fmt)
        ws.write(f"E{r}", f, x.fm["labw"]); x.nm(name, ws, f"C{r}", label, "dérivé"); r += 1
    ws.freeze_panes(4, 0)


def sheet_02(x: XL):
    ws = x.new("02_Market_Data", "Données de marché", "Distinction nette : cotations académiques (dossier) ≠ cours de référence BAM (moyens, non exécutables) ≠ cours des billets (non utilisés).",
               {"B": 34, "C": 16, "D": 16, "E": 14, "F": 44, "G": 46})
    ws.merge_range("B4:G4", "1. Cotations académiques du dossier (bid/ask exécutables)", x.fm["sec"])
    for j, h in enumerate(("Paire", "Acheteur (bid)", "Vendeur (ask)", "Spread", "Source", "Nature")):
        ws.write(4, 1 + j, h, x.fm["hl"])
    for i, (pair, key) in enumerate((("USD/MAD", "USD"), ("EUR/MAD", "EUR"))):
        r = 6 + i
        b, a = ACADEMIC_QUOTES[pair]
        ws.write(f"B{r}", pair, x.fm["lab"])
        ws.write(f"C{r}", b, x.fm["i_r4"]); ws.write(f"D{r}", a, x.fm["i_r4"])
        x.F(ws, f"E{r}", f"D{r}-C{r}", "n_r4")
        ws.write(f"F{r}", "Énoncé - Dossier 4 (données communes)", x.fm["lab"]); ws.write(f"G{r}", "Cotation académique - non issue du marché réel", x.fm["lab"])
        x.nm(f"Acad_{key}_Bid", ws, f"C{r}", f"{pair} acheteur académique", "entrée"); x.nm(f"Acad_{key}_Ask", ws, f"D{r}", f"{pair} vendeur académique", "entrée")
    ws.merge_range("B9:G9", "2. Saisie manuelle (mode « Manuel »)", x.fm["sec"])
    for i, (pair, key) in enumerate((("USD/MAD", "USD"), ("EUR/MAD", "EUR"))):
        r = 10 + i
        b, a = ACADEMIC_QUOTES[pair]
        ws.write(f"B{r}", pair + " (saisie)", x.fm["lab"])
        ws.write(f"C{r}", b, x.fm["i_r4"]); ws.write(f"D{r}", a, x.fm["i_r4"])
        x.F(ws, f"E{r}", f"D{r}-C{r}", "n_r4")
        ws.write(f"F{r}", "Cotations bancaires saisies par l'utilisateur", x.fm["lab"])
        ws.data_validation(f"C{r}:D{r}", {"validate": "decimal", "criteria": ">", "value": 0, "error_message": "Cours strictement positif."})
        x.nm(f"Man_{key}_Bid", ws, f"C{r}", f"{pair} acheteur saisi", "entrée"); x.nm(f"Man_{key}_Ask", ws, f"D{r}", f"{pair} vendeur saisi", "entrée")
    ws.merge_range("B13:G13", "3. Cours de référence Bank Al-Maghrib (relevé manuel daté - moyens, NON exécutables)", x.fm["sec"])
    for j, h in enumerate(("Date de valeur", "USD (MAD pour 1 USD)", "EUR (MAD pour 1 EUR)", "", "Source", "Consultation")):
        ws.write(13, 1 + j, h, x.fm["hl"])
    rows = [(dt.date(2026, 12, 11), 10.1760, 11.0153), (dt.date(2026, 12, 10), 10.1530, 11.0063)]
    for i, (d, u, e) in enumerate(rows):
        r = 15 + i
        ws.write_datetime(f"B{r}", dt.datetime(d.year, d.month, d.day), x.fm["i_date"])
        ws.write(f"C{r}", u, x.fm["i_r4"]); ws.write(f"D{r}", e, x.fm["i_r4"])
        ws.write(f"F{r}", "Bank Al-Maghrib - Cours de référence (www.bkam.ma)", x.fm["lab"])
        ws.write(f"G{r}", "Relevé manuel du 13/12/2026 à 11:32 (heure du poste, UTC+0)", x.fm["lab"])
    x.nm("BAM_USD_Mid", ws, "C15", "Cours de référence BAM USD/MAD (dernier relevé)", "entrée"); x.nm("BAM_EUR_Mid", ws, "D15", "Cours de référence BAM EUR/MAD (dernier relevé)", "entrée")
    ws.merge_range("B17:G17", "Ces valeurs sont des COURS MOYENS de référence : ils servent de point de départ du mode « Marché » avec un spread hypothétique (feuille 01). "
                              "Ils ne sont pas des cotations exécutables par une banque.", x.fm["note"])
    ws.set_row(16, 30)
    ws.merge_range("B19:G19", "4. Cotations actives (selon le mode choisi en feuille 01)", x.fm["sec"])
    for j, h in enumerate(("Paire", "Acheteur (bid)", "Vendeur (ask)", "Spread", "Source retenue", "")):
        ws.write(19, 1 + j, h, x.fm["hl"])
    for i, (pair, key) in enumerate((("USD/MAD", "USD"), ("EUR/MAD", "EUR"))):
        r = 21 + i
        ws.write(f"B{r}", pair, x.fm["labb"])
        x.F(ws, f"C{r}", f'IF(Mode_Donnees="Académique",Acad_{key}_Bid,IF(Mode_Donnees="Marché",BAM_{key}_Mid-Spr_{key}_Mkt/2,Man_{key}_Bid))', "k_r4")
        x.F(ws, f"D{r}", f'IF(Mode_Donnees="Académique",Acad_{key}_Ask,IF(Mode_Donnees="Marché",BAM_{key}_Mid+Spr_{key}_Mkt/2,Man_{key}_Ask))', "k_r4")
        x.F(ws, f"E{r}", f"D{r}-C{r}", "n_r4")
        x.F(ws, f"F{r}", 'IF(Mode_Donnees="Académique","Dossier (académique)",IF(Mode_Donnees="Marché","BAM moyen ± ½ spread hypothétique","Saisie manuelle"))', "lab")
        x.nm(f"{key}_Bid", ws, f"C{r}", f"{pair} acheteur actif", "calcul"); x.nm(f"{key}_Ask", ws, f"D{r}", f"{pair} vendeur actif", "calcul")
    ws.merge_range("B24:G24", "5. Écart entre le dossier et le dernier cours de référence BAM", x.fm["sec"])
    for j, h in enumerate(("Paire", "Mid dossier", "Référence BAM", "Écart relatif")):
        ws.write(24, 1 + j, h, x.fm["hl"])
    for i, (pair, key) in enumerate((("USD/MAD", "USD"), ("EUR/MAD", "EUR"))):
        r = 26 + i
        ws.write(f"B{r}", pair, x.fm["lab"])
        x.F(ws, f"C{r}", f"(Acad_{key}_Bid+Acad_{key}_Ask)/2", "n_r4"); x.F(ws, f"D{r}", f"BAM_{key}_Mid", "n_r4"); x.F(ws, f"E{r}", f"D{r}/C{r}-1", "n_pct")
    ws.merge_range("B29:G29", "Les cours de billets de banque (change manuel) sont distincts des cours scripturaux et ne sont pas utilisés. "
                              "Les taux d'intérêt du mode Marché restent les taux pédagogiques du dossier (taux de marché non relevés).", x.fm["note"])
    ws.set_row(28, 30)


def sheet_03(x: XL):
    ws = x.new("03_Cross_Rates", "Cours croisés EUR/USD", "Cross bid = EUR/MAD acheteur ÷ USD/MAD vendeur ; cross ask = EUR/MAD vendeur ÷ USD/MAD acheteur.",
               {"B": 46, "C": 18, "D": 18, "E": 18, "F": 50})
    for j, h in enumerate(("Grandeur", "Acheteur (bid)", "Vendeur (ask)", "Milieu")):
        ws.write(3, 1 + j, h, x.fm["hl"])
    ws.write("B5", "EUR/USD croisé (comptant)", x.fm["labb"])
    x.F(ws, "C5", "EUR_Bid/USD_Ask", "k_r6"); x.F(ws, "D5", "EUR_Ask/USD_Bid", "k_r6"); x.F(ws, "E5", "(C5+D5)/2", "n_r6")
    x.nm("Cross_Bid", ws, "C5", "EUR/USD croisé acheteur"); x.nm("Cross_Ask", ws, "D5", "EUR/USD croisé vendeur")
    ws.write("B6", "USD/EUR croisé (inverse)", x.fm["lab"]); x.F(ws, "C6", "1/D5", "n_r6"); x.F(ws, "D6", "1/C5", "n_r6"); x.F(ws, "E6", "(C6+D6)/2", "n_r6")
    ws.write("B7", "Spread du croisé", x.fm["lab"]); x.F(ws, "D7", "D5-C5", "n_r6"); x.F(ws, "E7", "D7/E5", "n_pct")
    ws.write("B9", "EUR/USD croisé à terme", x.fm["labb"])
    x.F(ws, "C9", "Fwd_EUR_Bid/Fwd_USD_Ask", "n_r6"); x.F(ws, "D9", "Fwd_EUR_Ask/Fwd_USD_Bid", "n_r6"); x.F(ws, "E9", "(C9+D9)/2", "n_r6")
    ws.write("B11", "Rapport implicite du dossier (USD payés ÷ EUR alternatifs)", x.fm["lab"]); x.F(ws, "C11", "Pay_USD/Alt_EUR", "n_r6")
    ws.write("B12", "Position du rapport implicite", x.fm["lab"])
    x.F(ws, "C12", 'IF(C11<C5,"sous le cross acheteur",IF(C11>D5,"au-dessus du cross vendeur","dans la fourchette du cross"))', "txt")
    ws.merge_range("B14:F15", "Lecture : le rapport implicite 100 000 USD / 92 000 EUR = 1,0870 est comparé à la fourchette du cross. "
                              "Le choix de la devise se juge en MAD (feuille 06), pas sur le seul taux croisé.", x.fm["note"])


def sheet_04(x: XL):
    ws = x.new("04_Forward_Pricing", "Cours à terme (parité des taux d'intérêt couverte)",
               "F_bid = S_bid·(1+i_MAD,dép·t)/(1+i_dev,emprunt·t) ; F_ask = S_ask·(1+i_MAD,emprunt·t)/(1+i_dev,dép·t) ; intérêts simples.",
               {"B": 30, "C": 16, "D": 16, "E": 16, "F": 16, "G": 16, "H": 16, "I": 16})
    heads = ("Paire", "Spot acheteur", "Spot vendeur", "Terme acheteur", "Terme vendeur", "Points acheteur (pips)", "Points vendeur (pips)", "Statut")
    for j, h in enumerate(heads):
        ws.write(3, 1 + j, h, x.fm["h"])
    ws.set_row(3, 30)
    ws.write("B5", "USD/MAD", x.fm["labb"])
    x.F(ws, "C5", "USD_Bid", "n_r4"); x.F(ws, "D5", "USD_Ask", "n_r4")
    x.F(ws, "E5", ex.fwd_bid(), "k_r6"); x.F(ws, "F5", ex.fwd_ask(), "k_r6")
    x.F(ws, "G5", "(E5-C5)*10000", "n_mad"); x.F(ws, "H5", "(F5-D5)*10000", "n_mad")
    x.F(ws, "I5", 'IF(AND(E5<C5,F5<D5),"Déport",IF(AND(E5>C5,F5>D5),"Report","Mixte"))', "ctr")
    x.nm("Fwd_USD_Bid", ws, "E5", "USD/MAD à terme acheteur"); x.nm("Fwd_USD_Ask", ws, "F5", "USD/MAD à terme vendeur")
    ws.write("B6", "EUR/MAD", x.fm["labb"])
    x.F(ws, "C6", "EUR_Bid", "n_r4"); x.F(ws, "D6", "EUR_Ask", "n_r4")
    x.F(ws, "E6", "EUR_Bid*(1+MAD_Dep*T_Fwd)/(1+EUR_Bor*T_Fwd)", "k_r6"); x.F(ws, "F6", "EUR_Ask*(1+MAD_Bor*T_Fwd)/(1+EUR_Dep*T_Fwd)", "k_r6")
    x.F(ws, "G6", "(E6-C6)*10000", "n_mad"); x.F(ws, "H6", "(F6-D6)*10000", "n_mad")
    x.F(ws, "I6", 'IF(AND(E6<C6,F6<D6),"Déport",IF(AND(E6>C6,F6>D6),"Report","Mixte"))', "ctr")
    x.nm("Fwd_EUR_Bid", ws, "E6", "EUR/MAD à terme acheteur"); x.nm("Fwd_EUR_Ask", ws, "F6", "EUR/MAD à terme vendeur")
    ws.write("B8", "Fraction d'année t", x.fm["lab"]); x.F(ws, "C8", "T_Fwd", "n_r6")
    ws.merge_range("B9:I10", "Déport sur USD/MAD tant que les taux USD dépassent les taux MAD ; report sur EUR/MAD tant que les taux EUR sont inférieurs aux taux MAD. "
                             "Le statut est calculé ci-dessus à partir des taux saisis.", x.fm["note"])
    ws.merge_range("B12:I12", "Courbe à terme USD/MAD selon l'échéance (mêmes taux, même décalage)", x.fm["sec"])
    for j, h in enumerate(("Échéance (jours)", "Spot acheteur", "Terme acheteur", "Terme vendeur", "Spot vendeur")):
        ws.write(12, 1 + j, h, x.fm["h"])
    for i, d in enumerate(range(0, 181, 30)):
        r = 14 + i
        ws.write(f"B{r}", d, x.fm["ctr"])
        x.F(ws, f"C{r}", "USD_Bid", "n_r4")
        x.F(ws, f"D{r}", f"USD_Bid*(1+MAD_Dep*B{r}/Base)/(1+USD_Bor*B{r}/Base)+Decal_Terme", "n_r6")
        x.F(ws, f"E{r}", f"USD_Ask*(1+MAD_Bor*B{r}/Base)/(1+USD_Dep*B{r}/Base)+Decal_Terme", "n_r6")
        x.F(ws, f"F{r}", "USD_Ask", "n_r4")
    ch = x.wb.add_chart({"type": "line"})
    for col, name, color in (("D", "Terme acheteur", CYAN), ("E", "Terme vendeur", ORANGE), ("C", "Spot acheteur", "#64748B")):
        ch.add_series({"name": name, "categories": x.rng(ws, "B14", "B20"), "values": x.rng(ws, f"{col}14", f"{col}20"),
                       "line": {"color": color, "width": 2.25}, "marker": {"type": "circle", "size": 5, "fill": {"color": color}}})
    ch.set_title({"name": "Courbe à terme USD/MAD", "name_font": {"size": 11}})
    ch.set_x_axis({"name": "Échéance (jours)"}); ch.set_y_axis({"name": "MAD pour 1 USD", "num_format": "0.00", "min": 9.7})
    ch.set_legend({"position": "bottom"}); ch.set_size({"width": 620, "height": 300})
    ws.insert_chart("B22", ch)


def sheet_05(x: XL):
    ws = x.new("05_Cash_Flow", "Flux de trésorerie et position de change", "Position nominale nulle, mais courte à J0 et longue à J+période : c'est un décalage de trésorerie, pas une couverture.",
               {"B": 46, "C": 18, "D": 18, "E": 18, "F": 40})
    for j, h in enumerate(("Échéance", "Jour", "Flux USD", "Cumul USD")):
        ws.write(3, 1 + j, h, x.fm["h"])
    ws.write("B5", "J0 - Paiement du fournisseur américain", x.fm["lab"]); ws.write("C5", 0, x.fm["ctr"]); x.F(ws, "D5", "-Pay_USD", "n_mad"); x.F(ws, "E5", "D5", "n_mad")
    ws.write("B6", "Encaissement du constructeur (client)", x.fm["lab"]); x.F(ws, "C6", "Jours+Retard", "ctr"); x.F(ws, "D6", "Recv_USD", "n_mad"); x.F(ws, "E6", "E5+D6", "n_mad")
    rows = [("Position nette nominale (USD)", "Recv_USD-Pay_USD", "n_mad", "Pos_Nette", "Nulle : les deux montants sont égaux"),
            ("Position courte à J0 (USD)", "Pay_USD", "n_mad", "", "Besoin de financement à J0"),
            ("Position longue à J+période (USD)", "Recv_USD", "n_mad", "", "Risque de change : cours acheteur futur"),
            ("Besoin de financement MAD à J0", "Pay_USD*USD_Ask", "k_mad", "Besoin_MAD", "Décaissement USD converti au cours vendeur"),
            ("Valeur actuelle de l'encaissement (USD, taux de placement USD)", "Recv_USD/(1+USD_Dep*(Jours+Retard)/Base)", "n_mad", "VA_Recv_USD", ""),
            ("Écart de valeur temps (USD)", "C12-Pay_USD", "n_mad", "Ecart_Temps_USD", "Encaisser plus tard vaut moins qu'avoir payé plus tôt"),
            ("Écart de valeur temps (MAD, cours milieu)", "C13*(USD_Bid+USD_Ask)/2", "n_mad", "Ecart_Temps_MAD", "")]
    for i, (lab, f, fm, name, note) in enumerate(rows):
        r = 8 + i
        ws.write(f"B{r}", lab, x.fm["lab"]); x.F(ws, f"C{r}", f, fm); ws.write(f"F{r}", note, x.fm["labw"])
        if name:
            x.nm(name, ws, f"C{r}", lab)
    ch = x.wb.add_chart({"type": "column"})
    ch.add_series({"name": "Flux USD", "categories": x.rng(ws, "B5", "B6"), "values": x.rng(ws, "D5", "D6"),
                   "points": [{"fill": {"color": RED}}, {"fill": {"color": GREEN}}], "data_labels": {"value": True, "num_format": "#,##0"}})
    ch.set_title({"name": "Chronologie des flux en USD", "name_font": {"size": 11}}); ch.set_legend({"none": True})
    ch.set_y_axis({"num_format": "#,##0"}); ch.set_size({"width": 560, "height": 280})
    ws.insert_chart("B17", ch)


def sheet_06(x: XL):
    ws = x.new("06_Currency_Choice", "Choix de la devise de paiement : USD ou EUR", "Coût en MAD à J0 : USD × cours vendeur USD/MAD contre EUR × cours vendeur EUR/MAD.",
               {"B": 46, "C": 16, "D": 14, "E": 14, "F": 14, "G": 14, "H": 14, "I": 14, "J": 14, "K": 14, "L": 14, "M": 14, "N": 14, "O": 14})
    items = [("Coût du paiement en USD (MAD)", "Pay_USD*USD_Ask", "k_mad", "Cout_USD_MAD"),
             ("Coût du paiement en EUR (MAD)", "Alt_EUR*EUR_Ask", "k_mad", "Cout_EUR_MAD"),
             ("Économie en payant en USD (MAD)", "C6-C5", "k_mad", "Eco_USD"),
             ("Devise la moins chère", 'IF(C7>0,"USD",IF(C7<0,"EUR","Indifférent"))', "k_txt", "Devise_Pref"),
             ("EUR/MAD vendeur d'équivalence", "C5/Alt_EUR", "n_r6", ""),
             ("USD/MAD vendeur d'équivalence", "C6/Pay_USD", "n_r6", ""),
             ("Montant EUR converti en USD au cross vendeur", "Alt_EUR*Cross_Ask", "n_mad", ""),
             ("Variante : coût EUR après vente à terme de l'encaissement USD", "C6-Recv_USD*Fwd_USD_Bid", "n_mad", ""),
             ("Variante : coût USD après swap (spot + vente à terme)", "C5-Recv_USD*Fwd_USD_Bid", "n_mad", ""),
             ("Surcoût de la voie EUR couverte vs voie USD swap (MAD)", "C12-C13", "n_mad", "")]
    for i, (lab, f, fm, nm) in enumerate(items):
        r = 5 + i
        ws.write(f"B{r}", lab, x.fm["lab"]); x.F(ws, f"C{r}", f, fm)
        if nm:
            x.nm(nm, ws, f"C{r}", lab)
    ws.merge_range("B16:O16", "Heatmap de décision : économie du paiement en USD = coût EUR − coût USD (positif = payer en USD est moins cher)", x.fm["sec"])
    ws.write("B17", "USD/MAD vendeur ↓   |   EUR/MAD vendeur →", x.fm["hl"])
    steps = [-0.06, -0.05, -0.04, -0.03, -0.02, -0.01, 0, 0.01, 0.02, 0.03, 0.04, 0.05, 0.06]
    for j, s in enumerate(steps):
        c = xl_col_to_name(2 + j)
        x.F(ws, f"{c}17", f"EUR_Ask*(1+({s}))", "n_r4")
    for i, s in enumerate(steps):
        r = 18 + i
        x.F(ws, f"B{r}", f"USD_Ask*(1+({s}))", "n_r4")
        for j in range(len(steps)):
            c = xl_col_to_name(2 + j)
            x.F(ws, f"{c}{r}", f"Alt_EUR*{c}$17-Pay_USD*$B{r}", "n_int")
    ws.conditional_format("C18:O30", {"type": "3_color_scale", "min_color": "#10B981", "mid_color": "#F8FAFC", "max_color": "#3B82F6", "mid_type": "num", "mid_value": 0})
    ws.merge_range("B32:O33", "Vert : payer en EUR est préférable ; bleu : payer en USD est préférable. La diagonale d'équivalence sépare les deux zones ; "
                              "la cellule centrale correspond aux cotations actives.", x.fm["note"])


def sheet_07(x: XL):
    ws = x.new("07_Swap", "Swap de change (stratégies B et E)", "Achat spot de USD à J0 (cours vendeur) + vente à terme à J+période (cours à terme acheteur).",
               {"B": 58, "C": 20, "D": 60})
    rows = [
        ("Jambe spot : décaissement MAD à J0", "Pay_USD*USD_Ask", "n_mad", "Init_Swap", "Pay_USD × USD/MAD vendeur"),
        ("Jambe terme : encaissement MAD à J+période (couverture totale)", "Recv_USD*Fwd_USD_Bid", "k_mad", "Swap_Recu", "Recv_USD × terme acheteur"),
        ("Coût nominal du swap (points de swap)", "C5-C6", "k_mad", "Swap_Nominal", "Spot vendeur − terme acheteur, appliqué à 100 000 USD"),
        ("Points de swap par USD", "USD_Ask-Fwd_USD_Bid", "n_r6", "", ""),
        ("Coût annualisé du swap (sur le décaissement)", "C7/C5*Base/Jours", "n_pct", "", "Taux implicite de l'opération"),
        ("B - Coût d'opportunité (trésorerie propre au taux de placement MAD)", "C5*MAD_Dep*Jours/Base", "n_mad", "Swap_Opport", "Un seul coût : opportunité (pas d'emprunt)"),
        ("B - Coût total du swap sur trésorerie propre", "C7+C10", "k_mad", "Swap_B_Total", "Nominal + opportunité"),
        ("E - Intérêts de l'emprunt MAD (taux d'emprunt MAD)", "C5*MAD_Bor*Jours/Base", "k_mad", "Swap_Int_MAD", "Un seul coût : emprunt (pas d'opportunité)"),
        ("E - Coût total du swap financé par emprunt MAD", "C7+C12", "k_mad", "Swap_E_Total", "Nominal + intérêts"),
        ("Écart E − B (MAD)", "C13-C11", "n_mad", "", "Positif : emprunter coûte plus que placer"),
    ]
    for j, h in enumerate(("Poste", "Valeur (MAD)", "Formule / remarque")):
        ws.write(3, 1 + j, h, x.fm["hl"])
    for i, (lab, f, fm, nm, note) in enumerate(rows):
        r = 5 + i
        ws.write(f"B{r}", lab, x.fm["lab"]); x.F(ws, f"C{r}", f, fm); ws.write(f"D{r}", note, x.fm["labw"])
        if nm:
            x.nm(nm, ws, f"C{r}", lab)
    ws.merge_range("B17:D19", "Anti double comptage : le coût d'opportunité (trésorerie propre) et le coût d'emprunt ne sont jamais additionnés sur le même montant. "
                              "Ces montants supposent une couverture totale ; le détail avec proportion couverte, frais et retard est en feuille 09.", x.fm["note"])


def sheet_08(x: XL):
    ws = x.new("08_Financing", "Emprunt USD et couverture des intérêts (stratégies C et D)", "Le capital emprunté est remboursé par l'encaissement client (couverture naturelle) ; seuls les intérêts restent exposés.",
               {"B": 58, "C": 20, "D": 60})
    rows = [
        ("Capital emprunté (USD)", "Pay_USD", "n_mad", "", "Montant du paiement fournisseur"),
        ("Intérêts de l'emprunt USD (USD)", "C5*USD_Bor*Jours/Base", "k_mad", "Int_USD", "Capital × taux d'emprunt USD × jours / base"),
        ("Remboursement total à J+période (USD)", "C5+C6", "n_mad", "Remb_USD", ""),
        ("Encaissement client (USD)", "Recv_USD", "n_mad", "", ""),
        ("Manquant à acheter pour rembourser (USD)", "C7-C8", "k_mad", "Manquant_USD", "Exposition résiduelle de la stratégie C"),
        ("Coût de la stratégie C : nominal + intérêts convertis au cours futur vendeur (MAD)", "C9*Fut_Ask", "n_mad", "", "Dépend du cours futur (central : spot acheteur + spread)"),
        ("D - Intérêts achetés à terme au cours à terme vendeur (MAD)", "C6*Fwd_USD_Ask", "k_mad", "Cout_D_Ref", "Coût final garanti de la stratégie D"),
        ("D - Cours à terme vendeur utilisé", "Fwd_USD_Ask", "n_r6", "", ""),
        ("Écart C (cours futur central) − D (MAD)", "C10-C11", "n_mad", "", "Positif : le terme sur intérêts fait économiser"),
    ]
    for j, h in enumerate(("Poste", "Valeur", "Formule / remarque")):
        ws.write(3, 1 + j, h, x.fm["hl"])
    for i, (lab, f, fm, nm, note) in enumerate(rows):
        r = 5 + i
        ws.write(f"B{r}", lab, x.fm["lab"]); x.F(ws, f"C{r}", f, fm); ws.write(f"D{r}", note, x.fm["labw"])
        if nm:
            x.nm(nm, ws, f"C{r}", lab)
    ws.merge_range("B16:D18", "Acheter à terme seulement ≈ 750 USD est un produit non standard : l'acceptation, le montant minimum et la marge de la banque restent à vérifier. "
                              "Cette valeur est donc présentée comme stratégie complémentaire (D), distincte des solutions A, B, C du dossier.", x.fm["note"])


S09_ROWS = [("fb", "Cours acheteur futur USD/MAD"), ("fa", "Cours vendeur futur USD/MAD"),
            ("init", "Décaissement MAD à J0 (conversion de USD)"), ("hed", "Montant USD couvert à terme"),
            ("recf", "Encaissement MAD sur la jambe à terme"), ("recs", "Encaissement MAD au comptant futur (partie non couverte)"),
            ("intr", "Intérêts USD de la période"), ("intd", "Intérêts USD sur la période de retard"),
            ("short", "USD manquants à acheter pour rembourser"), ("conv", "Cours de conversion du manquant"),
            ("hint", "Intérêts USD couverts à terme"),
            ("sep1", "Composantes du coût (MAD, à J+période)"),
            ("nom", "Coût nominal (écart de change)"), ("fin", "Coût de financement (emprunt)"), ("opp", "Coût d'opportunité (trésorerie propre)"),
            ("fee", "Frais bancaires"), ("dly", "Coût du retard d'encaissement"), ("tot", "COÛT TOTAL à J+période"),
            ("chk", "Contrôle : total par expression complète"), ("dif", "Écart (doit être nul)"), ("pv", "Coût actualisé à J0"),
            ("sep2", "Liquidité, crédit et risque"),
            ("liq", "Trésorerie MAD immobilisée à J0"), ("crm", "Crédit MAD utilisé"), ("cru", "Crédit USD utilisé (USD)"),
            ("res", "Exposition résiduelle totale (USD)"), ("cex", "Encaissement client non neutralisé (USD)")]


def sheet_09(x: XL):
    ws = x.new("09_Strategies", "Détail du coût des stratégies A à E", "Toutes les stratégies sont valorisées en MAD à la même date, avec les mêmes conventions, au cours futur « Fut_Bid » (feuille 01).",
               {"B": 54, "C": 20, "D": 20, "E": 20, "F": 20, "G": 20, "H": 38})
    ws.write(3, 1, "Poste", x.fm["hl"])
    for c in CODES:
        ws.write(f"{COLS[c]}4", f"{c} - {STRATEGY_META[c][0]}", x.fm["h"])
    ws.write("H4", "Origine : A, B, C = dossier ; D, E = complémentaires", x.fm["h"]); ws.set_row(3, 44)
    R, r = {}, 5
    for k, lab in S09_ROWS:
        R[k] = r
        if k.startswith("sep"):
            ws.merge_range(f"B{r}:H{r}", lab, x.fm["sec"])
        else:
            ws.write(f"B{r}", lab, x.fm["labb"] if k in ("tot",) else x.fm["lab"])
        r += 1
    cash = f'(Fin_A="{ex.CASH_LABEL}")'
    for c in CODES:
        col = COLS[c]
        ref = lambda k: f"{col}{R[k]}"
        f: dict[str, str] = {k: "0" for k, _ in S09_ROWS if not k.startswith("sep")}
        f["fb"], f["fa"] = "Fut_Bid", "Fut_Ask"
        if c == "A":
            f["init"] = "Pay_USD*USD_Ask"; f["recs"] = f"Recv_USD*{ref('fb')}"
            f["nom"] = f"{ref('init')}-{ref('recs')}"
            f["fin"] = f"IF({cash},0,{ref('init')}*MAD_Bor*Jours/Base)"; f["opp"] = f"IF({cash},{ref('init')}*MAD_Dep*Jours/Base,0)"
            f["fee"] = f"({ref('init')}+{ref('recs')})*Fee_Spot/10000"
            f["dly"] = f"{ref('init')}*IF({cash},MAD_Dep,MAD_Bor)*Retard/Base"
            f["liq"] = f"IF({cash},{ref('init')},0)"; f["crm"] = f"IF({cash},0,{ref('init')})"
            f["res"] = "Recv_USD"; f["cex"] = "Recv_USD"
        elif c in ("B", "E"):
            rate = "MAD_Dep" if c == "B" else "MAD_Bor"
            f["init"] = "Pay_USD*USD_Ask"; f["hed"] = "Couverture*Recv_USD"; f["recf"] = f"{ref('hed')}*Fwd_USD_Bid"
            f["recs"] = f"(Recv_USD-{ref('hed')})*{ref('fb')}"
            f["nom"] = f"{ref('init')}-{ref('recf')}-{ref('recs')}"
            f["opp" if c == "B" else "fin"] = f"{ref('init')}*{rate}*Jours/Base"
            f["fee"] = f"{ref('init')}*Fee_Swap/10000+{ref('recs')}*Fee_Spot/10000" + (f"+{ref('init')}*Fee_MADLoan/10000" if c == "E" else "")
            f["dly"] = f"{ref('hed')}*USD_Bor*Retard/Base*{ref('fa')}-{ref('recf')}*{rate}*Retard/Base"
            f["liq"] = ("%s+" % ref("init") if c == "B" else "") + f"Garantie_pct/100*{ref('recf')}"
            f["crm"] = ref("init") if c == "E" else "0"
            f["res"] = f"Recv_USD-{ref('hed')}"; f["cex"] = f"Recv_USD-{ref('hed')}"
        else:
            f["intr"] = "Pay_USD*USD_Bor*Jours/Base"; f["intd"] = "Pay_USD*USD_Bor*Retard/Base"
            f["short"] = f"Pay_USD+{ref('intr')}+{ref('intd')}-Recv_USD"
            f["conv"] = f"IF({ref('short')}>=0,{ref('fa')},{ref('fb')})"
            f["hint"] = f"MIN(Couverture*{ref('intr')},MAX({ref('short')},0))" if c == "D" else "0"
            f["nom"] = f"(Pay_USD-Recv_USD)*{ref('conv')}"
            f["fin"] = f"{ref('hint')}*Fwd_USD_Ask+({ref('intr')}-{ref('hint')})*{ref('conv')}"
            f["fee"] = "Pay_USD*USD_Ask*Fee_USDLoan/10000" + (f"+{ref('hint')}*Fwd_USD_Ask*Fee_Fwd/10000" if c == "D" else "")
            f["dly"] = f"{ref('intd')}*{ref('conv')}"
            f["liq"] = f"Garantie_pct/100*{ref('hint')}*Fwd_USD_Ask" if c == "D" else "0"
            f["cru"] = "Pay_USD"; f["res"] = f"ABS({ref('short')}-{ref('hint')})"; f["cex"] = "ABS(Recv_USD-Pay_USD)"
        f["tot"] = f"{ref('nom')}+{ref('fin')}+{ref('opp')}+{ref('fee')}+{ref('dly')}"
        f["chk"] = ex.total(c, "Fut_Bid", "Fut_Ask")
        f["dif"] = f"{ref('tot')}-{ref('chk')}"
        f["pv"] = f"{ref('tot')}/(1+Disc_Rate*Jours/Base)"
        for k, formula in f.items():
            fmt = "k_mad" if k == "tot" else ("n_r6" if k in ("fb", "fa", "conv") else "n_mad")
            x.F(ws, f"{col}{R[k]}", formula, fmt)
        for k, nmx in (("tot", "Tot"), ("liq", "Liq"), ("res", "Res"), ("cex", "CExp"), ("crm", "CreM"), ("cru", "CreU"), ("pv", "PV"), ("nom", "CNom"),
                       ("fin", "CFin"), ("opp", "COpp"), ("fee", "CFee"), ("dly", "CDly")):
            x.nm(f"{nmx}_{c}", ws, f"{col}{R[k]}", f"{dict(S09_ROWS)[k]} - stratégie {c}")
    ws.write(f"H{R['tot']}", "Nominal + financement + opportunité + frais + retard", x.fm["labw"])
    ws.write(f"H{R['chk']}", "Même résultat obtenu par la formule complète (feuilles 11-14)", x.fm["labw"])
    ws.conditional_format(f"C{R['dif']}:G{R['dif']}", {"type": "cell", "criteria": "not between", "minimum": -1e-6, "maximum": 1e-6, "format": x.fm["bad"]})
    ws.freeze_panes(4, 2)
    return R


def sheet_10(x: XL, R: dict):
    ws = x.new("10_Comparison", "Tableau comparatif des stratégies", "Classement par coût total uniquement (le classement multicritère sous contraintes est en feuille 16).",
               {"B": 8, "C": 38, "D": 14, "E": 14, "F": 14, "G": 14, "H": 14, "I": 14, "J": 16, "K": 16, "L": 18, "M": 18, "N": 12})
    heads = ("Code", "Stratégie", "Origine", "Nominal", "Financement", "Opportunité", "Frais", "Retard", "COÛT TOTAL", "Coût actualisé", "Liquidité J0", "Exposition résiduelle (USD)", "Rang coût")
    for j, h in enumerate(heads):
        ws.write(3, 1 + j, h, x.fm["h"])
    ws.set_row(3, 32)
    keymap = ["nom", "fin", "opp", "fee", "dly", "tot", "pv", "liq", "res"]
    for i, c in enumerate(CODES):
        r = 5 + i
        ws.write(f"B{r}", c, x.fm["ctr"]); ws.write(f"C{r}", STRATEGY_META[c][0], x.fm["lab"]); ws.write(f"D{r}", STRATEGY_META[c][1], x.fm["lab"])
        for j, k in enumerate(keymap):
            fm = "k_mad" if k == "tot" else "n_mad"
            x.F(ws, f"{xl_col_to_name(4 + j)}{r}", f"'09_Strategies'!{COLS[c]}{R[k]}", fm)
        x.F(ws, f"N{r}", f"RANK(J{r},$J$5:$J$9,1)", "ctr")
    ws.write("C11", "Économie de la moins chère vs A (MAD)", x.fm["lab"]); x.F(ws, "J11", "J5-MIN(J5:J9)", "n_mad")
    ws.write("C12", "Stratégie la moins chère (hors contraintes)", x.fm["lab"]); x.F(ws, "J12", "INDEX(B5:B9,MATCH(MIN(J5:J9),J5:J9,0))", "k_txt")
    ws.merge_range("C14:N15", "Attention : la stratégie la moins chère n'est pas forcément admissible. L'achat spot sans couverture (A) laisse l'encaissement client exposé : "
                              "il est exclu par la contrainte de neutralisation du risque (feuille 16).", x.fm["note"])
    ch = x.wb.add_chart({"type": "column", "subtype": "stacked"})
    for j, (lab, col, color) in enumerate((("Nominal", "E", "#3B82F6"), ("Financement", "F", ORANGE), ("Opportunité", "G", CYAN), ("Frais", "H", "#A78BFA"), ("Retard", "I", RED))):
        ch.add_series({"name": lab, "categories": x.rng(ws, "B5", "B9"), "values": x.rng(ws, f"{col}5", f"{col}9"), "fill": {"color": color}, "gap": 80})
    ch.set_title({"name": "Coût économique total par stratégie (composantes)", "name_font": {"size": 11}})
    ch.set_y_axis({"name": "MAD", "num_format": "#,##0", "major_gridlines": {"visible": True, "line": {"color": "#E2E8F0"}}}); ch.set_legend({"position": "bottom"})
    ch.set_size({"width": 700, "height": 320})
    ws.insert_chart("C17", ch)
