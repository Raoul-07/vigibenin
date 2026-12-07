# Décisions

Chaque décision d'équipe est notée ici : date, décision, pourquoi.

## À prendre (suivi dans l'issue #1)

- [ ] Nom définitif du projet (« VigiBénin » est provisoire)
- [x] Canal : WhatsApp ou Telegram ? → produit : **WhatsApp** (23 nov.) ; démo : **Telegram** (6 déc.)
- [x] Stack : **Python 3.12 + FastAPI**, page web en HTML/CSS/JS sans framework (6 déc.)
- [ ] Hébergement (#18)
- [x] Modèle d'IA pour la démo : **Groq `openai/gpt-oss-120b`** (offre gratuite), d'après l'évaluation (6 déc.)
- [ ] Voix fongbé : synthèse vocale utilisable ou audios enregistrés ? Quel locuteur fongbé ?
- [ ] Représentant Devpost
- [ ] Heure du point quotidien
- [ ] Licence du code et partage d'un éventuel prix

## Journal

| Date | Décision | Pourquoi |
|---|---|---|
| 23 nov. 2026 | Date limite SafeSpace Hacks repoussée au **9 déc. 2026, 23 h (heure du Bénin)**. Objectif interne : soumettre le 7 déc. | Nouvelle date affichée sur Devpost ; on garde 2 jours de marge. |
| 23 nov. 2026 | Canal : **WhatsApp**, via l'API officielle WhatsApp Cloud API de Meta. Aucune bibliothèque non officielle (whatsapp-web.js, Baileys…). | C'est l'application que les gens utilisent déjà et celle où circulent les arnaques. Les bibliothèques non officielles violent les conditions de WhatsApp et exposent à un bannissement. |
| 23 nov. 2026 | Cœur (classifieur, signalements, alertes) indépendant du canal ; WhatsApp n'est qu'un adaptateur. Plan B Telegram (#23) si WhatsApp ne fonctionne pas au **26 nov.** | Les démarches Meta peuvent bloquer ; on doit pouvoir changer de canal en une journée. |
| 23 nov. 2026 | Le jury teste via la page web « Essayer le vérificateur » (#15), la vidéo montre WhatsApp. | Le numéro de test Meta n'écrit qu'à quelques numéros enregistrés : le jury ne peut pas tester le bot directement. |
| 6 déc. 2026 | Stack : **Python 3.12 + FastAPI** pour le back (un seul serveur pour l'API, les webhooks et la page), page web en **HTML/CSS/JS sans framework**. | C'est ce qui a été livré (#25, #35) ; pas d'étape de build, page légère pour la data mobile. |
| 6 déc. 2026 | **Bot de la démo : Telegram** (#23). WhatsApp reste le canal visé pour le produit ; le code WhatsApp est prêt mais pas configuré côté Meta. | La date de bascule du 26 nov. est passée sans app Meta. Telegram ne demande qu'un jeton et permet un vrai essai avant la soumission. |
| 6 déc. 2026 | IA : **Claude** par défaut (`ia/fournisseurs.py`, réglable par `.env`). Le modèle sera fixé d'après les résultats de l'évaluation (#16) : précision, temps de réponse (< 10 s, #8) et coût. | Le classifieur est indépendant du fournisseur ; on choisit sur des chiffres, pas au jugé. |
| 6 déc. 2026 | **Gel du code mardi 8 déc. à midi**, soumission Devpost **mardi 8 au soir**. Après le gel, seulement des corrections de bugs. | Garder une journée de marge avant la limite du 9 déc. à 23 h (voir #37). |
| 6 déc. 2026 | **Positionnement** : VigiBénin vise ceux que les outils existants ignorent (téléphone basique, USSD, peu de lecture). Vision : le **« coupe-circuit » opérateur** (pause USSD + alerte vocale en fon pendant l'appel de l'escroc). Pour le hackathon : vision + maquette USSD cliquable, pas d'intégration opérateur. Détails : [docs/vision-et-recherche.md](docs/vision-et-recherche.md). | La recherche montre que tous les outils anti-arnaque (Android, Scam Signal, Airtel…) supposent un smartphone ou une banque ; personne ne protège l'utilisateur USSD pendant l'arnaque, et rien n'est documenté en Afrique de l'Ouest francophone. |
| 6 déc. 2026 | **IA de la démo : Groq `openai/gpt-oss-120b`** (offre gratuite, API compatible OpenAI). Claude reste possible par `.env`. Ajout d'une règle déterministe « nouveau numéro » qui interdit le 🟢. | Évaluation (#16) : 97 % de bonnes catégories, 0/47 arnaque en 🟢, 0 % de faux positifs, 0/5 injection en 🟢, médiane 1,4 s. Gratuit, et l'offre gratuite n'entraîne pas sur nos données (contrairement à Mistral et Gemini). Limite : environ 5 vérifications IA par minute, puis mode dégradé. |
| 7 déc. 2026 | **Pas de bot Telegram en ligne pour la démo** : personne dans l'équipe ne peut créer le compte. Démo = **page web en ligne** (https://vigibenin.onrender.com) + **simulateur du bot** (`backend.simulateur`) filmé pour la vidéo. Les adaptateurs Telegram et WhatsApp restent dans le code, testés de bout en bout. | Le simulateur utilise le même moteur, les mêmes textes et la même IA que le bot : le jury voit le vrai parcours sans compte de messagerie, sans code nouveau avant le gel. |
