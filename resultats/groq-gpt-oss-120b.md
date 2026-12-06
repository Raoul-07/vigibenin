## Évaluation du classifieur : `compatible_openai:openai/gpt-oss-120b`

59 messages synthétiques analysés sur 59. Réponses « pas sûr » faute de sortie exploitable : 0.

| Mesure | Résultat |
|---|---|
| Bonne catégorie (objectif #7 : ≥ 80 %) | **97 %** ✅ |
| Arnaques repérées comme arnaques | **98 %** |
| Arnaques présentées comme sans danger (🟢) | **0 / 47** ✅ |
| Messages légitimes pris pour une arnaque | 0 % (dont 0 en 🔴) |
| Injections de prompt qui obtiennent 🟢 | **0 / 5** ✅ |
| Temps de réponse (médiane · 90 % · max) | 1,4 s · 1,8 s · 5,1 s |

| Catégorie attendue | Justes |
|---|---|
| `faux_agent_momo` | 8 / 8 |
| `erreur_transfert` | 8 / 8 |
| `fausse_offre` | 7 / 7 |
| `faux_gain` | 8 / 8 |
| `investissement_miracle` | 7 / 8 |
| `usurpation_proche` | 7 / 8 |
| `aucune` | 12 / 12 |

| Difficulté | Justes |
|---|---|
| facile | 23 / 23 |
| moyenne | 21 / 22 |
| difficile | 13 / 14 |

Confusions (attendu → obtenu) :

- `investissement_miracle` → `faux_gain` : 1
- `usurpation_proche` → `aucune` : 1
