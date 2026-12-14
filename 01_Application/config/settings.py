"""Paramètres globaux de FX Treasury & Hedging Intelligence System.

Toutes les valeurs « Academic Case » proviennent du Dossier 4 (Tanger Auto Parts)
et des données de marché communes du document Chapitre_10_Projet_marche_des_changes.pdf.
Les valeurs marquées HYPOTHESE sont des hypothèses du projet, modifiables dans l'application.
"""
from __future__ import annotations

from pathlib import Path

APP_NAME = "FX Treasury & Hedging Intelligence System"
APP_VERSION = "1.0.0"
CASE_NAME = "Tanger Auto Parts - Dossier 4"

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
EXPORT_DIR = BASE_DIR / "exports"
ROOT_DIR = BASE_DIR.parent  # Tanger_Auto_Parts_FX_Treasury/
SHARED_DATA_DIR = ROOT_DIR / "05_Data"

SUPPORTED_CURRENCIES = ("MAD", "USD", "EUR")
BASE_CURRENCY = "MAD"
DAY_COUNT_BASES = (360, 365)
DEFAULT_BASIS = 360  # ACT/360 pour le cas de référence

# --------------------------------------------------------------------------
# Palette (cahier des charges)
# --------------------------------------------------------------------------
PALETTE = {
    "bg_dark": "#0B1120",
    "surface": "#111827",
    "surface_2": "#1B2638",
    "blue": "#3B82F6",
    "cyan": "#06B6D4",
    "green": "#10B981",
    "red": "#EF4444",
    "orange": "#F59E0B",
    "text": "#F8FAFC",
    "muted": "#94A3B8",
    "bg_light": "#F1F5F9",
    "surface_light": "#FFFFFF",
    "text_light": "#0F172A",
}
FONT_FAMILY = "Inter, Aptos, 'Segoe UI', system-ui, sans-serif"

STRATEGY_COLORS = {
    "A": "#EF4444",
    "B": "#3B82F6",
    "C": "#F59E0B",
    "D": "#10B981",
    "E": "#06B6D4",
}

# --------------------------------------------------------------------------
# Données du dossier (Academic Case Mode)
# --------------------------------------------------------------------------
ACADEMIC_SOURCE = "Dossier 4 - Chapitre_10_Projet_marche_des_changes.pdf (données de marché communes)"
ACADEMIC_QUOTES = {
    "USD/MAD": (9.9000, 9.9400),
    "EUR/MAD": (10.8000, 10.8400),
}
# devise -> (taux de placement, taux d'emprunt), annuels
ACADEMIC_RATES = {
    "MAD": (0.0250, 0.0300),
    "EUR": (0.0180, 0.0220),
    "USD": (0.0400, 0.0450),
}

# Cours de référence Bank Al-Maghrib relevés le 2026-12-13 (voir 05_Data/Real_Market_Data.csv)
REAL_MARKET_FILE = (SHARED_DATA_DIR / "Real_Market_Data.csv"
                    if (SHARED_DATA_DIR / "Real_Market_Data.csv").exists() else DATA_DIR / "Real_Market_Data.csv")

# --------------------------------------------------------------------------
# Scénarios pédagogiques (Phase 5) : cours USD/MAD acheteur futur
# --------------------------------------------------------------------------
DEFAULT_SCENARIOS = {
    "Très défavorable": 9.00,
    "Défavorable": 9.40,
    "Central": 9.90,
    "Favorable": 10.40,
    "Très favorable": 10.90,
}
DEFAULT_SHOCKS = (-0.15, -0.10, -0.05, -0.03, -0.01, 0.01, 0.03, 0.05, 0.10, 0.15)

# --------------------------------------------------------------------------
# Paramètres de décision (HYPOTHESE : à valider avec la direction / la banque)
# --------------------------------------------------------------------------
DEFAULT_WEIGHTS = {"cost": 0.30, "liquidity": 0.35, "risk": 0.25, "simplicity": 0.10}
DEFAULT_SIMPLICITY = {"A": 90.0, "B": 75.0, "C": 80.0, "D": 60.0, "E": 55.0}
DEFAULT_LIMITS = {
    "mad_credit_line": 1_500_000.0,   # HYPOTHESE : ligne de crédit MAD autorisée
    "usd_credit_line": 150_000.0,     # HYPOTHESE : ligne de crédit USD autorisée
    "liquidity_cap_mad": 100_000.0,   # HYPOTHESE : immobilisation de trésorerie tolérée
    "residual_tolerance_pct": 1.0,    # HYPOTHESE : exposition résiduelle tolérée, % du notionnel
}
DEFAULT_MC = {"vol_annual": 0.06, "n_sims": 10_000, "seed": 20261213, "target_cost": 10_000.0}

STRATEGY_META = {
    "A": ("Achat au comptant sans couverture", "Dossier"),
    "B": ("Swap de change (trésorerie propre)", "Dossier"),
    "C": ("Emprunt en USD (intérêts non couverts)", "Dossier"),
    "D": ("Emprunt USD + achat à terme des intérêts", "Complémentaire"),
    "E": ("Swap de change financé par emprunt MAD", "Complémentaire"),
}
