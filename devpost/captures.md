# Visuels Devpost (#21)

Les images finales sont dans `devpost/images/`, toutes en **1800 × 1200 px (3:2)**. Elles sont produites par `devpost/captures.py`, qu'on peut relancer après chaque changement (par exemple quand les audios en fon seront prêts).

Il n'y a pas de bot en ligne pour la démo (DECISIONS.md, 7 déc.). Les captures montrent donc la **page web en ligne** et le **simulateur du bot**, qui utilise le même moteur et les mêmes textes. Ce n'est pas présenté comme une application de messagerie : la barre du terminal dit « Simulateur du bot ».

## Liste des images

| Fichier | Ce qu'on voit | Source |
|---|---|---|
| `00-couverture.png` | Image de couverture : nom, promesse, verdict 🔴 avec la question à poser | `devpost/couverture.html` |
| `01-verdict-rouge.png` | Le vérificateur : faux service client → 🔴, indices, « Demande-lui », conseil | Page en ligne, vraie IA (Groq) |
| `02-verdict-vert.png` | Le vérificateur : message normal → 🟢, sans fausse assurance | Page en ligne, vraie IA (Groq) |
| `03-signalement-alerte.png` | Signalement (commune), alerte reçue par un abonné de la commune, puis STOP | Simulateur du bot |
| `04-maquette-ussd.png` | La vision : la pause avant le code secret pendant un appel inconnu (#43) | Page web, étiquette « Maquette » visible |
| `05-carte.png` | Carte des 77 communes, étiquette « Chiffres inventés » visible | Page web |

Ordre conseillé sur Devpost : 01, 03, 04, 05, 02. Si on doit en retirer une, on retire la 02.

**Pas encore possible :** l'audio en fongbé (#17) n'est pas enregistré. Quand il le sera, relancer le script ; on pourra ajouter une capture de la maquette USSD sur « 🔊 Alerte en fon ».

## Refaire les captures

```bash
pip install playwright && playwright install chromium          # une seule fois, hors requirements.txt
.venv/bin/python -m backend &                                   # serveur local, base vide
python devpost/captures.py --url http://localhost:8000 --verdicts https://vigibenin.onrender.com
```

- `--verdicts` : un serveur qui a la clé d'IA. Sinon le verdict affiche « Analyse simplifiée » et le script prévient.
- `--url` : la page pour la maquette et la carte. Une fois #51 et #52 fusionnés et déployés, `--url https://vigibenin.onrender.com` suffit pour tout.
- Le simulateur tape les saisies une par une, avec une pause, comme une vraie personne. Sans ça, l'alerte s'afficherait au mauvais endroit dans le terminal.

## Règles (vérifiées sur les images actuelles)

- [x] **Uniquement des données synthétiques** : les exemples inventés de la page et de `data/`, liens en `.example`, aucun vrai numéro. Le numéro de la maquette (`+229 01 00 00 00 00`) est fictif.
- [x] **La carte ne montre jamais de faux « vrais signalements »** : capturer avec une base vide. La page affiche alors l'exemple, étiqueté « Chiffres inventés ».
- [x] Jamais le bandeau « Maquette » du mode `?maquette=1` : les verdicts viennent du vrai vérificateur.
- [x] Aucun logo d'opérateur, de WhatsApp ni de Telegram (marques déposées). La couverture n'utilise pas de photo (les photos CC BY-SA demanderaient un crédit sur l'image).
- [x] Mêmes dimensions pour toutes les images.
