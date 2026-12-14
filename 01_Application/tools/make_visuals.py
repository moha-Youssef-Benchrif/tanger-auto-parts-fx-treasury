"""Génère toutes les visualisations : SVG + PNG (statiques), HTML (Plotly interactif), diagrammes pour l'application.

Usage :  python tools/make_visuals.py
"""
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import matplotlib.pyplot as plt  # noqa: E402

import diagrams  # noqa: E402
import static_charts  # noqa: E402
from components import charts  # noqa: E402
from services.calculation_service import compute  # noqa: E402

OUT = ROOT.parent / "06_Visualisations"
SVG, PNG, HTML = OUT / "SVG", OUT / "PNG", OUT / "HTML"
ASSET_DIAG = ROOT / "assets" / "diagrams"
for d in (SVG, PNG, HTML, ASSET_DIAG):
    d.mkdir(parents=True, exist_ok=True)


def save(fig, name):
    fig.savefig(SVG / f"{name}.svg", bbox_inches="tight", facecolor="white")
    fig.savefig(PNG / f"{name}.png", dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def main():
    b = compute()
    n = 0
    for name, fn in static_charts.ALL_CHARTS.items():
        save(fn(b), name); n += 1
    for name, fn in diagrams.ALL.items():
        save(fn(), name); n += 1
        # Préfixe \\?\ : contourne la limite MAX_PATH (260) de Windows pour les dossiers profonds.
        dst = str(ASSET_DIAG / f"{name}.svg")
        shutil.copyfile(SVG / f"{name}.svg", "\\\\?\\" + dst if len(dst) > 240 else dst)
    # --- HTML interactifs (Plotly) : plotly.min.js partagé
    th = "light"
    figs = {
        "payoff": charts.payoff(b.ctx, th), "heatmap_devise": charts.currency_heatmap(b.ctx, th),
        "sankey_couts": charts.sankey_costs(b.results, th), "cout_par_strategie": charts.cost_stack(b.results, th),
        "radar_scores": charts.radar(b.decision.table, th), "matrice_scores": charts.score_heatmap(b.decision.table, th),
        "matrice_risques": charts.risk_matrix(b.risk_register, th), "surface3d_B": charts.surface3d(b.inp, "B", th),
        "scenarios": charts.scenario_bars(b.scen_costs, th), "forward_curve": charts.forward_curve(b.ctx, th),
        "cashflow_timeline": charts.cashflow_timeline(b.flows, th), "stress": charts.stress_bars(b.shocks, th),
        "waterfall_B": charts.waterfall(b.results["B"], th), "waterfall_D": charts.waterfall(b.results["D"], th),
    }
    from core import risk_engine, scenario_engine
    sims, dist, met = risk_engine.monte_carlo(b.ctx)
    figs.update({"mc_box": charts.box_costs(dist, th), "mc_hist_A": charts.hist_costs(dist, "A", met, th), "mc_cdf": charts.cdf_costs(dist, th),
                 "tornado_D": charts.tornado(scenario_engine.tornado(b.inp, "D"), "D", th), "mc_scatter_A": charts.sims_scatter(sims, dist, "A", th)})
    for name, f in figs.items():
        f.write_html(HTML / f"{name}.html", include_plotlyjs="directory", full_html=True, config={"displaylogo": False})
    print(f"{n} figures statiques (SVG+PNG), {len(figs)} HTML interactifs -> {OUT}")


if __name__ == "__main__":
    main()
