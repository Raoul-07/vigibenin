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
| `/audio/{categorie}.ogg` | Ce sont les audios en fongbé (#17). S'il en manque un, la page l'indique. |

Les chemins se règlent dans l'objet `CONFIG`, en haut de `app.js`.

## Données

- `donnees-demo.json` : ces signalements par commune sont **fictifs** et la page l'affiche. Il faudra les remplacer par une route agrégée du back quand #13 sera prête.
- Les exemples cliquables sont synthétiques. Les liens éventuels doivent utiliser des domaines `.example`.
- La page n'enregistre rien : pas de cookie, pas de `localStorage`, pas d'outil de statistiques.

## Choix de design

- **Une conversation.** Le public utilise déjà ce geste tous les jours sur WhatsApp. L'accueil, les arnaques de la semaine et les verdicts sont des bulles. « Comment ça marche » et les limites sont derrière le bouton ℹ.
- **La tenture.** Le fond de la conversation reprend des formes plates colorées sur tissu sombre, inspirées des appliqués d'Abomey. Le motif est un SVG de moins de 1 Ko intégré au CSS.
- **Pas de vert WhatsApp ni de logo.** On n'imite pas une marque : les bulles de l'utilisateur sont ocre pâle.
- **Aucune police web.** Chaque Ko coûte de la data à l'utilisateur, et un CDN de polices voit son IP.
- **Mobile d'abord.** La page fonctionne comme une appli plein écran. Le champ de saisie est en bas et les exemples sont des réponses rapides. Sur un écran large (≥ 900 px), une colonne de présentation s'affiche à côté du téléphone, pour le jury.
- Entrée insère un retour à la ligne, parce que les messages collés en ont souvent. Pour envoyer : le bouton ➤, ou Ctrl/Cmd + Entrée.
