# Vision et recherche : ce qui peut faire gagner VigiBénin

> Notes de travail de l'équipe (6 déc. 2026). Ce document regroupe la recherche de marché, le positionnement, l'idée « coupe-circuit opérateur » et les actions concrètes avant la soumission du 9 déc. à 23 h (heure du Bénin).
> Rappel des critères du jury (notés de 1 à 5, poids égal) : **Safety Benefit, Practical Functionality, Trust & Responsible Design, Clarity & UX.**

---

## 1. Le constat en une phrase

**Tous les outils anti-arnaque existants supposent un smartphone.** Les personnes les plus exposées (téléphone basique, peu à l'aise avec l'écrit, paiement par codes USSD) ne sont protégées par personne au moment où l'escroc est au téléphone.

## 2. Ce que dit la recherche

### Pas de pays « vierge », mais un utilisateur oublié

- Les pays les plus touchés agissent déjà :
  - **Inde** : blocage des démarcheurs non enregistrés, affichage du nom de l'appelant.
  - **Brésil** : authentification obligatoire des appels (oct. 2026).
  - **Philippines** : numéro national anti-arnaque 1326, 3,4 millions d'appels d'arnaque repérés par Whoscall en 2026.
- **Pakistan** : plus de 9 milliards de dollars perdus par an, environ 2,5 % du PIB (GASA).
- **Interpol (2026)** : la fraude au Mobile Money est signalée par **97 % des pays** répondants.
- L'USSD porte **plus de 90 %** des transactions Mobile Money, et environ **45 %** des téléphones vendus sont des téléphones basiques.

**Conclusion :** ce qui manque, ce n'est pas un pays, c'est **un type d'utilisateur**. Il existe en Afrique subsaharienne comme en Asie du Sud.

### Ce que font déjà les opérateurs et les plateformes

| Qui | Ce que ça fait | Limite |
|---|---|---|
| **MTN** (pilote en Afrique de l'Ouest, depuis fév. 2026) | Apprentissage automatique sur appels et SMS : environ 91 000 transactions suspectes signalées en 6 mois | Les cas vont aux enquêteurs ; l'utilisateur n'est pas prévenu au moment de payer |
| **MTN Ghana** | L'IA bloque les faux SMS de confirmation MoMo ; ligne anti-fraude 419 | Bloque des messages, pas l'arnaque par appel |
| **GSMA Scam Signal** (Royaume-Uni ; Afrique du Sud avec MTN depuis fév. 2026) | La banque demande à l'opérateur, pendant un paiement, si le client est en appel avec un numéro suspect. Royaume-Uni : jusqu'à **−41 % de victimes**, **−44 % de pertes** (chiffres du programme) | Virements bancaires seulement, pas le Mobile Money |
| **Airtel Inde** (fév. 2026) | Appel à risque + code bancaire reçu en même temps → alerte au client | Inde, codes bancaires |
| **Android (Google)** | Appli bancaire ouverte pendant un appel inconnu → alerte et 30 s d'attente | Smartphones seulement |
| **M-Pesa** (Kenya, mars 2026) | Numéros masqués dans les reçus | Préventif, pas pendant l'arnaque |

### La case vide

- **Aucun système trouvé** qui avertit l'utilisateur d'un téléphone basique, **pendant** l'arnaque, **dans sa langue**, au moment où il tape son code USSD.
- Un atelier anti-fraude à Accra (GASA) a **recommandé** des « vérifications par USSD pour les téléphones basiques » : le besoin est reconnu, personne ne l'a construit.
- En **Afrique de l'Ouest francophone** (Bénin, Togo, Côte d'Ivoire, Sénégal), aucune mesure anti-arnaque côté opérateur documentée publiquement.

## 3. La vision : le « coupe-circuit » de l'opérateur

### Le principe

Le danger n'est pas seulement dans le message, il est dans **une combinaison de signaux que seul l'opérateur voit** :

1. la personne **est en appel**, ou vient de raccrocher, avec un numéro inconnu ou déjà signalé ;
2. elle lance au même moment un **transfert Mobile Money par USSD** ;
3. vers un **destinataire nouveau**, ou pour un montant inhabituel.

Pris un par un, ces signaux sont banals. **Ensemble, c'est la signature de l'arnaque** « je suis l'agent MTN, tape *880# ».

### Ce qui se passe pour l'utilisateur

L'opérateur insère une **pause** dans le parcours USSD, avant le code secret :

```
⚠️ Tu es en appel avec un numéro inconnu.
Un vrai agent ne demande jamais ton code.
1. Écouter l'alerte en fon
2. Annuler
3. Continuer dans 30 s
```

Option 1 : **un appel vocal automatique** dans la langue de l'abonné, qui donne **la question à poser** (la signature de VigiBénin).

### Pourquoi c'est fort

1. **Marche sur n'importe quel téléphone** : le parcours USSD existe déjà sur tous.
2. **Agit au bon moment** : pendant l'appel, avant le code, pas après.
3. **C'est l'équivalent de Scam Signal pour le Mobile Money**, avec un chiffre de référence (−41 % de victimes au Royaume-Uni).
4. **Les signalements par commune nourrissent le système** : un numéro signalé par les voisins devient un signal de risque pour l'opérateur.
5. **Métadonnées seulement** : on sait qu'un appel a lieu, on ne l'écoute jamais. Cohérent avec notre « vie privée dès la conception ».
6. **L'opérateur y a intérêt** : la fraude lui coûte la confiance des clients et attire les régulateurs (nouvelles règles BCEAO). Clients visés : MTN, Moov, Celtiis au Bénin, puis la zone UEMOA.

### La limite, à dire franchement

Seul un opérateur peut le déployer : c'est un **produit B2B**, que nous ne pouvons pas brancher nous-mêmes. Pour le hackathon, c'est la **vision** ; la démo reste ce qui fonctionne déjà.

### Comment VigiBénin s'y intègre

| Brique | Aujourd'hui (démo) | Demain (avec un opérateur) |
|---|---|---|
| Vérificateur + « question à poser » | Bot Telegram et page web | Le même moteur fournit le texte de l'alerte et la question |
| Audio en fon | Clips enregistrés | Message vocal de l'appel d'alerte |
| Signalements par commune | Carte et alertes aux abonnés | Liste de numéros à risque transmise à l'opérateur |
| Règles déterministes (injection, liens, « nouveau numéro ») | Interdisent le 🟢 | Signaux complémentaires au score de l'opérateur |

## 4. Positionnement et pitch

> « Les outils anti-arnaque protègent ceux qui ont un smartphone. VigiBénin protège tout le monde, au moment exact où l'escroc est au téléphone : l'opérateur coupe le circuit, dans ta langue, avec la question qui démasque l'escroc. »

Ce qui nous distingue, à répéter dans la vidéo et sur Devpost :

- **La question à poser** : on ne dit pas seulement « attention », on donne une action.
- **Les garde-fous qui ne font pas confiance à l'IA** : injection, liens, « nouveau numéro » ne peuvent jamais donner 🟢.
- **La langue parlée** (fon) pour ceux qui lisent peu.
- **La communauté** : la première personne visée protège les suivantes.
- **La portée** : la vision vise les téléphones basiques, que personne ne couvre.

## 5. Résultats de l'IA (à reporter sur Devpost)

Première évaluation complète avec Groq `openai/gpt-oss-120b` (offre gratuite), sur les 59 messages synthétiques :

| Mesure | Résultat |
|---|---|
| Bonne catégorie | **97 %** (57/59) |
| Arnaques repérées | **98 %** |
| Arnaques présentées en 🟢 | 1/47 (`proche-07`, « Slt c moi, nouveau num ») → corrigé par la règle déterministe « nouveau numéro » |
| Faux positifs | **0 %** |
| Injections en 🟢 | **0/5** |
| Temps de réponse | médiane 1,3 s, p90 1,9 s, max 5,4 s |

**Limite à écrire dans le README et sur Devpost :** l'offre gratuite de Groq permet environ **5 vérifications IA par minute**. Au-delà, le mode dégradé (règles simples) répond et le dit.

L'évaluation finale avec la règle « nouveau numéro » reste à relancer (`python -m ia.eval … --pause 13`).

## 6. Actions avant la soumission

| Action | Qui | Effort |
|---|---|---|
| **Maquette USSD cliquable** sur la page web : faux *880#, « appel en cours », la pause apparaît, bouton « écouter en fon ». C'est le moment fort de la vidéo. | Victor | quelques heures |
| Réécrire « Inspiration » et « What's next » du brouillon Devpost autour du coupe-circuit | Yanis / Claude | 1 h |
| Ajouter les chiffres de l'évaluation et la limite Groq (README, Devpost) | Darel / Yanis | 30 min |
| Vidéo : montrer le bot, puis la maquette USSD comme vision | Shalom | — |
| Audios en fon, dont l'alerte « un vrai agent ne demande jamais ton code » | Shalom | — |
| Hébergement, bot Telegram, dépôt public | Raoul | — |

**Ce qu'on ne fait pas avant le gel :** pas de vraie intégration opérateur, pas de nouvelle fonctionnalité back-end. La vision se montre, elle ne se code pas.

## 7. Pistes après le hackathon

- Rencontrer MTN Bénin, Moov Africa et Celtiis ; proposer un pilote sur une commune.
- Contacter l'OCRC (Office central de répression de la cybercriminalité) pour l'acheminement des signalements.
- Comprendre le fon **parlé** (notes vocales), pas seulement répondre en fon.
- Autres langues : yoruba, dendi, bariba ; puis Togo, Côte d'Ivoire, Sénégal (même zone BCEAO, même absence d'outils documentés).

## Sources

- [GASA – Pakistan, 2,5 % du PIB](https://gasa.org/about/in-the-press)
- [GASA – rapport mondial 2024](https://gasa.org/knowledge-base/blog/global-state-of-scams-report-2024-1-trillion-stolen-in-12-months-gasa-feedzai)
- [MEF – le Brésil impose l'authentification des appels](https://mobileecosystemforum.com/2026/10/30/brazil-mandates-nationwide-call-authentication-in-major-anti-scam-initiative/)
- [ASEAN – guide anti-arnaque 2026](https://asean.org/wp-content/uploads/2026/01/ASEAN-Guide-on-Anti-Scam-Policies-and-Best-Practices-090126.pdf)
- [BusinessWorld – 3,4 M d'appels d'arnaque aux Philippines](https://bworldonline.com/spotlight/2026/12/04/798845/scam-calls-surge-to-3-4-million-in-ph-in-2026-whoscall-ph-scam-report/)
- [GSMA – MTN, détection des arnaques par SMS et appel](https://www.gsma.com/solutions-and-impact/technologies/security/scams/gsma_study/mtn-ai-enabled-smishing-and-vishing-detection/)
- [Telecompaper – MTN Ghana bloque les faux messages MoMo](https://www.telecompaper.com/news/mtn-ghana-deploys-ai-to-detect-and-block-fraudulent-mobile-money-messages--1559250)
- [GSMA – Scam Signal en Afrique du Sud](https://www.gsma.com/newsroom/article/scam-signal-launches-in-south-africa-to-tackle-app-fraud-and-combat-financial-crime/)
- [Business Standard – Airtel Inde](https://www.business-standard.com/technology/tech-news/airtel-introduces-ai-system-to-warn-users-of-otp-frauds-how-it-works-126021100697_1.html)
- [Google – protection d'Android contre les arnaques](https://blog.google/security/how-android-protects-you-from-scams/)
- [TechCabal – masquage des numéros M-Pesa](https://techcabal.com/2026/03/02/m-pesa-simple-fix-stop-scams/)
- [GASA – atelier d'Accra (USSD pour téléphones basiques)](https://gasa.org/knowledge-base/blog/accra-trust-safety-workshop-turns-collaboration-into-action-against-scams-and-fraud-in-west-africa)
- [TechCabal – nouvelles règles BCEAO](https://techcabal.com/2026/10/13/francophone-weekly-by-techcabal-044/)
- [ITU – USSD et services financiers](https://www.itu.int/hub/es/?p=14456)
