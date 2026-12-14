"""Cartographie des flux, positions de change et besoin de financement (Phase 1)."""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from core.financing import present_value
from models.market_data import MarketSnapshot
from models.transaction import Transaction


@dataclass(frozen=True)
class Flow:
    day: int          # jours après J0
    ccy: str
    amount: float     # + encaissement, - décaissement
    label: str
    counterparty: str


def base_flows(tx: Transaction) -> list[Flow]:
    return [
        Flow(0, "USD", -tx.usd_payment, "Paiement du fournisseur américain", "Fournisseur (USA)"),
        Flow(tx.days + tx.delay_days, "USD", tx.usd_receipt, "Encaissement du constructeur (client)", "Client (Maroc, facturé en USD)"),
    ]


def flows_table(flows: list[Flow]) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "Échéance": f"J+{f.day}" if f.day else "J0",
                "Jour": f.day,
                "Devise": f.ccy,
                "Sens": "Encaissement" if f.amount > 0 else "Décaissement",
                "Montant": f.amount,
                "Libellé": f.label,
                "Contrepartie": f.counterparty,
            }
            for f in flows
        ]
    )


def position_by_maturity(flows: list[Flow]) -> pd.DataFrame:
    """Position de change par devise et par échéance (+ cumul)."""
    df = flows_table(flows)
    pos = df.pivot_table(index=["Jour", "Échéance"], columns="Devise", values="Montant", aggfunc="sum").fillna(0.0)
    pos = pos.reset_index().sort_values("Jour")
    for ccy in [c for c in pos.columns if c not in ("Jour", "Échéance")]:
        pos[f"Cumul {ccy}"] = pos[ccy].cumsum()
    return pos


def net_position(flows: list[Flow]) -> dict[str, float]:
    out: dict[str, float] = {}
    for f in flows:
        out[f.ccy] = out.get(f.ccy, 0.0) + f.amount
    return out


def funding_need_mad(flows: list[Flow], snap: MarketSnapshot) -> float:
    """Besoin de financement MAD à J0 : décaissements USD nets de la journée, convertis au cours vendeur."""
    need_usd = -sum(f.amount for f in flows if f.day == 0 and f.ccy == "USD")
    return max(need_usd, 0.0) * snap.quote("USD/MAD").ask


def timing_mismatch(tx: Transaction, snap: MarketSnapshot) -> dict[str, float]:
    """Pourquoi deux flux USD égaux à des dates différentes ne se couvrent pas.

    La position nette nominale est nulle (100 000 - 100 000), mais :
    - à J0 la position est courte de 100 000 USD (besoin de financement) ;
    - à J+60 elle est longue de 100 000 USD (risque de change sur le cours acheteur futur) ;
    - la valeur actuelle de l'encaissement est inférieure au décaissement (valeur temps).
    """
    usd = snap.rate("USD")
    pv_receipt = present_value(tx.usd_receipt, usd.deposit, tx.days + tx.delay_days, tx.basis)
    gap_usd = pv_receipt - tx.usd_payment
    spot = snap.quote("USD/MAD")
    return {
        "nominal_net_usd": tx.usd_receipt - tx.usd_payment,
        "pv_receipt_usd": pv_receipt,
        "time_value_gap_usd": gap_usd,
        "time_value_gap_mad": gap_usd * spot.mid,
        "short_usd_j0": tx.usd_payment,
        "long_usd_jT": tx.usd_receipt,
    }


def risk_register(tx: Transaction, snap: MarketSnapshot) -> pd.DataFrame:
    """Registre des risques qualitatif (probabilité et impact sur 1-5, modifiables)."""
    notional_mad = tx.usd_payment * snap.quote("USD/MAD").ask
    rows = [
        ("Risque de change (position longue USD à J+60)", 4, 5, "Baisse du USD/MAD acheteur entre J0 et J+60",
         "Swap ou emprunt USD (couverture naturelle)"),
        ("Risque de liquidité (immobilisation MAD à J0)", 4, 4, f"≈ {notional_mad:,.0f} MAD immobilisés pendant {tx.days} j",
         "Financer par emprunt (USD ou MAD) plutôt que par trésorerie propre"),
        ("Risque de transaction", 3, 3, "Écart de cotation entre l'engagement et le règlement",
         "Fixer les cours à J0 (spot + terme)"),
        ("Risque de contrepartie (banque)", 2, 4, "Défaillance de la banque sur le terme / swap",
         "Banque de premier rang, lignes de couverture documentées"),
        ("Risque de retard de paiement du client", 3, 4, "Désalignement entre l'échéance de la couverture et l'encaissement",
         "Roll-over du swap, clause de pénalité de retard, marge de sécurité"),
        ("Risque de taux (financement)", 2, 2, "Variation des taux MAD/USD pendant la période (négligeable à 60 j)",
         "Taux fixé à J0 dans la convention de prêt"),
        ("Risque réglementaire (Office des changes)", 2, 3, "Couverture non adossée à une opération sous-jacente",
         "Justificatifs (facture, bon de commande) adossant la couverture"),
        ("Risque opérationnel", 2, 2, "Erreur de saisie, documentation incomplète",
         "Procédures de confirmation, double validation"),
    ]
    return pd.DataFrame(rows, columns=["Risque", "Probabilité (1-5)", "Impact (1-5)", "Description", "Mitigation"]).assign(
        Score=lambda d: d["Probabilité (1-5)"] * d["Impact (1-5)"]
    )
