"""Graphiques Plotly (Graph Objects) : toutes les figures sont construites à partir des résultats du moteur.

Chaque fonction retourne une `go.Figure` ; `style()` applique le thème sombre/clair.
Un seul moteur de rendu (Plotly) est utilisé volontairement : D3, ECharts, Cytoscape, Three.js, etc. n'apporteraient
aucune information supplémentaire et alourdiraient la maintenance.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from config.settings import FONT_FAMILY, PALETTE, STRATEGY_COLORS
from core.hedging import STRATEGY_CODES, FxContext, build_context, currency_decision_grid, evaluate_strategy
from core import scenario_engine
from models.strategy import CaseInputs

P = PALETTE
SEQ = [P["blue"], P["cyan"], P["green"], P["orange"], P["red"], "#A78BFA"]


def style(fig: go.Figure, theme: str = "dark", title: str | None = None, height: int = 420,
          legend_bottom: bool = True) -> go.Figure:
    dark = theme != "light"
    txt = P["text"] if dark else P["text_light"]
    grid = "rgba(148,163,184,.18)" if dark else "rgba(15,23,42,.12)"
    fig.update_layout(
        template="plotly_dark" if dark else "plotly_white",
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family=FONT_FAMILY, color=txt, size=12),
        margin=dict(l=60, r=24, t=48 if title else 24, b=60),
        height=height, separators=", ",
        legend=dict(orientation="h", yanchor="top", y=-0.18, x=0) if legend_bottom else dict(),
        hoverlabel=dict(font_family=FONT_FAMILY),
        title=dict(text=title, x=0, font=dict(size=14)) if title else None,
    )
    fig.update_xaxes(gridcolor=grid, zerolinecolor=grid, linecolor=grid)
    fig.update_yaxes(gridcolor=grid, zerolinecolor=grid, linecolor=grid)
    return fig


def _c(code: str) -> str:
    return STRATEGY_COLORS.get(code, P["blue"])


# ---------------------------------------------------------------- flux / exposition
def cashflow_timeline(flows, theme="dark") -> go.Figure:
    fig = go.Figure()
    for f in flows:
        fig.add_trace(go.Bar(x=[f"J+{f.day}" if f.day else "J0"], y=[f.amount], width=0.35,
                             marker_color=P["green"] if f.amount > 0 else P["red"],
                             text=[f"{f.amount:+,.0f} {f.ccy}".replace(",", " ")], textposition="outside",
                             name=f.label, hovertemplate=f"{f.label}<br>%{{y:,.0f}} {f.ccy}<extra></extra>"))
    fig.add_hline(y=0, line_color="#94A3B8")
    fig.update_yaxes(title="Montant (USD)")
    fig.update_xaxes(title="Échéance")
    return style(fig, theme, height=360)


def position_bars(positions: pd.DataFrame, theme="dark") -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Bar(x=positions["Échéance"], y=positions["USD"], name="Position nette par échéance",
                         marker_color=[P["red"] if v < 0 else P["green"] for v in positions["USD"]]))
    fig.add_trace(go.Scatter(x=positions["Échéance"], y=positions["Cumul USD"], mode="lines+markers",
                             name="Position cumulée", line=dict(color=P["orange"], width=3)))
    fig.update_yaxes(title="USD")
    return style(fig, theme, height=360)


def forward_vs_spot(ctx: FxContext, theme="dark") -> go.Figure:
    cats = ["USD/MAD acheteur", "USD/MAD vendeur", "EUR/MAD acheteur", "EUR/MAD vendeur"]
    spot = [ctx.spot.bid, ctx.spot.ask, ctx.eur.bid, ctx.eur.ask]
    fwd = [ctx.fwd_usd.bid, ctx.fwd_usd.ask, ctx.fwd_eur.bid, ctx.fwd_eur.ask]
    fig = go.Figure()
    fig.add_trace(go.Bar(name="Comptant (spot)", x=cats, y=spot, marker_color=P["blue"],
                         text=[f"{v:.4f}" for v in spot], textposition="outside"))
    fig.add_trace(go.Bar(name="À terme", x=cats, y=fwd, marker_color=P["cyan"],
                         text=[f"{v:.4f}" for v in fwd], textposition="outside"))
    fig.update_yaxes(title="MAD pour 1 unité de devise", range=[min(spot + fwd) * 0.96, max(spot + fwd) * 1.03])
    return style(fig, theme, height=360)


def forward_curve(ctx: FxContext, theme="dark") -> go.Figure:
    from core.fx_pricing import forward_rate
    days = np.arange(7, 366, 7)
    snap = ctx.inp.snapshot
    fb, fa = [], []
    for d in days:
        f = forward_rate(ctx.spot, snap.rate("MAD"), snap.rate("USD"), int(d), ctx.inp.tx.basis)
        fb.append(f.bid); fa.append(f.ask)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=days, y=fa, name="Terme vendeur", line=dict(color=P["orange"])))
    fig.add_trace(go.Scatter(x=days, y=fb, name="Terme acheteur", line=dict(color=P["cyan"]), fill="tonexty",
                             fillcolor="rgba(6,182,212,.12)"))
    fig.add_hline(y=ctx.spot.bid, line_dash="dot", line_color=P["blue"], annotation_text="Spot acheteur")
    fig.add_hline(y=ctx.spot.ask, line_dash="dot", line_color=P["muted"] if "muted" in P else "#94A3B8", annotation_text="Spot vendeur")
    fig.add_vline(x=ctx.inp.tx.days, line_dash="dash", line_color=P["green"], annotation_text=f"{ctx.inp.tx.days} j")
    fig.update_xaxes(title="Échéance (jours)"); fig.update_yaxes(title="USD/MAD")
    return style(fig, theme, height=380)


# ---------------------------------------------------------------- devise de paiement
def currency_heatmap(ctx: FxContext, theme="dark") -> go.Figure:
    e0, u0 = ctx.eur.ask, ctx.spot.ask
    eur = np.round(np.linspace(e0 * 0.94, e0 * 1.06, 41), 4)
    usd = np.round(np.linspace(u0 * 0.94, u0 * 1.06, 41), 4)
    z = currency_decision_grid(ctx, eur, usd)
    lim = float(np.abs(z).max())
    fig = go.Figure(go.Heatmap(
        x=eur, y=usd, z=z, zmid=0, zmin=-lim, zmax=lim,
        colorscale=[[0, P["green"]], [0.5, "#1E293B" if theme != "light" else "#E2E8F0"], [1, P["blue"]]],
        colorbar=dict(title="Économie USD<br>(MAD)"),
        hovertemplate="EUR/MAD vendeur %{x:.4f}<br>USD/MAD vendeur %{y:.4f}<br>Écart (EUR − USD) : %{z:,.0f} MAD<extra></extra>"))
    fig.add_trace(go.Contour(x=eur, y=usd, z=z, contours=dict(start=0, end=0, size=1, coloring="none"),
                             line=dict(color="#F8FAFC" if theme != "light" else "#0F172A", width=2), showscale=False,
                             hoverinfo="skip", name="Seuil d'équivalence"))
    fig.add_trace(go.Scatter(x=[e0], y=[u0], mode="markers", name="Cotation actuelle",
                             marker=dict(size=14, color=P["orange"], line=dict(width=2, color="white"))))
    fig.add_annotation(x=eur.min(), y=usd.max(), text="Bleu : payer en USD préférable", showarrow=False, xanchor="left",
                       yanchor="top", font=dict(color=P["blue"]))
    fig.add_annotation(x=eur.max(), y=usd.min(), text="Vert : payer en EUR préférable", showarrow=False,
                       xanchor="right", yanchor="bottom", font=dict(color=P["green"]))
    fig.update_xaxes(title="EUR/MAD vendeur"); fig.update_yaxes(title="USD/MAD vendeur")
    return style(fig, theme, height=480)


# ---------------------------------------------------------------- stratégies
def cost_stack(results: dict, theme="dark") -> go.Figure:
    comps = ["Nominal", "Financement", "Opportunité", "Frais", "Retard"]
    colors = [P["blue"], P["orange"], P["cyan"], "#A78BFA", P["red"]]
    fig = go.Figure()
    codes = list(results)
    for comp, col in zip(comps, colors):
        fig.add_trace(go.Bar(name=comp, x=codes, y=[results[c].cost_components()[comp] for c in codes], marker_color=col))
    fig.add_trace(go.Scatter(x=codes, y=[results[c].total_cost_mad for c in codes], mode="markers+text", name="Total",
                             marker=dict(color="white", size=9, line=dict(width=2, color=P["bg_dark"])),
                             text=[f"{results[c].total_cost_mad:,.0f}".replace(",", " ") for c in codes],
                             textposition="top center"))
    fig.update_layout(barmode="relative")
    fig.update_yaxes(title="Coût à J+h (MAD)"); fig.update_xaxes(title="Stratégie")
    return style(fig, theme, height=400)


def waterfall(res, theme="dark") -> go.Figure:
    comps = res.cost_components()
    labels = list(comps) + ["Total"]
    fig = go.Figure(go.Waterfall(x=labels, y=list(comps.values()) + [0], measure=["relative"] * len(comps) + ["total"],
                                 connector=dict(line=dict(color="#94A3B8")),
                                 increasing=dict(marker=dict(color=P["red"])),
                                 decreasing=dict(marker=dict(color=P["green"])),
                                 totals=dict(marker=dict(color=P["blue"])),
                                 text=[f"{v:,.0f}".replace(",", " ") for v in list(comps.values()) + [res.total_cost_mad]],
                                 textposition="outside"))
    fig.update_yaxes(title="MAD")
    return style(fig, theme, height=360, legend_bottom=False)


def sankey_costs(results: dict, theme="dark") -> go.Figure:
    comps = ["Nominal", "Financement", "Opportunité", "Frais", "Retard"]
    codes = list(results)
    labels = [f"{c} - {results[c].name}" for c in codes] + comps
    src, tgt, val, col = [], [], [], []
    for i, c in enumerate(codes):
        for j, comp in enumerate(comps):
            v = results[c].cost_components()[comp]
            if v > 0.005:
                src.append(i); tgt.append(len(codes) + j); val.append(v)
                col.append(_c(c).replace("#", "rgba(") if False else "rgba(148,163,184,.35)")
    fig = go.Figure(go.Sankey(
        node=dict(label=labels, pad=18, thickness=16,
                  color=[_c(c) for c in codes] + ["#64748B"] * len(comps)),
        link=dict(source=src, target=tgt, value=val, color=col,
                  hovertemplate="%{source.label} → %{target.label}<br>%{value:,.2f} MAD<extra></extra>")))
    return style(fig, theme, height=420, legend_bottom=False)


def payoff(ctx: FxContext, theme="dark", codes=STRATEGY_CODES, marker_bid: float | None = None) -> go.Figure:
    lo, hi = ctx.spot.bid * 0.88, ctx.spot.bid * 1.12
    xs = np.linspace(lo, hi, 61)
    fig = go.Figure()
    for c in codes:
        ys = [evaluate_strategy(c, ctx, float(x)).total_cost_mad for x in xs]
        fig.add_trace(go.Scatter(x=xs, y=ys, name=f"{c} - {evaluate_strategy(c, ctx).name}", line=dict(color=_c(c), width=3)))
    fig.add_hline(y=0, line_color="#94A3B8", line_dash="dot")
    fig.add_vline(x=ctx.fwd_usd.bid, line_dash="dash", line_color=P["cyan"], annotation_text="Terme acheteur")
    if marker_bid:
        fig.add_vline(x=marker_bid, line_color=P["orange"], annotation_text="Cours futur retenu")
    fig.update_xaxes(title="Cours USD/MAD acheteur futur"); fig.update_yaxes(title="Coût économique total (MAD)")
    return style(fig, theme, height=440)


def scenario_bars(table: pd.DataFrame, theme="dark") -> go.Figure:
    fig = go.Figure()
    for c in table.index:
        fig.add_trace(go.Bar(name=c, x=list(table.columns), y=table.loc[c], marker_color=_c(c)))
    fig.update_layout(barmode="group")
    fig.update_yaxes(title="Coût total (MAD)")
    return style(fig, theme, height=400)


def scatter_cost_liquidity(results: dict, admissible: list[str], theme="dark") -> go.Figure:
    fig = go.Figure()
    for c, r in results.items():
        fig.add_trace(go.Scatter(
            x=[r.liquidity_j0_mad], y=[r.total_cost_mad], mode="markers+text", text=[c], textposition="middle center",
            name=f"{c} {'(admissible)' if c in admissible else '(exclue)'}",
            marker=dict(size=max(18, min(70, 18 + r.residual_exposure_usd / 1800)), color=_c(c),
                        opacity=1 if c in admissible else 0.35, line=dict(width=2, color="white"))))
    fig.update_xaxes(title="Trésorerie MAD immobilisée à J0 (MAD)"); fig.update_yaxes(title="Coût total (MAD)")
    return style(fig, theme, height=400)


def radar(table: pd.DataFrame, theme="dark") -> go.Figure:
    cats = ["Score coût", "Score liquidité", "Score risque", "Score simplicité"]
    fig = go.Figure()
    for c in table.index:
        if table.loc[c, "Admissible"] and not pd.isna(table.loc[c, "Score global"]):
            vals = [table.loc[c, k] for k in cats]
            fig.add_trace(go.Scatterpolar(r=vals + vals[:1], theta=cats + cats[:1], name=c, fill="toself",
                                          line=dict(color=_c(c)), opacity=0.55))
    fig.update_layout(polar=dict(radialaxis=dict(range=[0, 100], gridcolor="rgba(148,163,184,.25)"),
                                 bgcolor="rgba(0,0,0,0)"))
    return style(fig, theme, height=420)


def score_heatmap(table: pd.DataFrame, theme="dark") -> go.Figure:
    cols = ["Score coût", "Score liquidité", "Score risque", "Score simplicité", "Score global"]
    t = table[table["Admissible"]]
    fig = go.Figure(go.Heatmap(z=t[cols].values, x=cols, y=list(t.index), colorscale=[[0, P["red"]], [.5, P["orange"]], [1, P["green"]]],
                               zmin=0, zmax=100, text=np.round(t[cols].values.astype(float), 1), texttemplate="%{text}",
                               hovertemplate="%{y} · %{x} : %{z:.1f}<extra></extra>"))
    fig.update_yaxes(autorange="reversed")
    return style(fig, theme, height=300, legend_bottom=False)


def robustness_bar(rob: pd.Series, theme="dark") -> go.Figure:
    fig = go.Figure(go.Bar(x=list(rob.index), y=rob.values * 100, marker_color=[_c(c) for c in rob.index],
                           text=[f"{v:.1%}".replace(".", ",") for v in rob.values], textposition="outside"))
    fig.update_yaxes(title="% des tirages de pondérations", range=[0, 105])
    return style(fig, theme, height=320, legend_bottom=False)


# ---------------------------------------------------------------- sensibilité
def tornado(df: pd.DataFrame, code: str, theme="dark") -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Bar(y=df["Variable"], x=df["Δ bas"], orientation="h", name="Valeur basse", marker_color=P["cyan"],
                         customdata=df[["Bas", "Unité"]].values,
                         hovertemplate="%{y}<br>valeur basse %{customdata[0]} %{customdata[1]}<br>Δ coût %{x:,.2f} MAD<extra></extra>"))
    fig.add_trace(go.Bar(y=df["Variable"], x=df["Δ haut"], orientation="h", name="Valeur haute", marker_color=P["orange"],
                         customdata=df[["Haut", "Unité"]].values,
                         hovertemplate="%{y}<br>valeur haute %{customdata[0]} %{customdata[1]}<br>Δ coût %{x:,.2f} MAD<extra></extra>"))
    fig.update_layout(barmode="relative")
    fig.update_xaxes(title=f"Variation du coût total de la stratégie {code} (MAD)")
    return style(fig, theme, height=440)


def sensitivity_lines(curve: pd.DataFrame, label: str, theme="dark") -> go.Figure:
    fig = go.Figure()
    for c in STRATEGY_CODES:
        fig.add_trace(go.Scatter(x=curve["valeur"], y=curve[c], mode="lines+markers", name=c, line=dict(color=_c(c), width=3)))
    fig.update_xaxes(title=label); fig.update_yaxes(title="Coût total (MAD)")
    return style(fig, theme, height=380)


def surface3d(inp: CaseInputs, code: str, theme="dark") -> go.Figure:
    ctx = build_context(inp)
    days = np.arange(15, 181, 15)
    bids = np.linspace(ctx.spot.bid * 0.9, ctx.spot.bid * 1.1, 25)
    z = scenario_engine.surface_grid(inp, code, days, bids)
    fig = go.Figure(go.Surface(x=bids, y=days, z=z, colorscale="Viridis", colorbar=dict(title="MAD"),
                               hovertemplate="USD/MAD futur %{x:.3f}<br>Durée %{y} j<br>Coût %{z:,.0f} MAD<extra></extra>"))
    fig.update_layout(scene=dict(xaxis_title="USD/MAD acheteur futur", yaxis_title="Durée (jours)", zaxis_title="Coût (MAD)"))
    return style(fig, theme, height=500, legend_bottom=False)


# ---------------------------------------------------------------- risque
def risk_matrix(reg: pd.DataFrame, theme="dark") -> go.Figure:
    fig = go.Figure()
    for p in range(1, 6):
        for i in range(1, 6):
            s = p * i
            col = "rgba(16,185,129,.28)" if s <= 6 else ("rgba(245,158,11,.30)" if s <= 12 else "rgba(239,68,68,.32)")
            fig.add_shape(type="rect", x0=i - .5, x1=i + .5, y0=p - .5, y1=p + .5, fillcolor=col, line=dict(width=0), layer="below")
    jit = {}
    xs, ys, txt, hov = [], [], [], []
    for k, r in reg.reset_index(drop=True).iterrows():
        key = (r["Impact (1-5)"], r["Probabilité (1-5)"])
        n = jit.get(key, 0); jit[key] = n + 1
        xs.append(key[0] + (n % 2) * 0.28 - 0.14); ys.append(key[1] + (n // 2) * 0.28 - 0.14)
        txt.append(str(k + 1)); hov.append(f"{r['Risque']}<br>Score {r['Score']}")
    fig.add_trace(go.Scatter(x=xs, y=ys, mode="markers+text", text=txt, hovertext=hov, hoverinfo="text",
                             marker=dict(size=26, color=P["blue"], line=dict(width=2, color="white")), textfont=dict(color="white")))
    fig.update_xaxes(title="Impact (1-5)", range=[.5, 5.5], dtick=1); fig.update_yaxes(title="Probabilité (1-5)", range=[.5, 5.5], dtick=1)
    return style(fig, theme, height=440, legend_bottom=False)


def box_costs(dist: pd.DataFrame, theme="dark") -> go.Figure:
    fig = go.Figure()
    for c in dist.columns:
        fig.add_trace(go.Box(y=dist[c], name=c, marker_color=_c(c), boxmean=True))
    fig.update_yaxes(title="Coût total simulé (MAD)")
    return style(fig, theme, height=400)


def hist_costs(dist: pd.DataFrame, code: str, metrics: pd.DataFrame, theme="dark") -> go.Figure:
    fig = go.Figure(go.Histogram(x=dist[code], nbinsx=60, marker_color=_c(code), opacity=.85))
    var = metrics.loc[code, "VaR 95%"]; es = metrics.loc[code, "ES 95%"]
    fig.add_vline(x=var, line_dash="dash", line_color=P["orange"], annotation_text="VaR 95 %")
    fig.add_vline(x=es, line_dash="dot", line_color=P["red"], annotation_text="ES 95 %", annotation_position="top left")
    fig.update_xaxes(title="Coût total simulé (MAD)"); fig.update_yaxes(title="Fréquence")
    return style(fig, theme, height=380, legend_bottom=False)


def cdf_costs(dist: pd.DataFrame, theme="dark", target: float | None = None) -> go.Figure:
    fig = go.Figure()
    for c in dist.columns:
        v = np.sort(dist[c].values)
        fig.add_trace(go.Scatter(x=v, y=np.arange(1, len(v) + 1) / len(v), mode="lines", name=c, line=dict(color=_c(c), width=3)))
    if target is not None:
        fig.add_vline(x=target, line_dash="dash", line_color=P["orange"], annotation_text="Coût cible")
    fig.update_xaxes(title="Coût total simulé (MAD)"); fig.update_yaxes(title="Probabilité cumulée")
    return style(fig, theme, height=380)


def sims_scatter(sims: np.ndarray, dist: pd.DataFrame, code: str, theme="dark") -> go.Figure:
    """WebGL (Scattergl) : justifié par le volume (10 000 points)."""
    fig = go.Figure(go.Scattergl(x=sims, y=dist[code], mode="markers", marker=dict(size=3, color=_c(code), opacity=.35)))
    fig.update_xaxes(title="Cours USD/MAD acheteur futur simulé"); fig.update_yaxes(title="Coût total (MAD)")
    return style(fig, theme, height=380, legend_bottom=False)


def stress_bars(shocks: pd.DataFrame, theme="dark") -> go.Figure:
    fig = go.Figure()
    for c in ("A", "C"):
        fig.add_trace(go.Bar(name=c, x=list(shocks.columns), y=shocks.loc[c], marker_color=_c(c)))
    for c in ("B", "D", "E"):
        fig.add_trace(go.Scatter(name=f"{c} (figé)", x=list(shocks.columns), y=shocks.loc[c], mode="lines+markers",
                                 line=dict(color=_c(c), dash="dot")))
    fig.update_yaxes(title="Coût total (MAD)"); fig.update_xaxes(title="Choc sur le cours acheteur futur")
    return style(fig, theme, height=400)


def delay_curve(inp: CaseInputs, theme="dark") -> go.Figure:
    curve = scenario_engine.sensitivity_curve(inp, "delay", [0, 5, 10, 15, 20, 30, 45, 60, 90])
    return sensitivity_lines(curve, "Retard d'encaissement (jours)", theme)
