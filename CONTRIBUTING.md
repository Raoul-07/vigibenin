# Contribuer à VigiBénin

1. **Une issue, une branche :** `<numéro>-<mot-clé>`, par exemple `18-deploiement`.
2. **Jamais de push direct sur `main`.** On ouvre une pull request, qui ferme l'issue avec `Closes #<numéro>`.
3. **Une relecture avant la fusion.** Yanis relit et fusionne. Une PR qui dépend d'une autre le dit dans sa description, et on les fusionne dans l'ordre.
4. **Les tests passent** avant de demander une relecture (commandes dans le README).
5. **Les règles de protection des données du README s'appliquent à chaque PR**, en particulier :
   - aucune clé ni aucun jeton dans le dépôt : tout va dans `.env` (modèle : `.env.example`) ;
   - uniquement des messages, numéros et liens **synthétiques** (`.example`) ;
   - le message analysé n'est jamais stocké ni journalisé.
6. **Une décision d'équipe** (outil, canal, date…) est notée dans [DECISIONS.md](DECISIONS.md), avec la date et la raison.
7. **Bloqué ou en retard ?** Un commentaire sur l'issue, même court, suffit. Une branche poussée à moitié vaut mieux qu'un silence.

Du **mardi 8 décembre à midi** jusqu'à la soumission, on ne fusionne plus que des corrections de bugs.
