# Tanger Auto Parts - FX Treasury & Hedging Intelligence System

Projet de marché des changes (EMSI, 5AF, 2026-2027) : optimisation de la trésorerie internationale et gestion du risque de change, cas Tanger Auto Parts (Dossier 4). Devise de référence : MAD.

| Dossier | Contenu |
|---|---|
| `01_Application/` | Application Dash, moteur de décision, tests pytest, générateurs de documents. Voir `01_Application/README.md` pour l'installation et le lancement. |
| `02_Rapport/` | Rapport Word et PDF. |
| `03_Presentation/` | Trois versions de la présentation (23, 15 et 14 diapositives), scripts oraux, fiche de questions du jury. |
| `04_Excel/` | Classeur de modélisation avec formules natives. |
| `05_Data/` | Données du cas académique et relevé de cours de référence. |
| `06_Visualisations/` | Graphiques exportés (SVG, PNG, HTML). |
| `07_Documentation/` | Guide utilisateur, documentation technique, rapport de validation, captures de l'application. |

## Limites
- Les résultats reposent sur le cas académique du Dossier 4 (intérêts simples, ACT/360). Plusieurs paramètres sont des hypothèses signalées comme telles dans l'application et le rapport (lignes de crédit, plafond de liquidité, pondérations, volatilité).
- Les cours de référence Bank Al-Maghrib du mode marché sont des moyennes non exécutables ; aucune cotation bancaire réelle n'est utilisée.
- Le classeur Excel a été vérifié par un recalcul indépendant, pas dans Microsoft Excel.
- Le texte réglementaire marocain en vigueur et l'effet de la zone franche ne sont pas vérifiés.
