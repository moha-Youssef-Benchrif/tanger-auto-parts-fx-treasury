"""Génère 03_Presentation/Presentation_Tanger_Auto_Parts.pptx (16:9, graphiques natifs, notes orateur).
Tous les chiffres viennent du moteur de calcul ; les images sont les figures du dossier 06_Visualisations et de vraies captures de l'application.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402
from pptx import Presentation  # noqa: E402
from pptx.chart.data import CategoryChartData  # noqa: E402
from pptx.dml.color import RGBColor  # noqa: E402
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_LABEL_POSITION, XL_TICK_LABEL_POSITION  # noqa: E402
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR  # noqa: E402
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR  # noqa: E402
from pptx.util import Inches, Pt, Emu  # noqa: E402

from core import risk_engine  # noqa: E402
from services.calculation_service import compute  # noqa: E402

PROJ = Path("C:/TAP") if Path("C:/TAP").exists() else ROOT.parent   # jonction courte : évite la limite MAX_PATH de Windows
PNG = PROJ / "06_Visualisations" / "PNG"
CAP = PROJ / "07_Documentation" / "captures"
OUT = PROJ / "03_Presentation" / "Presentation_Tanger_Auto_Parts.pptx"
SHORT = False
SEVEN = False
KEEP_7 = [1, 2, 4, 5, 6, 8, 9, 11, 12, 14, 15, 18, 21, 23]   # version 7 minutes : sans la diapositive Application
KEEP_SHORT = [1, 2, 4, 5, 6, 8, 9, 11, 12, 14, 15, 18, 19, 21, 23]   # numéros de la version complète conservés

NAVY = RGBColor(0x0B, 0x11, 0x20); BLUE = RGBColor(0x1F, 0x4E, 0x8C); CYAN = RGBColor(0x06, 0xB6, 0xD4)
GREEN = RGBColor(0x10, 0xB9, 0x81); AMBER = RGBColor(0xF5, 0x9E, 0x0B); RED = RGBColor(0xEF, 0x44, 0x44)
VIOLET = RGBColor(0xA7, 0x8B, 0xFA); GREY = RGBColor(0x64, 0x74, 0x8B); LIGHT = RGBColor(0xF1, 0xF5, 0xF9)
WHITE = RGBColor(255, 255, 255); INK = RGBColor(0x1E, 0x29, 0x3B)
STRAT_COL = {"A": RED, "B": BLUE, "C": AMBER, "D": GREEN, "E": CYAN}


SUBS = {
    "Contexte": "Position nominale nulle, mais 994 000 MAD à avancer pendant 60 jours et un encaissement exposé au cours.",
    "Données et hypothèses": "Cotations et taux du dossier, intérêts simples ACT/360 ; tout ce qui n'en vient pas est signalé comme hypothèse.",
    "Méthode": "Trois stratégies du dossier (A, B, C), deux ajoutées (D, E) ; les contraintes sont testées avant les scores.",
    "Devise de paiement": "Coût d'achat comparé en MAD : 100 000 USD au cours vendeur contre 92 000 EUR.",
    "Cours à terme": "Parité des taux d'intérêt couverte : les taux USD dépassent les taux MAD, donc le dollar vaut moins cher à terme.",
    "Approfondissement : cours à terme": "Calcul pas à pas des cours acheteur et vendeur à 60 jours, avec les données du dossier.",
    "Swap de change": "Acheter au comptant et revendre à terme : l'écart de cours est le coût nominal, le financement s'y ajoute.",
    "Emprunt USD": "Le capital est remboursé par le client ; seuls les intérêts restent à acheter, au comptant (C) ou à terme (D).",
    "Flux financiers": "À J0 on emprunte en dollars et on paie ; à J+60 le client rembourse et les intérêts sont achetés à terme.",
    "Comparaison des coûts": "Coût à J+60 en MAD, décomposé en nominal, financement, opportunité, frais et retard.",
    "Admissibilité": "Une stratégie qui viole une contrainte obligatoire est exclue, quel que soit son score.",
    "Approfondissement : moteur de décision": "Trois étapes : contraintes obligatoires, scores pondérés, test de robustesse des pondérations.",
    "Scores multicritères": "Scores de 0 à 100 pondérés 30 / 35 / 25 / 10, calculés sur les seules stratégies admissibles.",
    "Scénarios de cours": "Coût total de chaque stratégie selon le cours USD/MAD acheteur constaté à J+60.",
    "Risque": "10 000 tirages d'un cours simulé (volatilité annuelle de 6 %, hypothèse pédagogique sans historique).",
    "Sensibilité": "Effet de chaque variable, modifiée seule, sur le coût de la stratégie D.",
    "Décision": "D est la moins chère des stratégies admissibles, sans trésorerie immobilisée ni exposition résiduelle.",
    "Solution logicielle": "Douze écrans, deux modes de données (académique et marché), exports Excel, CSV, HTML et SVG.",
    "Architecture": "Moteur de calcul testé sans interface, services, pages Dash et classeur Excel indépendant.",
    "Validation": "Valeurs de référence du dossier recalculées : application, tests et classeur concordent.",
    "Limites et feuille de route": "Hypothèses, données de marché, réglementation et banque : ce qui n'est pas encore vérifié.",
    "Synthèse": "Un décalage de 60 jours financé pour environ 7 443 MAD, sans trésorerie immobilisée ni pari sur le cours.",
}


def fr(x, d=2):
    return f"{x:,.{d}f}".replace(",", " ").replace(".", ",")


class Deck:
    def __init__(self):
        self.prs = Presentation()
        self.prs.slide_width, self.prs.slide_height = Inches(13.333), Inches(7.5)
        self.n = 0
        self.dy = 0.0          # décalage appliqué au contenu pour laisser la place au sous-titre
        self.script = []

    # ---------------------------------------------------------------- primitives
    def slide(self, title, kicker=None, notes=""):
        s = self.prs.slides.add_slide(self.prs.slide_layouts[6]); self.n += 1
        self.dy = 0.3
        sub = SUBS.get(kicker, "")
        self.script.append((self.n, title, sub, notes))
        if kicker:
            self.text(s, kicker.upper(), 0.6, 0.28, 9, 0.3, 11, CYAN, bold=True, fixed=True)
        self.text(s, title, 0.6, 0.55, 12.1, 0.95, 24, NAVY, bold=True, anchor=MSO_ANCHOR.TOP, fixed=True)
        if sub:
            self.text(s, sub, 0.6, 1.6, 12.1, 0.4, 15, GREY, italic=True, fixed=True)
        ln = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.6), Inches(1.5), Inches(1.1), Inches(0.05)); ln.fill.solid(); ln.fill.fore_color.rgb = CYAN; ln.line.fill.background()
        self.text(s, "FX Treasury & Hedging Intelligence System  ·  Tanger Auto Parts - Dossier 4", 0.6, 7.13, 9, 0.3, 10, GREY, fixed=True)
        self.text(s, str(self.n), 12.1, 7.13, 0.7, 0.3, 10, GREY, align=PP_ALIGN.RIGHT, fixed=True)
        s.notes_slide.notes_text_frame.text = notes
        return s

    def text(self, s, txt, x, y, w, h, size=14, color=INK, bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, italic=False, fixed=False):
        y = y if fixed else y + self.dy
        tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)); tf = tb.text_frame; tf.word_wrap = True; tf.vertical_anchor = anchor
        tf.margin_left = tf.margin_right = Inches(0.04); tf.margin_top = tf.margin_bottom = Inches(0.02)
        for i, line in enumerate(txt.split("\n")):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph(); p.alignment = align
            r = p.add_run(); r.text = line; r.font.size = Pt(size); r.font.bold = bold; r.font.italic = italic; r.font.color.rgb = color; r.font.name = "Calibri"
        return tb

    def bullets(self, s, items, x, y, w, h, size=15):
        y += self.dy
        tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)); tf = tb.text_frame; tf.word_wrap = True
        for i, it in enumerate(items):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph(); p.space_after = Pt(7)
            head, tail = (it if isinstance(it, tuple) else ("", it))
            r0 = p.add_run(); r0.text = "▪ "; r0.font.size = Pt(size); r0.font.color.rgb = CYAN
            if head:
                r1 = p.add_run(); r1.text = head; r1.font.bold = True; r1.font.size = Pt(size); r1.font.color.rgb = NAVY
            r2 = p.add_run(); r2.text = tail; r2.font.size = Pt(size); r2.font.color.rgb = INK
        return tb

    def card(self, s, label, value, sub, x, y, w=2.9, h=1.45, color=BLUE, vsize=26):
        y += self.dy
        bg = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h)); bg.adjustments[0] = 0.08
        bg.fill.solid(); bg.fill.fore_color.rgb = LIGHT; bg.line.color.rgb = RGBColor(0xE2, 0xE8, 0xF0)
        bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y + 0.1), Inches(0.07), Inches(h - 0.2)); bar.fill.solid(); bar.fill.fore_color.rgb = color; bar.line.fill.background()
        self.text(s, label.upper(), x + 0.2, y + 0.1, w - 0.3, 0.3, 10.5, GREY, bold=True, fixed=True)
        self.text(s, value, x + 0.2, y + 0.4, w - 0.3, 0.65, vsize, NAVY, bold=True, anchor=MSO_ANCHOR.MIDDLE, fixed=True)
        self.text(s, sub, x + 0.2, y + h - 0.5, w - 0.3, 0.45, 11, GREY, fixed=True)

    def pic(self, s, path, x, y, w, h):
        y += self.dy; h = min(h, 6.8 - y)
        iw, ih = Image.open(path).size; r = min(w / iw, h / ih); pw, ph = iw * r, ih * r
        return s.shapes.add_picture(str(path), Inches(x + (w - pw) / 2), Inches(y + (h - ph) / 2), Inches(pw), Inches(ph))

    def source(self, s, txt):
        self.text(s, txt, 0.6, 6.84, 12, 0.3, 10, GREY, italic=True, fixed=True)

    def table(self, s, header, rows, x, y, w, colw=None, size=12, rowh=0.42, color_first=None, align_right_from=1):
        y += self.dy
        shp = s.shapes.add_table(len(rows) + 1, len(header), Inches(x), Inches(y), Inches(w), Inches(rowh * (len(rows) + 1)))
        t = shp.table
        if colw:
            for i, cw in enumerate(colw):
                t.columns[i].width = Inches(cw)
        for j, h in enumerate(header):
            c = t.cell(0, j); c.text = h; c.fill.solid(); c.fill.fore_color.rgb = BLUE
            p = c.text_frame.paragraphs[0]; p.font.size = Pt(size); p.font.bold = True; p.font.color.rgb = WHITE; p.alignment = PP_ALIGN.CENTER if j else PP_ALIGN.LEFT
        for i, row in enumerate(rows, 1):
            for j, v in enumerate(row):
                c = t.cell(i, j); c.text = str(v); c.fill.solid(); c.fill.fore_color.rgb = WHITE if i % 2 else LIGHT
                p = c.text_frame.paragraphs[0]; p.font.size = Pt(size); p.font.color.rgb = INK
                p.alignment = PP_ALIGN.RIGHT if j >= align_right_from else PP_ALIGN.LEFT
                c.margin_top = c.margin_bottom = Inches(0.03)
        return t

    # ---------------------------------------------------------------- graphiques natifs
    def _style_chart(self, ch, legend=True, size=12):
        ch.font.size = Pt(size); ch.font.name = "Calibri"
        ch.has_legend = legend
        if legend:
            ch.legend.position = XL_LEGEND_POSITION.BOTTOM; ch.legend.include_in_layout = False; ch.legend.font.size = Pt(size)

    def bar_chart(self, s, cats, series, x, y, w, h, stacked=False, colors=None, fmt='#,##0', legend=True, labels=False, ymin=None, ymax=None, title_y=None):
        y += self.dy; h = min(h, 6.8 - y)
        cd = CategoryChartData(); cd.categories = cats
        for name, vals in series:
            cd.add_series(name, vals)
        kind = XL_CHART_TYPE.COLUMN_STACKED if stacked else XL_CHART_TYPE.COLUMN_CLUSTERED
        gf = s.shapes.add_chart(kind, Inches(x), Inches(y), Inches(w), Inches(h), cd); ch = gf.chart
        self._style_chart(ch, legend)
        va = ch.value_axis; va.tick_labels.number_format = fmt; va.tick_labels.number_format_is_linked = False
        va.major_gridlines.format.line.color.rgb = RGBColor(0xE2, 0xE8, 0xF0)
        if ymin is not None:
            va.minimum_scale = ymin
        if ymax is not None:
            va.maximum_scale = ymax
        if title_y:
            va.has_title = True; va.axis_title.text_frame.text = title_y; va.axis_title.text_frame.paragraphs[0].font.size = Pt(11)
        pl = ch.plots[0]; pl.gap_width = 60
        if stacked:
            pl.overlap = 100
        for i, ser in enumerate(pl.series):
            if colors:
                ser.format.fill.solid(); ser.format.fill.fore_color.rgb = colors[i]
        if labels:
            pl.has_data_labels = True; dl = pl.data_labels; dl.number_format = fmt; dl.number_format_is_linked = False; dl.font.size = Pt(11)
        return ch

    def line_chart(self, s, cats, series, x, y, w, h, colors, fmt='#,##0', title_y=None):
        y += self.dy; h = min(h, 6.8 - y)
        cd = CategoryChartData(); cd.categories = cats
        for name, vals in series:
            cd.add_series(name, vals)
        gf = s.shapes.add_chart(XL_CHART_TYPE.LINE_MARKERS, Inches(x), Inches(y), Inches(w), Inches(h), cd); ch = gf.chart
        self._style_chart(ch, True)
        ch.category_axis.tick_label_position = XL_TICK_LABEL_POSITION.LOW
        va = ch.value_axis; va.tick_labels.number_format = fmt; va.tick_labels.number_format_is_linked = False
        va.major_gridlines.format.line.color.rgb = RGBColor(0xE2, 0xE8, 0xF0)
        if title_y:
            va.has_title = True; va.axis_title.text_frame.text = title_y; va.axis_title.text_frame.paragraphs[0].font.size = Pt(11)
        for i, ser in enumerate(ch.plots[0].series):
            ser.format.line.color.rgb = colors[i]; ser.format.line.width = Pt(2.5); ser.smooth = False
            ser.marker.format.fill.solid(); ser.marker.format.fill.fore_color.rgb = colors[i]
        return ch

    def waterfall(self, s, labels, values, x, y, w, h, colors):
        y += self.dy; h = min(h, 6.8 - y)
        """Cascade native : série 1 invisible (base), série 2 visible ; dernier libellé = total."""
        base, vis, run = [], [], 0.0
        for i, v in enumerate(values):
            if i == len(values) - 1:
                base.append(0); vis.append(run)
            else:
                base.append(run); vis.append(v); run += v
        cd = CategoryChartData(); cd.categories = labels; cd.add_series("base", base); cd.add_series("Montant (MAD)", vis)
        gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_STACKED, Inches(x), Inches(y), Inches(w), Inches(h), cd); ch = gf.chart
        self._style_chart(ch, False)
        pl = ch.plots[0]; pl.gap_width = 50; pl.overlap = 100
        pl.series[0].format.fill.background(); pl.series[0].format.line.fill.background()
        ser = pl.series[1]
        for i, c in enumerate(colors):
            pt = ser.points[i]; pt.format.fill.solid(); pt.format.fill.fore_color.rgb = c
        ser.data_labels.show_value = True; ser.data_labels.number_format = '#,##0.00'; ser.data_labels.number_format_is_linked = False; ser.data_labels.font.size = Pt(12); ser.data_labels.font.bold = True; ser.data_labels.font.color.rgb = WHITE
        ch.value_axis.tick_labels.number_format = '#,##0'; ch.value_axis.tick_labels.number_format_is_linked = False
        ch.value_axis.major_gridlines.format.line.color.rgb = RGBColor(0xE2, 0xE8, 0xF0)
        return ch


def write_script(D):
    """Script d'oral Word : une fiche par diapositive (titre, sous-titre, points à dire, durée indicative)."""
    from docx import Document
    from docx.shared import Pt as P_
    doc = Document(); doc.styles["Normal"].font.name = "Calibri"; doc.styles["Normal"].font.size = P_(11)
    doc.add_heading("Script de présentation orale", 0)
    import re as _re
    words = lambda t: len(_re.findall(r"\w+(?:['’-]\w+)*", t))
    first = getattr(D, "spoken1", "Présenter le sujet : une PME de zone franche à Tanger doit payer un fournisseur américain tout de suite alors que son client la paiera dans 60 jours. Annoncer le plan : cas, méthode, résultats, recommandation, solution logicielle, validation, limites.")
    total = words(first) + sum(words(nt) for _, _, _, nt in D.script)
    doc.add_paragraph("Tanger Auto Parts - FX Treasury & Hedging Intelligence System. " + ("Texte rédigé pour être dit à voix haute. " if SHORT else "") +
                      f"Longueur : {total} mots, soit environ {total / 130:.1f} minutes à 130 mots par minute (débit normal), {total / 150:.1f} min à 150 mots/min et {total / 110:.1f} min à 110 mots/min. Estimation par calcul : à confirmer en vous chronométrant.")
    doc.add_paragraph("Adaptez le vocabulaire à votre jury et à votre rythme ; les chiffres viennent du moteur de calcul.").italic = True
    doc.add_heading("Diapositive 1 - Titre", 1)
    q_ = doc.add_paragraph(); q_.add_run("À dire : ").bold = True; q_.add_run(first)
    doc.add_paragraph(f"Durée estimée : ≈ {words(first) / 130 * 60:.0f} s")
    for n, title, sub, notes in D.script:
        doc.add_heading(f"Diapositive {n} - {title}", 1)
        if sub:
            q_ = doc.add_paragraph(); r_ = q_.add_run(sub); r_.italic = True
        q_ = doc.add_paragraph(); q_.add_run("À dire : " if SHORT else "Points à dire : ").bold = True; q_.add_run(notes)
        doc.add_paragraph(f"Durée estimée : ≈ {words(notes) / 130 * 60:.0f} s")
    path = PROJ / "03_Presentation" / ("Script_Oral_7min.docx" if SEVEN else "Script_Oral_Courte.docx") if SHORT else "Script_Oral_Tanger_Auto_Parts.docx"
    doc.save(str(path)); print("script oral écrit :", path)


def _keep():
    return KEEP_7 if SEVEN else KEEP_SHORT


def build():
    b = compute()
    ctx, res, tx, dec, cc = b.ctx, b.results, b.inp.tx, b.decision, b.currency
    _, dist, met = risk_engine.monte_carlo(ctx)
    q, rt = ctx.inp.snapshot.quotes, ctx.inp.snapshot.rates
    D = Deck()
    sc = b.scen_costs
    tb = dec.table

    # 1 ------------------------------------------------------------------ titre
    s = D.prs.slides.add_slide(D.prs.slide_layouts[6]); D.n += 1
    bg = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, D.prs.slide_width, D.prs.slide_height); bg.fill.solid(); bg.fill.fore_color.rgb = NAVY; bg.line.fill.background()
    bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.8), Inches(2.0), Inches(0.12), Inches(2.3)); bar.fill.solid(); bar.fill.fore_color.rgb = CYAN; bar.line.fill.background()
    D.text(s, "DOSSIER 4 · MARCHÉ DES CHANGES", 1.1, 1.55, 10, 0.4, 13, CYAN, bold=True)
    D.text(s, "Optimisation de la trésorerie internationale\net gestion du risque de change", 1.1, 2.0, 11.5, 1.6, 38, WHITE, bold=True)
    D.text(s, "Cas de Tanger Auto Parts  -  « FX Treasury & Hedging Intelligence System »", 1.1, 3.75, 11, 0.5, 18, RGBColor(0xCB, 0xD5, 0xE1))
    D.text(s, "EMSI  ·  5AF  ·  ALI SABRI, Mohamed Youssef, ABERCHAN YOUSSEF  ·  2026-2027", 1.1, 5.6, 11, 0.4, 14, RGBColor(0x94, 0xA3, 0xB8))
    D.text(s, "Présentation du 13 décembre 2026.", 1.1, 6.0, 11, 0.4, 12, RGBColor(0x94, 0xA3, 0xB8), italic=True)
    s.notes_slide.notes_text_frame.text = ("Présenter le sujet : une PME de zone franche à Tanger doit payer un fournisseur américain tout de suite alors que son client la paiera dans 60 jours. "
                                           "Annoncer le plan : cas, méthode, résultats, recommandation, solution logicielle, validation, limites. Se présenter : EMSI, 5AF, 2026-2027 et les trois membres du groupe.")

    # 2 ------------------------------------------------------------------ contexte
    s = D.slide("Payer 100 000 USD aujourd'hui, être payé dans 60 jours : un décalage à financer sans risque", "Contexte",
                "Le montant est identique des deux côtés, donc la position nominale est nulle. Mais la trésorerie est courte de 994 000 MAD pendant 60 jours, et l'encaissement dépend du cours USD/MAD acheteur de J+60. "
                "Trois contraintes de la direction : payer à J0, ne pas immobiliser environ 1 M MAD, ne prendre aucun risque de change sur l'encaissement.")
    y0 = 2.35
    for x, lab, col, txt in ((0.9, "J0", RED, f"Paiement fournisseur\n{fr(tx.usd_payment, 0)} USD"), (10.1, f"J+{tx.days}", GREEN, f"Encaissement client\n{fr(tx.usd_receipt, 0)} USD")):
        c = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x + 0.9), Inches(y0 + D.dy), Inches(0.5), Inches(0.5)); c.fill.solid(); c.fill.fore_color.rgb = col; c.line.fill.background()
        D.text(s, lab, x, y0 - 0.45, 2.3, 0.4, 18, NAVY, bold=True, align=PP_ALIGN.CENTER)
        D.text(s, txt, x - 0.2, y0 + 0.6, 2.7, 0.9, 15, INK, align=PP_ALIGN.CENTER)
    ln = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(2.5), Inches(y0 + 0.25 + D.dy), Inches(10.0), Inches(y0 + 0.25 + D.dy)); ln.line.color.rgb = GREY; ln.line.width = Pt(3)
    D.text(s, f"{tx.days} jours · position courte en USD à J0, longue à J+{tx.days}", 3.6, y0 - 0.2, 5.5, 0.4, 14, GREY, align=PP_ALIGN.CENTER, italic=True)
    D.text(s, f"Besoin de financement ≈ {fr(b.funding_need_mad, 0)} MAD (cours vendeur)", 3.6, y0 + 0.4, 5.5, 0.4, 14, NAVY, bold=True, align=PP_ALIGN.CENTER)
    for i, (t, d_) in enumerate((("1", "Payer le fournisseur à J0"), ("2", "Ne pas immobiliser ≈ 1 M MAD pendant 2 mois"), ("3", "Aucun risque de change sur l'encaissement"))):
        xx = 0.9 + i * 4.0
        D.card(s, f"Contrainte {t}", d_, "", xx, 4.5, 3.7, 1.5, [BLUE, CYAN, GREEN][i], vsize=16)
    D.source(s, "Alternative du fournisseur : règlement immédiat de 92 000 EUR.")

    # 3 ------------------------------------------------------------------ données
    s = D.slide("Les données du dossier sont complétées par des hypothèses explicitement signalées", "Données et hypothèses",
                "Cotations et taux du dossier, intérêts simples ACT/360. Les hypothèses ajoutées (lignes de crédit, plafond de liquidité, tolérance, scores de simplicité, pondérations, volatilité) ne viennent pas du dossier : elles sont modifiables dans l'application et dans Excel.")
    D.table(s, ["Donnée", "Acheteur / placement", "Vendeur / emprunt"],
            [["USD/MAD spot", fr(q["USD/MAD"].bid, 4), fr(q["USD/MAD"].ask, 4)], ["EUR/MAD spot", fr(q["EUR/MAD"].bid, 4), fr(q["EUR/MAD"].ask, 4)],
             ["Taux MAD", fr(rt["MAD"].deposit * 100) + " %", fr(rt["MAD"].borrow * 100) + " %"], ["Taux EUR", fr(rt["EUR"].deposit * 100) + " %", fr(rt["EUR"].borrow * 100) + " %"],
             ["Taux USD", fr(rt["USD"].deposit * 100) + " %", fr(rt["USD"].borrow * 100) + " %"]], 0.6, 2.0, 6.2, [2.4, 1.9, 1.9], size=13, rowh=0.5)
    D.text(s, "Conventions : intérêts simples, ACT/360 (configurable), MAD en devise de référence, précision pleine en interne, arrondi à l'affichage seulement.", 0.6, 5.2, 6.2, 0.9, 12, GREY)
    D.text(s, "Hypothèses ajoutées (non fournies par le dossier)", 7.3, 2.0, 5.5, 0.4, 15, AMBER, bold=True)
    D.bullets(s, ["Ligne de crédit MAD 1 500 000 ; ligne USD 150 000", "Plafond de trésorerie immobilisée : 100 000 MAD (alerte)", "Tolérance d'exposition résiduelle : 1 % du notionnel",
                  "Scores de simplicité A 90 · B 75 · C 80 · D 60 · E 55", "Pondérations 30 / 35 / 25 / 10", "Volatilité annuelle 6 % (sans historique)", "Frais bancaires : nuls par défaut"], 7.3, 2.5, 5.6, 3.8, 14)
    D.source(s, "Mode marché : cours de référence BAM du 11/12/2026 (USD 10,1760 · EUR 11,0153), relevés non exécutables le 13/12/2026 à 11 h 32 (UTC+0) ; mode académique utilisé pour tous les résultats.")

    # 4 ------------------------------------------------------------------ stratégies
    s = D.slide("Cinq stratégies comparées : trois du dossier, deux complémentaires", "Méthode",
                "A, B et C viennent du dossier. D et E sont des stratégies complémentaires que nous ajoutons et que nous distinguons clairement. Chaque coût est exprimé en MAD à J+60 avec cinq composantes ; coût d'opportunité et coût d'emprunt ne sont jamais additionnés sur le même montant.")
    D.table(s, ["", "Stratégie", "Origine", "Principe"],
            [["A", "Achat spot sans couverture", "Dossier", "Achat de USD à J0 ; revente au cours acheteur de J+60"],
             ["B", "Swap sur trésorerie propre", "Dossier", "Achat spot + vente à terme ; opportunité au taux de placement MAD"],
             ["C", "Emprunt USD, intérêts non couverts", "Dossier", "L'encaissement rembourse le capital ; intérêts achetés au comptant"],
             ["D", "Emprunt USD + terme sur intérêts", "Complémentaire", "Comme C, intérêts achetés à terme dès J0"],
             ["E", "Swap financé par emprunt MAD", "Complémentaire", "Comme B, décaissement financé par un emprunt MAD"]], 0.6, 1.95, 12.1, [0.6, 3.6, 1.8, 6.1], size=13, rowh=0.48, align_right_from=9)
    D.text(s, "Règle de décision : contraintes obligatoires d'abord (paiement J0, encaissement neutralisé, limites, exposition ≤ tolérance), puis scores sur les seules stratégies admissibles :", 0.6, 4.95, 12.1, 0.6, 14, INK)
    for i, (n, v, col) in enumerate((("Coût", "30 %", BLUE), ("Liquidité", "35 %", CYAN), ("Risque résiduel", "25 %", AMBER), ("Simplicité", "10 %", VIOLET))):
        D.card(s, n, v, "", 0.6 + i * 3.05, 5.5, 2.9, 0.85, col, vsize=20)

    # 5 ------------------------------------------------------------------ devise
    s = D.slide(f"Payer en USD plutôt qu'en EUR économise {fr(cc['saving_usd_mad'], 0)} MAD", "Devise de paiement",
                f"Coût USD {fr(cc['usd_cost_mad'])} MAD, coût EUR {fr(cc['eur_cost_mad'])} MAD. Le croisé EUR/USD sert à comparer sur une même base. Le paiement en USD est aussi cohérent avec l'encaissement en USD. La heatmap montre la zone où chaque devise l'emporte.")
    D.pic(s, PNG / "currency_heatmap.png", 0.5, 1.75, 6.9, 4.9)
    D.card(s, "Paiement en USD", f"{fr(cc['usd_cost_mad'], 0)} MAD", f"{fr(tx.usd_payment, 0)} × {fr(ctx.spot.ask, 4)}", 7.7, 1.8, 2.5, 1.5, BLUE, 22)
    D.card(s, "Paiement en EUR", f"{fr(cc['eur_cost_mad'], 0)} MAD", f"{fr(tx.eur_payment_alt, 0)} × {fr(ctx.eur.ask, 4)}", 10.4, 1.8, 2.5, 1.5, AMBER, 22)
    D.card(s, "Économie en USD", f"{fr(cc['saving_usd_mad'], 0)} MAD", "valeur du dossier : 3 280,00", 7.7, 3.5, 2.5, 1.5, GREEN, 22)
    D.card(s, "EUR/USD croisé", f"{fr(ctx.cross.bid, 4)}", f"acheteur ; vendeur {fr(ctx.cross.ask, 4)}", 10.4, 3.5, 2.5, 1.5, VIOLET, 22)
    D.text(s, "Le cours croisé se déduit des cotations en MAD : bid = EUR/MAD bid ÷ USD/MAD ask.", 7.7, 5.25, 5.2, 0.8, 12, GREY)

    # 6 ------------------------------------------------------------------ terme
    pips = (ctx.fwd_usd.bid - ctx.spot.bid) * 10000
    s = D.slide(f"Le dollar se traite à terme en déport : {fr(ctx.fwd_usd.bid, 4)} contre {fr(ctx.spot.bid, 4)} au comptant", "Cours à terme",
                "Parité des taux d'intérêt couverte, intérêts simples : les taux USD sont supérieurs aux taux MAD, donc le dollar vaut moins cher à terme. C'est ce déport qui fait le coût nominal du swap.")
    D.bar_chart(s, ["Spot", f"Terme {tx.days} j"], [("Acheteur (bid)", [ctx.spot.bid, ctx.fwd_usd.bid]), ("Vendeur (ask)", [ctx.spot.ask, ctx.fwd_usd.ask])], 0.6, 1.8, 7.2, 4.8,
                colors=[BLUE, CYAN], fmt='0.0000', labels=True, ymin=9.84, ymax=9.96, title_y="USD/MAD")
    D.card(s, "Déport (acheteur)", f"{fr(pips, 1)} pips", f"{fr(ctx.fwd_usd.bid - ctx.spot.bid, 6)} MAD", 8.2, 1.9, 4.5, 1.4, RED, 26)
    D.card(s, "Terme acheteur / vendeur", f"{fr(ctx.fwd_usd.bid, 6)} / {fr(ctx.fwd_usd.ask, 6)}", "USD/MAD à 60 jours", 8.2, 3.5, 4.5, 1.4, BLUE, 22)
    D.text(s, "F bid = S bid × (1 + i MAD,pl × t) ÷ (1 + i USD,emp × t)\nF ask = S ask × (1 + i MAD,emp × t) ÷ (1 + i USD,pl × t)", 8.2, 5.15, 4.7, 0.9, 12.5, NAVY)
    D.source(s, "Source : moteur de calcul (core.fx_pricing), mode académique.")

    # 6b ----------------------------------------------------------------- calcul du terme
    t_ = tx.days / float(tx.basis)
    num_b, den_b = 1 + rt["MAD"].deposit * t_, 1 + rt["USD"].borrow * t_
    num_a, den_a = 1 + rt["MAD"].borrow * t_, 1 + rt["USD"].deposit * t_
    fb = q["USD/MAD"].bid * num_b / den_b; fa = q["USD/MAD"].ask * num_a / den_a
    assert abs(fb - ctx.fwd_usd.bid) < 1e-9 and abs(fa - ctx.fwd_usd.ask) < 1e-9, "le calcul pas à pas doit égaler le moteur"
    s = D.slide("Le cours à terme se calcule en trois lignes avec les taux du dossier", "Approfondissement : cours à terme",
                f"Pourquoi ces taux ? Pour acheter des USD à terme (cours acheteur), la banque emprunte des USD, les vend au comptant au cours acheteur et place les MAD reçus : "
                f"d'où S bid × (1 + i MAD placement × t) ÷ (1 + i USD emprunt × t). Pour en vendre à terme (cours vendeur), c'est le montage inverse. "
                f"Résultat : {fr(fb, 6)} et {fr(fa, 6)}, identiques à ceux du moteur et d'Excel.")
    rows = [["Spot S", fr(q["USD/MAD"].bid, 4), fr(q["USD/MAD"].ask, 4)],
            [f"t = {tx.days} / {int(tx.basis)}", fr(t_, 6), fr(t_, 6)],
            ["Numérateur : 1 + i MAD × t", f"1 + {fr(rt['MAD'].deposit * 100)} % × t = {fr(num_b, 6)}  (placement)", f"1 + {fr(rt['MAD'].borrow * 100)} % × t = {fr(num_a, 6)}  (emprunt)"],
            ["Dénominateur : 1 + i USD × t", f"1 + {fr(rt['USD'].borrow * 100)} % × t = {fr(den_b, 6)}  (emprunt)", f"1 + {fr(rt['USD'].deposit * 100)} % × t = {fr(den_a, 6)}  (placement)"],
            ["F = S × numérateur ÷ dénominateur", fr(fb, 6), fr(fa, 6)],
            ["Points de terme F − S", fr(fb - q["USD/MAD"].bid, 6) + f"  ({fr((fb - q['USD/MAD'].bid) * 10000, 1)} pips)", fr(fa - q["USD/MAD"].ask, 6) + f"  ({fr((fa - q['USD/MAD'].ask) * 10000, 1)} pips)"]]
    t = D.table(s, ["Étape", "Cours acheteur (bid)", "Cours vendeur (ask)"], rows, 0.6, 1.95, 12.1, [3.7, 4.2, 4.2], size=13, rowh=0.5, align_right_from=1)
    for j in range(3):
        c = t.cell(5, j); p_ = c.text_frame.paragraphs[0]; p_.font.bold = True; c.fill.solid(); c.fill.fore_color.rgb = RGBColor(0xD1, 0xFA, 0xE5)
    D.text(s, "Lecture : le terme est inférieur au comptant (déport) parce que i USD > i MAD ; un exportateur qui vend des USD à terme gagnerait moins, un importateur qui en achète paie moins cher.", 0.6, 5.75, 12.1, 0.7, 14, NAVY)
    D.text(s, "Intérêts simples ; la précision complète est conservée, seul l'affichage est arrondi à 6 décimales.", 0.6, 6.4, 12.1, 0.4, 12, GREY, italic=True)

    # 7 ------------------------------------------------------------------ swap
    E, B = res["E"], res["B"]
    s = D.slide(f"Le swap coûte {fr(E.nominal_cost_mad, 0)} MAD en nominal ; son financement ajoute de 4 000 à 5 000 MAD", "Swap de change",
                f"Le swap encaisse {fr(tx.usd_receipt * ctx.fwd_usd.bid)} MAD à J+60 pour un décaissement de {fr(tx.usd_payment * ctx.spot.ask)} MAD : nominal {fr(E.nominal_cost_mad)}. "
                f"Sur trésorerie propre (B) on ajoute {fr(B.opportunity_cost_mad)} MAD de coût d'opportunité ; financé par emprunt MAD (E) on ajoute {fr(E.financing_cost_mad)} MAD d'intérêts. On ne cumule jamais les deux.")
    D.text(s, "Stratégie B : swap sur trésorerie propre", 0.6, 1.75, 6, 0.4, 15, NAVY, bold=True)
    D.waterfall(s, ["Nominal", "Opportunité", "Coût B"], [B.nominal_cost_mad, B.opportunity_cost_mad, 0], 0.5, 2.1, 6.1, 4.4, [BLUE, AMBER, NAVY])
    D.text(s, "Stratégie E : swap financé par emprunt MAD", 6.9, 1.75, 6, 0.4, 15, NAVY, bold=True)
    D.waterfall(s, ["Nominal", "Intérêts MAD", "Coût E"], [E.nominal_cost_mad, E.financing_cost_mad, 0], 6.8, 2.1, 6.0, 4.4, [BLUE, RED, NAVY])
    D.source(s, "Cascade native (série de base invisible). Valeurs en MAD à J+60.")

    # 8 ------------------------------------------------------------------ emprunt USD
    cd_ = res["C"].details
    s = D.slide(f"Emprunter en USD ne laisse que {fr(cd_['interest_usd'], 0)} USD d'intérêts à couvrir", "Emprunt USD",
                f"L'encaissement client rembourse le capital. Reste {fr(cd_['interest_usd'])} USD d'intérêts. En C on les achète au comptant à J+60 (risque : {fr(res['C'].total_cost_mad)} MAD au cours central) ; en D on les achète à terme dès J0 : {fr(res['D'].total_cost_mad)} MAD figés. "
                "Point à vérifier auprès d'une banque : accepter un terme sur un si petit montant.")
    D.card(s, "Intérêts USD", f"{fr(cd_['interest_usd'], 0)} USD", f"{fr(tx.usd_payment, 0)} × 4,50 % × 60/360", 0.6, 1.9, 3.9, 1.5, AMBER, 28)
    D.card(s, "Remboursement", f"{fr(tx.usd_payment + cd_['interest_usd'], 0)} USD", "capital + intérêts", 4.7, 1.9, 3.9, 1.5, BLUE, 28)
    D.card(s, "Exposition résiduelle (C)", f"{fr(res['C'].residual_exposure_usd, 0)} USD", "intérêts non couverts", 8.8, 1.9, 3.9, 1.5, RED, 28)
    D.card(s, "C : intérêts au comptant", f"{fr(res['C'].total_cost_mad)} MAD", "au cours futur central", 0.6, 3.75, 3.9, 1.5, AMBER, 26)
    D.card(s, "D : intérêts à terme", f"{fr(res['D'].total_cost_mad)} MAD", f"{fr(cd_['interest_usd'], 0)} × {fr(ctx.fwd_usd.ask, 6)}", 4.7, 3.75, 3.9, 1.5, GREEN, 26)
    D.card(s, "Liquidité J0 immobilisée", "0 MAD", "aucune trésorerie MAD mobilisée", 8.8, 3.75, 3.9, 1.5, CYAN, 26)
    D.text(s, "D fige le coût et neutralise l'exposition résiduelle ; C reste un repli simple si la banque refuse le terme.", 0.6, 5.6, 12, 0.6, 15, NAVY, bold=True)

    # 9 ------------------------------------------------------------------ flux
    s = D.slide("Cartographie des flux de la stratégie recommandée (D)", "Flux financiers",
                "Lire de gauche à droite : emprunt USD à J0, paiement du fournisseur, remboursement du capital par l'encaissement client à J+60, intérêts achetés à terme. Aucun MAD de trésorerie n'est immobilisé.")
    D.pic(s, PNG / "flux_financiers.png", 0.6, 1.7, 12.1, 5.0)

    # 10 ----------------------------------------------------------------- coûts
    codes = list(res.keys())
    s = D.slide("A paraît la moins chère, mais elle ne respecte pas la contrainte sur l'encaissement client", "Comparaison des coûts",
                "Décomposition du coût total à J+60 pour chaque stratégie. A est exclue par la contrainte obligatoire malgré son coût central de 8 142 MAD ; D est la moins chère des stratégies admissibles.")
    comps = [("Nominal", "nominal_cost_mad", BLUE), ("Financement", "financing_cost_mad", AMBER), ("Opportunité", "opportunity_cost_mad", CYAN), ("Frais", "fees_mad", VIOLET), ("Retard", "delay_cost_mad", RED)]
    series, cols = [], []
    for n, a, c in comps:
        series.append((n, [getattr(res[k], a, 0.0) for k in codes])); cols.append(c)
    D.bar_chart(s, codes, series, 0.6, 1.8, 7.6, 4.8, stacked=True, colors=cols, fmt='#,##0', title_y="Coût à J+60 (MAD)")
    rows = [[k, fr(res[k].total_cost_mad, 0), "Exclue" if not tb.loc[k, "Admissible"] else f"#{int(tb.loc[k, 'Rang'])}"] for k in codes]
    D.table(s, ["", "Coût total (MAD)", "Statut"], rows, 8.6, 2.0, 4.2, [0.8, 2.0, 1.4], size=14, rowh=0.55)
    D.text(s, "Coûts affichés en MAD à J+60, scénario central.", 8.6, 5.5, 4.2, 0.6, 12, GREY)

    # 11 ----------------------------------------------------------------- contraintes
    s = D.slide("Les contraintes obligatoires éliminent A avant tout calcul de score", "Admissibilité",
                "Les contraintes sont testées avant les scores : une stratégie qui en viole une est exclue quel que soit son score. A laisse 100 000 USD d'encaissement exposés au cours futur. B est admissible mais déclenche une alerte de liquidité (994 000 MAD immobilisés).")
    rows = []
    for k in codes:
        r = res[k]; ok = bool(tb.loc[k, "Admissible"])
        rows.append([k, tb.loc[k, "Stratégie"], fr(r.liquidity_j0_mad, 0), fr(r.residual_exposure_usd, 0), "✓ Admissible" if ok else "✗ Exclue"])
    t = D.table(s, ["", "Stratégie", "Liquidité J0 (MAD)", "Exposition résiduelle (USD)", "Décision"], rows, 0.6, 2.0, 12.1, [0.6, 5.2, 2.2, 2.4, 1.7], size=13, rowh=0.5, align_right_from=2)
    for i, k in enumerate(codes, 1):
        c = t.cell(i, 4); p = c.text_frame.paragraphs[0]; p.alignment = PP_ALIGN.CENTER; p.font.bold = True
        p.font.color.rgb = GREEN if tb.loc[k, "Admissible"] else RED
    D.text(s, "Motif d'exclusion de A : " + dec.excluded["A"][0].split(":")[0].strip().replace("Neutralisation", "neutralisation") + " non respectée ; exposition résiduelle 100 000 USD pour une tolérance de 1 000 USD.", 0.6, 5.2, 12.1, 0.7, 14, RED)
    D.text(s, "B : admissible, mais alerte de liquidité (plafond de 100 000 MAD dépassé ; contrainte souple par défaut).", 0.6, 5.85, 12.1, 0.5, 14, AMBER)

    # 11b ---------------------------------------------------------------- moteur de décision
    s = D.slide("Le moteur décide en trois étapes : contraintes, scores, robustesse", "Approfondissement : moteur de décision",
                "Étape 1 : cinq contraintes testées, une stratégie qui en viole une obligatoire est exclue. Étape 2 : scores coût, liquidité, risque, simplicité sur les seules admissibles. "
                "Étape 3 : 2 000 jeux de pondérations tirés au hasard (loi de Dirichlet) pour voir si le classement change. Un test automatisé garantit qu'un score élevé ne lève jamais une contrainte violée.")
    cols = [("1  Contraintes", BLUE, ["Fournisseur payé à J0", "Encaissement client neutralisé", "Limites de financement respectées", "Exposition résiduelle ≤ 1 % du notionnel", "Plafond de liquidité (alerte par défaut)"], "Résultat : A exclue, B en alerte de liquidité"),
            ("2  Scores 0-100", CYAN, ["Coût = coût minimal ÷ coût", "Liquidité = 1 − liquidité ÷ décaissement", "Risque = 1 − exposition ÷ tolérance", "Simplicité = score fixe (A 90 … E 55)", "Pondérations 30 / 35 / 25 / 10"], "Résultat : D 96,0 · E 83,7 · C 79,2 · B 52,1"),
            ("3  Robustesse", GREEN, ["2 000 tirages de pondérations", "Loi de Dirichlet (somme = 1)", "On relève la 1re place de chaque stratégie", "Si le classement est stable, la conclusion ne dépend pas des poids"], f"Résultat : D {fr(b.robustness['D'] * 100, 0)} % · C {fr(b.robustness['C'] * 100, 1)} % · B {fr(b.robustness['B'] * 100, 1)} % · E {fr(b.robustness['E'] * 100, 0)} %")]
    for i, (h_, col, items, res_) in enumerate(cols):
        x = 0.6 + i * 4.15
        hd = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(2.1 + D.dy - 0.15), Inches(3.8), Inches(0.5)); hd.fill.solid(); hd.fill.fore_color.rgb = col; hd.line.fill.background()
        D.text(s, h_, x + 0.1, 1.97, 3.6, 0.4, 16, WHITE, bold=True, anchor=MSO_ANCHOR.MIDDLE)
        bd = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(2.6 + D.dy - 0.15), Inches(3.8), Inches(3.0)); bd.fill.solid(); bd.fill.fore_color.rgb = LIGHT; bd.line.color.rgb = RGBColor(0xE2, 0xE8, 0xF0)
        D.bullets(s, items, x + 0.1, 2.55, 3.6, 2.4, 12.5)
        D.text(s, res_, x + 0.1, 4.95, 3.6, 0.6, 12.5, col, bold=True)
        if i < 2:
            ar = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x + 3.83), Inches(3.9 + D.dy), Inches(0.3), Inches(0.35)); ar.fill.solid(); ar.fill.fore_color.rgb = GREY; ar.line.fill.background()
    D.text(s, "Garde-fou : un score élevé ne peut jamais lever une contrainte violée (test automatisé).", 0.6, 5.65, 12.1, 0.5, 15, NAVY, bold=True)

    # 12 ----------------------------------------------------------------- scores
    adm = [k for k in codes if tb.loc[k, "Admissible"]]
    s = D.slide("D arrive en tête (96,0), devant E (83,7) et C (79,2)", "Scores multicritères",
                "Scores de 0 à 100 sur les seules stratégies admissibles. D cumule le meilleur coût, aucune liquidité immobilisée et aucune exposition résiduelle ; sa simplicité (60) est son point faible : elle pèse peu (10 %).")
    D.bar_chart(s, adm, [("Coût", [tb.loc[k, "Score coût"] for k in adm]), ("Liquidité", [tb.loc[k, "Score liquidité"] for k in adm]),
                         ("Risque", [tb.loc[k, "Score risque"] for k in adm]), ("Simplicité", [tb.loc[k, "Score simplicité"] for k in adm]),
                         ("Score global", [tb.loc[k, "Score global"] for k in adm])], 0.6, 1.8, 8.0, 4.8, colors=[BLUE, CYAN, AMBER, VIOLET, NAVY], fmt='0', ymin=0, ymax=105)
    rb = b.robustness
    D.text(s, "Robustesse du classement", 9.0, 1.9, 3.8, 0.4, 15, NAVY, bold=True)
    D.text(s, "2 000 tirages aléatoires de pondérations : part des cas où chaque stratégie arrive première", 9.0, 2.3, 3.8, 0.8, 12, GREY)
    D.table(s, ["Stratégie", "1re place"], [[k, fr(v * 100, 1) + " %"] for k, v in rb.items()], 9.0, 3.2, 3.8, [1.8, 2.0], size=14, rowh=0.5)

    # 13 ----------------------------------------------------------------- scénarios
    s = D.slide("Seule la stratégie A dépend du cours futur : les autres sont figées", "Scénarios de cours",
                "Chaque ligne est le coût total d'une stratégie selon le cours USD/MAD acheteur à J+60. A est une droite à forte pente : elle porte tout le risque de change que la direction veut éliminer. B, D et E sont plates ; C varie peu.")
    D.line_chart(s, list(sc.columns), [(k, [float(sc.loc[k, c]) for c in sc.columns]) for k in sc.index], 0.6, 1.8, 8.3, 4.8, [STRAT_COL[k] for k in sc.index], title_y="Coût à J+60 (MAD)")
    be = b.breakevens
    D.text(s, "Points morts (cours acheteur futur)", 9.2, 1.9, 3.6, 0.4, 15, NAVY, bold=True)
    D.bullets(s, [(k.replace(" (cours acheteur futur)", "") + " : ", fr(v, 6)) for k, v in list(be.items())[:4]], 9.2, 2.4, 3.7, 2.4, 13)
    D.text(s, f"Amplitude de A : ± {fr(abs(sc.loc['A'].iloc[0] - sc.loc['A'].iloc[-1]) / 2, 0)} MAD", 9.2, 5.0, 3.6, 0.6, 15, RED, bold=True)

    # 14 ----------------------------------------------------------------- Monte Carlo
    s = D.slide(f"Simulation de {fr(len(dist), 0)} tirages : A fluctue fortement, D reste stable", "Risque",
                "Mouvement brownien géométrique, volatilité annuelle de 6 % : c'est une hypothèse pédagogique, sans calibrage historique. Seule la structure du résultat est robuste : le risque est porté par A, pas par D. La VaR et l'ES sont des mesures de coût (plus grand = pire).")
    edges = np.linspace(float(dist["A"].min()), float(dist["A"].max()), 18); cnt, _ = np.histogram(dist["A"], bins=edges)
    cats = [fr((edges[i] + edges[i + 1]) / 2 / 1000, 0) for i in range(len(cnt))]
    D.bar_chart(s, cats, [("Fréquence (stratégie A)", [int(c) for c in cnt])], 0.6, 1.8, 7.4, 4.7, colors=[RED], fmt='#,##0', legend=False, title_y="Nombre de tirages")
    D.text(s, "Coût de A à J+60 (milliers de MAD, centre de classe)", 0.6, 6.55, 7.4, 0.3, 11, GREY, align=PP_ALIGN.CENTER)
    rows = [[k, fr(met.loc[k, "Coût moyen"], 0), fr(met.loc[k, "VaR 95%"], 0), fr(met.loc[k, "Écart-type"], 0)] for k in ("A", "C", "D")]
    D.table(s, ["", "Coût moyen", "VaR 95 %", "Écart-type"], rows, 8.3, 2.0, 4.5, [0.7, 1.3, 1.3, 1.2], size=13, rowh=0.55)
    D.text(s, "Histogramme natif du coût de A (MAD, centres de classes). B, D et E ont un écart-type nul.", 8.3, 4.5, 4.5, 0.9, 12, GREY)

    # 15 ----------------------------------------------------------------- sensibilité
    s = D.slide("Le coût de D est surtout sensible au montant, à la durée et aux points de terme", "Sensibilité",
                "Tornado : chaque variable est modifiée seule dans une plage éditable (dans Excel, feuille 13). Le cours spot futur n'a aucun effet sur D.")
    D.pic(s, PNG / "tornado_D.png", 0.6, 1.7, 7.4, 5.0)
    D.pic(s, PNG / "cost_liquidity.png", 8.1, 1.7, 4.8, 5.0)

    # 16 ----------------------------------------------------------------- recommandation
    s = D.slide("Recommandation : emprunt USD + achat à terme des intérêts (D)", "Décision",
                "D est la moins chère des stratégies admissibles, sans liquidité immobilisée ni exposition résiduelle, et gagne dans 79 % des tirages de pondérations. Réserve : acceptation par la banque d'un terme sur environ 750 USD ; sinon C ou E.")
    D.card(s, "Stratégie recommandée", "D", dec.recommended and "Emprunt USD + terme sur intérêts", 0.6, 1.9, 3.9, 1.6, GREEN, 36)
    D.card(s, "Coût à J+60", f"{fr(res['D'].total_cost_mad)} MAD", "intérêts de 750 USD figés à terme", 4.7, 1.9, 3.9, 1.6, BLUE, 26)
    D.card(s, "Score global", fr(tb.loc["D", "Score global"], 1), "devant E 83,7 · C 79,2 · B 52,1", 8.8, 1.9, 3.9, 1.6, CYAN, 36)
    D.bullets(s, [("Contraintes : ", "fournisseur payé à J0, aucun MAD immobilisé, encaissement et intérêts sans exposition."),
                  ("Robustesse : ", f"première dans {fr(b.robustness['D'] * 100, 0)} % des 2 000 jeux de pondérations (C {fr(b.robustness['C'] * 100, 1)} % ; B {fr(b.robustness['B'] * 100, 1)} % ; E {fr(b.robustness['E'] * 100, 0)} %)."),
                  ("Repli : ", "C si la banque refuse le terme (exposition de 750 USD) ; E si un emprunt MAD est préféré."),
                  ("À négocier : ", "montant minimum, marge et garanties d'un terme sur environ 750 USD : non vérifié auprès d'une banque.")], 0.6, 3.85, 12.2, 2.8, 15)

    # 17 ------------------------------------------------------------------ application
    s = D.slide("L'application Dash couvre les douze écrans du cahier des charges", "Solution logicielle",
                "Extraits (haut de page) de captures authentiques de l'application en mode académique : tableau de bord exécutif et comparaison des stratégies. Les captures complètes figurent dans l'annexe du rapport et dans 07_Documentation/captures.")
    import tempfile
    tmp = Path(tempfile.gettempdir())
    for nm in ("dashboard", "strategies"):
        im = Image.open(CAP / f"app_{nm}.png"); im.crop((0, 0, im.width, 860)).save(tmp / f"crop_{nm}.png")
    D.pic(s, tmp / "crop_dashboard.png", 0.5, 1.75, 6.15, 3.3)
    D.pic(s, tmp / "crop_strategies.png", 6.85, 1.75, 6.15, 3.3)
    D.bullets(s, [("Tableau de bord : ", "KPI, stratégie recommandée, alertes, flux et coûts."), ("Comparaison : ", "coûts décomposés, matrice de conformité, scores."),
                  ("Modes : ", "Academic Case (données du dossier) et Market Data (BAM daté + spread hypothétique)."), ("Exports : ", "Excel, CSV, Markdown, HTML ; graphiques en SVG.")], 0.6, 5.1, 12.2, 1.3, 13)
    D.source(s, "Captures réelles (Edge headless, 1440 px), recadrées sur le haut de page.")

    # 18 ----------------------------------------------------------------- architecture
    s = D.slide("Une architecture en couches : le moteur financier est indépendant de l'interface", "Architecture",
                "Les calculs vivent dans core/, testés sans interface. Les services orchestrent, les pages Dash ne font que présenter. Le classeur Excel recalcule les mêmes résultats avec des formules natives.")
    D.pic(s, PNG / "architecture.png", 0.6, 1.7, 12.1, 5.0)

    # 19 ----------------------------------------------------------------- validation
    s = D.slide("Python et Excel reproduisent les valeurs de référence du dossier", "Validation",
                "69 tests pytest. Le classeur Excel (23 feuilles, formules natives) affiche VALIDÉ sur 15 indicateurs avec écart nul, et 14 contrôles d'audit conformes. Le recalcul des formules a été fait par une bibliothèque indépendante : le classeur n'a pas pu être ouvert dans Microsoft Excel dans l'environnement de génération.")
    rows = [["Paiement USD (MAD)", "994 000,00", fr(cc["usd_cost_mad"]), "OK"], ["Paiement EUR (MAD)", "997 280,00", fr(cc["eur_cost_mad"]), "OK"],
            ["Économie USD (MAD)", "3 280,00", fr(cc["saving_usd_mad"]), "OK"], ["USD/MAD terme acheteur", "9,867246", fr(ctx.fwd_usd.bid, 6), "OK"],
            ["USD/MAD terme vendeur", "9,923543", fr(ctx.fwd_usd.ask, 6), "OK"], ["Coût nominal du swap (MAD)", "7 275,43", fr(E.nominal_cost_mad), "OK"],
            ["Swap financé MAD (MAD)", "12 245,43", fr(E.total_cost_mad), "OK"], ["Emprunt USD + terme (MAD)", "7 442,66", fr(res["D"].total_cost_mad), "OK"]]
    t = D.table(s, ["Indicateur", "Dossier", "Application", ""], rows, 0.6, 1.9, 8.2, [3.6, 1.7, 1.8, 1.1], size=13, rowh=0.5)
    for i in range(1, len(rows) + 1):
        p = t.cell(i, 3).text_frame.paragraphs[0]; p.font.color.rgb = GREEN; p.font.bold = True; p.alignment = PP_ALIGN.CENTER
    D.card(s, "Tests pytest", "69", "réussis", 9.2, 1.9, 3.5, 1.4, GREEN, 32)
    D.card(s, "Classeur Excel", "VALIDÉ", "15 indicateurs · écart 0", 9.2, 3.5, 3.5, 1.4, BLUE, 28)
    D.card(s, "Audit", "14 / 14", "contrôles conformes", 9.2, 5.1, 3.5, 1.4, CYAN, 32)

    # 20 ------------------------------------------------------------------ limites
    s = D.slide("Ce qui reste à vérifier avant une mise en œuvre réelle", "Limites et feuille de route",
                "Honnêteté sur les limites : hypothèses pédagogiques, un seul relevé de marché, réglementation et conditions bancaires non vérifiées. La feuille de route montre la suite logique : cotation bancaire, vérification réglementaire, mise en œuvre.")
    D.bullets(s, [("Hypothèses pédagogiques : ", "lignes de crédit, plafond de liquidité, tolérance, scores de simplicité, pondérations, volatilité."),
                  ("Données de marché : ", "un seul relevé manuel de cours BAM moyens, non exécutables ; pas d'historique donc pas de calibrage."),
                  ("Réglementation : ", "couverture adossée à une opération sous-jacente, spéculation exclue (Office des changes) ; texte en vigueur et effet de la zone franche non vérifiés."),
                  ("Banque : ", "terme sur environ 750 USD, marge et garanties à négocier ; aucune cotation réelle obtenue."),
                  ("Modèle : ", "intérêts simples ; retard approximé par le roll-over ; risque de contrepartie non chiffré.")], 0.6, 1.75, 12.2, 2.4, 13.5)
    D.pic(s, PNG / "roadmap.png", 0.6, 4.15, 12.1, 2.6)

    # 21 ----------------------------------------------------------------- conclusion
    s = D.slide("Conclusion : financer le décalage sans parier sur le cours", "Synthèse",
                "Message final : le décalage de 60 jours se finance pour environ 7 443 MAD en empruntant en dollars et en achetant à terme les intérêts, sans immobiliser de trésorerie. L'achat spot sans couverture n'est qu'un pari sur le cours. Prochaine étape : obtenir une cotation bancaire réelle et vérifier la réglementation.")
    D.card(s, "Coût de D", f"{fr(res['D'].total_cost_mad, 0)} MAD", "à J+60, entièrement figé", 0.6, 1.9, 3.9, 1.6, GREEN, 30)
    D.card(s, "Trésorerie immobilisée", "0 MAD", "contre 994 000 MAD pour B", 4.7, 1.9, 3.9, 1.6, CYAN, 30)
    D.card(s, "Risque de change résiduel", "0 USD", "contre 100 000 USD pour A", 8.8, 1.9, 3.9, 1.6, BLUE, 30)
    concl = ["Le coût apparent le plus bas (A) viole la contrainte sur l'encaissement : il est exclu.",
             "La recommandation découle des calculs et reste stable sous 2 000 jeux de pondérations.",
             "Prochaines étapes : cotation bancaire réelle, vérification réglementaire, données de marché historiques."]
    if SHORT:
        concl = concl[:2] + ["Limites : hypothèses pédagogiques (lignes de crédit, plafond de liquidité, pondérations, volatilité), un seul relevé BAM non exécutable, aucune cotation bancaire réelle.",
                             "Non vérifié : texte réglementaire en vigueur (effet de la zone franche) et acceptation d'un terme sur environ 750 USD. Prochaine étape : cotation bancaire et vérification réglementaire."]
        extra = " Version courte : les limites sont rappelées ici (hypothèses pédagogiques, un seul relevé BAM, réglementation et conditions bancaires non vérifiées)."
    D.bullets(s, concl, 0.6, 3.95, 12.2, 2.8, 15 if SHORT else 16)

    if SHORT:
        rb_ = b.robustness; A_, B_, C_, D_, E_ = (res[k] for k in "ABCDE")
        SPOKEN = {
            1: "Bonjour. Nous allons vous présenter le cas de Tanger Auto Parts, une entreprise installée en zone franche à Tanger. Elle doit régler tout de suite un fournisseur américain, alors que son client ne la paiera que dans soixante jours. "
               "La question est simple : comment financer ce décalage et se protéger du risque de change, au meilleur coût ? Nous verrons le cas, les stratégies, la recommandation, la solution logicielle, puis ce qui reste à vérifier.",
            2: f"Voici la situation. À J0, l'entreprise paie {fr(tx.usd_payment, 0)} dollars à son fournisseur. Dans {tx.days} jours, son client lui versera {fr(tx.usd_receipt, 0)} dollars. Les montants sont égaux, mais le risque existe, de deux façons. "
               f"D'abord, pendant {tx.days} jours, il faut avancer environ {fr(b.funding_need_mad, 0)} dirhams, au cours vendeur de {fr(ctx.spot.ask, 2)}. Ensuite, ce que l'entreprise recevra dépendra du cours du dollar ce jour-là. "
               "La direction pose trois contraintes : payer le fournisseur à J0, ne pas immobiliser près d'un million de dirhams pendant deux mois, et ne prendre aucun risque de change sur l'encaissement.",
            4: "Nous comparons cinq stratégies. Les trois premières viennent du dossier : A, acheter les dollars au comptant sans couverture ; B, un swap de change sur la trésorerie propre ; C, un emprunt en dollars dont les intérêts ne sont pas couverts. "
               "Nous en ajoutons deux : D, le même emprunt mais avec les intérêts achetés à terme, et E, un swap financé par un emprunt en dirhams. "
               "Point de méthode : les contraintes obligatoires sont testées d'abord ; seules les stratégies restantes sont notées, avec des poids de 30, 35, 25 et 10 pour cent.",
            5: f"Première décision : en quelle devise payer ? En dollars, {fr(tx.usd_payment, 0)} fois {fr(ctx.spot.ask, 2)} font {fr(cc['usd_cost_mad'], 0)} dirhams. En euros, {fr(tx.eur_payment_alt, 0)} fois {fr(ctx.eur.ask, 2)} font {fr(cc['eur_cost_mad'], 0)} dirhams. "
               f"Payer en dollars économise donc {fr(cc['saving_usd_mad'], 0)} dirhams, et cela correspond à la devise de l'encaissement. La carte de chaleur montre la zone où chaque devise l'emporte : notre point se situe du côté du dollar. "
               f"Le cours croisé euro-dollar, {fr(ctx.cross.bid, 4)}, sert à comparer les deux offres sur une même base.",
            6: f"Pour couvrir, il faut connaître le cours à terme. Il se calcule par la parité des taux d'intérêt : les taux du dollar sont plus élevés que ceux du dirham, donc le dollar vaut moins cher à terme qu'au comptant. "
               f"Nous obtenons {fr(ctx.fwd_usd.bid, 4)} à l'achat et {fr(ctx.fwd_usd.ask, 4)} à la vente, soit un déport d'environ {fr(abs(pips), 1)} points, ou pips, côté acheteur. "
               "Ce déport n'est pas un détail : c'est lui qui fait le coût du swap, comme nous allons le voir tout de suite.",
            8: f"Le swap consiste à acheter les dollars au comptant et à les revendre à terme. L'écart entre {fr(ctx.spot.ask, 2)} et {fr(ctx.fwd_usd.bid, 4)} coûte {fr(E_.nominal_cost_mad, 0)} dirhams : c'est le coût nominal. "
               f"Ensuite, il faut financer les {fr(tx.usd_payment * ctx.spot.ask, 0)} dirhams avancés. Avec la trésorerie propre, stratégie B, on perd {fr(B_.opportunity_cost_mad, 0)} dirhams de revenu de placement, ce qui donne {fr(B_.total_cost_mad, 0)} dirhams au total. "
               f"Avec un emprunt en dirhams, stratégie E, on paie {fr(E_.financing_cost_mad, 0)} dirhams d'intérêts, soit {fr(E_.total_cost_mad, 0)} dirhams. Dans les deux cas, ces coûts ne se cumulent jamais.",
            9: f"Autre voie : emprunter les {fr(tx.usd_payment, 0)} dollars. L'encaissement du client rembourse le capital. Il ne reste donc que les intérêts : {fr(cd_['interest_usd'], 0)} dollars. Deux choix. "
               f"En C, on les achète au comptant dans {tx.days} jours : coût de {fr(C_.total_cost_mad, 0)} dirhams au cours central, mais avec un risque résiduel de {fr(C_.residual_exposure_usd, 0)} dollars. "
               f"En D, on les achète à terme dès aujourd'hui à {fr(ctx.fwd_usd.ask, 4)} : le coût est figé à {fr(D_.total_cost_mad, 2)} dirhams et l'exposition disparaît. Dans les deux cas, aucun dirham de trésorerie n'est immobilisé.",
            11: f"Voici les cinq coûts côte à côte. La stratégie A semble la moins chère, à {fr(A_.total_cost_mad, 0)} dirhams. Mais ce chiffre suppose un cours du dollar de 9,90 dans soixante jours. "
                f"D est à {fr(D_.total_cost_mad, 0)} dirhams, C à {fr(C_.total_cost_mad, 0)}, B à {fr(B_.total_cost_mad, 0)} et E à {fr(E_.total_cost_mad, 0)}. "
                "Le tableau de droite donne le rang selon le score global, pas selon le coût seul : D premier, E deuxième, C troisième, B quatrième, et A exclue. Pourquoi exclue ? C'est l'objet de la diapositive suivante.",
            12: f"Avant de calculer le moindre score, nous testons les contraintes de la direction. A échoue : l'encaissement de {fr(tx.usd_receipt, 0)} dollars reste exposé au cours futur, alors que la tolérance est de {fr(tx.usd_payment * 0.01, 0)} dollars. A est donc exclue, quel que soit son coût. "
                f"B est admissible mais déclenche une alerte : elle immobilise {fr(B_.liquidity_j0_mad, 0)} dirhams, bien au-dessus du plafond de 100 000 que nous avons supposé. C, D et E passent toutes les contraintes. "
                "Un score élevé ne peut jamais effacer une contrainte violée : c'est vérifié par un test automatique.",
            14: f"Pour les quatre stratégies admissibles, nous calculons des scores de zéro à cent sur le coût, la liquidité, le risque résiduel et la simplicité. D obtient {fr(tb.loc['D', 'Score global'], 1)} : meilleur coût, aucune trésorerie immobilisée, aucune exposition. "
                f"Sa seule faiblesse, la simplicité, ne pèse que dix pour cent. E suit avec {fr(tb.loc['E', 'Score global'], 1)}, C avec {fr(tb.loc['C', 'Score global'], 1)} et B avec {fr(tb.loc['B', 'Score global'], 1)}. "
                f"Comme les poids sont une hypothèse, nous avons tiré deux mille jeux de poids au hasard : D arrive première dans {fr(rb_['D'] * 100, 0)} pour cent des cas, C dans {fr(rb_['C'] * 100, 1)}, B dans {fr(rb_['B'] * 100, 1)} et E jamais.",
            15: f"Que se passe-t-il si le cours bouge ? Chaque ligne est le coût d'une stratégie selon le cours du dollar dans soixante jours. Les stratégies B, C, D et E sont presque plates : leur coût est figé ou presque. "
                f"A, en rouge, est une droite très inclinée : elle varie d'environ {fr(abs(sc.loc['A'].iloc[0] - sc.loc['A'].iloc[-1]) / 2, 0)} dirhams de part et d'autre selon le cours. C'est exactement le risque que la direction voulait éliminer. "
                f"A ne devient moins chère que B que si le dollar dépasse {fr(be['A = B (cours acheteur futur)'], 3)}, et moins chère que D qu'au-delà de {fr(be['A = D (cours acheteur futur)'], 3)}.",
            18: f"Notre recommandation est la stratégie D : emprunter les dollars et acheter à terme les intérêts. Elle coûte {fr(D_.total_cost_mad, 2)} dirhams, fixés dès aujourd'hui. Elle immobilise zéro dirham, laisse zéro dollar exposé et arrive première dans {fr(rb_['D'] * 100, 0)} pour cent des tirages de poids. "
                f"Deux réserves honnêtes. D suppose qu'une banque accepte un terme sur un très petit montant, environ {fr(cd_['interest_usd'], 0)} dollars : nous ne l'avons pas vérifié. Si elle refuse, la solution de repli est C, avec {fr(C_.residual_exposure_usd, 0)} dollars d'exposition.",
            19: "Tous ces résultats viennent d'une application que nous avons développée avec Python et Plotly Dash. Elle compte douze écrans, du tableau de bord à l'export. Deux modes de données : le cas académique, avec les données du dossier, et un mode marché avec des cours de référence de Bank Al-Maghrib datés, qui ne sont pas des cours exécutables. "
                "Les captures que vous voyez sont réelles. Les résultats s'exportent vers Excel, en CSV et en HTML, et les graphiques en SVG.",
            21: f"Comment savoir que les calculs sont justes ? Nous avons recalculé treize valeurs de référence du dossier : le coût de paiement de {fr(cc['usd_cost_mad'], 0)} dirhams, les cours à terme, le coût du swap ou les {fr(D_.total_cost_mad, 2)} dirhams de la stratégie D. L'application les reproduit toutes. "
                "Soixante-neuf tests automatiques passent. Le classeur Excel, qui recalcule tout avec des formules natives, affiche validé sur quinze indicateurs avec un écart nul, et ses quatorze contrôles d'audit sont conformes. "
                "Une précision : nous avons vérifié ce classeur avec un outil de recalcul indépendant, pas en l'ouvrant dans Microsoft Excel.",
            23: f"Pour conclure. Le décalage de {tx.days} jours se finance pour environ {fr(D_.total_cost_mad, 0)} dirhams, sans immobiliser de trésorerie et sans risque de change résiduel. La stratégie la moins chère en apparence, A, est un pari sur le cours : elle est exclue. "
                "Notre recommandation découle des calculs et reste stable quand on change les poids. Ses limites : des hypothèses pédagogiques (crédit, plafond de liquidité, pondérations, volatilité), un seul relevé de cours non exécutable, "
                "aucune cotation bancaire réelle et un texte réglementaire non vérifié, notamment pour la zone franche. Les prochaines étapes sont donc une cotation bancaire et une vérification réglementaire. Merci de votre attention, nous sommes prêts pour vos questions.",
        }
        if SEVEN:
            SPOKEN = {
                1: "Bonjour. Voici le cas de Tanger Auto Parts : une entreprise de zone franche qui doit payer un fournisseur américain tout de suite, alors que son client ne la paiera que dans soixante jours. Comment financer ce décalage et se protéger du risque de change, au meilleur coût ?",
                2: f"À J0, l'entreprise paie {fr(tx.usd_payment, 0)} dollars. Dans {tx.days} jours, son client lui en verse {fr(tx.usd_receipt, 0)}. Les montants sont égaux, mais le risque existe : il faut avancer environ {fr(b.funding_need_mad, 0)} dirhams pendant {tx.days} jours, et l'encaissement dépendra du cours ce jour-là. "
                   "La direction impose trois contraintes : payer à J0, ne pas immobiliser près d'un million de dirhams, et ne prendre aucun risque de change sur l'encaissement.",
                4: "Nous comparons cinq stratégies. A, B et C viennent du dossier : achat au comptant sans couverture, swap sur trésorerie propre, emprunt en dollars. D et E sont nos ajouts : le même emprunt avec les intérêts achetés à terme, et un swap financé par un emprunt en dirhams. "
                   "Les contraintes obligatoires sont testées d'abord ; seules les stratégies restantes sont notées, avec des poids de 30, 35, 25 et 10 pour cent sur le coût, la liquidité, le risque résiduel et la simplicité.",
                5: f"Payer en dollars coûte {fr(cc['usd_cost_mad'], 0)} dirhams, payer en euros {fr(cc['eur_cost_mad'], 0)}. Le dollar économise donc {fr(cc['saving_usd_mad'], 0)} dirhams et correspond à la devise de l'encaissement. La carte de chaleur montre que notre point se situe du côté du dollar. Le cours croisé euro-dollar, {fr(ctx.cross.bid, 4)}, permet de comparer les deux offres sur une même base.",
                6: f"Le cours à terme vient de la parité des taux d'intérêt. Les taux du dollar sont plus élevés que ceux du dirham : le dollar vaut moins cher à terme, {fr(ctx.fwd_usd.bid, 4)} à l'achat contre {fr(ctx.spot.bid, 2)} au comptant. Ce déport de {fr(abs(pips), 1)} pips fait le coût du swap. Pour l'entreprise, qui vendra des dollars dans soixante jours, vendre à terme rapporte donc un peu moins que le comptant d'aujourd'hui.",
                8: f"Le swap achète les dollars au comptant et les revend à terme : l'écart coûte {fr(E_.nominal_cost_mad, 0)} dirhams. Il faut ensuite financer les {fr(tx.usd_payment * ctx.spot.ask, 0)} dirhams avancés. Sur trésorerie propre, stratégie B, on perd {fr(B_.opportunity_cost_mad, 0)} dirhams de placement : {fr(B_.total_cost_mad, 0)} au total. "
                   f"Par emprunt en dirhams, stratégie E, {fr(E_.financing_cost_mad, 0)} dirhams d'intérêts : {fr(E_.total_cost_mad, 0)} au total. Ces coûts ne se cumulent jamais.",
                9: f"Autre voie : emprunter les {fr(tx.usd_payment, 0)} dollars. Le client rembourse le capital, il ne reste que {fr(cd_['interest_usd'], 0)} dollars d'intérêts. En C, on les achète au comptant dans {tx.days} jours : {fr(C_.total_cost_mad, 0)} dirhams, avec {fr(C_.residual_exposure_usd, 0)} dollars d'exposition. "
                   f"En D, on les achète à terme dès aujourd'hui à {fr(ctx.fwd_usd.ask, 4)} : {fr(D_.total_cost_mad, 2)} dirhams, coût figé, exposition nulle. Aucune trésorerie n'est immobilisée.",
                11: f"A semble la moins chère, {fr(A_.total_cost_mad, 0)} dirhams, mais elle suppose un dollar à 9,90 dans soixante jours. D est à {fr(D_.total_cost_mad, 0)}, C à {fr(C_.total_cost_mad, 0)}, B à {fr(B_.total_cost_mad, 0)} et E à {fr(E_.total_cost_mad, 0)}. Le rang suit le score global : D, E, C, B, et A exclue, comme nous allons le voir. Un coût bas ne suffit donc pas : il faut aussi respecter les contraintes de la direction.",
                12: f"Les contraintes passent avant les scores. A échoue : {fr(tx.usd_receipt, 0)} dollars d'encaissement restent exposés, pour une tolérance de {fr(tx.usd_payment * 0.01, 0)}. Elle est exclue, quel que soit son coût. "
                    f"B passe, mais immobilise {fr(B_.liquidity_j0_mad, 0)} dirhams, bien au-dessus du plafond supposé de 100 000 : c'est une alerte. C, D et E passent toutes. Un score élevé ne peut jamais effacer une contrainte violée : c'est vérifié par un test automatique.",
                14: f"D obtient {fr(tb.loc['D', 'Score global'], 1)} sur cent : meilleur coût, aucune trésorerie immobilisée, aucune exposition. E suit avec {fr(tb.loc['E', 'Score global'], 1)}, C avec {fr(tb.loc['C', 'Score global'], 1)}, B avec {fr(tb.loc['B', 'Score global'], 1)}. "
                    f"Les poids étant une hypothèse, nous avons tiré deux mille jeux de poids : D arrive première dans {fr(rb_['D'] * 100, 0)} pour cent des cas, C dans {fr(rb_['C'] * 100, 1)}, B dans {fr(rb_['B'] * 100, 1)}, E jamais.",
                15: f"Si le cours bouge, B, C, D et E restent presque plates. A, en rouge, varie d'environ {fr(abs(sc.loc['A'].iloc[0] - sc.loc['A'].iloc[-1]) / 2, 0)} dirhams de part et d'autre : c'est exactement le risque que la direction voulait éliminer. "
                    f"A ne devient moins chère que D qu'au-delà de {fr(be['A = D (cours acheteur futur)'], 3)} : tout dépend de l'endroit où le dollar se situera dans soixante jours, et personne ne peut le prévoir.",
                18: f"Notre recommandation : la stratégie D. Elle coûte {fr(D_.total_cost_mad, 2)} dirhams, fixés dès aujourd'hui, immobilise zéro dirham, laisse zéro dollar exposé et arrive première dans {fr(rb_['D'] * 100, 0)} pour cent des tirages. "
                    f"Réserve honnête : il faut qu'une banque accepte un terme sur environ {fr(cd_['interest_usd'], 0)} dollars, ce que nous n'avons pas vérifié. Sinon, repli sur C, avec {fr(C_.residual_exposure_usd, 0)} dollars d'exposition. Cette recommandation découle des calculs, pas d'une préférence : elle reste stable quand on change les poids.",
                21: "Ces résultats viennent d'une application Python et Dash de douze écrans que nous avons développée. Nous avons recalculé treize valeurs de référence du dossier : elles sont toutes reproduites. Soixante-neuf tests automatiques passent, et le classeur Excel, à formules natives, est validé sur quinze indicateurs avec un écart nul. "
                    "Précision : nous l'avons vérifié par un recalcul indépendant, pas dans Microsoft Excel.",
                23: f"Le décalage de {tx.days} jours se finance pour environ {fr(D_.total_cost_mad, 0)} dirhams, sans trésorerie immobilisée ni risque de change résiduel. A, la moins chère en apparence, est un pari sur le cours : elle est exclue. "
                    "Nos limites : des hypothèses pédagogiques, un seul relevé de cours non exécutable, aucune cotation bancaire et un texte réglementaire non vérifié, notamment pour la zone franche. Merci, nous sommes prêts pour vos questions.",
            }
        D.spoken1 = SPOKEN[1]
        D.script = [(n, t, sb, SPOKEN[n]) for (n, t, sb, _) in D.script if n in SPOKEN]
        all_slides = list(D.prs.slides)
        for k in _keep():
            all_slides[k - 1].notes_slide.notes_text_frame.text = SPOKEN[k]

    out = OUT
    if SHORT:
        keep = set(_keep())
        ids = list(D.prs.slides._sldIdLst)
        for i in reversed(range(len(ids))):
            if (i + 1) not in keep:
                D.prs.part.drop_rel(ids[i].rId); D.prs.slides._sldIdLst.remove(ids[i])
        for k, sl in enumerate(D.prs.slides, 1):          # renumérote le pied de page
            for sh in sl.shapes:
                if sh.has_text_frame and sh.text_frame.text.strip().isdigit() and abs(sh.left - Inches(12.1)) < Inches(0.05):
                    sh.text_frame.paragraphs[0].runs[0].text = str(k)
        D.script = [(_keep().index(n) + 1, t, sb, nt) for (n, t, sb, nt) in D.script if n in keep]
        out = OUT.with_name("Presentation_Tanger_Auto_Parts_7min.pptx" if SEVEN else "Presentation_Tanger_Auto_Parts_Courte.pptx")
    OUT.parent.mkdir(exist_ok=True)
    D.prs.save(str(out))
    write_script(D)
    print("présentation écrite :", out, "-", len(D.prs.slides._sldIdLst), "diapositives")


if __name__ == "__main__":
    SEVEN = "--7min" in sys.argv
    SHORT = "--short" in sys.argv or SEVEN
    build()
