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
| `GET /api/signalements` | Signalements des 7 derniers jours par commune et par type, au format de `donnees-demo.json` (#13). `503` si les signalements sont désactivés : la carte le dit. |
| `POST /api/signaler` `{ "categorie": "…", "commune": "…" }` | Signalement anonyme depuis la page (section « Signaler » et bouton 🚩 après un verdict). Mêmes règles que le bot : catégorie + commune + heure. L'IP ne sert qu'à éviter les doublons (empreinte salée, 24 h) ; 5 par minute au plus. Compte pour les alertes du bot. |
| `GET /api/alertes?commune=…` | Ce qui circule dans une commune : alertes en cours (même seuil et même fenêtre que les alertes du bot) et total de la semaine par type. |
| `GET /api/sante` | Voyants « en ligne » de la conversation et du pied de page (`ia: false` = mode simple). |
| `/audio/{categorie}.ogg` | Ce sont les audios en fongbé (#17). S'il en manque un, la page l'indique. |

Les chemins se règlent dans l'objet `CONFIG`, en haut de `app.js`.

## Données

- **La carte et la scène d'accueil montrent toujours les vrais signalements** (`GET /api/signalements`, #13, #35), même quand il n'y en a aucun : la carte dit alors « Aucun signalement cette semaine » et invite à signaler. Elle se met à jour toute seule chaque minute (si la page est visible) et juste après un signalement fait sur la page (« En direct »).
- `donnees-demo.json` : un **exemple aux chiffres inventés**, affiché **seulement avec `?maquette=1`**, toujours étiqueté « Chiffres inventés ». Attention : sur l'offre gratuite de Render, la base est vidée à chaque redéploiement.
- Les exemples cliquables sont synthétiques. Les liens éventuels doivent utiliser des domaines `.example`.
- La page n'enregistre rien : pas de cookie, pas de `localStorage`, pas d'outil de statistiques.
- Le bouton « Écouter en fongbé » n'apparaît que si l'audio existe (`HEAD /audio/{categorie}.ogg`).
- Les fichiers CSS et JS sont appelés avec `?v=2` : changer ce numéro dans `index.html` à chaque mise en ligne, pour que les visiteurs ne gardent pas l'ancienne version en cache.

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
- **C'est un concept, et la page le dit** (une étiquette « Concept » sous le texte : « ce service n'existe pas encore chez les opérateurs »). Le code `*000#`, le numéro `+229 01 00 00 00 00` et le montant sont **fictifs**. Aucun nom ni logo d'opérateur.
- **Aucun appel réseau**, sauf l'audio `/audio/alerte_ussd.ogg` (#17) quand on choisit 1. S'il n'existe pas encore, l'écran affiche la question à poser (tirée de `data/taxonomie.json`, `faux_agent_momo`).
- **Clavier :** Tab jusqu'aux touches (Entrée les active), ou focus sur l'écran puis `0-9`, `*`, `#`, Entrée (touche verte), Retour arrière (touche rouge). L'écran est lu par les lecteurs d'écran ; le compte à rebours et la durée de l'appel ne le sont pas, pour ne pas parler chaque seconde.
- `prefers-reduced-motion` : le curseur ne clignote pas.

## Scène d'accueil en 3D (`scene.js`)

La une est une scène pilotée par le défilement : le défilement sert de tête de lecture (0 en haut, 1 à la fin de la section, haute de 460vh, dont le contenu reste collé à l'écran).

| Avancement | Ce qu'on voit |
|---|---|
| 0 | Le zem démarre tout seul à l'arrivée (moteur qui tremble, fumée, feu arrière) ; le titre dans un panneau en verre dépoli |
| 0 → 0,30 | Il roule vers l'horizon, la route défile, les maisons s'écartent |
| 0,22 → 0,40 | La caméra monte au ciel |
| 0,34 → 0,58 | Le globe descend (« Au Bénin, l'argent passe par le Mobile Money ») |
| 0,58 → 0,76 | Zoom sur le Bénin |
| 0,70 → 0,95 | Le Bénin se détache en relief, les communes les plus touchées montent en colonnes ; lien vers la carte |

- **Vidéo d'abord, code en secours.** Si `video/zem.mp4` est entièrement chargée moins de **5 s** après le début du chargement de la page, elle remplace la rue dessinée : elle joue 1,2 s (le démarrage), puis son temps suit le défilement. Sinon (fichier absent, réseau lent), la rue dessinée en code (SVG + perspective CSS) reste pour toute la visite. Pas de vidéo non plus si le téléphone est en mode **économie de données**.
- **Préparer la vidéo** (8 s, 16:9) pour qu'on puisse la parcourir au défilement sans saccades : une image clé toutes les 8 images, pas de son. Le défilement demande une position à la fois (la suivante quand la précédente est affichée), pour que le décodeur ne prenne jamais de retard.
  ```bash
  # paysage (ordinateur) : 1280 px, débruitée puis accentuée, 3 Mo
  ffmpeg -i flow.mp4 -an -vf "hqdn3d=6:5:8:8,eq=contrast=1.05:saturation=1.1,scale=1280:-2:flags=lanczos,unsharp=5:5:0.8" -c:v libx264 -preset veryslow -tune film -crf 30 -g 8 -bf 0 -pix_fmt yuv420p -movflags +faststart web/video/zem.mp4
  # portrait (téléphone) : recadrée au centre, 1 Mo
  ffmpeg -i flow.mp4 -an -vf "hqdn3d=6:5:8:8,eq=contrast=1.05:saturation=1.1,crop=480:720:400:0,unsharp=5:5:0.7" -c:v libx264 -preset veryslow -tune film -crf 29 -g 8 -bf 0 -pix_fmt yuv420p -movflags +faststart web/video/zem-portrait.mp4
  ```
  Prompt utilisé dans Flow : *Cinematic, photorealistic 3D animation. Golden hour on a red-dirt street in Cotonou, Benin, with ochre houses and palm trees. A zemidjan motorcycle taxi driver in a yellow shirt and red helmet starts the engine […] rides off down the street away from the camera. The camera follows […] then cranes up into the open sky […]. No text, no logos, no brand names, no license plates.*
- **Deuxième vidéo, le ciel** (`video/ciel.mp4`, 1,6 Mo ; `video/ciel-portrait.mp4`, 0,7 Mo) : la suite du zem, générée dans Flow (Veo 3.1 Lite, mode « Images ») **à partir de la dernière image de `zem.mp4`** (`ffmpeg -sseof -0.1 -i web/video/zem.mp4 -frames:v 1 zem-fin.jpg`), donc le raccord est invisible. Elle est chargée en arrière-plan une fois le zem prêt, et ne sert que si elle est prête avant son passage. Elle prend le relais à 0,37–0,40 et suit le défilement jusqu'à 0,74 : nuages dorés, ville au crépuscule, au-dessus des nuages sous les étoiles, puis la Terre de nuit avec la côte ouest-africaine illuminée. Le globe dessiné s'efface (la vraie Terre le remplace) et le Bénin en relief se pose par-dessus la dernière image, un peu assombrie. Sans elle, la nuit et le globe en code restent. Mêmes réglages ffmpeg que pour le zem (`-g 8 -bf 0`, sans son ; portrait recadré au centre).
  Prompt : *Continuous cinematic shot, photorealistic, no cuts. The camera keeps rising straight up from a street in Cotonou, Benin, flying up through the golden sunset clouds. Above the clouds the sky turns deep blue, then night falls and stars appear. The camera keeps climbing into space until the curve of the Earth at night fills the lower part of the frame: the coast of West Africa along the Gulf of Guinea glows with warm city lights, a thin turquoise line of atmosphere on the horizon, the Milky Way above. Smooth, slow, steady upward motion. No text, no logos, no labels, no borders, no people.*
- **Globe** : `donnees/globe.json` (15 Ko), déjà projeté. Pour le refaire : `python3 web/donnees/globe.py ne_110m_land.geojson ne_110m_admin_0_countries.geojson`.
- **Chiffres** : les mêmes que la carte (`/api/signalements` ; `donnees-demo.json` seulement avec `?maquette=1`, étiqueté « Chiffres inventés »). Sans signalement, le Bénin s'affiche sans colonnes et le texte invite à signaler.
- **Fin de la scène, un fond vivant** : le Bénin (dessus satellite, tranche en latérite) se soulève d'un **sol** (`images/benin-terrain.jpg` : le satellite des voisins assombri, avec un quadrillage discret et une lumière en dessous). Des **flux Mobile Money** (traits jaunes) circulent entre les grandes villes ; les communes signalées émettent des **ondes rouges** ; le ciel respire (lueurs qui dérivent, étoiles qui scintillent) et le Bénin flotte doucement. Ces animations ne tournent que quand la fin de la scène est à l'écran (classe `.vivant`).
- **Détachement** : avec la vidéo du ciel, le Bénin part de sa vraie place sur la dernière image (côte du golfe de Guinée, `CONFIG.beninDansCiel`, en pixels de l'image 1280×720 ; recalculé pour « object-fit: cover » et pour la vidéo portrait). Une lueur pulse d'abord à cet endroit, puis le pays se soulève, couché comme le sol (rotateX 62°), grandit, glisse au centre et se redresse à 12°. Si la vidéo change, il faut relever à nouveau ces coordonnées sur sa dernière image. Sans la vidéo, il sort du globe dessiné, déjà au centre.
- **Cadrage** : le Bénin est au centre, face à l'utilisateur (presque droit, légèrement incliné vers l'arrière, sans tourner de côté), la phrase au-dessus, la source et le bouton en dessous. S'il doit se déplacer (téléphone), c'est le conteneur qui porte la perspective (`.benin3d`) qui bouge : le point de vue le suit, il n'est jamais vu de biais.
- **Mouvement** : seulement `transform` et `opacity`, écrits dans des variables CSS une fois par image ; la tête de lecture suit le doigt 1 pour 1, avec un lissage court qui absorbe les crans de la molette.
- **Réduire les animations** (`prefers-reduced-motion`) ou **pas de JS** : une seule image fixe (la rue, le zem à l'arrêt, le titre), section de hauteur normale. **Transparence réduite** : panneaux pleins au lieu du verre dépoli.
- **Clavier et lecteurs d'écran** : le titre reste toujours lisible ; les textes des étapes suivantes ne sont lus (et leur lien atteignable) que lorsqu'ils sont à l'écran. Un lien « Passer l'animation » saute directement à la suite.

## Finitions

- **Logo** (`images/logo.svg`, et le symbole `#logo-vigi` dans la page) : un bouclier qui ouvre l'œil (protection + vigilance), une pastille rouge pour l'alerte. Vert, jaune, rouge : les couleurs du Bénin, sans copier le drapeau. L'œil cligne une fois à l'arrivée et au survol.
- **En-tête** : transparent sur la scène d'accueil (texte clair sur la vidéo), verre clair ensuite (`finitions.js`).
- **Formes** : bords arrondis partout (boutons en pilule, cartes 24 px, blocs photo 36 px), ombres en deux couches, retour immédiat à l'appui (`scale(.97)`).
- **Apparitions** : titres, cartes et listes glissent en place quand ils arrivent à l'écran, en cascade. Rien avec « réduire les animations ».

## Sources et licences

| Fichier | Source | Licence |
|---|---|---|
| `images/zem-porto-novo.jpg` | [Zemidjan Porto Novo](https://commons.wikimedia.org/wiki/File:Zemidjan_Porto_Novo.jpg), Oloudare king | CC BY-SA 4.0 |
| `images/amazone.jpg` | [Monument de l'Amazone au Benin](https://commons.wikimedia.org/wiki/File:Monument_de_l%27Amazone_au_Benin.jpg), Alfrednadjere | CC BY-SA 4.0 |
| `donnees/communes.json` | [geoBoundaries](https://www.geoboundaries.org) BEN ADM2 (Map Maker Ltd., Stanford Earthworks) | Domaine public |
| `images/benin-satellite.jpg` (600 × 1 222, 84 Ko), `images/benin-voisins.jpg` (420 × 700, 15 Ko), `images/benin-terrain.jpg` (420 × 700, 17 Ko) | [NASA Blue Marble Next Generation](https://earthobservatory.nasa.gov/features/BlueMarble) (NASA Earth Observatory, Reto Stöckli), via [NASA GIBS](https://gibs.earthdata.nasa.gov) ; voisins pâlis et compressés avec ImageMagick (voir plus bas) | Domaine public (NASA) |
| `donnees/globe.json` | [Natural Earth](https://www.naturalearthdata.com) 1:110m, terres et pays, projeté par `donnees/globe.py` | Domaine public |
| `video/zem.mp4`, `video/zem-portrait.mp4`, `video/ciel.mp4`, `video/ciel-portrait.mp4` | Générée par IA avec Google Flow (Veo), prompt ci-dessus ; créditée sur la page quand elle s'affiche | Vidéo générée par l'équipe |

**Fond satellite de la carte et du Bénin en 3D.** Les images sont demandées à NASA GIBS (WMS, EPSG:4326) sur le cadre exact des tracés geoBoundaries, donc elles se calent sans déformation sur le viewBox de `communes.json` (même projection : longitude et latitude linéaires). Cadre : longitudes 0,774575 à 3,851701, latitudes 6,225748 à 12,408610. Les voisins couvrent le viewBox de x = −60 à 360 et y = −30 à 670 (`CONFIG.voisins` dans `app.js`). Pour les refaire :

```bash
GIBS="https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi?SERVICE=WMS&REQUEST=GetMap&VERSION=1.1.1&SRS=EPSG:4326&FORMAT=image/jpeg"
curl -o benin.jpg   "$GIBS&LAYERS=BlueMarble_NextGeneration&WIDTH=600&HEIGHT=1222&BBOX=0.774575,6.225748,3.851701,12.408610"
curl -o voisins.jpg "$GIBS&LAYERS=BlueMarble_ShadedRelief_Bathymetry&WIDTH=420&HEIGHT=700&BBOX=0.159150,5.627026,4.467126,12.712263"
convert benin.jpg -strip -interlace Plane -sampling-factor 4:2:0 -quality 70 web/images/benin-satellite.jpg
convert voisins.jpg -modulate 125,35 -fill '#eef0ea' -colorize 55 -strip -interlace Plane -quality 62 web/images/benin-voisins.jpg
convert voisins.jpg -modulate 85,80 -fill '#0a3b2d' -colorize 22 -strip -interlace Plane -quality 62 web/images/benin-terrain.jpg
```

Sur la carte, les communes sans signalement laissent voir le satellite ; les autres prennent la couleur du palier, un peu transparente. Dans la scène, le dessus du Bénin est le satellite et la tranche est en terre rouge (latérite).

Les photos ont été réduites et compressées. Les crédits sont affichés en bas de la page, comme l'exige la licence CC BY-SA. Les tracés ont été simplifiés (Douglas-Peucker), et les noms de communes accentués à la main.

**Pinterest** sert uniquement d'inspiration : les images qu'on y trouve appartiennent à leurs auteurs, on ne les met pas sur le site.
