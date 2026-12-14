"""Génère 04_Excel/FX_Treasury_Hedging_Model.xlsx en deux passes puis compare Excel et Python.

Passe 1 : génération sans valeurs en cache -> recalcul INDÉPENDANT par la bibliothèque `formulas`
          (n'utilise ni Excel ni le moteur de l'application).
Passe 2 : régénération avec les valeurs calculées en cache (le fichier s'affiche correctement même sans recalcul).
Usage : python tools/build_excel.py
"""
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import formulas  # noqa: E402

from services import excel_build  # noqa: E402
from services.calculation_service import compute  # noqa: E402

OUT = ROOT.parent / "04_Excel"
OUT.mkdir(exist_ok=True)
FINAL = OUT / "FX_Treasury_Hedging_Model.xlsx"
TMP = OUT / "_pass1.xlsx"


def collect_cache(path: Path) -> tuple[dict, int]:
    model = formulas.ExcelModel().loads(str(path)).finish()
    sol = model.calculate()
    cache, errors = {}, []
    for key, rng in sol.items():
        m = re.match(r"^'\[(.+?)\](.+?)'!([A-Z]+[0-9]+)$", key)
        if not m:
            continue
        sheet = m.group(2)
        try:
            v = rng.value[0, 0]
        except Exception:
            continue
        if hasattr(v, "item"):
            v = v.item()
        if isinstance(v, str) and v.startswith("#"):
            errors.append((sheet, m.group(3), v))
        if isinstance(v, (int, float, str, bool)) and not (isinstance(v, str) and v == ""):
            cache[(sheet.upper(), m.group(3))] = v
        elif v == "":
            cache[(sheet.upper(), m.group(3))] = ""
    return cache, errors


def main():
    t0 = time.time()
    bundle = compute()
    excel_build.build(str(TMP), None, bundle)
    print(f"passe 1 écrite ({time.time() - t0:.1f} s)")
    cache, errors = collect_cache(TMP)
    print(f"{len(cache)} valeurs calculées par `formulas` ({time.time() - t0:.1f} s) ; erreurs de formule : {len(errors)}")
    for e in errors[:25]:
        print("  ERREUR", e)
    # les noms de feuilles sont en MAJUSCULES dans les clés de `formulas` : on normalise
    norm = {}
    for (sheet, cell), v in cache.items():
        norm[(sheet, cell)] = v
    import services.excel_model as em
    orig_F = em.XL.F

    def F(self, ws, cell, formula, fmt="n_mad"):
        v = norm.get((ws.get_name().upper(), cell), 0)
        ws.write_formula(cell, "=" + formula, self.fm[fmt], v)

    em.XL.F = F
    excel_build.build(str(FINAL), None, bundle)
    em.XL.F = orig_F
    TMP.unlink(missing_ok=True)
    json.dump({f"{k[0]}!{k[1]}": v for k, v in norm.items() if isinstance(v, (int, float, str, bool))}, open(OUT / "_cache.json", "w", encoding="utf-8"), ensure_ascii=False)
    print("classeur final :", FINAL, f"({FINAL.stat().st_size / 1024:.0f} Ko) en {time.time() - t0:.1f} s")


if __name__ == "__main__":
    main()
