# VigiBénin

> Vérifier, signaler, alerter, en fongbé et en français.
> *Nom provisoire. Projet pour SafeSpace Hacks 2026 (Devpost).*

Un assistant de messagerie (Telegram pour la démo, WhatsApp visé) et une page web qui aident chacun à **vérifier** un message suspect (arnaque Mobile Money, fausse offre de bourse, d'emploi ou de visa), à **signaler** une arnaque de façon anonyme, et qui **alertent** les habitants d'une commune quand une arnaque y circule. Chaque verdict donne **la question à poser** pour démasquer l'escroc. Réponses écrites en français ; audios en fongbé en préparation (#17).

## Statut

Prototype fonctionnel : vérificateur (page web et bot), mode dégradé sans IA, signalements, alertes par commune.

- **Limite Devpost :** mercredi 9 décembre 2026, 23 h (heure du Bénin). **Gel du code :** mardi 8 à midi. Voir [DECISIONS.md](DECISIONS.md) et #37.
- **Pas encore fait :** hébergement public (#18), bot Telegram en ligne (#23), chiffres de l'évaluation (#16), audios en fongbé (#17), configuration WhatsApp chez Meta (#6).

## Protection des données

1. Le message analysé n'est jamais stocké : il est analysé en mémoire, puis oublié.
2. Aucun numéro de téléphone en clair. Pour un signalement, aucun numéro n'est gardé (un hash salé, conservé 24 h au plus, sert seulement à éviter les doublons). Pour un abonnement aux alertes, le numéro est chiffré (clé hors du dépôt), utilisé uniquement pour envoyer les alertes, et effacé dès que la personne écrit STOP.
3. Un signalement = type d'arnaque + commune + date. Rien d'autre.
4. Le bot dit ce qu'il garde, dès le premier message.
5. Aucun lien n'est ouvert automatiquement : on analyse l'adresse sans visiter la page.
6. Tests uniquement sur des messages synthétiques, jamais sur de vrais comptes, numéros ou services tiers.
7. Les clés d'API restent hors du dépôt (fichier `.env` non versionné).

## Lancer le projet

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env && .venv/bin/python -m backend.cles >> .env   # puis ajouter ANTHROPIC_API_KEY
.venv/bin/python -m backend                                         # http://localhost:8000
```

La page web est servie à http://localhost:8000. Sans clé d'IA, le vérificateur répond en mode dégradé (règles simples). Brancher WhatsApp ou Telegram, et déployer : voir [backend/README.md](backend/README.md).

Tests (sans réseau ni clé d'API) :

```bash
.venv/bin/python -m unittest discover -s backend -t .                                   # back
.venv/bin/python -m unittest ia.test_classifieur ia.test_eval ia.test_liens ia.test_injection   # IA
.venv/bin/python data/verifier_messages.py                                              # messages de test
```

## Organisation du dépôt

| Dossier | Contenu | Responsable |
|---|---|---|
| `backend/` | Serveur FastAPI, conversation du bot, canaux WhatsApp et Telegram, signalements et alertes | Raoul |
| `ia/` | Classifieur, analyse des liens, protection contre l'injection, évaluation | Darel |
| `data/` | Taxonomie des arnaques, messages de test synthétiques | Darel |
| `contenu/` | Tous les textes du bot (source unique pour le bot et la page) | Victor |
| `web/` | Page publique : vérificateur et carte des signalements | Victor |
| `audio/` | Verdicts en fongbé | Shalom |
| `devpost/` | Page Devpost, liste des captures | Yanis, Victor |

Pour contribuer : [CONTRIBUTING.md](CONTRIBUTING.md).

Recherche de marché et vision (le « coupe-circuit » opérateur) : [docs/vision-et-recherche.md](docs/vision-et-recherche.md).

## Équipe

| Rôle | Membre | GitHub |
|---|---|---|
| Idées, coordination, revue et merges | Yanis | [@lokossayanis](https://github.com/lokossayanis) |
| Backend, bot WhatsApp, déploiement | Raoul | [@Raoul-07](https://github.com/Raoul-07) |
| Frontend, textes du bot, page web | Victor | [@Jean-Victor-vinksmark](https://github.com/Jean-Victor-vinksmark) |
| IA, classification des arnaques | Darel | [@darel07](https://github.com/darel07) |
| Tests, pitch, vidéo, audios fongbé | Shalom | [@Lurcri](https://github.com/Lurcri) |
