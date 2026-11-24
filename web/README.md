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
