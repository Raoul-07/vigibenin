# Page web publique (#15)

C'est la page que le jury utilise pour tester VigiBénin sans WhatsApp. Elle est écrite en HTML, CSS et JS, sans framework ni étape de build.

## Lancer en local

Depuis la racine du dépôt (la page lit `/contenu/reponses.json`) :

```bash
python3 -m http.server 8000
```

- Avec le vrai vérificateur : http://localhost:8000/web/ (il faut que le back expose `POST /api/analyser`)
- Sans back, en **mode maquette** : http://localhost:8000/web/?maquette=1 (les réponses sont fictives et un bandeau l'indique)

## Ce que le back doit fournir (#8)

| Route | Rôle |
|---|---|
| `POST /api/analyser` `{ "texte": "…" }` | Renvoie la sortie de `analyser()` (#7), avec en option `mode_degrade: true` (#12). Ne stocke rien. |
| Limite de requêtes | **Côté serveur** (par IP, par exemple 10 par minute) avec une réponse `429`. La pause de 3 s dans la page n'est qu'un confort. |
| `/contenu/reponses.json` | Ce sont les textes du bot (#9). La page s'en sert pour afficher le même verdict que WhatsApp. |
| `GET /api/signalements` | Signalements des 7 derniers jours par commune et par type, au format de `donnees-demo.json` (#13). `503` si les signalements sont désactivés : la page montre alors l'exemple. |
| `/audio/{categorie}.ogg` | Ce sont les audios en fongbé (#17). S'il en manque un, la page l'indique. |

Les chemins se règlent dans l'objet `CONFIG`, en haut de `app.js`.

## Données

- **La carte lit les vrais signalements** à `GET /api/signalements` (#13, #35) : type d'arnaque et nombre par commune, rien d'autre. Une étiquette verte « Vrais signalements » le dit.
- `donnees-demo.json` : un **exemple aux chiffres inventés**, toujours étiqueté « Chiffres inventés ». La page l'affiche à la place des vrais signalements quand il n'y en a encore aucun sur la période (base neuve, ou effacée par un redéploiement sur l'offre gratuite de Render), quand le back ne répond pas, ou avec `?maquette=1`. Quand il y a de vrais signalements, un bouton permet de voir l'exemple puis de revenir.
- Les exemples cliquables sont synthétiques. Les liens éventuels doivent utiliser des domaines `.example`.
- La page n'enregistre rien : pas de cookie, pas de `localStorage`, pas d'outil de statistiques.

## Choix de design

La page reprend la structure d'un site de service public (référence choisie par l'équipe) : une photo avec une carte verte, des cartes d'action, des blocs photo + vert, une cartographie. Les couleurs sont le vert profond, la menthe et le jaune. Le rouge est réservé au danger. On n'utilise ni drapeau ni armoiries, pour que le site ne passe pas pour un site de l'État.

- **Le vérificateur reste une conversation**, intégrée dans sa section.
- **Carte des arnaques** : les 77 communes sont coloriées selon le nombre de signalements, avec un filtre par type d'arnaque et un zoom sur le sud (la côte concentre les signalements).
- **Aucune police web** : chaque Ko coûte de la data, et un CDN de polices voit l'IP du visiteur. Les titres utilisent la police condensée du téléphone quand elle existe.
- **Images légères** : sur téléphone, la photo de la une fait 78 Ko. La carte (`donnees/communes.json`) fait 35 Ko.
- Entrée insère un retour à la ligne, parce que les messages collés en ont souvent. Pour envoyer : le bouton ➤, ou Ctrl/Cmd + Entrée.

## Maquette « coupe-circuit » de l'opérateur (#43)

La section `#vision` (« Demain : même sans smartphone ») montre la vision décrite dans [docs/vision-et-recherche.md](../docs/vision-et-recherche.md), section 3. Le code est dans `ussd.js`, à part de `app.js` : la maquette marche même si le vérificateur ne charge pas.

- **Scénario :** appel en cours avec un numéro inconnu, code de menu `*000#`, *1. Transfert*, destinataire et montant dictés par l'escroc, puis la **pause avant le code secret** : *1. Écouter l'alerte en fon*, *2. Annuler*, *3. Continuer dans 30 s*.
- **C'est une maquette, et la page le dit** (étiquette jaune à côté du téléphone et sous le texte). Le code `*000#`, le numéro `+229 01 00 00 00 00` et le montant sont **fictifs**. Aucun nom ni logo d'opérateur.
- **Aucun appel réseau**, sauf l'audio `/audio/alerte_ussd.ogg` (#17) quand on choisit 1. S'il n'existe pas encore, l'écran affiche la question à poser (tirée de `data/taxonomie.json`, `faux_agent_momo`).
- **Clavier :** Tab jusqu'aux touches (Entrée les active), ou focus sur l'écran puis `0-9`, `*`, `#`, Entrée (touche verte), Retour arrière (touche rouge). L'écran est lu par les lecteurs d'écran ; le compte à rebours et la durée de l'appel ne le sont pas, pour ne pas parler chaque seconde.
- `prefers-reduced-motion` : le curseur ne clignote pas.

## Sources et licences

| Fichier | Source | Licence |
|---|---|---|
| `images/zem-calavi-*.jpg` | [Zémidjan Abomey Calavi](https://commons.wikimedia.org/wiki/File:Z%C3%A9midjan_Abomey_Calavi.jpg), Oloudare king | CC BY-SA 4.0 |
| `images/zem-porto-novo.jpg` | [Zemidjan Porto Novo](https://commons.wikimedia.org/wiki/File:Zemidjan_Porto_Novo.jpg), Oloudare king | CC BY-SA 4.0 |
| `images/amazone.jpg` | [Monument de l'Amazone au Benin](https://commons.wikimedia.org/wiki/File:Monument_de_l%27Amazone_au_Benin.jpg), Alfrednadjere | CC BY-SA 4.0 |
| `donnees/communes.json` | [geoBoundaries](https://www.geoboundaries.org) BEN ADM2 (Map Maker Ltd., Stanford Earthworks) | Domaine public |

Les photos ont été réduites et compressées. Les crédits sont affichés en bas de la page, comme l'exige la licence CC BY-SA. Les tracés ont été simplifiés (Douglas-Peucker), et les noms de communes accentués à la main.

**Pinterest** sert uniquement d'inspiration : les images qu'on y trouve appartiennent à leurs auteurs, on ne les met pas sur le site.
