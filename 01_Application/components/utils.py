"""Formatage français des nombres (séparateur de milliers = espace insécable, décimale = virgule)."""
from __future__ import annotations

NBSP = " "


def num(x: float | None, dec: int = 2) -> str:
    if x is None or x != x:
        return "-"
    s = f"{x:,.{dec}f}".replace(",", NBSP).replace(".", ",")
    return s.replace("-", "−")


def mad(x: float | None, dec: int = 2) -> str:
    return f"{num(x, dec)} MAD"


def usd(x: float | None, dec: int = 0) -> str:
    return f"{num(x, dec)} USD"


def pct(x: float | None, dec: int = 2) -> str:
    return "-" if x is None else f"{num(x, dec)} %"


def rate(x: float | None, dec: int = 4) -> str:
    return num(x, dec)
