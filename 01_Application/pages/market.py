"""Page 2 - Market Intelligence."""
import dash
import dash_bootstrap_components as dbc
import plotly.graph_objects as go
from dash import Input, Output, State, callback, dcc, html, no_update

from components import charts
from components.cards import fig_card, formula_block, kpi_card, kpi_row, note, page_header, section, two_cols
from components.tables import df_grid
from components.utils import num
from config.settings import ACADEMIC_QUOTES
from core.market_rates import compare_snapshots
from pages._common import safe_render
from services import market_data_service as mds
from services.calculation_service import default_params, default_scenarios_for

dash.register_page(__name__, path="/market", name="Market Intelligence", order=2)

layout = html.Div([
    html.Div(id="pg-market", className="page"),
    html.Div([
        html.H5("Importer des données de marché (CSV / Excel)", className="section-title"),
        html.P("Format attendu : colonnes rate_type, currency, effective_date, value_mid (voir 05_Data/Real_Market_Data.csv). "
               "Aucune connexion API n'est simulée : les données viennent d'un relevé daté, d'une saisie manuelle ou d'un import.",
               className="section-sub"),
        dcc.Upload(id="upload-market", children=html.Div(["Glisser-déposer ou ", html.A("choisir un fichier")]),
                   className="upload-box",
                   style={"border": "1px dashed var(--muted)", "borderRadius": "10px", "padding": "18px", "textAlign": "center"}),
        html.Div(id="upload-msg", className="mt-2"),
    ], className="section"),
])


@callback(Output("pg-market", "children"), Input("store-params", "data"), Input("store-theme", "data"))
@safe_render
def render(b, theme):
    ctx, snap, tx = b.ctx, b.inp.snapshot, b.inp.tx
    q = ctx.spot
    cards = [
        kpi_card("USD/MAD acheteur / vendeur", f"{num(q.bid, 4)} / {num(q.ask, 4)}", f"Spread {num(q.spread_abs, 4)} ({num(q.spread_rel * 100, 3)} %)", "blue"),
        kpi_card("EUR/MAD acheteur / vendeur", f"{num(ctx.eur.bid, 4)} / {num(ctx.eur.ask, 4)}",
                 f"Spread {num(ctx.eur.spread_abs, 4)} ({num(ctx.eur.spread_rel * 100, 3)} %)", "blue"),
        kpi_card("EUR/USD croisé", f"{num(ctx.cross.bid, 6)} / {num(ctx.cross.ask, 6)}", "Acheteur = EUR bid / USD ask", "cyan"),
        kpi_card(f"USD/MAD à terme {tx.days} j", f"{num(ctx.fwd_usd.bid, 6)} / {num(ctx.fwd_usd.ask, 6)}",
                 f"{ctx.fwd_usd.status} {num(ctx.fwd_usd.pips_bid, 1)} / {num(ctx.fwd_usd.pips_ask, 1)} pips", "orange"),
        kpi_card("Date / nature", snap.as_of, snap.nature, "green" if snap.mode == "academic" else "orange"),
    ]
    mt = b.market_df.rename(columns={"Spread relatif (%)": "Spread relatif (%)"})
    parts = [
        page_header("Market Intelligence", "Cotations, spreads, cours croisés, taux et cours à terme - avec la provenance de chaque donnée."),
        kpi_row(cards, 5),
        two_cols(section("Cotations au comptant", df_grid(mt, {"Acheteur (bid)": 4, "Vendeur (ask)": 4, "Cours moyen": 6, "Spread absolu": 4, "Spread relatif (%)": 4}, height=210)),
                 section("Taux d'intérêt annuels", df_grid(b.rates_df, 2, height=210))),
        section(f"Cours à terme ({tx.days} jours, base {tx.basis})", df_grid(b.forwards_df, {"Jours": 0, "Spot acheteur": 4, "Spot vendeur": 4,
                "Terme acheteur": 6, "Terme vendeur": 6, "Points acheteur (pips)": 1, "Points vendeur (pips)": 1, "Taux annualisé (%)": 3}, height=170)),
        two_cols(fig_card(charts.forward_vs_spot(ctx, theme), "Comptant vs terme", "Le dollar est moins cher à terme qu'au comptant "
                          "(déport) car le taux USD (4,00-4,50 %) est supérieur au taux MAD (2,50-3,00 %) : parité couverte.",
                          "core.fx_pricing.forward_rate", unit="MAD pour 1 unité"),
                 fig_card(charts.forward_curve(ctx, theme), "Courbe des cours à terme USD/MAD", "Plus l'échéance est longue, plus le déport "
                          "s'accentue : à 60 jours le terme acheteur est inférieur au spot acheteur.", "core.fx_pricing.forward_rate", unit="USD/MAD")),
        two_cols(formula_block([
            "Spread absolu   = Ask − Bid",
            "Spread relatif  = (Ask − Bid) / Mid          Mid = (Bid + Ask) / 2",
            "EUR/USD acheteur = EUR/MAD bid / USD/MAD ask",
            "EUR/USD vendeur  = EUR/MAD ask / USD/MAD bid",
            f"t = jours / base = {tx.days}/{tx.basis} = {num(tx.t, 6)}",
            "F_bid = S_bid × (1 + i_MAD,placement × t) / (1 + i_USD,emprunt × t)",
            "F_ask = S_ask × (1 + i_MAD,emprunt × t)   / (1 + i_USD,placement × t)",
            "Points de terme = F − S ; Report si F > S, Déport si F < S"], "Formules utilisées"),
            formula_block([
                f"EUR/USD acheteur = {num(ctx.eur.bid, 4)} / {num(ctx.spot.ask, 4)} = {num(ctx.cross.bid, 6)}",
                f"EUR/USD vendeur  = {num(ctx.eur.ask, 4)} / {num(ctx.spot.bid, 4)} = {num(ctx.cross.ask, 6)}",
                f"F_bid USD/MAD = {num(q.bid, 4)} × (1+{b.inp.snapshot.rate('MAD').deposit:.4f}×{num(tx.t, 6)}) / (1+{b.inp.snapshot.rate('USD').borrow:.4f}×{num(tx.t, 6)}) = {num(ctx.fwd_usd.bid, 6)}",
                f"F_ask USD/MAD = {num(q.ask, 4)} × (1+{b.inp.snapshot.rate('MAD').borrow:.4f}×{num(tx.t, 6)}) / (1+{b.inp.snapshot.rate('USD').deposit:.4f}×{num(tx.t, 6)}) = {num(ctx.fwd_usd.ask, 6)}",
                f"Points de terme (acheteur) = {num(ctx.fwd_usd.points_bid, 6)} MAD = {num(ctx.fwd_usd.pips_bid, 2)} pips → {ctx.fwd_usd.status}"],
                "Application numérique")),
    ]
    parts.append(real_data_section())
    return parts


def real_data_section():
    try:
        df = mds.load_real_market_file()
        gap = mds.real_data_gap_table(df)
    except Exception as exc:  # noqa: BLE001
        return note(f"Données réelles indisponibles ({exc}). Utiliser l'import CSV/Excel ou la saisie manuelle.", "warn")
    ref = df[df["rate_type"] == "Cours de référence (moyen)"]
    consulted = ref["consulted_at"].iloc[0]
    fig = go.Figure(go.Bar(x=gap["Paire"], y=gap["Écart relatif (%)"], marker_color=["#3B82F6", "#06B6D4"],
                           text=[f"{v:+.2f} %".replace(".", ",") for v in gap["Écart relatif (%)"]], textposition="outside"))
    fig.update_yaxes(title="Écart relatif du moyen BAM vs dossier (%)", range=[0, max(gap["Écart relatif (%)"]) * 1.4])
    charts.style(fig, "dark", height=300, legend_bottom=False)
    band = df[df["rate_type"].str.contains("Bande", na=False)]
    return section("Données réelles Bank Al-Maghrib vs données du dossier", [
        note([html.B("Source : "), "Bank Al-Maghrib, « Cours de référence » (www.bkam.ma) ; ", html.B("consulté le "), consulted,
              "; ", html.B("date effective : "), "11/12/2026 (cotations du 10/12/2026 également relevées) ; ",
              html.B("nature : "), "cours de référence MOYEN publiés par la banque centrale - ce ne sont ", html.B("pas"),
              " des cotations acheteur/vendeur exécutables ; devises : EUR et USD contre MAD. Les cours des billets de banque "
              "(change manuel) sont distincts et n'ont pas été utilisés."], "info"),
        two_cols(df_grid(gap, {"Cours de référence BAM (moyen)": 4, "Dossier (moyen)": 4, "Écart absolu": 4, "Écart relatif (%)": 2,
                               "Dossier acheteur": 4, "Dossier vendeur": 4}, height=190),
                 fig_card(fig, "Écart BAM / dossier", "Les cours réels (USD ≈ 10,18 ; EUR ≈ 11,02) sont supérieurs de 1,8 à 2,6 % "
                          "aux données du dossier : le dossier est un cas pédagogique, pas une photographie du marché.",
                          "05_Data/Real_Market_Data.csv", unit="%")),
        note(["Contexte : la page « Bande de fluctuation » de BAM publie pour le USD un cours minimum et maximum "
              f"(≈ {num(band['value_mid'].min(), 4)} - {num(band['value_mid'].max(), 4)} MAD, informations de contexte non utilisées dans les calculs). "
              "Les scénarios pédagogiques 9,00 et 10,90 se situent hors de cette bande : ce sont des stress tests extrêmes. "
              "Le mode Market Data applique un spread HYPOTHÉTIQUE (0,04 MAD, celui du dossier) aux cours moyens ; "
              "les taux d'intérêt restent ceux du dossier (taux de marché non relevés)."], "warn"),
    ], "Les données pédagogiques ne sont jamais remplacées silencieusement : le basculement se fait par le sélecteur de mode.")


@callback(Output("store-params", "data", allow_duplicate=True), Output("upload-msg", "children"),
          Input("upload-market", "contents"), State("upload-market", "filename"), State("store-params", "data"),
          prevent_initial_call=True)
def on_upload(contents, filename, current):
    if not contents:
        return no_update, no_update
    try:
        df = mds.parse_upload(contents, filename)
        usd, d_usd = mds.latest_reference(df, "USD")
        eur, _ = mds.latest_reference(df, "EUR")
        aq = ACADEMIC_QUOTES
        snap = mds.snapshot_from_mid(usd, eur, aq["USD/MAD"][1] - aq["USD/MAD"][0], aq["EUR/MAD"][1] - aq["EUR/MAD"][0],
                                     as_of=f"Fichier importé « {filename} » - cours du {d_usd}", source=f"Import utilisateur ({filename})",
                                     nature="Cours moyens importés + spread hypothétique")
    except Exception as exc:  # noqa: BLE001
        return no_update, dbc.Alert(f"Import impossible : {exc}", color="danger")
    p = {**default_params(), **(current or {})}
    q = snap.quotes
    p.update(mode="market", source=snap.source, as_of=snap.as_of, nature=snap.nature, usd_bid=q["USD/MAD"].bid,
             usd_ask=q["USD/MAD"].ask, eur_bid=q["EUR/MAD"].bid, eur_ask=q["EUR/MAD"].ask,
             scenarios=default_scenarios_for(q["USD/MAD"].bid), future_bid=None)
    return p, dbc.Alert(f"Données importées : USD/MAD moyen {usd:.4f}, EUR/MAD moyen {eur:.4f} (spread hypothétique appliqué).", color="success")
