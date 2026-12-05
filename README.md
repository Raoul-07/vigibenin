# VigiBénin

> Vérifier, signaler, alerter, en fongbé et en français.
> *Nom provisoire. Projet pour SafeSpace Hacks 2026 (Devpost).*

Un assistant sur WhatsApp (ou Telegram) qui aide chacun à **vérifier** un message suspect (arnaque Mobile Money, fausse offre de bourse, d'emploi ou de visa), à **signaler** une arnaque de façon anonyme, et qui **alerte** les habitants d'une commune quand une arnaque y circule. Il répond par la voix en fongbé et par écrit en français.

## Statut

🚧 En construction. Rendu le dimanche 22 novembre 2026 à 23 h (heure du Bénin).

## Protection des données

1. Le message analysé n'est jamais stocké : il est analysé en mémoire, puis oublié.
2. Aucun numéro de téléphone en clair : un identifiant haché avec sel, utilisé seulement pour les abonnements.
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

| Rôle | Membre |
|---|---|
| M1 · Backend | |
| M2 · Systèmes & réseau | |
| M3 · Frontend & UX | |
| M4 · IA | |
| M5 · Tests & pitch | |
