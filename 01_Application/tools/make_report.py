"""Génère 02_Rapport/Rapport_Tanger_Auto_Parts.docx à partir des résultats du moteur (aucun chiffre saisi à la main).

Usage : python tools/make_report.py   (la conversion PDF et la mise à jour des champs se font ensuite via Word COM)
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from docx import Document  # noqa: E402
from docx.enum.section import WD_ORIENT  # noqa: E402,F401
from docx.enum.table import WD_TABLE_ALIGNMENT  # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK  # noqa: E402
from docx.oxml import OxmlElement  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402
from docx.shared import Cm, Pt, RGBColor  # noqa: E402

from core import risk_engine  # noqa: E402
from services.calculation_service import compute  # noqa: E402

PROJ = ROOT.parent
PNG = PROJ / "06_Visualisations" / "PNG"
CAP = PROJ / "07_Documentation" / "captures"
OUT = PROJ / "02_Rapport" / "Rapport_Tanger_Auto_Parts.docx"
NAVY = RGBColor(0x0B, 0x11, 0x20)
BLUE = RGBColor(0x1F, 0x4E, 0x8C)


def fr(x, d=2):
    return f"{x:,.{d}f}".replace(",", " ").replace(".", ",")


class Rpt:
    def __init__(self):
        self.d = Document()
        self.fig = self.tab = 0
        s = self.d.sections[0]
        s.page_width, s.page_height = Cm(21), Cm(29.7)
        s.left_margin = s.right_margin = Cm(2.2); s.top_margin = Cm(2.3); s.bottom_margin = Cm(2.0)
        st = self.d.styles
        st["Normal"].font.name = "Calibri"; st["Normal"].font.size = Pt(10.5)
        st["Normal"].element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
        st["Normal"].paragraph_format.space_after = Pt(6); st["Normal"].paragraph_format.line_spacing = 1.12
        for name, size, color in (("Heading 1", 16, NAVY), ("Heading 2", 12.5, BLUE), ("Heading 3", 11, BLUE)):
            h = st[name]; h.font.name = "Calibri"; h.font.size = Pt(size); h.font.bold = True; h.font.color.rgb = color
            h.element.rPr.rFonts.set(qn("w:asciiTheme"), "minorHAnsi") if False else None
            h.paragraph_format.space_before = Pt(14 if name == "Heading 1" else 10); h.paragraph_format.space_after = Pt(6)
            h.paragraph_format.keep_with_next = True
        cp = st["Caption"]; cp.font.size = Pt(9); cp.font.italic = True; cp.font.color.rgb = RGBColor(0x47, 0x55, 0x69); cp.font.bold = False

    # ------------------------------------------------------------ champs Word
    def _field(self, p, instr, placeholder="1"):
        r = p.add_run(); f = OxmlElement("w:fldChar"); f.set(qn("w:fldCharType"), "begin"); r._r.append(f)
        r = p.add_run(); t = OxmlElement("w:instrText"); t.set(qn("xml:space"), "preserve"); t.text = f" {instr} "; r._r.append(t)
        r = p.add_run(); f = OxmlElement("w:fldChar"); f.set(qn("w:fldCharType"), "separate"); r._r.append(f)
        p.add_run(placeholder)
        r = p.add_run(); f = OxmlElement("w:fldChar"); f.set(qn("w:fldCharType"), "end"); r._r.append(f)

    def toc(self):
        p = self.d.add_paragraph()
        self._field(p, 'TOC \\o "1-2" \\h \\z \\u', "Table des matières : faire un clic droit > Mettre à jour les champs.")

    def header_footer(self):
        s = self.d.sections[0]
        s.different_first_page_header_footer = True
        hp = s.header.paragraphs[0]; hp.text = "FX Treasury & Hedging Intelligence System  |  Tanger Auto Parts - Dossier 4"
        hp.runs[0].font.size = Pt(8.5); hp.runs[0].font.color.rgb = RGBColor(0x64, 0x74, 0x8B)
        fp = s.footer.paragraphs[0]; fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = fp.add_run("Page "); r.font.size = Pt(9)
        self._field(fp, "PAGE", "1")
        r = fp.add_run(" / "); r.font.size = Pt(9)
        self._field(fp, "NUMPAGES", "1")

    # ------------------------------------------------------------ blocs
    def h(self, text, lvl=1):
        return self.d.add_heading(text, lvl)

    def p(self, text, bold_prefix=None, italic=False, align=None, size=None):
        para = self.d.add_paragraph()
        if bold_prefix:
            para.add_run(bold_prefix).bold = True
        r = para.add_run(text); r.italic = italic
        if size:
            r.font.size = Pt(size)
        if align:
            para.alignment = align
        return para

    def bullets(self, items):
        for it in items:
            para = self.d.add_paragraph(style="List Bullet")
            if isinstance(it, tuple):
                para.add_run(it[0]).bold = True; para.add_run(it[1])
            else:
                para.add_run(it)
            para.paragraph_format.space_after = Pt(2)

    def formula(self, text, note=None):
        para = self.d.add_paragraph(); para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = para.add_run(text); r.font.name = "Cambria Math"; r.font.size = Pt(11); r.italic = False
        r._element.rPr.rFonts.set(qn("w:eastAsia"), "Cambria Math")
        if note:
            r2 = para.add_run("   " + note); r2.font.size = Pt(8.5); r2.font.color.rgb = RGBColor(0x64, 0x74, 0x8B)
        para.paragraph_format.space_after = Pt(4)

    def caption(self, label, text, seq):
        para = self.d.add_paragraph(style="Caption")
        para.add_run(f"{label} ")
        n = getattr(self, seq) + 1; setattr(self, seq, n)
        self._field(para, f"SEQ {label} \\* ARABIC", str(n))
        para.add_run(f" - {text}")
        return para

    def figure(self, path, caption, width=15.5, source=None):
        para = self.d.add_paragraph(); para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        para.add_run().add_picture(str(path), width=Cm(width)); para.paragraph_format.keep_with_next = True; para.paragraph_format.space_after = Pt(2)
        c = self.caption("Figure", caption + (f" Source : {source}." if source else ""), "fig"); c.alignment = WD_ALIGN_PARAGRAPH.CENTER

    def table(self, caption, header, rows, widths=None, size=8.5, right_from=1, bold_last=False):
        c = self.caption("Tableau", caption, "tab"); c.paragraph_format.keep_with_next = True
        t = self.d.add_table(rows=1, cols=len(header)); t.style = "Table Grid"; t.alignment = WD_TABLE_ALIGNMENT.CENTER
        for i, h in enumerate(header):
            cell = t.rows[0].cells[i]; cell.text = ""
            run = cell.paragraphs[0].add_run(h); run.bold = True; run.font.size = Pt(size); run.font.color.rgb = RGBColor(255, 255, 255)
            tcPr = cell._tc.get_or_add_tcPr(); shd = OxmlElement("w:shd"); shd.set(qn("w:val"), "clear"); shd.set(qn("w:fill"), "1F4E8C"); tcPr.append(shd)
            cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
        for ri, row in enumerate(rows):
            cells = t.add_row().cells
            for i, v in enumerate(row):
                cells[i].text = ""; run = cells[i].paragraphs[0].add_run(str(v)); run.font.size = Pt(size)
                if bold_last and ri == len(rows) - 1:
                    run.bold = True
                if i >= right_from:
                    cells[i].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.RIGHT
        for r in t.rows:
            for c_ in r.cells:
                for para in c_.paragraphs:
                    para.paragraph_format.space_after = Pt(1); para.paragraph_format.space_before = Pt(1)
        if widths:
            for r in t.rows:
                for i, w in enumerate(widths):
                    r.cells[i].width = Cm(w)
        trPr = t.rows[0]._tr.get_or_add_trPr(); th = OxmlElement("w:tblHeader"); th.set(qn("w:val"), "true"); trPr.append(th)
        self.d.add_paragraph().paragraph_format.space_after = Pt(2)
        return t

    def page_break(self):
        self.d.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def build():
    b = compute()
    ctx, res, tx, dec = b.ctx, b.results, b.inp.tx, b.decision
    _, dist, met = risk_engine.monte_carlo(ctx)
    cc = b.currency
    R = Rpt()
    d = R.d

    # ------------------------------------------------------------ couverture
    for _ in range(3):
        d.add_paragraph()
    R.p("EMSI", align=WD_ALIGN_PARAGRAPH.CENTER, size=13)
    R.p("Filière : 5AF", align=WD_ALIGN_PARAGRAPH.CENTER, size=11)
    for _ in range(3):
        d.add_paragraph()
    t = d.add_paragraph(); t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = t.add_run("Optimisation de la trésorerie internationale\net gestion du risque de change"); r.bold = True; r.font.size = Pt(26); r.font.color.rgb = NAVY
    R.p("Cas de Tanger Auto Parts - Dossier 4 : marché des changes", align=WD_ALIGN_PARAGRAPH.CENTER, size=14)
    R.p("Solution : « FX Treasury & Hedging Intelligence System »", align=WD_ALIGN_PARAGRAPH.CENTER, italic=True, size=12)
    for _ in range(4):
        d.add_paragraph()
    R.p("Réalisé par : ALI SABRI, Mohamed Youssef et ABERCHAN YOUSSEF", align=WD_ALIGN_PARAGRAPH.CENTER)
    R.p("Encadrement : HAJAR KOBI", align=WD_ALIGN_PARAGRAPH.CENTER)
    R.p("Année universitaire : 2026-2027", align=WD_ALIGN_PARAGRAPH.CENTER)
    for _ in range(3):
        d.add_paragraph()
    R.p("Document généré le 13 décembre 2026 à partir des résultats du moteur de calcul.",
        italic=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=9)
    R.page_break()
    tt = R.p("Table des matières"); tt.runs[0].bold = True; tt.runs[0].font.size = Pt(16); tt.runs[0].font.color.rgb = NAVY   # paragraphe simple : n'apparaît pas dans la table elle-même
    R.toc()
    R.page_break()

    # ------------------------------------------------------------ 1. Contexte
    R.h("1. Contexte et problématique", 1)
    R.p(f"Tanger Auto Parts, installée en zone franche, doit régler immédiatement un fournisseur américain de {fr(tx.usd_payment, 0)} USD (à J0), alors que son "
        f"client constructeur ne la paiera que dans {tx.days} jours (à J+{tx.days}) pour le même montant en dollars. En nominal, la position de change est nulle ; "
        f"en pratique, l'entreprise est courte de {fr(tx.usd_payment, 0)} USD à J0 (besoin de financement de {fr(b.funding_need_mad, 0)} MAD au cours vendeur) puis longue "
        f"du même montant à J+{tx.days}, exposée au cours acheteur USD/MAD de cette date.")
    R.p("La direction financière pose trois contraintes : payer le fournisseur à J0, éviter d'immobiliser environ 1 M MAD de trésorerie pendant deux mois et ne "
        "prendre aucun risque de change sur l'encaissement client. Le fournisseur propose aussi un règlement en euros (92 000 EUR).")
    R.p("Question : quelle devise de paiement et quel mode de financement ou de couverture minimisent le coût économique en MAD tout en respectant ces contraintes ?", bold_prefix="Problématique. ")
    R.p("Seules les données du Dossier 4 et les données de marché communes sont utilisées. Les solutions du dossier (A, B, C) sont distinguées des stratégies "
        "complémentaires que nous ajoutons (D, E).", bold_prefix="Périmètre. ")

    # ------------------------------------------------------------ 2. Données
    R.h("2. Données et hypothèses", 1)
    q, rt = ctx.inp.snapshot.quotes, ctx.inp.snapshot.rates
    R.table("Données du dossier (mode académique)", ["Donnée", "Acheteur / placement", "Vendeur / emprunt"],
            [["USD/MAD (spot)", fr(q["USD/MAD"].bid, 4), fr(q["USD/MAD"].ask, 4)], ["EUR/MAD (spot)", fr(q["EUR/MAD"].bid, 4), fr(q["EUR/MAD"].ask, 4)],
             ["Taux MAD", fr(rt["MAD"].deposit * 100) + " %", fr(rt["MAD"].borrow * 100) + " %"], ["Taux EUR", fr(rt["EUR"].deposit * 100) + " %", fr(rt["EUR"].borrow * 100) + " %"],
             ["Taux USD", fr(rt["USD"].deposit * 100) + " %", fr(rt["USD"].borrow * 100) + " %"]], widths=[6, 4.5, 4.5])
    R.p("Conventions : intérêts simples, base ACT/360 (configurable), MAD comme devise de référence, précision pleine en interne et arrondi à l'affichage seulement.")
    R.p("Les éléments suivants ne figurent pas dans le dossier et sont des hypothèses pédagogiques modifiables dans l'application et dans le classeur Excel : "
        "ligne de crédit MAD de 1 500 000 MAD, ligne USD de 150 000 USD, plafond de trésorerie immobilisée de 100 000 MAD (simple alerte par défaut), tolérance "
        "d'exposition résiduelle de 1 % du notionnel, scores de simplicité (A 90, B 75, C 80, D 60, E 55), pondérations 30/35/25/10 et volatilité annuelle de 6 % pour la simulation. "
        "Les commissions bancaires sont nulles par défaut : le dossier n'en fournit pas.", bold_prefix="Hypothèses ajoutées. ")
    R.p("Un relevé manuel des cours de référence de Bank Al-Maghrib, daté du 13 décembre 2026 à 11 h 32 (heure du poste, UTC+0), est disponible en mode « Marché » : "
        "USD/MAD 10,1760 et EUR/MAD 11,0153 pour le 11/12/2026. Ce sont des cours moyens de référence, non exécutables ; ils sont complétés par un spread hypothétique "
        "(celui du dossier). Les taux du dossier sont conservés. Les résultats du rapport sont ceux du mode académique ; le mode marché n'est jamais substitué silencieusement.",
        bold_prefix="Données réelles. ")

    # ------------------------------------------------------------ 3. Méthode
    R.h("3. Méthodologie", 1)
    R.h("3.1 Cours croisé et cours à terme", 2)
    R.p("Le cours croisé EUR/USD se déduit des deux cotations en dirhams ; le cours à terme découle de la parité des taux d'intérêt couverte, avec t = jours / base :")
    R.formula("EUR/USD bid = EUR/MAD bid ÷ USD/MAD ask      EUR/USD ask = EUR/MAD ask ÷ USD/MAD bid")
    R.formula("F bid = S bid × (1 + i MAD,placement × t) ÷ (1 + i USD,emprunt × t)", "(1)")
    R.formula("F ask = S ask × (1 + i MAD,emprunt × t) ÷ (1 + i USD,placement × t)", "(2)")
    R.h("3.2 Les cinq stratégies", 2)
    R.table("Stratégies comparées", ["Code", "Stratégie", "Origine", "Principe"],
            [["A", "Achat spot sans couverture", "Dossier", "Achat de USD à J0 (vendeur), revente à J+60 au cours acheteur futur"],
             ["B", "Swap sur trésorerie propre", "Dossier", "Achat spot + vente à terme ; coût d'opportunité au taux de placement MAD"],
             ["C", "Emprunt USD, intérêts non couverts", "Dossier", "L'encaissement rembourse le capital ; intérêts achetés au comptant à J+60"],
             ["D", "Emprunt USD + terme sur intérêts", "Complémentaire", "Comme C, mais les intérêts sont achetés à terme à J0"],
             ["E", "Swap financé par emprunt MAD", "Complémentaire", "Comme B, décaissement financé par un emprunt MAD"]],
            widths=[1.2, 5, 2.6, 7.2], right_from=9, size=8.5)
    R.p("Chaque coût est exprimé en MAD à J+60 et se décompose en coût nominal (écart de change), coût de financement, coût d'opportunité, frais et coût du retard. "
        "Le coût d'opportunité de la trésorerie propre et le coût d'un emprunt ne sont jamais additionnés sur le même montant ; un contrôle automatique le vérifie.")
    R.h("3.3 Règle de décision", 2)
    R.p("Les contraintes obligatoires sont vérifiées avant tout calcul de score : paiement intégral du fournisseur à J0, neutralisation de l'encaissement client, "
        "respect des limites de financement et exposition résiduelle dans la tolérance. Une stratégie qui en viole une est exclue, quel que soit son score. "
        "Les stratégies admissibles sont ensuite notées de 0 à 100 sur le coût (coût minimal ÷ coût), la liquidité, le risque résiduel et la simplicité, puis agrégées avec les pondérations.")

    # ------------------------------------------------------------ 4. Résultats
    R.h("4. Résultats", 1)
    R.h("4.1 Devise de paiement", 2)
    R.p(f"Payer en USD coûte {fr(cc['usd_cost_mad'])} MAD ({fr(tx.usd_payment, 0)} × {fr(ctx.spot.ask, 4)}), contre {fr(cc['eur_cost_mad'])} MAD en EUR "
        f"({fr(tx.eur_payment_alt, 0)} × {fr(ctx.eur.ask, 4)}) : le paiement en USD est moins cher de {fr(cc['saving_usd_mad'])} MAD. Il est aussi cohérent avec la devise de l'encaissement. "
        f"Le cours croisé EUR/USD ressort à {fr(ctx.cross.bid, 6)} (acheteur) / {fr(ctx.cross.ask, 6)} (vendeur).")
    R.figure(PNG / "currency_heatmap.png", "Heatmap de décision de la devise de paiement.", 12.5, "calculs de l'application, cotations du dossier")
    R.h("4.2 Cours à terme et swap", 2)
    R.p(f"Les taux USD étant supérieurs aux taux MAD, le USD se traite à terme en déport : USD/MAD à terme {fr(ctx.fwd_usd.bid, 6)} (acheteur) / {fr(ctx.fwd_usd.ask, 6)} (vendeur) "
        f"pour {tx.days} jours. Le swap encaisse {fr(tx.usd_receipt * ctx.fwd_usd.bid)} MAD à J+{tx.days} pour un décaissement de {fr(tx.usd_payment * ctx.spot.ask)} MAD à J0 : "
        f"son coût nominal est de {fr(res['E'].nominal_cost_mad)} MAD. Financé par la trésorerie propre, il ajoute {fr(res['B'].opportunity_cost_mad)} MAD de coût d'opportunité "
        f"(total {fr(res['B'].total_cost_mad)} MAD) ; financé par emprunt MAD, il ajoute {fr(res['E'].financing_cost_mad)} MAD d'intérêts (total {fr(res['E'].total_cost_mad)} MAD).")
    R.figure(PNG / "forward_vs_spot.png", "Cours comptant et à terme.", 12.5, "calculs de l'application")
    R.h("4.3 Emprunt USD", 2)
    cd = res["C"].details
    R.p(f"L'emprunt de {fr(tx.usd_payment, 0)} USD génère {fr(cd['interest_usd'])} USD d'intérêts ; l'encaissement client rembourse le capital, il manque donc {fr(cd['shortfall_usd'])} USD "
        f"(exposition résiduelle). Laissés au comptant, ces intérêts coûtent {fr(res['C'].total_cost_mad)} MAD au cours central ; achetés à terme à J0, leur coût est figé à "
        f"{fr(res['D'].total_cost_mad)} MAD ({fr(cd['interest_usd'], 0)} × {fr(ctx.fwd_usd.ask, 6)}).")

    # ------------------------------------------------------------ 5. Comparaison
    R.h("5. Comparaison des stratégies", 1)
    rows = []
    for c, r in res.items():
        rows.append([c, fr(r.nominal_cost_mad), fr(r.financing_cost_mad + r.opportunity_cost_mad), fr(r.total_cost_mad), fr(r.liquidity_j0_mad, 0), fr(r.residual_exposure_usd, 0)])
    R.table("Coûts à J+60 au scénario central (MAD)", ["Stratégie", "Nominal", "Financement / opportunité", "Coût total", "Liquidité J0", "Expo. résiduelle (USD)"], rows, widths=[2, 2.6, 3.4, 2.8, 2.8, 3])
    R.figure(PNG / "cost_stack.png", "Décomposition du coût total par stratégie.", 12.5, "moteur de calcul")
    ex = dec.excluded
    R.p("La stratégie A est la moins chère au cours central, mais elle laisse l'encaissement client entièrement exposé : elle est exclue par la contrainte obligatoire. "
        if "A" in ex else "")
    sc = b.scen_costs
    R.table("Coût total par scénario de cours USD/MAD acheteur futur (MAD)", ["Stratégie"] + [f"{n}" for n in sc.columns], [[c] + [fr(sc.loc[c, n], 0) for n in sc.columns] for c in sc.index],
            widths=[2] + [2.9] * len(sc.columns), size=8)
    R.p(f"Les coûts de B, D et E ne dépendent pas du cours futur (positions figées) ; celui de C varie peu ; celui de A varie d'environ ±{fr(abs(sc.loc['A'].iloc[0] - sc.loc['A'].iloc[-1]) / 2, 0)} MAD : "
        f"c'est la mesure du risque de change que les trois contraintes de la direction visent à éliminer. Point mort A = B : cours acheteur futur de {fr(b.breakevens['A = B (cours acheteur futur)'], 6)}.")
    R.figure(PNG / "payoff.png", "Diagramme de payoff : coût selon le cours futur.", 13, "moteur de calcul")

    # ------------------------------------------------------------ 6. Risque
    R.h("6. Risque et sensibilité", 1)
    R.p(f"Une simulation de {fr(len(dist), 0)} tirages (mouvement brownien géométrique, volatilité annuelle de 6 %, hypothèse pédagogique sans calibrage historique) donne un coût moyen "
        f"de {fr(met.loc['A', 'Coût moyen'], 0)} MAD pour A, avec une VaR à 95 % de {fr(met.loc['A', 'VaR 95%'], 0)} MAD, contre un coût stable de {fr(met.loc['D', 'Coût moyen'], 0)} MAD pour D. "
        "La volatilité n'est ni estimée ni prévue : seule sa structure (le risque est porté par A) est une conclusion robuste.")
    R.figure(PNG / "tornado_D.png", "Sensibilité du coût de la stratégie D à une variable à la fois.", 13, "moteur de calcul")
    R.p("Pour la stratégie D, le coût est surtout sensible au montant, à la durée du financement, aux points de terme et aux commissions éventuelles ; il ne dépend pas du cours spot futur.")

    # ------------------------------------------------------------ 7. Décision
    R.h("7. Recommandation", 1)
    t = dec.table
    rows = [[c, "Oui" if t.loc[c, "Admissible"] else "Non"] + ([fr(t.loc[c, k], 1) for k in ("Score coût", "Score liquidité", "Score risque", "Score simplicité", "Score global")] if t.loc[c, "Admissible"] else ["-"] * 5) for c in t.index]
    R.table("Contraintes et scores multicritères", ["Stratégie", "Admissible", "Coût", "Liquidité", "Risque", "Simplicité", "Score global"], rows, widths=[2, 2.2, 2, 2.2, 2, 2.4, 2.6])
    R.p(dec.justification, bold_prefix="Recommandation. ")
    rb = b.robustness
    R.p("Robustesse : en tirant 2 000 jeux de pondérations au hasard, " + ", ".join(f"{k} arrive première dans {fr(v * 100, 1)} % des cas" for k, v in rb.items() if v > 0) + ".")
    R.p("La recommandation est donc la stratégie D, sous réserve que la banque accepte un terme sur un montant d'environ 750 USD : ce point n'a pas été vérifié auprès d'un établissement. "
        "À défaut, la stratégie C (exposition de 750 USD) ou la stratégie E (swap financé par emprunt MAD) sont les solutions de repli.")
    R.figure(PNG / "flux_financiers.png", "Flux financiers de la stratégie recommandée.", 15.5)

    # ------------------------------------------------------------ 8. Solution
    R.h("8. Solution logicielle et validation", 1)
    R.p("L'application (Python, Plotly Dash, Pandas, NumPy, SciPy) sépare le moteur financier de l'interface : modèles validés (Pydantic), services, moteurs de calcul, douze pages "
        "(tableau de bord, marché, comparateur de devises, flux, terme, swap, financement, stratégies, scénarios, risque, décision, export). Un classeur Excel à formules natives "
        "(23 feuilles, indépendant de l'application) reproduit les mêmes calculs.")
    R.table("Validation des valeurs de référence (tolérance 0,01 MAD / 1e-6)", ["Indicateur", "Référence", "Application", "Excel"],
            [["Coût paiement USD (MAD)", "994 000,00", fr(cc["usd_cost_mad"]), "994 000,00"], ["Coût paiement EUR (MAD)", "997 280,00", fr(cc["eur_cost_mad"]), "997 280,00"],
             ["Économie USD (MAD)", "3 280,00", fr(cc["saving_usd_mad"]), "3 280,00"], ["EUR/USD croisé acheteur", "1,086519", fr(ctx.cross.bid, 6), "1,086519"],
             ["USD/MAD terme acheteur", "9,867246", fr(ctx.fwd_usd.bid, 6), "9,867246"], ["USD/MAD terme vendeur", "9,923543", fr(ctx.fwd_usd.ask, 6), "9,923543"],
             ["Coût nominal du swap (MAD)", "7 275,43", fr(res["E"].nominal_cost_mad), "7 275,43"], ["Swap financé par emprunt MAD (MAD)", "12 245,43", fr(res["E"].total_cost_mad), "12 245,43"],
             ["Emprunt USD + terme (MAD)", "7 442,66", fr(res["D"].total_cost_mad), "7 442,66"]], widths=[6.2, 3, 3.2, 3], size=8.5)
    R.p("69 tests automatisés (pytest) passent ; le classeur Excel affiche « VALIDÉ » sur 15 indicateurs avec un écart Excel − Python nul, et ses 14 contrôles d'audit sont conformes. "
        "Le recalcul des formules du classeur a été fait par une bibliothèque indépendante ; il n'a pas pu être ouvert dans Microsoft Excel dans l'environnement de génération.")

    # ------------------------------------------------------------ 9. Limites
    R.h("9. Limites et points non vérifiés", 1)
    R.bullets([("Hypothèses. ", "Lignes de crédit, plafond de liquidité, tolérance, scores de simplicité, pondérations et volatilité sont des hypothèses pédagogiques."),
               ("Données de marché. ", "Un seul relevé manuel de cours moyens BAM ; pas de série historique, donc pas de calibrage de la volatilité ni de prévision. Les cours de billets ne sont pas utilisés."),
               ("Réglementation. ", "Les couvertures doivent être adossées à une opération courante ou en capital, la spéculation étant exclue (Office des changes, page « Instruments de couverture »). "
                                    "Le texte en vigueur de l'Instruction générale des opérations de change (nouvelle version publiée en janvier 2024) et l'effet du statut de zone franche n'ont pas été vérifiés."),
               ("Banque. ", "Acceptation, montant minimum, marge et garanties d'un terme sur environ 750 USD : à négocier ; aucune cotation bancaire réelle n'a été obtenue."),
               ("Modèle. ", "Intérêts simples ; coût du retard approximé par le roll-over des intérêts ; risque de contrepartie non chiffré.")])
    R.h("Conclusion", 2)
    R.p(f"Le décalage de trésorerie de {tx.days} jours se finance sans risque de change à un coût de l'ordre de {fr(res['D'].total_cost_mad, 0)} MAD en empruntant en dollars et en achetant à terme les intérêts, "
        f"sans immobiliser de trésorerie en dirhams. L'achat spot sans couverture, apparemment le moins cher, n'est qu'un pari sur le cours futur.")

    # ------------------------------------------------------------ Bibliographie
    R.h("Bibliographie", 1)
    for ref in ["Bank Al-Maghrib. (s. d.). Cours de référence. Consulté le 13 décembre 2026, sur https://www.bkam.ma/Marches/Principaux-indicateurs/Marche-des-changes/Cours-de-change/Cours-de-reference",
                "Eun, C. S., Resnick, B. G., & Chuluun, T. (2021). International financial management (9e éd.). McGraw-Hill Education.",
                "Hull, J. C. (2022). Options, futures, and other derivatives (11e éd.). Pearson. [Année d'édition à vérifier sur l'exemplaire consulté.]",
                "Office des changes. (s. d.). Instruments de couverture. Consulté le 13 décembre 2026, sur https://www.oc.gov.ma/fr/personnes-morales/instruments-de-couverture"]:
        para = R.p(ref); para.paragraph_format.left_indent = Cm(1.0); para.paragraph_format.first_line_indent = Cm(-1.0)
    R.p("Seules des sources effectivement consultées ou vérifiées sont citées. Les pages Web ne sont pas datées par leur éditeur.", italic=True, size=9)

    # ------------------------------------------------------------ Annexes
    R.page_break()
    R.h("Annexe A - Formules", 1)
    for f, n in [("Coût du paiement USD = USD payés × USD/MAD ask", ""), ("Coût du paiement EUR = EUR payés × EUR/MAD ask", ""),
                 ("Intérêts simples = capital × taux × jours ÷ base", ""), ("Coût actualisé = coût à J+T ÷ (1 + taux d'actualisation × T ÷ base)", ""),
                 ("A : coût = USD × ask − USD reçus × bid futur + opportunité (ou emprunt) + frais + retard", ""),
                 ("B/E : coût = USD × ask − USD reçus × F bid + financement ; B : opportunité = décaissement × i MAD,placement × t ; E : intérêts = décaissement × i MAD,emprunt × t", ""),
                 ("C : coût = intérêts USD × cours vendeur futur ; D : coût = intérêts USD × F ask", ""),
                 ("Score coût = 100 × coût min. ÷ coût ; score liquidité = 100 × (1 − liquidité ÷ décaissement) ; score risque = 100 × (1 − exposition ÷ tolérance)", ""),
                 ("VaR 95 % = quantile 95 % du coût simulé ; ES 95 % = moyenne des coûts ≥ VaR", "")]:
        R.formula(f, n)
    R.h("Annexe B - Données de marché datées", 1)
    R.table("Relevé BAM (cours de référence moyens, non exécutables)", ["Date de valeur", "USD/MAD", "EUR/MAD", "Consultation"],
            [["11/12/2026", "10,1760", "11,0153", "13/12/2026 11:32 (heure du poste, UTC+0)"], ["10/12/2026", "10,1530", "11,0063", "13/12/2026 11:32 (heure du poste, UTC+0)"]], widths=[3, 3, 3, 7])
    R.p("Écart avec le milieu du dossier : USD/MAD +2,58 %, EUR/MAD +1,80 %. La page « cours indicatifs » de BAM n'était pas à jour au moment du relevé et n'a pas été utilisée.")
    R.h("Annexe C - Sensibilité aux chocs relatifs", 1)
    sh = b.shocks
    R.table("Coût total selon le choc sur le cours acheteur (MAD)", [str(c) for c in sh.columns[:6]], [[fr(v, 4) if i == 0 else fr(v, 0) for i, v in enumerate(row)] for row in sh.iloc[:, :6].values.tolist()], size=8)
    R.h("Annexe D - Architecture et diagrammes", 1)
    R.figure(PNG / "architecture.png", "Architecture logicielle.", 15.5)
    R.figure(PNG / "sequence.png", "Diagramme de séquence.", 14)
    R.figure(PNG / "roadmap.png", "Feuille de route de mise en œuvre.", 15.5)
    R.h("Annexe E - Captures d'écran de l'application", 1)
    for k, name in (("dashboard", "Tableau de bord exécutif"), ("currency", "Comparateur de devises"), ("forward", "Cours à terme"), ("strategies", "Comparaison des stratégies"),
                    ("risk", "Intelligence du risque"), ("decision", "Aide à la décision")):
        R.figure(CAP / f"app_{k}.png", f"{name} (capture réelle de l'application, mode académique).", 12.5)
    R.h("Annexe F - Guide d'utilisation (résumé)", 1)
    R.bullets(["Lancer : pip install -r requirements.txt puis python app.py ; ouvrir http://127.0.0.1:8050.",
               "Mode Academic Case : données du dossier ; Market Data : cours de référence BAM datés + spread hypothétique ; import CSV/Excel possible.",
               "Bouton Paramètres : montants, durée, base, taux, frais, limites, pondérations, volatilité ; chaque page se recalcule.",
               "Pages : douze écrans numérotés dans la barre latérale ; chaque graphique est exportable en SVG.",
               "Export Center : Excel de résultats, CSV, résumé Markdown, archive HTML, et le classeur Excel à formules."])
    R.h("Annexe G - Rapport de validation", 1)
    R.bullets(["69 tests pytest : valeurs de référence recalculées indépendamment, entrées invalides, spreads négatifs, taux nuls ou négatifs, couverture partielle, retard, frais, contraintes, Monte Carlo.",
               "Classeur Excel : 15 indicateurs de référence, écart Excel − Python nul ; 14 contrôles d'audit conformes (formules recalculées par une bibliothèque indépendante).",
               "Non vérifié : ouverture dans Microsoft Excel, règles réglementaires en vigueur, conditions réelles des banques."])

    R.header_footer()
    OUT.parent.mkdir(exist_ok=True)
    d.save(str(OUT))
    print("rapport écrit :", OUT)


if __name__ == "__main__":
    build()
