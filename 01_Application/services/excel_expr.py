"""Générateur d'expressions Excel : une seule source de vérité pour toutes les formules de coût du classeur.

Chaque fonction renvoie une CHAÎNE de formule (sans « = ») construite à partir de plages nommées. Le même
générateur alimente la feuille de détail (09), les scénarios (11), les chocs (12), le tornado (13) et la
simulation Monte Carlo (14) : les écarts de logique entre feuilles sont donc impossibles par construction.

Les formules reproduisent `core.hedging.evaluate_strategy` ligne à ligne (mêmes conventions : intérêts simples,
base configurable, coûts exprimés en MAD à J+horizon).
"""
from __future__ import annotations

CODES = ("A", "B", "C", "D", "E")
CASH_LABEL, LOAN_LABEL = "Trésorerie propre", "Emprunt MAD"


def _g(ov):
    ov = ov or {}
    return lambda k: ov.get(k, k)


def fwd_bid(ov=None) -> str:
    g = _g(ov)
    t = f"({g('Jours')}/{g('Base')})"
    return f"({g('USD_Bid')}*(1+{g('MAD_Dep')}*{t})/(1+{g('USD_Bor')}*{t})+{g('Decal_Terme')})"


def fwd_ask(ov=None) -> str:
    g = _g(ov)
    t = f"({g('Jours')}/{g('Base')})"
    return f"({g('USD_Ask')}*(1+{g('MAD_Bor')}*{t})/(1+{g('USD_Dep')}*{t})+{g('Decal_Terme')})"


def components(code: str, fb: str, fa: str, ov=None) -> dict[str, str]:
    """Composantes de coût de la stratégie `code` (nominal, financement, opportunité, frais, retard)."""
    g = _g(ov)
    N, R, d, h, D, B = g("Pay_USD"), g("Recv_USD"), g("Retard"), g("Couverture"), g("Jours"), g("Base")
    sa = g("USD_Ask")
    init = f"({N}*{sa})"

    def bp(amount: str, fee: str) -> str:
        return f"(({amount})*{g(fee)}/10000)"

    if code == "A":
        cash = f'({g("Fin_A")}="{CASH_LABEL}")'
        rate = f"IF({cash},{g('MAD_Dep')},{g('MAD_Bor')})"
        return {
            "nominal": f"({init}-{R}*{fb})",
            "financing": f'IF({cash},0,{init}*{g("MAD_Bor")}*{D}/{B})',
            "opportunity": f'IF({cash},{init}*{g("MAD_Dep")}*{D}/{B},0)',
            "fees": f'({bp(init, "Fee_Spot")}+{bp(f"{R}*{fb}", "Fee_Spot")})',
            "delay": f"({init}*{rate}*{d}/{B})",
        }
    if code in ("B", "E"):
        hed = f"({h}*{R})"
        recf = f"({hed}*{fwd_bid(ov)})"
        recs = f"(({R}-{hed})*{fb})"
        rate = g("MAD_Dep") if code == "B" else g("MAD_Bor")
        fund = f"({init}*{rate}*{D}/{B})"
        fees = f'({bp(init, "Fee_Swap")}+{bp(recs, "Fee_Spot")}' + (f'+{bp(init, "Fee_MADLoan")}' if code == "E" else "") + ")"
        return {
            "nominal": f"({init}-{recf}-{recs})",
            "financing": fund if code == "E" else "0",
            "opportunity": fund if code == "B" else "0",
            "fees": fees,
            "delay": f"({hed}*{g('USD_Bor')}*{d}/{B}*{fa}-{recf}*{rate}*{d}/{B})",
        }
    # C ou D : emprunt USD
    L = N
    intr = f"({L}*{g('USD_Bor')}*{D}/{B})"
    intd = f"({L}*{g('USD_Bor')}*{d}/{B})"
    short = f"({L}+{intr}+{intd}-{R})"
    conv = f"IF({short}>=0,{fa},{fb})"
    hint = f"MIN({h}*{intr},MAX({short},0))" if code == "D" else "0"
    fees = bp(f"{L}*{sa}", "Fee_USDLoan") + (f'+{bp(f"({hint})*{fwd_ask(ov)}", "Fee_Fwd")}' if code == "D" else "")
    return {
        "nominal": f"(({L}-{R})*{conv})",
        "financing": f"(({hint})*{fwd_ask(ov)}+({intr}-({hint}))*{conv})",
        "opportunity": "0",
        "fees": f"({fees})",
        "delay": f"({intd}*{conv})",
    }


def total(code: str, fb: str, fa: str, ov=None) -> str:
    c = components(code, fb, fa, ov)
    return "+".join(c[k] for k in ("nominal", "financing", "opportunity", "fees", "delay"))
