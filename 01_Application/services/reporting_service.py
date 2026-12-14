"""Synthèse financière automatique (texte) : réutilisée par le tableau de bord, l'export et les livrables."""
from __future__ import annotations

from components.utils import mad, num, usd
from services.calculation_service import Bundle


def financial_summary(b: Bundle) -> list[str]:
    tx, snap, ctx, d = b.inp.tx, b.inp.snapshot, b.ctx, b.decision
    cc = b.currency
    r = b.results
    paras = [
        (f"Situation. Tanger Auto Parts règle {usd(tx.usd_payment)} à son fournisseur à J0 et n'encaisse {usd(tx.usd_receipt)} "
         f"qu'à J+{tx.days}. Les deux flux sont égaux en nominal mais pas dans le temps : à J0 l'entreprise est courte de "
         f"{usd(tx.usd_payment)} (besoin de financement de {mad(b.funding_need_mad, 0)} au cours vendeur "
         f"{num(ctx.spot.ask, 4)}), et à J+{tx.days} elle est longue du même montant, exposée au cours acheteur USD/MAD de cette date."),
        (f"Devise de paiement. Régler en USD coûte {mad(cc['usd_cost_mad'])} contre {mad(cc['eur_cost_mad'])} en EUR : "
         f"{'le paiement en USD est moins cher de ' + mad(abs(cc['saving_usd_mad'])) if cc['saving_usd_mad'] > 0 else 'le paiement en EUR est moins cher de ' + mad(abs(cc['saving_usd_mad']))}"
         f" (seuil d'équivalence EUR/MAD vendeur : {num(cc['breakeven_eur_ask'], 4)}). Payer en USD préserve en outre la couverture "
         f"naturelle avec l'encaissement libellé en USD."),
        (f"Marché. Parité couverte : le terme {tx.days} jours USD/MAD ressort à {num(ctx.fwd_usd.bid, 6)} (acheteur) / "
         f"{num(ctx.fwd_usd.ask, 6)} (vendeur), soit un {ctx.fwd_usd.status.lower()} de {num(abs(ctx.fwd_usd.pips_bid), 1)} points "
         f"côté acheteur (les taux USD sont supérieurs aux taux MAD)."),
    ]
    sw, e, c, dd, a = r["B"], r["E"], r["C"], r["D"], r["A"]
    paras.append(
        f"Stratégies. Sans couverture (A), le coût central est de {mad(a.total_cost_mad)} mais l'encaissement reste exposé "
        f"({usd(a.client_receipt_exposure_usd)}). Le swap (B) garantit {mad(sw.details['forward_receipt_mad'])} à J+{tx.days} pour un coût "
        f"nominal de {mad(sw.nominal_cost_mad)} et {mad(sw.total_cost_mad)} avec le coût d'opportunité, mais immobilise "
        f"{mad(sw.liquidity_j0_mad, 0)}. Financé par emprunt MAD (E) il coûte {mad(e.total_cost_mad)}. L'emprunt USD (C) coûte "
        f"{mad(c.total_cost_mad)} en scénario central avec {usd(c.residual_exposure_usd)} d'intérêts exposés ; leur achat à terme (D) "
        f"fige le coût à {mad(dd.total_cost_mad)}.")
    if d.recommended:
        best = r[d.recommended]
        paras.append(
            f"Recommandation. Stratégie {d.recommended} - {best.name} : coût total garanti {mad(best.total_cost_mad)}, "
            f"liquidité MAD immobilisée {mad(best.liquidity_j0_mad, 0)}, exposition résiduelle {usd(best.residual_exposure_usd)}. "
            f"Elle ressort première dans {num(b.robustness.get(d.recommended, 0) * 100, 0)} % des tirages aléatoires de pondérations.")
    else:
        paras.append("Recommandation. Aucune stratégie n'est admissible avec les contraintes actuelles.")
    paras.append(
        "Réserves. Résultats fondés sur les données pédagogiques du dossier (intérêts simples, ACT/360, sans commissions sauf "
        "paramétrage). Les lignes de crédit, plafonds et scores de simplicité sont des hypothèses à valider avec la banque ; la "
        "faisabilité d'un terme sur 750 USD et l'adossement réglementaire (Office des changes) restent à confirmer.")
    return paras


def summary_text(b: Bundle) -> str:
    return "\n\n".join(financial_summary(b))
