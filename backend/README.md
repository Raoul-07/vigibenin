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

## Tester le bot sans compte Telegram ni Meta

**Simulateur** : le bot complet dans le terminal (même moteur, mêmes textes, mêmes boutons). Base en mémoire, rien n'est écrit. IA de `.env` si elle est configurée, sinon mode dégradé.

```bash
.venv/bin/python -m backend.simulateur
```

Taper le numéro d'un bouton pour appuyer dessus ; `/personne 2` pour changer de téléphone. Scénario de démo : la personne 1 écrit `alertes` et choisit Cotonou ; les personnes 2 et 3 collent la même arnaque, appuient sur « Signaler » puis Cotonou ; l'alerte s'affiche sur le téléphone de la personne 1 ; elle écrit `STOP`.

**De bout en bout** : `backend/tests/test_bout_en_bout.py` lance le vrai serveur, lui envoie de vrais webhooks Telegram et WhatsApp (secret et signature compris) et fait répondre le bot à de fausses API Telegram et Meta. Celles-ci refusent ce que les vraies refusent (HTML Telegram mal formé, `callback_data` > 64 octets, bouton > 20 caractères, liste > 10 lignes…). Le scénario de démo y passe en entier sur les deux canaux, y compris l'alerte par modèle Meta hors de la fenêtre de 24 h.

Ce que ces tests ne prouvent pas : que les vrais serveurs de Telegram et Meta acceptent nos messages au premier essai. Il faudra un essai avec un vrai jeton avant la démo.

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

1. Créer le bot avec @BotFather (`/newbot`) et mettre son jeton dans `TG_JETON` (dans `.env`, ou dans Render > Environment).
2. En local, sans URL publique : `.venv/bin/python -m backend.canaux.telegram` (interrogation).
3. En production, rien à faire : au démarrage, le serveur déclare lui-même son webhook à Telegram (`setWebhook`), avec l'URL publique (`VIGI_URL_PUBLIQUE`, ou `RENDER_EXTERNAL_URL` sur Render) et un jeton secret dérivé de `TG_SECRET`. Le journal affiche « webhook Telegram déclaré : True ».

## Déployer sur Render (#18)

Le fichier [render.yaml](../render.yaml) décrit le service : image Docker, offre gratuite, région Francfort, redéploiement à chaque fusion sur `main`, contrôle de santé sur `/api/sante`. Render génère lui-même le sel, la clé de chiffrement et les secrets : personne ne les voit.

1. https://dashboard.render.com : se connecter **avec GitHub**, autoriser l'accès au dépôt `vigibenin`.
2. **New > Blueprint**, choisir le dépôt : Render lit `render.yaml`.
3. Render demande les deux valeurs marquées `sync: false` :
   - `VIGI_API_CLE` : la clé Groq (sinon le vérificateur marche en mode dégradé) ;
   - `TG_JETON` : le jeton @BotFather (peut rester vide et être ajouté plus tard dans *Environment* ; le service redémarre et déclare le webhook).
4. **Apply**. Le premier déploiement prend quelques minutes. L'URL est de la forme `https://vigibenin-xxxx.onrender.com`.
5. Vérifier : `curl https://<url>/api/sante` doit répondre `{"ok":true,…}`, et la page doit s'ouvrir à l'adresse racine.

**Limites de l'offre gratuite** (à dire dans le pitch si on la garde) :
- Le service s'endort après 15 minutes sans visite ; le visiteur suivant attend environ une minute. Le workflow [.github/workflows/reveil.yml](../.github/workflows/reveil.yml) l'appelle toutes les 10 minutes : il s'active quand on crée la variable de dépôt `URL_PUBLIQUE` (*Settings > Secrets and variables > Actions > Variables*). Sur un dépôt **privé**, chaque appel compte une minute d'Actions (environ 4 300 par mois, pour 2 000 gratuites) : rendre le dépôt public à la soumission, ou ne l'activer que pendant le jugement.
- Pas de disque : les signalements et abonnements sont effacés à chaque redéploiement ou redémarrage. Pour les garder, passer à une offre payante avec un disque monté sur `/donnees`.

**Autre hébergeur** : l'image Docker contient le back et la page : `docker build -t vigibenin . && docker run -p 8000:8000 --env-file .env -v vigi-donnees:/donnees vigibenin`. Il faut une URL HTTPS et, pour garder les données, un disque persistant monté sur `/donnees`.
