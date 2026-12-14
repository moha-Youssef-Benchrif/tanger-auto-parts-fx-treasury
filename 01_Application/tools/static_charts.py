"""Graphiques statiques vectoriels (matplotlib) pour Word, PowerPoint et PDF, alimentés par le même moteur que l'application."""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker  # noqa: F401
import numpy as np
from matplotlib.patches import PathPatch
from matplotlib.path import Path as MPath

from core import risk_engine, scenario_engine
from core.hedging import STRATEGY_CODES, currency_decision_grid, evaluate_strategy
from services.calculation_service import Bundle

COL = {"A": "#EF4444", "B": "#3B82F6", "C": "#F59E0B", "D": "#10B981", "E": "#06B6D4"}
NAVY, MUTED = "#0B1120", "#64748B"
COMP_COL = {"Nominal": "#3B82F6", "Financement": "#F59E0B", "Opportunité": "#06B6D4", "Frais": "#A78BFA", "Retard": "#EF4444"}

plt.rcParams.update({"font.family": ["Segoe UI", "DejaVu Sans"], "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#CBD5E1", "axes.labelcolor": "#334155", "xtick.color": "#334155", "ytick.color": "#334155",
                     "axes.grid": True, "grid.color": "#E2E8F0", "grid.linewidth": .8, "axes.titleweight": "bold", "axes.titlesize": 11,
                     "legend.frameon": False, "svg.fonttype": "path"})


def fr(x, d=0):
    return f"{x:,.{d}f}".replace(",", " ").replace(".", ",")


def cashflow(b: Bundle):
    fig, ax = plt.subplots(figsize=(7, 3.4))
    labels = ["J0\nPaiement fournisseur", f"J+{b.inp.tx.days}\nEncaissement client"]
    vals = [-b.inp.tx.usd_payment, b.inp.tx.usd_receipt]
    ax.bar(labels, vals, color=["#EF4444", "#10B981"], width=.45)
    for i, v in enumerate(vals):
        ax.text(i, v + (4000 if v > 0 else -4000), f"{v:+,.0f} USD".replace(",", " "), ha="center", va="bottom" if v > 0 else "top", fontweight="bold")
    ax.axhline(0, color="#64748B", lw=1); ax.set_ylim(-130000, 130000); ax.set_ylabel("USD")
    ax.set_title("Flux en dollars : position nette nulle, mais courte à J0 et longue à J+60")
    return fig


def currency_heat(b: Bundle):
    ctx = b.ctx
    e0, u0 = ctx.eur.ask, ctx.spot.ask
    eur = np.linspace(e0 * .94, e0 * 1.06, 81); usd = np.linspace(u0 * .94, u0 * 1.06, 81)
    z = currency_decision_grid(ctx, eur, usd)
    lim = abs(z).max()
    fig, ax = plt.subplots(figsize=(7, 4.4))
    im = ax.pcolormesh(eur, usd, z, cmap="RdYlBu_r" if False else matplotlib.colors.LinearSegmentedColormap.from_list("d", ["#10B981", "#F8FAFC", "#3B82F6"]),
                       vmin=-lim, vmax=lim, shading="auto")
    ax.contour(eur, usd, z, levels=[0], colors="#0F172A", linewidths=2)
    ax.plot([e0], [u0], "o", color="#F59E0B", ms=10, mec="white", mew=2)
    ax.annotate("Cotation actuelle", (e0, u0), (e0 - .35, u0 + .33), arrowprops=dict(arrowstyle="->"), fontsize=8.5)
    # z = EUR − USD : positif (bleu, bas-droite : USD/MAD bas, EUR/MAD haut) → payer en USD ; négatif (vert, haut-gauche) → payer en EUR
    ax.text(eur.max() - .02, usd.min() + .03, "Bleu : payer en USD préférable", color="#1D4ED8", fontsize=8.5, ha="right", fontweight="bold")
    ax.text(eur.min() + .02, usd.max() - .03, "Vert : payer en EUR préférable", color="#047857", fontsize=8.5, va="top", fontweight="bold")
    ax.set_xlabel("EUR/MAD vendeur"); ax.set_ylabel("USD/MAD vendeur"); ax.grid(False)
    fig.colorbar(im, label="EUR − USD, MAD (positif : USD moins cher)")
    ax.set_title("Heatmap de décision de la devise de paiement (ligne noire = équivalence)")
    return fig


def waterfall(b: Bundle, code: str):
    r = b.results[code]
    comps = r.cost_components()
    names = [k for k, v in comps.items() if abs(v) > 1e-9] or ["Nominal"]
    vals = [comps[k] for k in names]
    fig, ax = plt.subplots(figsize=(6.4, 3.4))
    cum = 0
    for i, (n, v) in enumerate(zip(names, vals)):
        ax.bar(i, v, bottom=cum, color=COMP_COL[n], width=.55)
        ax.text(i, cum + v + max(vals) * .03, fr(v, 2), ha="center", fontsize=8.5)
        cum += v
    ax.bar(len(names), cum, color=NAVY, width=.55); ax.text(len(names), cum + max(vals) * .03, fr(cum, 2), ha="center", fontweight="bold", fontsize=8.5)
    ax.set_xticks(range(len(names) + 1)); ax.set_xticklabels(names + ["Total"]); ax.set_ylabel("MAD")
    ax.set_title(f"Cascade du coût - stratégie {code} ({r.name})", fontsize=10)
    return fig


def cost_stack(b: Bundle):
    fig, ax = plt.subplots(figsize=(7, 3.8))
    codes = list(b.results)
    pos = np.zeros(len(codes)); neg = np.zeros(len(codes))
    for comp in COMP_COL:
        v = np.array([b.results[c].cost_components()[comp] for c in codes])
        ax.bar(codes, np.where(v > 0, v, 0), bottom=pos, color=COMP_COL[comp], label=comp, width=.55); pos += np.where(v > 0, v, 0)
    for i, c in enumerate(codes):
        ax.text(i, pos[i] + 250, fr(b.results[c].total_cost_mad, 0), ha="center", fontsize=8.5, fontweight="bold")
    ax.set_ylim(0, pos.max() * 1.12)
    ax.set_ylabel("Coût à J+60 (MAD)"); ax.legend(ncol=5, loc="upper center", bbox_to_anchor=(.5, -.12), fontsize=8)
    ax.set_title("Coût économique total par stratégie - scénario central")
    return fig


def payoff(b: Bundle):
    ctx = b.ctx
    xs = np.linspace(ctx.spot.bid * .88, ctx.spot.bid * 1.12, 80)
    fig, ax = plt.subplots(figsize=(7.2, 4))
    for c in STRATEGY_CODES:
        ax.plot(xs, [evaluate_strategy(c, ctx, x).total_cost_mad for x in xs], color=COL[c], lw=2.4, label=f"{c} - {b.results[c].name}")
    ax.axhline(0, color="#64748B", lw=1, ls=":"); ax.axvline(ctx.fwd_usd.bid, color="#06B6D4", ls="--", lw=1.4)
    ax.text(ctx.fwd_usd.bid, ax.get_ylim()[0] * .92, " terme acheteur", color="#0891B2", fontsize=8, va="bottom")
    ax.set_xlabel("Cours USD/MAD acheteur à J+60"); ax.set_ylabel("Coût total (MAD)"); ax.legend(fontsize=7.4, loc="lower left")
    ax.set_title("Diagramme de payoff : le coût selon le cours futur")
    return fig


def scenarios(b: Bundle):
    t = b.scen_costs
    fig, ax = plt.subplots(figsize=(7.2, 3.8))
    w = .15; x = np.arange(len(t.columns))
    for i, c in enumerate(t.index):
        ax.bar(x + (i - 2) * w, t.loc[c], w, color=COL[c], label=c)
    ax.axhline(0, color="#64748B", lw=1); ax.set_xticks(x); ax.set_xticklabels([f"{n}\n({b.params['scenarios'].get(n, '')})" for n in t.columns], fontsize=8)
    ax.set_ylabel("Coût total (MAD)"); ax.legend(ncol=5, fontsize=8)
    ax.set_title("Coût total par scénario de cours USD/MAD acheteur futur")
    return fig


def tornado(b: Bundle, code="D"):
    df = scenario_engine.tornado(b.inp, code)
    fig, ax = plt.subplots(figsize=(7.2, 4))
    y = np.arange(len(df))
    ax.barh(y, df["Δ bas"], color="#06B6D4", label="Valeur basse"); ax.barh(y, df["Δ haut"], color="#F59E0B", label="Valeur haute")
    ax.set_yticks(y); ax.set_yticklabels(df["Variable"], fontsize=8.5); ax.axvline(0, color="#334155", lw=1)
    ax.set_xlabel(f"Variation du coût total de {code} (MAD)"); ax.legend(fontsize=8)
    ax.set_title(f"Tornado - sensibilité de la stratégie {code} (base {fr(df.attrs['base'], 2)} MAD)")
    return fig


def radar(b: Bundle):
    t = b.decision.table
    cats = ["Coût", "Liquidité", "Risque", "Simplicité"]; keys = ["Score coût", "Score liquidité", "Score risque", "Score simplicité"]
    ang = np.linspace(0, 2 * np.pi, 4, endpoint=False).tolist(); ang += ang[:1]
    fig = plt.figure(figsize=(5.4, 4.6)); ax = fig.add_subplot(111, polar=True)
    for c in t.index:
        if t.loc[c, "Admissible"]:
            v = [t.loc[c, k] for k in keys]; v += v[:1]
            ax.plot(ang, v, color=COL[c], lw=2.2, label=c); ax.fill(ang, v, color=COL[c], alpha=.12)
    ax.set_xticks(ang[:-1]); ax.set_xticklabels(cats); ax.set_ylim(0, 100); ax.legend(loc="upper right", bbox_to_anchor=(1.18, 1.1))
    ax.set_title("Radar des scores multicritères (0-100)", pad=18)
    return fig


def score_heat(b: Bundle):
    t = b.decision.table; t = t[t["Admissible"]]
    cols = ["Score coût", "Score liquidité", "Score risque", "Score simplicité", "Score global"]
    fig, ax = plt.subplots(figsize=(7, 2.9))
    im = ax.imshow(t[cols].values.astype(float), cmap=matplotlib.colors.LinearSegmentedColormap.from_list("s", ["#EF4444", "#F59E0B", "#10B981"]), vmin=0, vmax=100, aspect="auto")
    ax.set_xticks(range(len(cols))); ax.set_xticklabels([c.replace("Score ", "") for c in cols]); ax.set_yticks(range(len(t))); ax.set_yticklabels(t.index); ax.grid(False)
    for i in range(len(t)):
        for j in range(len(cols)):
            ax.text(j, i, f"{t[cols].values[i, j]:.0f}", ha="center", va="center", fontsize=9, fontweight="bold")
    ax.set_title("Matrice multicritère (stratégies admissibles)")
    return fig


def risk_matrix(b: Bundle):
    reg = b.risk_register
    fig, ax = plt.subplots(figsize=(6.4, 4.4))
    for p in range(1, 6):
        for i in range(1, 6):
            s = p * i
            ax.add_patch(plt.Rectangle((i - .5, p - .5), 1, 1, color="#BBF7D0" if s <= 6 else ("#FDE68A" if s <= 12 else "#FECACA"), lw=0))
    seen = {}
    for k, r in reg.reset_index(drop=True).iterrows():
        key = (r["Impact (1-5)"], r["Probabilité (1-5)"]); n = seen.get(key, 0); seen[key] = n + 1
        ax.scatter(key[0] + (n % 2) * .3 - .15, key[1] + (n // 2) * .3 - .15, s=330, color="#3B82F6", ec="white", lw=2, zorder=3)
        ax.text(key[0] + (n % 2) * .3 - .15, key[1] + (n // 2) * .3 - .15, str(k + 1), color="white", ha="center", va="center", fontsize=8.5, fontweight="bold", zorder=4)
    ax.set_xlim(.5, 5.5); ax.set_ylim(.5, 5.5); ax.set_xlabel("Impact (1-5)"); ax.set_ylabel("Probabilité (1-5)"); ax.grid(False)
    ax.set_title("Matrice des risques (numéros = registre des risques)")
    return fig


def mc_box(b: Bundle):
    sims, dist, met = risk_engine.monte_carlo(b.ctx)
    fig, axs = plt.subplots(1, 3, figsize=(10.5, 3.5))
    axs[0].boxplot([dist[c] for c in dist.columns], tick_labels=list(dist.columns), patch_artist=True,
                   boxprops=dict(facecolor="#BFDBFE"), medianprops=dict(color="#0F172A"))
    axs[0].set_title("Box plot du coût simulé (MAD)")
    axs[1].hist(dist["A"], bins=60, color="#EF4444", alpha=.85)
    axs[1].axvline(met.loc["A", "VaR 95%"], color="#F59E0B", ls="--", label="VaR 95 %"); axs[1].axvline(met.loc["A", "ES 95%"], color="#7F1D1D", ls=":", label="ES 95 %")
    axs[1].legend(fontsize=8); axs[1].set_title("Histogramme - stratégie A (MAD)")
    for c in ("A", "C", "D"):
        v = np.sort(dist[c].values); axs[2].plot(v, np.arange(1, len(v) + 1) / len(v), color=COL[c], lw=2.2, label=c)
    axs[2].legend(fontsize=8); axs[2].set_title("Distribution cumulative (MAD)")
    fig.suptitle("Simulation Monte Carlo : 10 000 tirages, volatilité 6 % (HYPOTHÈSE pédagogique, ni historique ni prévision)", fontsize=9, y=1.02)
    fig.tight_layout()
    return fig


def surface3d(b: Bundle, code="B"):
    ctx = b.ctx
    days = np.arange(15, 181, 15); bids = np.linspace(ctx.spot.bid * .9, ctx.spot.bid * 1.1, 30)
    z = scenario_engine.surface_grid(b.inp, code, days, bids)
    X, Y = np.meshgrid(bids, days)
    fig = plt.figure(figsize=(6.6, 4.6)); ax = fig.add_subplot(111, projection="3d")
    ax.plot_surface(X, Y, z, cmap="viridis", edgecolor="none", alpha=.95)
    ax.set_xlabel("USD/MAD futur", fontsize=8); ax.set_ylabel("Durée (j)", fontsize=8); ax.set_zlabel("Coût (MAD)", fontsize=8)
    ax.set_title(f"Surface de sensibilité - stratégie {code}")
    return fig


def scatter_cl(b: Bundle):
    fig, ax = plt.subplots(figsize=(6.6, 3.8)); adm = b.decision.admissible
    for c, r in b.results.items():
        ax.scatter(r.liquidity_j0_mad, r.total_cost_mad, s=300 + r.residual_exposure_usd / 60, color=COL[c], alpha=1 if c in adm else .3, ec="white", lw=2)
        ax.text(r.liquidity_j0_mad, r.total_cost_mad, c, ha="center", va="center", color="white", fontweight="bold")
    ax.margins(x=.18, y=.18)
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: fr(v)))
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: fr(v)))
    ax.set_xlabel("Trésorerie MAD immobilisée à J0 (MAD)"); ax.set_ylabel("Coût total (MAD)")
    ax.set_title("Coût vs liquidité (taille = exposition résiduelle ; translucide = exclue)")
    return fig


def forward_chart(b: Bundle):
    ctx = b.ctx
    cats = ["USD/MAD\nacheteur", "USD/MAD\nvendeur", "EUR/MAD\nacheteur", "EUR/MAD\nvendeur"]
    spot = [ctx.spot.bid, ctx.spot.ask, ctx.eur.bid, ctx.eur.ask]; fw = [ctx.fwd_usd.bid, ctx.fwd_usd.ask, ctx.fwd_eur.bid, ctx.fwd_eur.ask]
    x = np.arange(4); fig, ax = plt.subplots(figsize=(7, 3.6))
    ax.bar(x - .18, spot, .36, color="#3B82F6", label="Comptant"); ax.bar(x + .18, fw, .36, color="#06B6D4", label="À terme 60 j")
    for i in range(4):
        ax.text(x[i] - .18, spot[i] + .03, f"{spot[i]:.4f}", ha="center", fontsize=7.5); ax.text(x[i] + .18, fw[i] + .03, f"{fw[i]:.4f}", ha="center", fontsize=7.5)
    ax.set_ylim(9.5, 11.2); ax.set_xticks(x); ax.set_xticklabels(cats); ax.set_ylabel("MAD pour 1 unité"); ax.legend()
    ax.set_title("Comptant vs terme : déport sur le USD, report sur l'EUR")
    return fig


def sankey_costs(b: Bundle):
    """Sankey statique : stratégies -> composantes de coût (rubans de Bézier)."""
    comps = list(COMP_COL); codes = list(b.results)
    flows = [(c, k, b.results[c].cost_components()[k]) for c in codes for k in comps if b.results[c].cost_components()[k] > .005]
    left_tot = {c: sum(v for a, _, v in flows if a == c) for c in codes}
    right_tot = {k: sum(v for _, kk, v in flows if kk == k) for k in comps}
    gap = 1200.0
    def stack(totals):
        y, pos = 0, {}
        for k, t in totals.items():
            if t <= 0: continue
            pos[k] = [y, y + t]; y += t + gap
        return pos, y
    L, hl = stack(left_tot); R, hr = stack(right_tot); H = max(hl, hr)
    fig, ax = plt.subplots(figsize=(7.4, 4.2)); ax.axis("off"); ax.set_xlim(-.35, 1.45); ax.set_ylim(-gap, H)
    lo = {k: v[0] for k, v in L.items()}; ro = {k: v[0] for k, v in R.items()}
    for a, k, v in flows:
        y0, y1 = lo[a], ro[k]
        verts = [(0, y0), (.5, y0), (.5, y1), (1, y1), (1, y1 + v), (.5, y1 + v), (.5, y0 + v), (0, y0 + v), (0, y0)]
        codes_p = [MPath.MOVETO, MPath.CURVE4, MPath.CURVE4, MPath.CURVE4, MPath.LINETO, MPath.CURVE4, MPath.CURVE4, MPath.CURVE4, MPath.CLOSEPOLY]
        ax.add_patch(PathPatch(MPath(verts, codes_p), fc=COL[a], alpha=.35, ec="none")); lo[a] += v; ro[k] += v
    for c, (s, e) in L.items():
        ax.add_patch(plt.Rectangle((-.02, s), .02, e - s, color=COL[c])); ax.text(-.04, (s + e) / 2, f"{c}", ha="right", va="center", fontweight="bold")
    for k, (s, e) in R.items():
        ax.add_patch(plt.Rectangle((1, s), .02, e - s, color=COMP_COL[k])); ax.text(1.04, (s + e) / 2, f"{k}  {fr(e - s, 0)} MAD", va="center", fontsize=8.5)
    ax.set_title("Sankey : stratégies → composantes du coût (MAD)")
    return fig


ALL_CHARTS = {
    "cashflow_timeline": cashflow, "currency_heatmap": currency_heat, "waterfall_B": lambda b: waterfall(b, "B"),
    "waterfall_D": lambda b: waterfall(b, "D"), "waterfall_E": lambda b: waterfall(b, "E"), "cost_stack": cost_stack,
    "payoff": payoff, "scenarios": scenarios, "tornado_D": lambda b: tornado(b, "D"), "tornado_B": lambda b: tornado(b, "B"),
    "radar": radar, "score_heatmap": score_heat, "risk_matrix": risk_matrix, "monte_carlo": mc_box,
    "surface3d_B": lambda b: surface3d(b, "B"), "cost_liquidity": scatter_cl, "forward_vs_spot": forward_chart,
    "sankey_costs": sankey_costs,
}
