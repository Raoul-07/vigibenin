# VigiBénin

> Vérifier, signaler, alerter, en fongbé et en français.
> *Nom provisoire. Projet pour SafeSpace Hacks 2026 (Devpost).*

Un assistant sur WhatsApp (ou Telegram) qui aide chacun à **vérifier** un message suspect (arnaque Mobile Money, fausse offre de bourse, d'emploi ou de visa), à **signaler** une arnaque de façon anonyme, et qui **alerte** les habitants d'une commune quand une arnaque y circule. Il répond par la voix en fongbé et par écrit en français.

## Statut

🚧 En construction. Rendu le dimanche 22 novembre 2026 à 23 h (heure du Bénin).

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

## Équipe

| Rôle | Membre | GitHub |
|---|---|---|
| Idées, coordination, revue et merges | Yanis | [@lokossayanis](https://github.com/lokossayanis) |
| Backend, bot WhatsApp, déploiement | Raoul | [@Raoul-07](https://github.com/Raoul-07) |
| Frontend, textes du bot, page web | Victor | [@Jean-Victor-vinksmark](https://github.com/Jean-Victor-vinksmark) |
| IA, classification des arnaques | Darel | [@darel07](https://github.com/darel07) |
| Tests, pitch, vidéo, audios fongbé | Shalom | [@Lurcri](https://github.com/Lurcri) |
