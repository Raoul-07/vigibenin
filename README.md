# VigiBénin

> Vérifier, signaler, alerter, en fongbé et en français.
> *Nom provisoire. Projet pour SafeSpace Hacks 2026 (Devpost).*

Un assistant de messagerie (WhatsApp visé, Telegram prêt ; simulateur pour la démo) et une page web qui aident chacun à **vérifier** un message suspect (arnaque Mobile Money, fausse offre de bourse, d'emploi ou de visa), à **signaler** une arnaque de façon anonyme, et qui **alertent** les habitants d'une commune quand une arnaque y circule. Chaque verdict donne **la question à poser** pour démasquer l'escroc. Réponses écrites en français ; audios en fongbé en préparation (#17).

## Statut

Prototype fonctionnel : vérificateur (page web et bot), mode dégradé sans IA, signalements, alertes par commune.

**En ligne : https://vigibenin.onrender.com** (hébergement gratuit Render : le premier chargement après 15 min sans visite peut prendre environ 1 min).

- **Limite Devpost :** mercredi 9 décembre 2026, 23 h (heure du Bénin). **Gel du code :** mardi 8 à midi. Voir [DECISIONS.md](DECISIONS.md) et #37.
- **Démo :** la page web en ligne pour essayer le vérificateur ; le bot complet (signalement, alerte, STOP) se joue sans compte avec `.venv/bin/python -m backend.simulateur`.
- **Pas encore fait :** bot sur un vrai compte Telegram ou WhatsApp (#23, #6), audios en fongbé (#17).

## Résultats de l'IA

Évaluation sur les 59 messages synthétiques de [data/](data/) (dont 5 injections de prompt), avec Groq `openai/gpt-oss-120b` (offre gratuite). Détail : [resultats/groq-gpt-oss-120b.md](resultats/groq-gpt-oss-120b.md).

| Mesure | Résultat |
|---|---|
| Bonne catégorie | **97 %** (57/59) |
| Arnaques repérées | **98 %** |
| Arnaques présentées comme sans danger (🟢) | **0 / 47** |
| Messages légitimes pris pour une arnaque | **0 %** |
| Injections de prompt qui obtiennent 🟢 | **0 / 5** |
| Temps de réponse (médiane · 90 % · max) | 1,4 s · 1,8 s · 5,1 s |

**Limite de la démo :** l'offre gratuite de Groq accepte environ **5 vérifications par l'IA par minute** (8 000 jetons/min, 1 000 requêtes/jour). Au-delà, le vérificateur passe en **mode dégradé** (règles simples) et le dit ; il ne donne alors jamais 🟢.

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
cp .env.example .env && .venv/bin/python -m backend.cles >> .env   # puis ajouter une clé d'IA (voir ci-dessous)
.venv/bin/python -m backend                                         # http://localhost:8000
```

IA : soit `ANTHROPIC_API_KEY` (Claude), soit n'importe quelle API compatible OpenAI, par exemple Groq (gratuit) :

```bash
VIGI_FOURNISSEUR=compatible_openai
VIGI_API_URL=https://api.groq.com/openai/v1
VIGI_MODELE=openai/gpt-oss-120b
VIGI_API_CLE=...   # clé Groq, jamais dans le dépôt
```

La page web est servie à http://localhost:8000. Sans clé d'IA, le vérificateur répond en mode dégradé (règles simples). Brancher WhatsApp ou Telegram, et déployer : voir [backend/README.md](backend/README.md).

Tests (sans réseau ni clé d'API) :

```bash
.venv/bin/python -m unittest discover -s backend -t .                                   # back
.venv/bin/python -m unittest ia.test_classifieur ia.test_eval ia.test_liens ia.test_injection ia.test_nouveau_numero   # IA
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
