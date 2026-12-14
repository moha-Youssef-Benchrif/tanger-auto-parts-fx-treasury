"""Classeur Excel - feuilles 11 à 22 (scénarios, sensibilité, simulation, décision, validation, audit, documentation)."""
from __future__ import annotations

import numpy as np
from xlsxwriter.utility import xl_col_to_name

from config.settings import DEFAULT_SCENARIOS, DEFAULT_SHOCKS, DEFAULT_MC, STRATEGY_META
from services import excel_expr as ex
from services.excel_model import CODES, COLS, SC, XL, CYAN, ORANGE, RED, GREEN, BLUE

N_MC = 1000


def _scol(i):          # colonnes F.. pour les 5 stratégies
    return xl_col_to_name(5 + i)


def sheet_11(x: XL):
    ws = x.new("11_Scenarios", "Scénarios de cours USD/MAD acheteur à J+période", "Coût total de chaque stratégie pour chaque cours futur ; le spread futur reste celui de la feuille 01.",
               {"B": 24, "C": 16, "D": 14, "E": 14, "F": 14, "G": 14, "H": 14, "I": 14, "J": 14, "K": 16, "L": 16, "M": 16, "N": 3, "O": 12, "P": 12, "Q": 12, "R": 12, "S": 12})
    for j, h in enumerate(("Scénario", "Cours de base (modifiable)", "Cours acheteur effectif", "Cours vendeur effectif", "A", "B", "C", "D", "E",
                           "Moins chère (toutes)", "Moins chère (admissibles)", "Écart A − meilleure admissible")):
        ws.write(3, 1 + j, h, x.fm["h"])
    ws.set_row(3, 44)
    ws.write("B3", "Coût total (MAD) →", x.fm["sub"])
    for i, (c, lab) in enumerate(zip("ABCDE", [STRATEGY_META[k][0] for k in CODES])):
        ws.write(f"{_scol(i)}3", lab[:16], x.fm["note"])
    names = list(DEFAULT_SCENARIOS.items()) + [("Personnalisé", 9.95)]
    for i, (n, v) in enumerate(names):
        r = 5 + i
        x.put(ws, f"B{r}", n, "i_txt" if i == 5 else "labb"); ws.write(f"C{r}", v, x.fm["i_r4"])
        x.F(ws, f"D{r}", f"ROUND(C{r}*Scn_Scale,4)", "n_r4"); x.F(ws, f"E{r}", f"D{r}+Fut_Spr", "n_r4")
        for k, c in enumerate(CODES):
            x.F(ws, f"{_scol(k)}{r}", ex.total(c, f"$D{r}", f"$E{r}"), "n_mad")
        x.F(ws, f"K{r}", f"INDEX($F$4:$J$4,MATCH(MIN(F{r}:J{r}),F{r}:J{r},0))", "ctr")
        for k, c in enumerate(CODES):
            x.F(ws, f"{xl_col_to_name(14 + k)}{r}", f'IF(Adm_{c},{_scol(k)}{r},"")', "n_mad")
        x.F(ws, f"L{r}", f'IF(COUNT(O{r}:S{r})=0,"aucune",INDEX($F$4:$J$4,MATCH(MIN(O{r}:S{r}),O{r}:S{r},0)))', "ctr")
        x.F(ws, f"M{r}", f'IF(COUNT(O{r}:S{r})=0,0,F{r}-MIN(O{r}:S{r}))', "n_mad")
    for k, c in enumerate(CODES):
        ws.write(f"{_scol(k)}4", c, x.fm["h"])
        ws.write(f"{xl_col_to_name(14 + k)}4", f"{c} adm.", x.fm["h"])
    ws.write("O3", "Coûts des seules stratégies admissibles (feuille 16)", x.fm["note"])
    ws.data_validation("C5:C10", {"validate": "decimal", "criteria": ">", "value": 0, "error_message": "Cours strictement positif."})
    ws.conditional_format("F5:J10", {"type": "3_color_scale", "min_color": "#86EFAC", "mid_color": "#FEF9C3", "max_color": "#FCA5A5"})
    ws.write("B12", "Facteur d'échelle des scénarios", x.fm["lab"]); x.F(ws, "C12", "USD_Bid/Acad_USD_Bid", "n_r6")
    x.nm("Scn_Scale", ws, "C12", "Recentrage proportionnel des scénarios sur le spot actif (1 en mode académique)")
    ws.merge_range("D12:M12", "Les scénarios pédagogiques (9,00 à 10,90) sont recentrés proportionnellement sur le cours acheteur actif en mode Marché/Manuel. Ce sont des hypothèses, pas des prévisions.", x.fm["note"])
    ws.merge_range("B14:M14", "Scénario sélectionné", x.fm["sec"])
    ws.write("B15", "Choix du scénario", x.fm["labb"]); ws.write("C15", "Central", x.fm["i_txt"])
    ws.data_validation("C15", {"validate": "list", "source": "=$B$5:$B$10"})
    ws.write("B16", "Cours acheteur effectif", x.fm["lab"]); x.F(ws, "C16", "INDEX($D$5:$D$10,MATCH($C$15,$B$5:$B$10,0))", "k_r4")
    for k, c in enumerate(CODES):
        r = 18 + k
        ws.write(f"B{r}", f"{c} - {STRATEGY_META[c][0]}", x.fm["lab"])
        x.F(ws, f"C{r}", f"INDEX({_scol(k)}$5:{_scol(k)}$10,MATCH($C$15,$B$5:$B$10,0))", "k_mad")
        x.F(ws, f"D{r}", f"C{r}-Tot_{c}", "n_mad")
        x.nm(f"ScnSel_{c}", ws, f"C{r}", f"Coût de {c} au scénario sélectionné")
    ws.write("B17", "Stratégie", x.fm["h"]); ws.write("C17", "Coût (MAD)", x.fm["h"]); ws.write("D17", "Δ vs cas de base", x.fm["h"])
    ch = x.wb.add_chart({"type": "column"})
    for k, c in enumerate(CODES):
        ch.add_series({"name": c, "categories": x.rng(ws, "B5", "B9"), "values": x.rng(ws, f"{_scol(k)}5", f"{_scol(k)}9"), "fill": {"color": SC[c]}, "gap": 60})
    ch.set_title({"name": "Coût total par scénario de cours futur", "name_font": {"size": 11}}); ch.set_legend({"position": "bottom"})
    ch.set_y_axis({"num_format": "#,##0", "name": "MAD"}); ch.set_size({"width": 720, "height": 320})
    ws.insert_chart("F14", ch)


def sheet_12(x: XL):
    ws = x.new("12_Sensitivity", "Chocs, points morts et diagramme de payoff", "Les coûts sont affines en le cours acheteur futur : coût = a + b × cours. Les coefficients permettent des points morts exacts.",
               {"B": 40, "C": 16, "D": 14, "E": 14, "F": 14, "G": 14, "H": 14, "I": 14})
    ws.merge_range("B4:H4", "1. Chocs relatifs sur le cours acheteur", x.fm["sec"])
    for j, h in enumerate(("Choc (modifiable)", "Cours acheteur", "A", "B", "C", "D", "E")):
        ws.write(4, 1 + j, h, x.fm["h"])
    for i, s in enumerate(sorted(DEFAULT_SHOCKS)):
        r = 6 + i
        ws.write(f"B{r}", s, x.fm["i_pct"]); x.F(ws, f"C{r}", f"USD_Bid*(1+B{r})", "n_r4")
        for k, c in enumerate(CODES):
            x.F(ws, f"{xl_col_to_name(3 + k)}{r}", ex.total(c, f"$C{r}", f"($C{r}+Fut_Spr)"), "n_mad")
    ws.conditional_format("D6:H15", {"type": "3_color_scale", "min_color": "#86EFAC", "mid_color": "#FEF9C3", "max_color": "#FCA5A5"})
    ws.merge_range("B17:H17", "2. Coefficients affines : coût = a + b × cours acheteur futur", x.fm["sec"])
    for j, h in enumerate(("Stratégie", "a (MAD)", "b (USD exposés)")):
        ws.write(17, 1 + j, h, x.fm["h"])
    for k, c in enumerate(CODES):
        r = 19 + k
        ws.write(f"B{r}", f"{c} - {STRATEGY_META[c][0]}", x.fm["lab"])
        x.F(ws, f"C{r}", ex.total(c, "0", "Fut_Spr"), "n_mad")
        x.F(ws, f"D{r}", ex.total(c, "1", "(1+Fut_Spr)") + f"-C{r}", "n_mad")
        x.nm(f"Aff_a_{c}", ws, f"C{r}", f"Coefficient a de la stratégie {c}"); x.nm(f"Aff_b_{c}", ws, f"D{r}", f"Coefficient b de la stratégie {c}")
    ws.merge_range("B25:H25", "3. Points morts (cours acheteur futur d'égalité des coûts)", x.fm["sec"])
    be = [("A = B", "A", "B"), ("A = C", "A", "C"), ("A = D", "A", "D"), ("A = E", "A", "E"), ("C = D (cours acheteur futur)", "C", "D")]
    for j, h in enumerate(("Égalité", "Cours acheteur", "Cours vendeur")):
        ws.write(25, 1 + j, h, x.fm["h"])
    for i, (lab, p, q) in enumerate(be):
        r = 27 + i
        ws.write(f"B{r}", lab, x.fm["lab"])
        x.F(ws, f"C{r}", f"IF(Aff_b_{p}=Aff_b_{q},\"sans objet\",(Aff_a_{q}-Aff_a_{p})/(Aff_b_{p}-Aff_b_{q}))", "k_r6")
        x.F(ws, f"D{r}", f'IF(ISNUMBER(C{r}),C{r}+Fut_Spr,"")', "n_r6")
        x.nm(f"BE_{p}{q}", ws, f"C{r}", f"Point mort {lab}")
    ws.write("B32", "Cours à terme acheteur (référence)", x.fm["lab"]); x.F(ws, "C32", "Fwd_USD_Bid", "n_r6")
    ws.write("B33", "Cours à terme vendeur (référence)", x.fm["lab"]); x.F(ws, "C33", "Fwd_USD_Ask", "n_r6")
    ws.merge_range("B35:H35", "4. Diagramme de payoff (coût total selon le cours acheteur futur)", x.fm["sec"])
    for j, h in enumerate(("Cours acheteur futur", "A", "B", "C", "D", "E")):
        ws.write(35, 1 + j, h, x.fm["h"])
    n = 25
    for i in range(n):
        r = 37 + i
        x.F(ws, f"B{r}", f"USD_Bid*(0.88+0.24*{i}/{n - 1})", "n_r4")
        for k, c in enumerate(CODES):
            x.F(ws, f"{xl_col_to_name(2 + k)}{r}", f"Aff_a_{c}+Aff_b_{c}*$B{r}", "n_mad")
    ch = x.wb.add_chart({"type": "scatter", "subtype": "straight"})
    for k, c in enumerate(CODES):
        col = xl_col_to_name(2 + k)
        ch.add_series({"name": f"{c} - {STRATEGY_META[c][0]}", "categories": x.rng(ws, f"B37", f"B{36 + n}"), "values": x.rng(ws, f"{col}37", f"{col}{36 + n}"),
                       "line": {"color": SC[c], "width": 2.5}})
    ch.set_title({"name": "Payoff : coût total selon le cours USD/MAD acheteur futur", "name_font": {"size": 11}})
    ch.set_x_axis({"name": "USD/MAD acheteur à J+période", "num_format": "0.00", "min": 8.6, "major_gridlines": {"visible": False}})
    ch.set_y_axis({"name": "MAD", "num_format": "#,##0"}); ch.set_legend({"position": "bottom"}); ch.set_size({"width": 760, "height": 360})
    ws.insert_chart("J4", ch)


TORNADO_VARS = [
    ("Montant de la transaction (× montant)", 0.5, 1.5, "× montant"),
    ("Durée du financement (jours)", 30, 90, "jours"),
    ("Cours spot USD/MAD (variation relative)", -0.02, 0.02, "relatif"),
    ("Taux d'emprunt MAD (écart, points)", -0.005, 0.005, "pp"),
    ("Taux d'emprunt USD (écart, points)", -0.005, 0.005, "pp"),
    ("Taux de placement MAD (écart, points)", -0.005, 0.005, "pp"),
    ("Points de terme (décalage, MAD)", -0.02, 0.02, "MAD"),
    ("Commissions bancaires (pb sur toutes les opérations)", 0, 20, "pb"),
    ("Retard d'encaissement (jours)", 0, 30, "jours"),
    ("Proportion couverte (ratio)", 0.5, 1.0, "ratio"),
]


def _tornado_overrides(i: int, v: str) -> tuple[dict, str, str]:
    """Renvoie (substitutions, fb, fa) pour la variable i prise à la valeur `v` (référence de cellule)."""
    ov: dict[str, str] = {}
    fb, fa = "Fut_Bid", "Fut_Ask"
    if i == 0:
        ov = {"Pay_USD": f"(Pay_USD*{v})", "Recv_USD": f"(Recv_USD*{v})"}
    elif i == 1:
        ov = {"Jours": v}
    elif i == 2:
        ov = {"USD_Bid": f"(USD_Bid*(1+{v}))", "USD_Ask": f"(USD_Ask*(1+{v}))"}
        fb = f"IF(ISNUMBER(Fut_Bid_In),Fut_Bid_In,USD_Bid*(1+{v}))"
        fa = f"({fb}+IF(ISNUMBER(Fut_Spr_In),Fut_Spr_In,(USD_Ask-USD_Bid)*(1+{v})))"
    elif i == 3:
        ov = {"MAD_Bor": f"(MAD_Bor+{v})"}
    elif i == 4:
        ov = {"USD_Bor": f"(USD_Bor+{v})"}
    elif i == 5:
        ov = {"MAD_Dep": f"(MAD_Dep+{v})"}
    elif i == 6:
        ov = {"Decal_Terme": v}
    elif i == 7:
        ov = {k: v for k in ("Fee_Spot", "Fee_Fwd", "Fee_Swap", "Fee_USDLoan", "Fee_MADLoan")}
    elif i == 8:
        ov = {"Retard": v}
    elif i == 9:
        ov = {"Couverture": v}
    return ov, fb, fa


def sheet_13(x: XL):
    ws = x.new("13_Tornado", "Analyse de sensibilité à une variable (tornado)", "Chaque variable est déplacée seule vers sa valeur basse / haute ; toutes les autres restent aux paramètres de la feuille 01.",
               {"B": 50, "C": 12, "D": 12, "E": 12, "F": 12, "G": 12, "H": 12, "I": 12, "J": 12, "K": 12, "L": 12, "M": 12, "N": 12, "O": 12, "P": 14, "Q": 14, "R": 14, "S": 14, "T": 14, "U": 8})
    ws.write("B3", "Stratégie analysée", x.fm["labb"]); ws.write("C3", "D", x.fm["i_txt"])
    ws.data_validation("C3", {"validate": "list", "source": list(CODES)}); x.nm("Tornado_Code", ws, "C3", "Stratégie analysée par le tornado", "entrée")
    ws.write("D3", "Rang de la stratégie :", x.fm["note"]); x.F(ws, "F3", "MATCH(C3,$F$4:$J$4,0)", "ctr"); x.nm("Tornado_Pos", ws, "F3", "Position de la stratégie analysée")
    for k, c in enumerate(CODES):
        ws.write(f"{xl_col_to_name(5 + k)}4", c, x.fm["h"])
    ws.write("L3", "(codes ci-contre : référence pour le choix)", x.fm["note"])
    heads = ["Variable", "Valeur basse", "Valeur haute", "Unité"]
    for j, h in enumerate(heads):
        ws.write(4, 1 + j, h, x.fm["h"])
    # grille brute : 10 colonnes (A bas, A haut, B bas, ...)
    for k, c in enumerate(CODES):
        for e, side in enumerate(("bas", "haut")):
            ws.write(4, 5 + 2 * k + e, f"{c} {side}", x.fm["h"])
    for j, h in enumerate(("Coût bas", "Coût haut", "Δ bas", "Δ haut", "Amplitude", "Rang")):
        ws.write(4, 15 + j, h, x.fm["h"])
    for i, (lab, lo, hi, unit) in enumerate(TORNADO_VARS):
        r = 6 + i
        ws.write(f"B{r}", lab, x.fm["lab"]); ws.write(f"C{r}", lo, x.fm["i_r4"]); ws.write(f"D{r}", hi, x.fm["i_r4"]); ws.write(f"E{r}", unit, x.fm["lab"])
        for k, c in enumerate(CODES):
            for e, vc in enumerate(("C", "D")):
                ov, fb, fa = _tornado_overrides(i, f"${vc}{r}")
                x.F(ws, f"{xl_col_to_name(5 + 2 * k + e)}{r}", ex.total(c, fb, fa, ov), "n_mad")
        x.F(ws, f"P{r}", f"INDEX($F{r}:$O{r},2*Tornado_Pos-1)", "n_mad"); x.F(ws, f"Q{r}", f"INDEX($F{r}:$O{r},2*Tornado_Pos)", "n_mad")
        x.F(ws, f"R{r}", f"P{r}-Tornado_Base", "n_mad"); x.F(ws, f"S{r}", f"Q{r}-Tornado_Base", "n_mad"); x.F(ws, f"T{r}", f"ABS(Q{r}-P{r})", "n_mad")
        x.F(ws, f"U{r}", f"RANK(T{r},$T$6:$T$15,0)+COUNTIF($T$6:T{r},T{r})-1", "ctr")
    ws.write("B17", "Coût de base de la stratégie analysée (MAD)", x.fm["labb"])
    x.F(ws, "C17", "CHOOSE(Tornado_Pos,Tot_A,Tot_B,Tot_C,Tot_D,Tot_E)", "k_mad"); x.nm("Tornado_Base", ws, "C17", "Coût de base de la stratégie analysée")
    ws.merge_range("B19:E19", "Classement par amplitude (pour le graphique)", x.fm["sec"])
    for j, h in enumerate(("Variable", "Δ bas", "Δ haut")):
        ws.write(19, 1 + j, h, x.fm["h"])
    for k in range(10):
        r = 21 + k
        x.F(ws, f"B{r}", f"INDEX($B$6:$B$15,MATCH({k + 1},$U$6:$U$15,0))", "lab")
        x.F(ws, f"C{r}", f"INDEX($R$6:$R$15,MATCH({k + 1},$U$6:$U$15,0))", "n_mad"); x.F(ws, f"D{r}", f"INDEX($S$6:$S$15,MATCH({k + 1},$U$6:$U$15,0))", "n_mad")
    ch = x.wb.add_chart({"type": "bar"})
    ch.add_series({"name": "Valeur basse", "categories": x.rng(ws, "B21", "B30"), "values": x.rng(ws, "C21", "C30"), "fill": {"color": CYAN}, "overlap": 100, "gap": 40})
    ch.add_series({"name": "Valeur haute", "categories": x.rng(ws, "B21", "B30"), "values": x.rng(ws, "D21", "D30"), "fill": {"color": ORANGE}})
    ch.set_y_axis({"reverse": True, "label_position": "low"}); ch.set_x_axis({"name": "Variation du coût total (MAD)", "num_format": "#,##0"})
    ch.set_title({"name": "Tornado - impact sur le coût de la stratégie choisie", "name_font": {"size": 11}}); ch.set_legend({"position": "bottom"}); ch.set_size({"width": 760, "height": 380})
    ws.insert_chart("G19", ch)
    ws.merge_range("B32:E34", "Plages basse/haute modifiables (cellules jaunes). Par défaut, elles sont celles du moteur Python. Le terme « Δ » est l'écart au coût de base.", x.fm["note"])


def mc_draws(n: int = N_MC, seed: int = DEFAULT_MC["seed"]) -> np.ndarray:
    return np.random.default_rng(seed).standard_normal(n)


def sheet_14(x: XL):
    ws = x.new("14_Monte_Carlo", "Simulation du cours futur et distribution des coûts", f"{N_MC} tirages normaux FIGÉS (numpy, graine {DEFAULT_MC['seed']}) : les résultats sont reproductibles et ne changent pas à chaque recalcul. Volatilité = hypothèse.",
               {"B": 8, "C": 12, "D": 14, "E": 14, "F": 14, "G": 14, "H": 14, "I": 14, "J": 14, "K": 3, "L": 30, "M": 14, "N": 14, "O": 14, "P": 14, "Q": 14})
    for j, h in enumerate(("N°", "z (loi N(0,1))", "Cours acheteur simulé", "Cours vendeur simulé", "A", "B", "C", "D", "E")):
        ws.write(3, 1 + j, h, x.fm["h"])
    ws.set_row(3, 32)
    z = mc_draws()
    r0, r1 = 5, 4 + N_MC
    for i in range(N_MC):
        r = r0 + i
        ws.write_number(f"B{r}", i + 1, x.fm["ctr"]); ws.write_number(f"C{r}", float(z[i]), x.fm["n_r6"])
        x.F(ws, f"D{r}", f"USD_Bid*EXP((0-0.5*Vol_Ann^2)*T_Fwd+Vol_Ann*SQRT(T_Fwd)*C{r})", "n_r4"); x.F(ws, f"E{r}", f"D{r}+Fut_Spr", "n_r4")
        for k, c in enumerate(CODES):
            x.F(ws, f"{xl_col_to_name(5 + k)}{r}", ex.total(c, f"$D{r}", f"$E{r}"), "n_mad")
    ws.merge_range("L3:Q3", "Mesures de risque (MAD)", x.fm["sec"])
    ws.write("L4", "Mesure", x.fm["h"])
    for k, c in enumerate(CODES):
        ws.write(f"{xl_col_to_name(12 + k)}4", c, x.fm["h"])
    stats = [("Coût moyen", "AVERAGE({r})", "Mean"), ("Écart-type", "STDEV({r})", "Std"), ("Médiane", "MEDIAN({r})", "Med"), ("Minimum", "MIN({r})", "Min"), ("Maximum", "MAX({r})", "Max"),
             ("VaR 95 %", "PERCENTILE({r},0.95)", "VaR"), ("ES 95 % (moyenne des coûts ≥ VaR)", 'AVERAGEIF({r},">="&{v})', "ES"),
             ("P(coût > cible)", 'COUNTIF({r},">"&Cible_Cout)/COUNT({r})', "PCible")]
    for i, (lab, f, key) in enumerate(stats):
        r = 5 + i
        ws.write(f"L{r}", lab, x.fm["lab"])
        for k, c in enumerate(CODES):
            col = xl_col_to_name(5 + k)
            rng = f"${col}${r0}:${col}${r1}"
            cell_col = xl_col_to_name(12 + k)
            ff = f.format(r=rng, v=f"{cell_col}10")
            x.F(ws, f"{cell_col}{r}", ff, "n_pct" if key == "PCible" else "n_mad")
            x.nm(f"MC_{key}_{c}", ws, f"{cell_col}{r}", f"{lab} - stratégie {c}")
    ws.write("L14", "Cible de coût (feuille 01)", x.fm["lab"]); x.F(ws, "M14", "Cible_Cout", "n_mad")
    ws.write("L15", "Nombre de tirages", x.fm["lab"]); x.F(ws, "M15", f"COUNT($F${r0}:$F${r1})", "n_int"); x.nm("MC_N", ws, "M15", "Nombre de tirages")
    ws.merge_range("L17:Q17", "Histogramme du coût de la stratégie A (20 classes)", x.fm["sec"])
    for j, h in enumerate(("Classe", "Borne basse", "Borne haute", "Effectif")):
        ws.write(17, 11 + j, h, x.fm["h"])
    for b in range(20):
        r = 19 + b
        ws.write(f"L{r}", b + 1, x.fm["ctr"])
        x.F(ws, f"M{r}", f"MC_Min_A+(MC_Max_A-MC_Min_A)*{b}/20", "n_mad"); x.F(ws, f"N{r}", f"MC_Min_A+(MC_Max_A-MC_Min_A)*{b + 1}/20", "n_mad")
        crit = f'COUNTIFS($F${r0}:$F${r1},">="&M{r},$F${r0}:$F${r1},"<"&N{r})' if b < 19 else f'COUNTIFS($F${r0}:$F${r1},">="&M{r},$F${r0}:$F${r1},"<="&N{r})'
        x.F(ws, f"O{r}", crit, "n_int")
    ch = x.wb.add_chart({"type": "column"})
    ch.add_series({"name": "Effectif", "categories": x.rng(ws, "M19", "M38"), "values": x.rng(ws, "O19", "O38"), "fill": {"color": RED}, "gap": 10})
    ch.set_title({"name": "Distribution simulée du coût - stratégie A (sans couverture)", "name_font": {"size": 11}}); ch.set_legend({"none": True})
    ch.set_x_axis({"num_format": "#,##0", "name": "Coût (MAD)", "num_font": {"rotation": -45}}); ch.set_size({"width": 640, "height": 320})
    ws.insert_chart("L40", ch)
    ws.freeze_panes(4, 0)


RISK_ROWS = None


def sheet_15(x: XL, risk_df):
    ws = x.new("15_Risk", "Registre et matrice des risques", "Probabilité et impact (1-5) modifiables ; score = probabilité × impact.", {"B": 46, "C": 12, "D": 10, "E": 10, "F": 12, "G": 56, "H": 56})
    for j, h in enumerate(("Risque", "Probabilité", "Impact", "Score", "Niveau", "Description", "Mitigation")):
        ws.write(3, 1 + j, h, x.fm["h"])
    n = len(risk_df)
    for i, row in risk_df.reset_index(drop=True).iterrows():
        r = 5 + i
        ws.write(f"B{r}", row["Risque"], x.fm["labw"]); ws.write(f"C{r}", int(row["Probabilité (1-5)"]), x.fm["i_int"]); ws.write(f"D{r}", int(row["Impact (1-5)"]), x.fm["i_int"])
        for cc in ("C", "D"):
            ws.data_validation(f"{cc}{r}", {"validate": "integer", "criteria": "between", "minimum": 1, "maximum": 5})
        x.F(ws, f"E{r}", f"C{r}*D{r}", "n_int")
        x.F(ws, f"F{r}", f'IF(E{r}>12,"Critique",IF(E{r}>6,"À surveiller","Acceptable"))', "ctr")
        ws.write(f"G{r}", row["Description"], x.fm["labw"]); ws.write(f"H{r}", row["Mitigation"], x.fm["labw"])
        ws.set_row(r - 1, 30)
    last = 4 + n
    ws.conditional_format(f"F5:F{last}", {"type": "cell", "criteria": "==", "value": '"Critique"', "format": x.fm["bad"]})
    ws.conditional_format(f"F5:F{last}", {"type": "cell", "criteria": "==", "value": '"À surveiller"', "format": x.fm["amb"]})
    ws.conditional_format(f"F5:F{last}", {"type": "cell", "criteria": "==", "value": '"Acceptable"', "format": x.fm["ok"]})
    m0 = last + 3
    ws.merge_range(f"B{m0 - 1}:H{m0 - 1}", "Matrice probabilité (lignes) × impact (colonnes) : nombre de risques", x.fm["sec"])
    ws.write(f"B{m0}", "Probabilité ↓ / Impact →", x.fm["hl"])
    for i in range(1, 6):
        ws.write(m0 - 1, 1 + i, i, x.fm["h"])
    for p in range(5, 0, -1):
        r = m0 + (5 - p) + 1
        ws.write(f"B{r}", p, x.fm["h"])
        for i in range(1, 6):
            c = xl_col_to_name(1 + i)
            x.F(ws, f"{c}{r}", f"COUNTIFS($C$5:$C${last},$B{r},$D$5:$D${last},{c}${m0})", "ctr")
            ws.conditional_format(f"{c}{r}", {"type": "no_blanks", "format": x.wb.add_format({"bg_color": "#BBF7D0" if p * i <= 6 else ("#FDE68A" if p * i <= 12 else "#FECACA"), "align": "center", "border": 1, "border_color": "#CBD5E1"})})
    r = m0 + 8
    ws.merge_range(f"B{r}:H{r}", "Mesures quantifiées (simulation, feuille 14)", x.fm["sec"])
    ws.write(f"B{r + 1}", "Mesure", x.fm["h"]); ws.write(f"C{r + 1}", "A", x.fm["h"]); ws.write(f"D{r + 1}", "D", x.fm["h"])
    for i, (lab, key, fm) in enumerate((("VaR 95 % (MAD)", "VaR", "n_mad"), ("ES 95 % (MAD)", "ES", "n_mad"), ("P(coût > cible)", "PCible", "n_pct"))):
        ws.write(f"B{r + 2 + i}", lab, x.fm["lab"]); x.F(ws, f"C{r + 2 + i}", f"MC_{key}_A", fm); x.F(ws, f"D{r + 2 + i}", f"MC_{key}_D", fm)


def sheet_16(x: XL, robustness: dict | None):
    ws = x.new("16_Decision", "Moteur de décision : contraintes obligatoires puis scores", "1) une stratégie qui viole une contrainte obligatoire est exclue quel que soit son score ; 2) seules les admissibles sont notées.",
               {"B": 58, "C": 22, "D": 22, "E": 22, "F": 22, "G": 22, "H": 40})
    ws.write("B3", "Stratégie", x.fm["hl"]); ws.write("B4", "Code", x.fm["hl"])
    for c in CODES:
        ws.write(f"{COLS[c]}3", STRATEGY_META[c][0], x.fm["h"]); ws.write(f"{COLS[c]}4", c, x.fm["h"])
    ws.set_row(2, 44)
    rows = ["Contraintes obligatoires", "Paiement intégral du fournisseur à J0", "Encaissement client entièrement neutralisé", "Respect des limites de financement",
            "Exposition résiduelle dans la tolérance", "Plafond de trésorerie immobilisée (bloquant si activé)", "ADMISSIBLE", "Alerte / motif",
            "Scores (0-100) des seules stratégies admissibles", "Coût total (MAD)", "Coût des admissibles", "Score coût", "Score liquidité", "Score risque résiduel", "Score simplicité",
            "SCORE GLOBAL", "Clé de classement (score − coût × 1e-9)", "RANG"]
    r = 5
    R = {}
    for lab in rows:
        R[lab] = r
        if lab in ("Contraintes obligatoires", "Scores (0-100) des seules stratégies admissibles"):
            ws.merge_range(f"B{r}:H{r}", lab, x.fm["sec"])
        else:
            ws.write(f"B{r}", lab, x.fm["labb"] if lab.isupper() else x.fm["lab"])
        r += 1
    g = lambda k: R[k]
    rngc = lambda k: f"$C{g(k)}:$G{g(k)}"
    ws.write("B25", "Montant de référence pour la liquidité (décaissement MAD complet)", x.fm["lab"]); x.F(ws, "C25", "Pay_USD*USD_Ask", "n_mad"); x.nm("Ref_Liq", ws, "C25", "Référence de liquidité = décaissement MAD complet")
    for c in CODES:
        col = COLS[c]
        paid = "TRUE" if c in ("A", "B", "E") else f"CreU_{c}>=Pay_USD-0.000001"
        x.F(ws, f"{col}{g('Paiement intégral du fournisseur à J0')}", paid, "ctr")
        x.F(ws, f"{col}{g('Encaissement client entièrement neutralisé')}", f"CExp_{c}<=0.000001", "ctr")
        x.F(ws, f"{col}{g('Respect des limites de financement')}", f"AND(CreM_{c}<=Ligne_MAD+0.000001,CreU_{c}<=Ligne_USD+0.000001)", "ctr")
        x.F(ws, f"{col}{g('Exposition résiduelle dans la tolérance')}", f"Res_{c}<=Tol_USD+0.000001", "ctr")
        x.F(ws, f"{col}{g('Plafond de trésorerie immobilisée (bloquant si activé)')}", f"Liq_{c}<=Plafond_Liq+0.000001", "ctr")
        a = lambda k: f"{col}{g(k)}"
        x.F(ws, a("ADMISSIBLE"), f'AND({a("Paiement intégral du fournisseur à J0")},{a("Encaissement client entièrement neutralisé")},{a("Respect des limites de financement")},{a("Exposition résiduelle dans la tolérance")},IF(Liq_Bloquant="Oui",{a("Plafond de trésorerie immobilisée (bloquant si activé)")},TRUE))', "ctr")
        x.nm(f"Adm_{c}", ws, a("ADMISSIBLE"), f"Stratégie {c} admissible")
        x.F(ws, a("Alerte / motif"),
            f'IF(NOT({a("Paiement intégral du fournisseur à J0")}),"Exclue : paiement incomplet",IF(NOT({a("Encaissement client entièrement neutralisé")}),"Exclue : encaissement client exposé",'
            f'IF(NOT({a("Respect des limites de financement")}),"Exclue : limite de financement",IF(NOT({a("Exposition résiduelle dans la tolérance")}),"Exclue : exposition résiduelle",'
            f'IF(NOT({a("Plafond de trésorerie immobilisée (bloquant si activé)")}),IF(Liq_Bloquant="Oui","Exclue : liquidité","Alerte : liquidité immobilisée"),"Conforme")))))', "txtw")
        x.F(ws, a("Coût total (MAD)"), f"Tot_{c}", "n_mad")
        x.F(ws, a("Coût des admissibles"), f'IF({a("ADMISSIBLE")},Tot_{c},"")', "n_mad")
        cr = rngc("Coût des admissibles")
        x.F(ws, a("Score coût"), f'IF({a("ADMISSIBLE")},IF(MIN({cr})>0,100*MIN({cr})/Tot_{c},IF(MAX({cr})-MIN({cr})>0,100*(MAX({cr})-Tot_{c})/(MAX({cr})-MIN({cr})),100)),"")', "n_mad")
        x.F(ws, a("Score liquidité"), f'IF({a("ADMISSIBLE")},IF(Ref_Liq>0,100*(1-MIN(Liq_{c}/Ref_Liq,1)),100),"")', "n_mad")
        x.F(ws, a("Score risque résiduel"), f'IF({a("ADMISSIBLE")},IF(Tol_USD>0,100*(1-MIN(Res_{c}/Tol_USD,1)),IF(Res_{c}<=0.000001,100,0)),"")', "n_mad")
        x.F(ws, a("Score simplicité"), f'IF({a("ADMISSIBLE")},Simp_{c},"")', "n_mad")
        x.F(ws, a("SCORE GLOBAL"), f'IF({a("ADMISSIBLE")},(W_Cout*{a("Score coût")}+W_Liq*{a("Score liquidité")}+W_Risque*{a("Score risque résiduel")}+W_Simpl*{a("Score simplicité")})/W_Somme,"")', "k_mad")
        x.nm(f"Score_{c}", ws, a("SCORE GLOBAL"), f"Score global de la stratégie {c}")
        x.F(ws, a("Clé de classement (score − coût × 1e-9)"), f'IF({a("ADMISSIBLE")},{a("SCORE GLOBAL")}-Tot_{c}*0.000000001,"")', "n_r6")
        x.F(ws, a("RANG"), f'IF({a("ADMISSIBLE")},RANK({a("Clé de classement (score − coût × 1e-9)")},{rngc("Clé de classement (score − coût × 1e-9)")},0),"")', "ctr")
    ws.conditional_format(f"C{g('Paiement intégral du fournisseur à J0')}:G{g('ADMISSIBLE')}", {"type": "cell", "criteria": "==", "value": "TRUE", "format": x.fm["ok"]})
    ws.conditional_format(f"C{g('Paiement intégral du fournisseur à J0')}:G{g('ADMISSIBLE')}", {"type": "cell", "criteria": "==", "value": "FALSE", "format": x.fm["bad"]})
    ws.conditional_format(f"C{g('Alerte / motif')}:G{g('Alerte / motif')}", {"type": "text", "criteria": "begins with", "value": "Exclue", "format": x.fm["bad"]})
    ws.conditional_format(f"C{g('Alerte / motif')}:G{g('Alerte / motif')}", {"type": "text", "criteria": "begins with", "value": "Alerte", "format": x.fm["amb"]})
    rk = rngc("RANG")
    hdr = "$C$4:$G$4"
    ws.write("B27", "Résultat de la décision", x.fm["sec"]); ws.write("C27", "", x.fm["sec"]); ws.write("D27", "", x.fm["sec"])
    outs = [("Reco_Code", "Code de la stratégie recommandée", f'IF(ISNUMBER(MATCH(1,{rk},0)),INDEX({hdr},MATCH(1,{rk},0)),"Aucune")', "k_txt"),
            ("Reco_Libelle", "Libellé", f'IF(Reco_Code="Aucune","Aucune stratégie admissible",Reco_Code&" - "&INDEX($C$3:$G$3,MATCH(Reco_Code,{hdr},0)))', "k_txt"),
            ("Reco_Cost", "Coût total de la recommandée (MAD)", f'IF(Reco_Code="Aucune",0,INDEX({rngc("Coût total (MAD)")},MATCH(Reco_Code,{hdr},0)))', "k_mad"),
            ("Reco_Liq", "Liquidité immobilisée à J0 (MAD)", f'IF(Reco_Code="Aucune",0,CHOOSE(MATCH(Reco_Code,{hdr},0),Liq_A,Liq_B,Liq_C,Liq_D,Liq_E))', "k_mad"),
            ("Reco_Res", "Exposition résiduelle (USD)", f'IF(Reco_Code="Aucune",0,CHOOSE(MATCH(Reco_Code,{hdr},0),Res_A,Res_B,Res_C,Res_D,Res_E))', "k_mad"),
            ("Reco_Score", "Score global (0-100)", f'IF(Reco_Code="Aucune",0,INDEX({rngc("SCORE GLOBAL")},MATCH(Reco_Code,{hdr},0)))', "k_mad"),
            ("Second_Code", "Code de la deuxième stratégie", f'IF(ISNUMBER(MATCH(2,{rk},0)),INDEX({hdr},MATCH(2,{rk},0)),"Aucune")', "k_txt"),
            ("Second_Score", "Score de la deuxième", f'IF(Second_Code="Aucune",0,INDEX({rngc("SCORE GLOBAL")},MATCH(Second_Code,{hdr},0)))', "n_mad"),
            ("N_Adm", "Nombre de stratégies admissibles", f'COUNTIF({rngc("ADMISSIBLE")},TRUE)', "n_int")]
    for i, (nm_, lab, f, fm) in enumerate(outs):
        r = 28 + i
        ws.write(f"B{r}", lab, x.fm["lab"]); x.F(ws, f"C{r}", f, fm); x.nm(nm_, ws, f"C{r}", lab)
    r = 45
    ws.merge_range(f"B{r}:G{r}", "Robustesse du classement aux pondérations (résultat FIGÉ du moteur Python : 2 000 tirages de Dirichlet, graine 7)", x.fm["sec"])
    if robustness:
        for c in CODES:
            ws.write(f"{COLS[c]}{r + 1}", c, x.fm["h"])
            ws.write(f"{COLS[c]}{r + 2}", float(robustness.get(c, 0.0)), x.fm["n_pct"])
        ws.write(f"B{r + 1}", "Stratégie", x.fm["hl"]); ws.write(f"B{r + 2}", "Part des tirages où elle arrive première", x.fm["lab"])
    ch = x.wb.add_chart({"type": "column"})
    ch.add_series({"name": "Score global", "categories": x.rng(ws, "C4", "G4"), "values": x.rng(ws, f"C{g('SCORE GLOBAL')}", f"G{g('SCORE GLOBAL')}"),
                   "points": [{"fill": {"color": SC[c]}} for c in CODES], "data_labels": {"value": True, "num_format": "0.0"}})
    ch.set_title({"name": "Score global des stratégies admissibles", "name_font": {"size": 11}}); ch.set_legend({"none": True}); ch.set_y_axis({"min": 0, "max": 100}); ch.set_size({"width": 520, "height": 280})
    ws.insert_chart("E27", ch)
    return R


def sheet_17(x: XL, texts: dict):
    ws = x.new("17_Recommendation", "Recommandation et plan d'action", "Texte généré par formules à partir des résultats : il change si les paramètres changent.", {"B": 30, "C": 130})
    lines = [
        ("Stratégie recommandée", '="La stratégie recommandée est « "&Reco_Libelle&" »."', "k_txt"),
        ("Justification chiffrée", '=IF(Reco_Code="Aucune","Aucune stratégie ne satisfait simultanément les contraintes obligatoires : assouplir une contrainte ou négocier un instrument complémentaire.",'
                                  '"Coût économique total à J+"&Jours&" : "&ROUND(Reco_Cost,2)&" MAD ; trésorerie MAD immobilisée à J0 : "&ROUND(Reco_Liq,2)&" MAD ; exposition résiduelle : "&ROUND(Reco_Res,2)&" USD ; score "&ROUND(Reco_Score,1)&"/100.")', "txtw"),
        ("Comparaison", '=IF(Second_Code="Aucune","Aucune autre stratégie admissible.","Elle devance la stratégie "&Second_Code&" ("&ROUND(Reco_Score,1)&" points contre "&ROUND(Second_Score,1)&").")', "txtw"),
        ("Contraintes", '=IF(Reco_Code="Aucune","","Paiement intégral du fournisseur à J0, encaissement client neutralisé, limites de financement respectées, exposition résiduelle dans la tolérance de "&ROUND(Tol_USD,2)&" USD.")', "txtw"),
    ]
    for i, c in enumerate(CODES):
        lines.append((f"Statut de {c}", f'=IF(Adm_{c},"{c} - admissible (score "&ROUND(Score_{c},1)&")","{c} - EXCLUE : "&INDEX(\'16_Decision\'!$C$12:$G$12,{i + 1}))', "txtw"))
    for i, (lab, f, fm) in enumerate(lines):
        r = 4 + i
        ws.write(f"B{r}", lab, x.fm["labb"]); x.F(ws, f"C{r}", f[1:], fm); ws.set_row(r - 1, 32 if fm == "txtw" else 24)
    r = 4 + len(lines) + 1
    ws.merge_range(f"B{r}:C{r}", "Conditions bancaires et risques de la stratégie recommandée", x.fm["sec"])
    tb = r + 6        # table des textes par stratégie (en dessous)
    ws.write(f"B{r + 1}", "Conditions bancaires", x.fm["labb"])
    x.F(ws, f"C{r + 1}", f'IF(Reco_Code="Aucune","",INDEX($C${tb + 1}:$C${tb + 5},MATCH(Reco_Code,$B${tb + 1}:$B${tb + 5},0)))', "txtw")
    ws.write(f"B{r + 2}", "Risques restants", x.fm["labb"])
    x.F(ws, f"C{r + 2}", f'IF(Reco_Code="Aucune","",INDEX($D${tb + 1}:$D${tb + 5},MATCH(Reco_Code,$B${tb + 1}:$B${tb + 5},0)))', "txtw")
    ws.set_row(r, 60); ws.set_row(r + 1, 60)
    ws.set_column("D:D", 90)
    ws.write(f"B{tb}", "Code", x.fm["h"]); ws.write(f"C{tb}", "Conditions bancaires (issues du moteur)", x.fm["h"]); ws.write(f"D{tb}", "Risques (issus du moteur)", x.fm["h"])
    for i, c in enumerate(CODES):
        ws.write(f"B{tb + 1 + i}", c, x.fm["ctr"]); ws.write(f"C{tb + 1 + i}", texts[c]["bank"], x.fm["txtw"]); ws.write(f"D{tb + 1 + i}", texts[c]["risk"], x.fm["txtw"])
        ws.set_row(tb + i, 62)
    r = tb + 6
    ws.merge_range(f"B{r}:C{r}", "Plan d'action (stratégie D : emprunt USD + terme sur intérêts) - à adapter si une autre stratégie est retenue", x.fm["sec"])
    plan = [("J-10 à J-5", "Négocier avec la banque la ligne USD de 100 000 USD sur 60 jours et la cotation du terme sur ≈ 750 USD ; vérifier le montant minimum et la marge."),
            ("J-5 à J-1", "Constituer le dossier d'adossement (facture fournisseur, contrat client) conformément aux règles de l'Office des changes ; faire valider par la banque."),
            ("J0", "Tirer le prêt USD, payer le fournisseur, acheter à terme les intérêts au cours convenu."),
            ("J+30", "Point de suivi : relance du client, vérification de la date d'encaissement (risque de retard)."),
            ("J+60", "Encaissement du client, remboursement du capital, livraison des USD du terme : coût garanti."),
            ("Plan B", "Si la banque refuse le terme sur petit montant : stratégie C (exposition de 750 USD) ou stratégie E (swap financé par emprunt MAD).")]
    for i, (when, what) in enumerate(plan):
        ws.write(f"B{r + 1 + i}", when, x.fm["labb"]); ws.write(f"C{r + 1 + i}", what, x.fm["txtw"]); ws.set_row(r + i, 30)
    ws.merge_range(f"B{r + 8}:C{r + 9}", "Points à vérifier hors modèle : acceptation et conditions de la banque, texte en vigueur de l'Instruction générale des opérations de change (Office des changes), "
                                          "effet éventuel du statut de zone franche. Ces éléments n'ont pas été vérifiés auprès d'une banque.", x.fm["note"])


def sheet_18(x: XL):
    ws = x.new("18_Dashboard", "Tableau de bord", "Indicateurs et graphiques liés aux feuilles de calcul (se mettent à jour avec les paramètres).",
               {"B": 28, "C": 22, "D": 3, "E": 28, "F": 22, "G": 3, "H": 28, "I": 22})
    tiles = [("B", "Stratégie recommandée", "Reco_Libelle", "k_txt"), ("E", "Coût total de la recommandée (MAD)", "Reco_Cost", "k_mad"), ("H", "Liquidité immobilisée à J0 (MAD)", "Reco_Liq", "k_mad")]
    tiles2 = [("B", "Économie de payer en USD vs EUR (MAD)", "Eco_USD", "k_mad"), ("E", "Terme USD/MAD acheteur / vendeur", None, None), ("H", "Statut de validation", "Statut_Validation", "k_txt")]
    for col, lab, nm_, fm in tiles + tiles2:
        r = 4 if (col, lab, nm_, fm) in tiles else 7
        c2 = chr(ord(col) + 1)
        ws.write(f"{col}{r}", lab, x.fm["hl"]); ws.write(f"{c2}{r}", "", x.fm["hl"])
        if nm_:
            ws.merge_range(f"{col}{r + 1}:{c2}{r + 1}", "", x.fm[fm]); x.F(ws, f"{col}{r + 1}", nm_, fm)
        else:
            ws.merge_range(f"{col}{r + 1}:{c2}{r + 1}", "", x.fm["k_txt"]); x.F(ws, f"{col}{r + 1}", 'ROUND(Fwd_USD_Bid,4)&" / "&ROUND(Fwd_USD_Ask,4)', "k_txt")
        ws.set_row(r, 26)
    x.cf_status(ws, "H8", "VALIDÉ", "ÉCART")
    ch = x.wb.add_chart({"type": "column", "subtype": "stacked"})
    for lab, col, color in (("Nominal", "E", "#3B82F6"), ("Financement", "F", ORANGE), ("Opportunité", "G", CYAN), ("Frais", "H", "#A78BFA"), ("Retard", "I", RED)):
        ch.add_series({"name": lab, "categories": "='10_Comparison'!$B$5:$B$9", "values": f"='10_Comparison'!${col}$5:${col}$9", "fill": {"color": color}, "gap": 70})
    ch.set_title({"name": "Coût par stratégie", "name_font": {"size": 11}}); ch.set_legend({"position": "bottom"}); ch.set_size({"width": 560, "height": 300})
    ws.insert_chart("B11", ch)
    ch2 = x.wb.add_chart({"type": "column"})
    for k, c in enumerate(CODES):
        ch2.add_series({"name": c, "categories": "='11_Scenarios'!$B$5:$B$9", "values": f"='11_Scenarios'!${_scol(k)}$5:${_scol(k)}$9", "fill": {"color": SC[c]}})
    ch2.set_title({"name": "Coût par scénario de cours", "name_font": {"size": 11}}); ch2.set_legend({"position": "bottom"}); ch2.set_size({"width": 560, "height": 300})
    ws.insert_chart("F11", ch2)
    ch3 = x.wb.add_chart({"type": "scatter", "subtype": "straight"})
    for k, c in enumerate(CODES):
        col = xl_col_to_name(2 + k)
        ch3.add_series({"name": c, "categories": "='12_Sensitivity'!$B$37:$B$61", "values": f"='12_Sensitivity'!${col}$37:${col}$61", "line": {"color": SC[c], "width": 2.25}})
    ch3.set_title({"name": "Payoff selon le cours acheteur futur", "name_font": {"size": 11}}); ch3.set_legend({"position": "bottom"})
    ch3.set_x_axis({"num_format": "0.0", "min": 8.6}); ch3.set_size({"width": 560, "height": 300})
    ws.insert_chart("B27", ch3)
    ch4 = x.wb.add_chart({"type": "column"})
    ch4.add_series({"name": "Effectif", "categories": "='14_Monte_Carlo'!$M$19:$M$38", "values": "='14_Monte_Carlo'!$O$19:$O$38", "fill": {"color": RED}, "gap": 10})
    ch4.set_title({"name": "Distribution simulée du coût de A", "name_font": {"size": 11}}); ch4.set_legend({"none": True}); ch4.set_x_axis({"num_format": "#,##0"}); ch4.set_size({"width": 560, "height": 300})
    ws.insert_chart("F27", ch4)
    ch5 = x.wb.add_chart({"type": "column"})
    ch5.add_series({"name": "Score", "categories": "='16_Decision'!$C$4:$G$4", "values": "='16_Decision'!$C$20:$G$20", "points": [{"fill": {"color": SC[c]}} for c in CODES], "data_labels": {"value": True, "num_format": "0.0"}})
    ch5.set_title({"name": "Score multicritère (admissibles)", "name_font": {"size": 11}}); ch5.set_legend({"none": True}); ch5.set_y_axis({"min": 0, "max": 100}); ch5.set_size({"width": 560, "height": 300})
    ws.insert_chart("B43", ch5)
    ch6 = x.wb.add_chart({"type": "bar"})
    ch6.add_series({"name": "Δ bas", "categories": "='13_Tornado'!$B$21:$B$30", "values": "='13_Tornado'!$C$21:$C$30", "fill": {"color": CYAN}, "overlap": 100, "gap": 40})
    ch6.add_series({"name": "Δ haut", "categories": "='13_Tornado'!$B$21:$B$30", "values": "='13_Tornado'!$D$21:$D$30", "fill": {"color": ORANGE}})
    ch6.set_y_axis({"reverse": True, "label_position": "low"}); ch6.set_title({"name": "Tornado de la stratégie choisie", "name_font": {"size": 11}}); ch6.set_legend({"position": "bottom"}); ch6.set_size({"width": 560, "height": 300})
    ws.insert_chart("F43", ch6)


REFS = [  # (libellé, nom Excel, valeur de référence du dossier / recalcul indépendant, tolérance, format)
    ("Coût du paiement en USD (MAD)", "Cout_USD_MAD", 994000.00, 0.01, "n_mad"),
    ("Coût du paiement en EUR (MAD)", "Cout_EUR_MAD", 997280.00, 0.01, "n_mad"),
    ("Économie en payant en USD (MAD)", "Eco_USD", 3280.00, 0.01, "n_mad"),
    ("EUR/USD croisé acheteur", "Cross_Bid", 1.086519, 0.000001, "n_r6"),
    ("EUR/USD croisé vendeur", "Cross_Ask", 1.094949, 0.000001, "n_r6"),
    ("USD/MAD à terme acheteur", "Fwd_USD_Bid", 9.867246, 0.000001, "n_r6"),
    ("USD/MAD à terme vendeur", "Fwd_USD_Ask", 9.923543, 0.000001, "n_r6"),
    ("Encaissement du swap (MAD)", "Swap_Recu", 986724.57, 0.01, "n_mad"),
    ("Coût nominal du swap (MAD)", "Swap_Nominal", 7275.43, 0.01, "n_mad"),
    ("Intérêts de financement MAD (MAD)", "Swap_Int_MAD", 4970.00, 0.01, "n_mad"),
    ("Swap financé par emprunt MAD (MAD)", "Swap_E_Total", 12245.43, 0.01, "n_mad"),
    ("Intérêts de l'emprunt USD (USD)", "Int_USD", 750.00, 0.01, "n_mad"),
    ("Remboursement de l'emprunt USD (USD)", "Remb_USD", 100750.00, 0.01, "n_mad"),
    ("Exposition résiduelle (USD)", "Manquant_USD", 750.00, 0.01, "n_mad"),
    ("Emprunt USD + terme sur intérêts (MAD)", "Cout_D_Ref", 7442.66, 0.01, "n_mad"),
]


def sheet_19(x: XL, pyvals: dict | None):
    ws = x.new("19_Validation", "Validation : valeurs de référence du dossier et écart Excel / Python", "Les références sont les valeurs attendues du dossier (recalculées indépendamment à la calculatrice). Valides pour les paramètres académiques par défaut.",
               {"B": 44, "C": 18, "D": 18, "E": 14, "F": 12, "G": 12, "H": 18, "I": 14, "J": 12})
    for j, h in enumerate(("Indicateur", "Valeur de référence", "Valeur Excel", "Écart", "Tolérance", "Statut", "Valeur Python", "Écart Excel − Python", "Statut Python")):
        ws.write(3, 1 + j, h, x.fm["h"])
    ws.set_row(3, 32)
    for i, (lab, nm_, ref, tol, fm) in enumerate(REFS):
        r = 5 + i
        ws.write(f"B{r}", lab, x.fm["lab"]); ws.write(f"C{r}", ref, x.fm[fm]); x.F(ws, f"D{r}", nm_, fm)
        x.F(ws, f"E{r}", f"D{r}-C{r}", "n_r6"); ws.write(f"F{r}", tol, x.fm["n_r6"])
        x.F(ws, f"G{r}", f'IF(ABS(E{r})<=F{r},"OK","ÉCART")', "ctr")
        pv = (pyvals or {}).get(nm_)
        if pv is not None:
            ws.write(f"H{r}", float(pv), x.fm[fm])
            x.F(ws, f"I{r}", f"D{r}-H{r}", "n_r6"); x.F(ws, f"J{r}", f'IF(ABS(I{r})<=F{r},"OK","ÉCART")', "ctr")
    last = 4 + len(REFS)
    x.cf_status(ws, f"G5:G{last}"); x.cf_status(ws, f"J5:J{last}")
    r = last + 2
    ws.write(f"B{r}", "Paramètres du cas de référence ?", x.fm["labb"])
    x.F(ws, f"C{r}", 'AND(Mode_Donnees="Académique",Pay_USD=100000,Recv_USD=100000,Alt_EUR=92000,Jours=60,Base=360,Retard=0,MAD_Dep=0.025,MAD_Bor=0.03,EUR_Dep=0.018,EUR_Bor=0.022,USD_Dep=0.04,USD_Bor=0.045,'
                 'Acad_USD_Bid=9.9,Acad_USD_Ask=9.94,Acad_EUR_Bid=10.8,Acad_EUR_Ask=10.84,Decal_Terme=0)', "ctr")
    ws.write(f"B{r + 1}", "Nombre d'écarts", x.fm["lab"]); x.F(ws, f"C{r + 1}", f'COUNTIF(G5:G{last},"ÉCART")+COUNTIF(J5:J{last},"ÉCART")', "n_int")
    ws.write(f"B{r + 2}", "STATUT GLOBAL", x.fm["labb"])
    x.F(ws, f"C{r + 2}", f'IF(NOT(C{r}),"HORS CAS DE RÉFÉRENCE",IF(C{r + 1}=0,"VALIDÉ","ÉCART"))', "k_txt")
    x.nm("Statut_Validation", ws, f"C{r + 2}", "Statut global de la validation")
    x.cf_status(ws, f"C{r + 2}", "VALIDÉ", "ÉCART")
    ws.merge_range(f"B{r + 4}:J{r + 6}", "Hors du cas de référence (paramètres modifiés), la comparaison aux valeurs du dossier n'a plus de sens : le statut devient « HORS CAS DE RÉFÉRENCE ». "
                                          "Les valeurs Python sont celles du moteur de l'application au moment de la génération du fichier ; elles ne sont pas recalculées dans Excel.", x.fm["note"])


def sheet_20(x: XL, R: dict):
    ws = x.new("20_Audit", "Contrôles de cohérence automatiques", "Chaque test renvoie VRAI/FAUX puis un statut ; le statut global est repris en page d'accueil.", {"B": 78, "C": 14, "D": 14})
    for j, h in enumerate(("Contrôle", "Résultat", "Statut")):
        ws.write(3, 1 + j, h, x.fm["h"])
    checks = [
        ("Coût de la feuille 09 = coût par expression complète (A à E)", f"SUMPRODUCT(ABS('09_Strategies'!C{R['dif']}:G{R['dif']}))<0.000001"),
        ("Anti double comptage : opportunité et emprunt jamais cumulés (A, B, E) ; pas d'opportunité sur C et D",
         "AND(NOT(AND(COpp_A>0.000000001,CFin_A>0.000000001)),NOT(AND(COpp_B>0.000000001,CFin_B>0.000000001)),NOT(AND(COpp_E>0.000000001,CFin_E>0.000000001)),COpp_C<=0.000000001,COpp_D<=0.000000001)"),
        ("Cotations : vendeur ≥ acheteur (USD/MAD, EUR/MAD)", "AND(USD_Ask>=USD_Bid,EUR_Ask>=EUR_Bid)"),
        ("Taux : placement ≤ emprunt (MAD, EUR, USD)", "AND(MAD_Dep<=MAD_Bor,EUR_Dep<=EUR_Bor,USD_Dep<=USD_Bor)"),
        ("Cours à terme : acheteur ≤ vendeur (USD, EUR)", "AND(Fwd_USD_Bid<=Fwd_USD_Ask,Fwd_EUR_Bid<=Fwd_EUR_Ask)"),
        ("Cours croisé : acheteur ≤ vendeur", "Cross_Bid<=Cross_Ask"),
        ("Cours futur cohérent (acheteur > 0, vendeur ≥ acheteur)", "AND(Fut_Bid>0,Fut_Ask>=Fut_Bid)"),
        ("Paramètres valides (montants > 0, durée ≥ 1, base 360/365, couverture dans [0 ; 1], retard ≥ 0)",
         "AND(Pay_USD>0,Recv_USD>0,Alt_EUR>0,Jours>=1,OR(Base=360,Base=365),Couverture>=0,Couverture<=1,Retard>=0)"),
        ("Pondérations : somme strictement positive", "W_Somme>0"),
        ("Coûts affines : a + b × cours futur = coût total (A à E)",
         "AND(" + ",".join(f"ABS(Aff_a_{c}+Aff_b_{c}*Fut_Bid-Tot_{c})<0.000001" for c in CODES) + ")"),
        ("Position nominale : écart encaissement − paiement = position nette", "ABS(Pos_Nette-(Recv_USD-Pay_USD))<0.000001"),
        ("Tornado : coût de base = coût de la feuille 09 pour la stratégie choisie", "ABS(Tornado_Base-CHOOSE(Tornado_Pos,Tot_A,Tot_B,Tot_C,Tot_D,Tot_E))<0.000001"),
        ("Décision : la stratégie recommandée (si elle existe) est admissible", 'OR(Reco_Code="Aucune",INDEX(\'16_Decision\'!$C$11:$G$11,MATCH(Reco_Code,\'16_Decision\'!$C$4:$G$4,0)))'),
        ("Simulation : volatilité ≥ 0 et tirages disponibles", f"AND(Vol_Ann>=0,MC_N={N_MC})"),
    ]
    for i, (lab, f) in enumerate(checks):
        r = 5 + i
        ws.write(f"B{r}", lab, x.fm["labw"]); x.F(ws, f"C{r}", f, "ctr"); x.F(ws, f"D{r}", f'IF(C{r},"OK","ÉCART")', "ctr")
        ws.set_row(r - 1, 28)
    last = 4 + len(checks)
    x.cf_status(ws, f"D5:D{last}")
    ws.write(f"B{last + 2}", "STATUT GLOBAL DES CONTRÔLES", x.fm["labb"])
    x.F(ws, f"C{last + 2}", f'IF(COUNTIF(D5:D{last},"ÉCART")=0,"COHÉRENT","INCOHÉRENT")', "k_txt")
    x.nm("Statut_Audit", ws, f"C{last + 2}", "Statut global des contrôles d'audit")
    x.cf_status(ws, f"C{last + 2}", "COHÉRENT", "INCOHÉRENT")


DOC = [
    ("Objet", "Modèle de calcul autonome pour comparer cinq façons de financer un paiement fournisseur de 100 000 USD à J0 financé par un encaissement client de 100 000 USD à J+60 (Dossier 4) : A achat spot sans couverture, B swap sur trésorerie propre, C emprunt USD (intérêts non couverts) - solutions du dossier - ; D emprunt USD + terme sur intérêts, E swap financé par emprunt MAD - stratégies complémentaires, distinguées des solutions du dossier."),
    ("Conventions", "Intérêts simples ; base ACT/360 par défaut (configurable 365) ; monnaie de référence MAD ; coût économique total valorisé à J+période ; précision pleine en interne, arrondi à l'affichage uniquement."),
    ("Cours à terme", "F_bid = S_bid·(1+i_MAD,placement·t)/(1+i_devise,emprunt·t) ; F_ask = S_ask·(1+i_MAD,emprunt·t)/(1+i_devise,placement·t). Cours croisé EUR/USD : bid = EUR/MAD bid ÷ USD/MAD ask ; ask = EUR/MAD ask ÷ USD/MAD bid."),
    ("Stratégies", "A : achat de USD au cours vendeur à J0, revente au cours acheteur futur. B : achat spot + vente à terme (cours à terme acheteur) ; trésorerie propre → coût d'opportunité au taux de placement MAD. C : emprunt USD au taux d'emprunt USD ; l'encaissement rembourse le capital, les intérêts sont achetés au comptant au cours vendeur futur. D : comme C mais intérêts achetés à terme au cours à terme vendeur. E : comme B mais décaissement financé par emprunt MAD (coût d'emprunt)."),
    ("Anti double comptage", "Le coût d'opportunité de la trésorerie et le coût d'un emprunt ne sont jamais additionnés sur le même montant (contrôle en feuille 20)."),
    ("Décision", "Contraintes obligatoires d'abord (fournisseur payé à J0, encaissement client neutralisé, limites de financement, exposition résiduelle ≤ tolérance), puis scores sur les seules stratégies admissibles : coût = coût minimum ÷ coût ; liquidité = 1 − liquidité immobilisée ÷ décaissement MAD ; risque = 1 − exposition ÷ tolérance ; simplicité = jugement. Pondérations modifiables, normalisées automatiquement."),
    ("Hypothèses non fournies par le dossier", "Lignes de crédit (1,5 M MAD ; 150 000 USD), plafond de liquidité (100 000 MAD), tolérance d'exposition résiduelle (1 %), scores de simplicité, pondérations 30/35/25/10, volatilité de 6 % : toutes sont des HYPOTHÈSES pédagogiques modifiables en feuille 01."),
    ("Données de marché", "Mode Académique = données du dossier. Mode Marché = cours de référence moyens Bank Al-Maghrib (relevé manuel du 13/12/2026, valeurs du 11/12/2026) + spread hypothétique ; ce ne sont pas des cotations exécutables. Les taux d'intérêt restent ceux du dossier. Aucune actualisation automatique, aucune connexion externe."),
    ("Limites", "Pas de dérive ni de queues épaisses dans la simulation ; volatilité non estimée sur données historiques ; coût du retard approximé par le roll-over des intérêts ; commissions nulles par défaut ; produit à terme sur ≈ 750 USD à confirmer auprès d'une banque ; pas de risque de contrepartie chiffré."),
    ("Points non vérifiés", "Texte en vigueur de l'Instruction générale des opérations de change (Office des changes) et conditions d'adossement des couvertures ; effet du statut de zone franche ; conditions réelles des banques (seuils minimum, marges, garanties). À confirmer auprès de l'Office des changes et de la banque."),
    ("Fonctions utilisées", "SI, ET, OU, MIN, MAX, INDEX, EQUIV, CHOISIR, SOMME.SI.ENS/NB.SI.ENS, RANG, CENTILE, MOYENNE.SI, SOMMEPROD, ARRONDI, EXP, RACINE, ECARTYPE, MEDIANE (noms anglais dans le fichier). Pas de macro, pas de Power Query, pas de Solveur, pas de XLOOKUP/LET."),
    ("Protection", "Feuilles protégées sans mot de passe (Révision > Ôter la protection de la feuille). Seules les cellules jaunes sont modifiables."),
    ("Version", "Modèle généré par le moteur de l'application (module services/excel_model.py) ; les valeurs en cache ont été calculées indépendamment puis comparées au moteur Python (feuille 19)."),
]


def sheet_21(x: XL):
    ws = x.new("21_Documentation", "Documentation du modèle", "Méthode, formules, hypothèses, limites et points non vérifiés.", {"B": 30, "C": 140})
    for i, (t, txt) in enumerate(DOC):
        r = 4 + i
        ws.write(f"B{r}", t, x.fm["labb"]); ws.write(f"C{r}", txt, x.fm["txtw"]); ws.set_row(r - 1, max(30, 15 * (len(txt) // 125 + 1)))


def sheet_22(x: XL):
    ws = x.new("22_Data_Dictionary", "Dictionnaire des plages nommées", "Généré automatiquement : chaque plage nommée utilisée dans les formules.", {"B": 22, "C": 22, "D": 10, "E": 12, "F": 80})
    for j, h in enumerate(("Nom", "Feuille", "Cellule", "Type", "Description")):
        ws.write(3, 1 + j, h, x.fm["h"])
    for i, (n, sh, cell, desc, kind) in enumerate(sorted(x.names, key=lambda t: (t[1], t[0]))):
        r = 5 + i
        ws.write(f"B{r}", n, x.fm["lab"]); ws.write_url(f"C{r}", f"internal:'{sh}'!{cell}", x.fm["link"], sh)
        ws.write(f"D{r}", cell, x.fm["ctr"]); ws.write(f"E{r}", kind, x.fm["ctr"]); ws.write(f"F{r}", desc, x.fm["lab"])
    ws.autofilter(3, 1, 4 + len(x.names), 5)
    ws.freeze_panes(4, 0)
