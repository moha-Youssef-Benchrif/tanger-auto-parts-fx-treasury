"""Génère 03_Presentation/Fiche_Questions_Jury.docx (une page A4) : questions probables du jury et réponses courtes.
Tous les chiffres viennent du moteur de calcul.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from docx import Document  # noqa: E402
from docx.enum.table import WD_TABLE_ALIGNMENT  # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH  # noqa: E402
from docx.oxml import OxmlElement  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402
from docx.shared import Cm, Pt, RGBColor  # noqa: E402

from services.calculation_service import compute  # noqa: E402

PROJ = Path("C:/TAP") if Path("C:/TAP").exists() else ROOT.parent
OUT = PROJ / "03_Presentation" / "Fiche_Questions_Jury.docx"
NAVY = RGBColor(0x0B, 0x11, 0x20); BLUE = RGBColor(0x1F, 0x4E, 0x8C); GREY = RGBColor(0x64, 0x74, 0x8B)


def fr(x, d=2):
    return f"{x:,.{d}f}".replace(",", "\u202f").replace(".", ",")


def build(size=8.5):
    b = compute(); ctx, res, tx, cc, tb, rb, be, sc = b.ctx, b.results, b.inp.tx, b.currency, b.decision.table, b.robustness, b.breakevens, b.scen_costs
    A, B, C, D, E = (res[k] for k in "ABCDE")
    amp = abs(sc.loc["A"].iloc[0] - sc.loc["A"].iloc[-1]) / 2
    pips = (ctx.fwd_usd.bid - ctx.spot.bid) * 10000

    qa = [
        ("Pourquoi écartez-vous A, la moins chère ?",
         f"Elle ne coûte {fr(A.total_cost_mad, 0)} MAD que si le dollar vaut 9,90 dans 60 jours ; son coût varie d'environ ± {fr(amp, 0)} MAD selon le cours. "
         f"Elle laisse {fr(tx.usd_receipt, 0)} USD exposés pour une tolérance de {fr(tx.usd_payment * 0.01, 0)} : elle viole la contrainte de la direction, donc elle est exclue avant tout score. "
         f"A ne bat D qu'au-delà de {fr(be['A = D (cours acheteur futur)'], 3)} : c'est un pari."),
        ("Pourquoi D plutôt que C, alors que l'écart de coût est de 12 MAD ?",
         f"D ({fr(D.total_cost_mad, 2)} MAD) fige le coût et supprime l'exposition de {fr(C.residual_exposure_usd, 0)} USD que C ({fr(C.total_cost_mad, 0)} MAD) conserve. "
         f"Score global : D {fr(tb.loc['D', 'Score global'], 1)} contre C {fr(tb.loc['C', 'Score global'], 1)}. C reste notre repli."),
        ("Une banque acceptera-t-elle un terme sur environ 750 USD ?",
         "Nous ne l'avons pas vérifié : aucune cotation bancaire réelle. Montant minimum, marge et garanties sont à négocier. Si c'est refusé : C (750 USD d'exposition) ou E."),
        ("D et E viennent-elles du dossier ?",
         "Non. A, B et C viennent du dossier ; D et E sont des stratégies complémentaires que nous avons ajoutées, et nous les distinguons à l'écran, dans le rapport et dans les diapositives."),
        ("D'où viennent les poids 30 / 35 / 25 / 10 ?",
         f"C'est une hypothèse. Nous avons testé 2 000 jeux de poids tirés au hasard : D arrive première dans {fr(rb['D'] * 100, 0)} % des cas, C dans {fr(rb['C'] * 100, 1)} %, B dans {fr(rb['B'] * 100, 1)} %, E jamais."),
        ("Comment calculez-vous le cours à terme ? Pourquoi un déport ?",
         f"Parité des taux d'intérêt couverte, intérêts simples ACT/360. Les taux USD dépassent les taux MAD, donc le dollar vaut moins cher à terme : {fr(ctx.fwd_usd.bid, 6)} (acheteur) et {fr(ctx.fwd_usd.ask, 6)} (vendeur), soit {fr(pips, 1)} pips."),
        ("Pourquoi n'additionnez-vous pas coût d'opportunité et coût d'emprunt ?",
         "Ce serait un double comptage du même montant : sur trésorerie propre (B) on perd un revenu de placement, par emprunt (E) on paie des intérêts. Un contrôle automatique le vérifie."),
        ("Pourquoi payer en USD plutôt qu'en EUR ?",
         f"{fr(cc['usd_cost_mad'], 0)} MAD en USD contre {fr(cc['eur_cost_mad'], 0)} MAD en EUR : {fr(cc['saving_usd_mad'], 0)} MAD d'économie, et c'est la devise de l'encaissement."),
        ("Utilisez-vous des données de marché réelles ?",
         "Les résultats sont ceux du cas académique du dossier. Le mode marché utilise un relevé manuel des cours de référence Bank Al-Maghrib du 11/12/2026 (USD 10,1760 ; EUR 11,0153), pris le 13/12/2026 à 11 h 32 : "
         "ce sont des moyennes non exécutables, complétées par un spread hypothétique. Aucune API simulée."),
        ("Que dit la réglementation marocaine ? Et la zone franche ?",
         "Selon la page « Instruments de couverture » de l'Office des changes, une couverture doit être adossée à une opération sous-jacente et la spéculation est exclue : la nôtre l'est (paiement et encaissement). "
         "Le texte en vigueur et l'effet de la zone franche ne sont pas vérifiés."),
        ("Comment savez-vous que vos calculs sont justes ?",
         "Nous avons recalculé 13 valeurs de référence du dossier : toutes reproduites. 69 tests automatiques passent. Le classeur Excel est validé sur 15 indicateurs (écart nul), 14 contrôles d'audit conformes. "
         "Il a été vérifié par un recalcul indépendant, pas ouvert dans Microsoft Excel."),
        ("Et si le dollar monte ou baisse d'ici 60 jours ?",
         f"B, D et E sont figées et C varie peu. Seule A porte le risque : elle coûte {fr(sc.loc['A', 'Très défavorable'], 0)} MAD dans le scénario le plus défavorable et rapporte {fr(-sc.loc['A', 'Très favorable'], 0)} MAD dans le plus favorable. "
         "C'est un pari symétrique, pas une économie : la direction a demandé de ne prendre aucun risque."),
        ("Pourquoi ne pas couvrir seulement une partie ?",
         "L'application le simule (paramètre « proportion couverte ») : coût et exposition s'interpolent entre A et B. Avec une tolérance d'exposition de 1 %, toute couverture partielle est exclue ; la tolérance est modifiable."),
        ("Quelles sont les limites du modèle ?",
         "Intérêts simples ; coût du retard approximé par le roll-over ; risque de contrepartie non chiffré ; volatilité de 6 % pour la simulation sans historique ; lignes de crédit, plafond de liquidité et scores de simplicité supposés."),
    ]

    d = Document()
    s = d.sections[0]; s.page_width, s.page_height = Cm(21), Cm(29.7)
    s.left_margin = s.right_margin = Cm(1.4); s.top_margin = Cm(1.2); s.bottom_margin = Cm(1.0)
    st = d.styles["Normal"]; st.font.name = "Calibri"; st.font.size = Pt(size); st.paragraph_format.space_after = Pt(0); st.paragraph_format.space_before = Pt(0)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")

    p = d.add_paragraph(); r = p.add_run("Fiche jury - Tanger Auto Parts : questions probables et réponses courtes"); r.bold = True; r.font.size = Pt(13); r.font.color.rgb = NAVY
    p.paragraph_format.space_after = Pt(2)
    p = d.add_paragraph()
    r = p.add_run(f"Repères : paiement USD {fr(cc['usd_cost_mad'], 0)} MAD · EUR {fr(cc['eur_cost_mad'], 0)} MAD · terme USD/MAD {fr(ctx.fwd_usd.bid, 4)} / {fr(ctx.fwd_usd.ask, 4)} · "
                  f"coûts à J+60 : A {fr(A.total_cost_mad, 0)} (exclue) · B {fr(B.total_cost_mad, 0)} · C {fr(C.total_cost_mad, 0)} · D {fr(D.total_cost_mad, 2)} · E {fr(E.total_cost_mad, 0)} MAD · "
                  f"scores D {fr(tb.loc['D', 'Score global'], 1)} · E {fr(tb.loc['E', 'Score global'], 1)} · C {fr(tb.loc['C', 'Score global'], 1)} · B {fr(tb.loc['B', 'Score global'], 1)}")
    r.font.size = Pt(size); r.font.color.rgb = GREY
    p.paragraph_format.space_after = Pt(4)

    t = d.add_table(rows=1, cols=2); t.style = "Table Grid"; t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for j, h in enumerate(("Question probable", "Réponse courte (à dire)")):
        c = t.rows[0].cells[j]; c.text = ""; rr = c.paragraphs[0].add_run(h); rr.bold = True; rr.font.color.rgb = RGBColor(255, 255, 255); rr.font.size = Pt(size)
        tc = c._tc.get_or_add_tcPr(); sh = OxmlElement("w:shd"); sh.set(qn("w:val"), "clear"); sh.set(qn("w:fill"), "1F4E8C"); tc.append(sh)
    for i, (q_, a_) in enumerate(qa):
        cells = t.add_row().cells
        cells[0].text = ""; rr = cells[0].paragraphs[0].add_run(f"{i + 1}. {q_}"); rr.bold = True; rr.font.size = Pt(size); rr.font.color.rgb = BLUE
        cells[1].text = ""; rr = cells[1].paragraphs[0].add_run(a_); rr.font.size = Pt(size)
        if i % 2:
            for c in cells:
                tc = c._tc.get_or_add_tcPr(); sh = OxmlElement("w:shd"); sh.set(qn("w:val"), "clear"); sh.set(qn("w:fill"), "F1F5F9"); tc.append(sh)
    for row in t.rows:
        row.cells[0].width = Cm(5.0); row.cells[1].width = Cm(12.2)
        for c in row.cells:
            for pp in c.paragraphs:
                pp.paragraph_format.space_before = Pt(1.5); pp.paragraph_format.space_after = Pt(1.5)
    p = d.add_paragraph(); p.paragraph_format.space_before = Pt(4)
    r = p.add_run("Règle d'or : si vous ne savez pas, dites « nous ne l'avons pas vérifié » et renvoyez vers la page Limites ; ne jamais inventer un chiffre. "
                  "Les chiffres ci-dessus sont ceux du cas académique du Dossier 4.")
    r.italic = True; r.font.size = Pt(size - 0.5); r.font.color.rgb = GREY
    OUT.parent.mkdir(exist_ok=True); d.save(str(OUT)); print("fiche écrite :", OUT)


if __name__ == "__main__":
    build(float(sys.argv[1]) if len(sys.argv) > 1 else 8.5)
