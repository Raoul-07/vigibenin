# Visuels Devpost (#21)

Les fichiers finaux vont dans `devpost/images/`. On les fait **après** #8, #13, #14 et #15, quand le bot et la page fonctionnent pour de vrai.

## Liste des captures

| # | Capture | Source | Dépend de | Fichier |
|---|---|---|---|---|
| 1 | Accueil `/start` avec le message de confidentialité | WhatsApp, numéro de test | #6 | `01-accueil.png` |
| 2 | Verdict 🔴 (faux agent Mobile Money) + boutons | WhatsApp | #8 | `02-verdict-rouge.png` |
| 3 | Verdict 🟢 (message normal) | WhatsApp | #8 | `03-verdict-vert.png` |
| 4 | Audio fongbé reçu dans la conversation | WhatsApp | #17 | `04-audio-fongbe.png` |
| 5 | Signalement : choix de la commune + confirmation | WhatsApp | #13 | `05-signalement.png` |
| 6 | Alerte reçue par un abonné | WhatsApp | #14 | `06-alerte.png` |
| 7 | Page web : verdict + liste des communes | `web/` | #15 | `07-page-web.png` |

Devpost accepte jusqu'à 6 ou 7 images, ce qui reste à vérifier sur le formulaire. Si on doit en retirer une, on retire la n° 3.

## Image de couverture

- [ ] Nom du projet, slogan (« Vérifier, signaler, alerter, en fongbé et en français ») et une bulle de verdict 🔴
- [ ] Format 3:2 (vérifier la taille demandée sur Devpost au moment de l'envoi)
- [ ] Aucun logo d'opérateur ni de WhatsApp : ce sont des marques déposées

## Règles avant chaque capture

- [ ] **Uniquement des données synthétiques** : messages inventés, liens en `.example`, aucun vrai numéro
- [ ] Masquer les numéros de téléphone de l'équipe (barre du haut de WhatsApp, numéro de test)
- [ ] Masquer l'heure et la batterie, ou garder les mêmes sur toutes les captures
- [ ] Pour la page web, ne jamais montrer le bandeau « Maquette » : capturer la page branchée sur le vrai back
- [ ] Mêmes dimensions pour toutes les captures du téléphone
