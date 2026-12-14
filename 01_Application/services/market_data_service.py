"""Accès aux données de marché : Academic Case Mode et Market Data Mode.

Règles :
* Aucune donnée de marché n'est fabriquée et aucune connexion API n'est simulée.
* Les données réelles proviennent d'un relevé manuel daté (CSV fourni dans 05_Data), d'une saisie manuelle
  ou d'un import CSV/Excel de l'utilisateur.
* Les cours de référence de Bank Al-Maghrib sont des cours MOYENS (ni acheteur ni vendeur) : ils ne
  sont pas des cotations exécutables. Pour calculer des coûts il faut leur appliquer un spread, qui est
  alors une HYPOTHÈSE explicite (par défaut : le spread absolu du dossier).
* Les cours des billets de banque sont des cours de change manuel distincts des cours scripturaux : ils
  ne doivent pas être mélangés avec les cours commerciaux.
"""
from __future__ import annotations

import base64
import io
from pathlib import Path
from typing import Optional

import pandas as pd

from config.settings import ACADEMIC_QUOTES, REAL_MARKET_FILE
from models.market_data import MarketSnapshot, Quote

REAL_COLUMNS = ["source", "consulted_at", "effective_date", "rate_type", "nature", "currency", "unit",
                "value_mid", "bid", "ask", "url", "comment"]


def academic_snapshot() -> MarketSnapshot:
    return MarketSnapshot.academic()


def load_real_market_file(path: Optional[Path | str | io.BytesIO | io.StringIO] = None) -> pd.DataFrame:
    """Charge le relevé de marché (CSV standard du projet). Lève une erreur claire si absent/incomplet."""
    path = path or REAL_MARKET_FILE
    if isinstance(path, (str, Path)) and not Path(path).exists():
        raise FileNotFoundError(f"Fichier de données réelles introuvable : {path}")
    df = pd.read_csv(path, sep=";", encoding="utf-8-sig", decimal=",") if _is_semicolon(path) else pd.read_csv(path)
    missing = [c for c in ("rate_type", "currency", "effective_date", "value_mid") if c not in df.columns]
    if missing:
        raise ValueError(f"Colonnes manquantes dans le fichier de marché : {missing}")
    return df


def _is_semicolon(path) -> bool:
    try:
        if isinstance(path, (str, Path)):
            head = Path(path).read_text(encoding="utf-8-sig").splitlines()[0]
        else:
            pos = path.tell()
            head = path.readline()
            head = head.decode() if isinstance(head, bytes) else head
            path.seek(pos)
        return head.count(";") > head.count(",")
    except Exception:
        return False


def parse_upload(contents: str, filename: str) -> pd.DataFrame:
    """Décode un fichier envoyé par dcc.Upload (CSV ou Excel)."""
    try:
        _, b64 = contents.split(",", 1)
        raw = base64.b64decode(b64)
    except Exception as exc:  # noqa: BLE001
        raise ValueError("Fichier illisible") from exc
    name = filename.lower()
    if name.endswith(".csv"):
        buf = io.BytesIO(raw)
        return load_real_market_file(buf)
    if name.endswith((".xlsx", ".xls")):
        return pd.read_excel(io.BytesIO(raw))
    raise ValueError("Format non pris en charge (CSV ou Excel attendu)")


def reference_rates(df: pd.DataFrame, rate_type: str = "Cours de référence (moyen)") -> pd.DataFrame:
    sub = df[df["rate_type"] == rate_type].copy()
    sub["effective_date"] = pd.to_datetime(sub["effective_date"])
    return sub.sort_values("effective_date")


def latest_reference(df: pd.DataFrame, currency: str) -> tuple[float, str]:
    sub = reference_rates(df)
    sub = sub[sub["currency"] == currency]
    if sub.empty:
        raise ValueError(f"Aucun cours de référence pour {currency} dans le fichier")
    row = sub.iloc[-1]
    return float(row["value_mid"]), pd.Timestamp(row["effective_date"]).strftime("%Y-%m-%d")


def snapshot_from_mid(usd_mid: float, eur_mid: float, spread_usd: float, spread_eur: float,
                      as_of: str, source: str, nature: str, base: Optional[MarketSnapshot] = None) -> MarketSnapshot:
    """Construit un jeu de cotations exécutables à partir de cours moyens + un spread HYPOTHÉTIQUE."""
    base = base or academic_snapshot()
    quotes = {
        "USD/MAD": Quote(pair="USD/MAD", bid=usd_mid - spread_usd / 2, ask=usd_mid + spread_usd / 2),
        "EUR/MAD": Quote(pair="EUR/MAD", bid=eur_mid - spread_eur / 2, ask=eur_mid + spread_eur / 2),
    }
    return MarketSnapshot(
        mode="market", source=source, as_of=as_of, nature=nature, quotes=quotes, rates=dict(base.rates),
        notes=[
            "Cours moyens de référence + spread HYPOTHÉTIQUE (ce n'est pas une cotation bancaire exécutable).",
            "Taux d'intérêt : valeurs pédagogiques du dossier conservées (taux de marché non relevés).",
        ],
    )


def market_snapshot_from_file(spread_usd: Optional[float] = None, spread_eur: Optional[float] = None,
                              path: Optional[Path | str] = None) -> MarketSnapshot:
    df = load_real_market_file(path)
    usd, d_usd = latest_reference(df, "USD")
    eur, d_eur = latest_reference(df, "EUR")
    aq = ACADEMIC_QUOTES
    su = spread_usd if spread_usd is not None else aq["USD/MAD"][1] - aq["USD/MAD"][0]
    se = spread_eur if spread_eur is not None else aq["EUR/MAD"][1] - aq["EUR/MAD"][0]
    return snapshot_from_mid(
        usd, eur, su, se, as_of=f"Cours de référence BAM du {d_usd}",
        source="Bank Al-Maghrib - Cours de référence (www.bkam.ma)",
        nature="Cours de référence MOYEN (non exécutable) + spread hypothétique",
    )


def manual_snapshot(usd_bid: float, usd_ask: float, eur_bid: float, eur_ask: float, as_of: str,
                    source: str = "Saisie manuelle", nature: str = "Cotations acheteur/vendeur saisies",
                    base: Optional[MarketSnapshot] = None) -> MarketSnapshot:
    base = base or academic_snapshot()
    return MarketSnapshot(
        mode="market", source=source, as_of=as_of, nature=nature,
        quotes={"USD/MAD": Quote(pair="USD/MAD", bid=usd_bid, ask=usd_ask),
                "EUR/MAD": Quote(pair="EUR/MAD", bid=eur_bid, ask=eur_ask)},
        rates=dict(base.rates),
        notes=["Cotations saisies par l'utilisateur ; taux pédagogiques du dossier conservés."],
    )


def real_data_gap_table(df: pd.DataFrame) -> pd.DataFrame:
    """Écart entre le cours de référence BAM le plus récent et les cours moyens du dossier."""
    rows = []
    for ccy, pair in (("USD", "USD/MAD"), ("EUR", "EUR/MAD")):
        mid, d = latest_reference(df, ccy)
        b, a = ACADEMIC_QUOTES[pair]
        m = (a + b) / 2
        rows.append({"Paire": pair, "Date effective BAM": d, "Cours de référence BAM (moyen)": mid,
                     "Dossier (moyen)": m, "Écart absolu": mid - m, "Écart relatif (%)": (mid / m - 1) * 100,
                     "Dossier acheteur": b, "Dossier vendeur": a})
    return pd.DataFrame(rows)
