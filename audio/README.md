# Audios en fongbé (#17)

Un fichier par catégorie de data/taxonomie.json, au format **OGG/Opus** (le seul format vocal accepté par WhatsApp) :

`faux_agent_momo.ogg`, `erreur_transfert.ogg`, `fausse_offre.ogg`, `faux_gain.ogg`, `investissement_miracle.ogg`, `usurpation_proche.ogg`, `aucune.ogg`

Conversion depuis un enregistrement : `ffmpeg -i entree.m4a -c:a libopus -b:a 24k -ac 1 faux_gain.ogg`

Le bot envoie le fichier quand on appuie sur « Écouter en fongbé ». S'il manque, il répond que l'audio n'est pas encore prêt. La page web les lit à `/audio/{categorie}.ogg`.
