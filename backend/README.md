# Back de VigiBénin

Python 3.12 + FastAPI. Un seul serveur sert l'API, les webhooks des bots et la page web.

```
backend/
  verifier.py       message -> verdict, avec délai max et mode dégradé (#8, #12)
  degrade.py        règles simples quand l'IA ne répond pas (#12)
  conversation.py   le bot, indépendant du canal : accueil, verdict, boutons, signalement, alertes
  donnees.py        SQLite : signalements anonymes (#13), abonnements chiffrés (#14)
  textes.py         textes de contenu/reponses.json (#9), même mise en forme que la page web
  communes.py       les 77 communes (mêmes identifiants que la carte de la page)
  canaux/whatsapp.py   adaptateur WhatsApp Cloud API (#6)
  canaux/telegram.py   adaptateur Telegram, plan B (#23)
  app.py            routes HTTP
```

## Lancer en local

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env && .venv/bin/python -m backend.cles >> .env   # puis ajouter ANTHROPIC_API_KEY
.venv/bin/python -m backend                                         # http://localhost:8000
```

Sans clé d'IA, tout marche en **mode dégradé** (règles simples, le bot le dit).
Sans `VIGI_SEL` ni `VIGI_CLE_CHIFFREMENT`, la vérification marche, mais pas les signalements ni les alertes.

Tests (sans réseau ni clé) : `.venv/bin/python -m unittest discover -s backend -t .`

## Routes

| Route | Rôle |
|---|---|
| `POST /api/analyser` `{"texte": "…"}` | Verdict de `ia.analyser()` + `mode_degrade`. 400 si vide, 413 si > 10 000 caractères, 429 au-delà de 10 requêtes/min par IP. Rien n'est stocké. |
| `GET /api/signalements?jours=7` | Signalements par commune et par type, **même format que `web/donnees-demo.json`** : la page peut passer `CONFIG.alertes` à `/api/signalements`. |
| `GET /api/sante` | Canaux actifs, signalements actifs ou non. |
| `GET/POST /webhook/whatsapp` | Vérification Meta (`hub.verify_token`) et messages ; signature `X-Hub-Signature-256` **obligatoire**. |
| `POST /webhook/telegram` | Messages Telegram ; en-tête `X-Telegram-Bot-Api-Secret-Token` obligatoire. |
| `/`, `/contenu/…`, `/audio/…` | Page web, textes du bot, audios fongbé. |

## Ce que le back garde (règles 1 à 3, PR #27)

| Donnée | Gardée ? |
|---|---|
| Texte du message | **Non.** Analysé en mémoire, jamais écrit ni journalisé. |
| Signalement | Catégorie, commune, heure arrondie. |
| Anti-doublon | Empreinte HMAC (sel dans `.env`) de « personne + catégorie + commune », **effacée après 24 h**. Une même personne ne peut pas déclencher seule une alerte. |
| Numéro d'un abonné | **Chiffré** (Fernet, clé dans `.env`), seulement pour envoyer les alertes. `STOP` efface la ligne. |
| Mémoire de conversation | En RAM seulement : catégorie du dernier verdict et étape en cours, pour les boutons. Perdue au redémarrage. |
| Journaux | Catégorie, commune, durée, mode dégradé. Ni texte, ni numéro, ni IP (journal d'accès coupé). |

## Alertes (#14)

Quand une catégorie atteint `VIGI_SEUIL_ALERTE` signalements (2 pour la démo), venant de personnes différentes, dans une commune en `VIGI_FENETRE_ALERTE_H` heures, chaque abonné de la commune reçoit une alerte. La même alerte n'est pas renvoyée dans la fenêtre.

Sur WhatsApp, le bot essaie d'abord le **texte libre** (gratuit, possible si l'abonné a écrit au bot dans les 24 h). Si Meta refuse (code 131047, hors fenêtre), il envoie le **modèle approuvé** `WA_MODELE_ALERTE`, avec les variables `{{1}}` commune, `{{2}}` type d'arnaque, `{{3}}` question à poser (texte dans `contenu/reponses.json`, clé `alerte.modele_meta`).

## Brancher WhatsApp (#6)

1. developers.facebook.com : créer une app **Business** et ajouter le produit **WhatsApp**.
2. Dans *WhatsApp > Configuration de l'API* : noter l'**ID du numéro de téléphone** (`WA_ID_NUMERO`) et ajouter les numéros de l'équipe comme destinataires de test.
3. *Paramètres de l'app > Général* : **clé secrète** (`WA_SECRET_APP`).
4. Jeton : le jeton temporaire (24 h) suffit pour essayer. Pour le jugement, il faut un jeton **permanent** d'utilisateur système (Business Manager > Utilisateurs système), avec les droits `whatsapp_business_messaging` (`WA_JETON`).
5. *WhatsApp > Configuration > Webhook* : URL `https://<serveur>/webhook/whatsapp`, jeton de vérification = `WA_JETON_VERIFICATION`, puis s'abonner au champ **messages**.

En local, il faut une URL HTTPS publique : `cloudflared tunnel --url http://localhost:8000` (ou ngrok).

## Brancher Telegram (#23)

1. Créer le bot avec @BotFather et mettre son jeton dans `TG_JETON`.
2. En local, sans URL publique : `.venv/bin/python -m backend.canaux.telegram` (interrogation).
3. En production :
   `curl "https://api.telegram.org/bot$TG_JETON/setWebhook" -d url=https://<serveur>/webhook/telegram -d secret_token=$TG_SECRET`

## Déployer (#18)

L'image Docker contient le back et la page : `docker build -t vigibenin . && docker run -p 8000:8000 --env-file .env -v vigi-donnees:/donnees vigibenin`.
Tout hébergeur qui accepte un Dockerfile et donne une URL HTTPS convient. Il faut un **disque persistant** monté sur `/donnees`, sinon les signalements et les abonnements sont perdus à chaque redéploiement.
