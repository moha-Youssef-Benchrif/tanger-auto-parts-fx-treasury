"""Utilitaires communs aux pages (le préfixe « _ » exclut ce fichier de l'enregistrement des pages)."""
from __future__ import annotations

from functools import wraps

from components.cards import note
from services.calculation_service import compute


def safe_render(fn):
    """Calcule le bundle depuis le store ; affiche une alerte lisible si les paramètres sont invalides."""

    @wraps(fn)
    def wrapper(params, theme, *args):
        try:
            b = compute(params)
        except Exception as exc:  # noqa: BLE001
            return note(f"Paramètres invalides : {str(exc)[:300]}", "bad")
        return fn(b, theme or "dark", *args)

    return wrapper
