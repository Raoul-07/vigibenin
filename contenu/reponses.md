# Réponses du bot (#9)

L'UX de VigiBénin, c'est la conversation. Elle doit pouvoir être lue par quelqu'un qui lit peu, sur un petit écran.

- **Source de vérité :** [`reponses.json`](reponses.json). Le bot WhatsApp (#6, #8), Telegram (#23) et la page web (#15) y lisent les mêmes textes. Ce fichier-ci sert à relire et à discuter.
- **Catégories :** les identifiants (`faux_agent_momo`…) sont provisoires, à aligner sur la taxonomie (#4).
- Tous les exemples ci-dessous sont **synthétiques**.

## 1. Gabarit de verdict

Quatre lignes au maximum, plus une phrase de limite (#11) :

```
{emoji} {titre}
Pourquoi : {2 ou 3 indices}
Demande-lui : « {question à poser} »
Fais : {action}
Je peux me tromper. En cas de doute, n'envoie rien et appelle ton opérateur au numéro officiel.
```

### Choix du niveau (à partir de la sortie de `analyser()`, #7)

| Catégorie | Confiance | Niveau |
|---|---|---|
| `aucune` | haute | 🟢 |
| `aucune` | moyenne / faible | 🟠 « Je ne suis pas sûr » |
| une arnaque | haute | 🔴 « Arnaque très probable » |
| une arnaque | moyenne | 🔴 « Arnaque probable » |
| une arnaque | faible | 🟠 « Ça ressemble à… » |

Le 🟢 ne dit **jamais** « c'est sûr » : il dit « Je ne vois pas de signe d'arnaque » et rappelle de ne jamais donner son code.

### Exemple 🔴

> 🔴 **Arnaque très probable : faux agent Mobile Money.**
>
> **Pourquoi :** demande ton code secret, parle d'une « mise à jour du compte », dit que c'est urgent
>
> **Demande-lui :** « Donne-moi ton nom et ton numéro d'agent, je rappelle le service client pour vérifier. »
>
> **Fais :** ne donne jamais ton code. Raccroche et appelle ton opérateur au numéro officiel.
>
> _Je peux me tromper. En cas de doute, n'envoie rien et appelle ton opérateur au numéro officiel._
>
> `[Signaler l'arnaque]` `[Écouter en fongbé]` `[Alertes ma commune]`

### Exemple 🟢

> 🟢 **Je ne vois pas de signe d'arnaque.**
>
> **Pourquoi :** pas de demande d'argent, pas de demande de code, pas de lien
>
> **Fais :** reste prudent : ne donne jamais ton code secret, même à un « agent ».
>
> _Je peux me tromper. En cas de doute, n'envoie rien et appelle ton opérateur au numéro officiel._
>
> `[Écouter en fongbé]` `[Alertes ma commune]`

### Quand le bot n'est pas sûr

> 🟠 **Je ne suis pas sûr.**
>
> Je n'ai pas assez d'indices pour dire si c'est une arnaque.
>
> **Fais :** ne donne ni code, ni argent, ni photo de ta pièce d'identité tant que tu n'as pas vérifié. Appelle la personne ou l'entreprise avec un numéro que tu connais déjà, pas celui du message.

## 2. Accueil et confidentialité (pour #6, règle 4)

Premier message, trois lignes, et il dit ce que le bot garde :

> 👋 Bonjour, je suis **VigiBénin**.
> Transfère-moi un message qui te semble louche : je te dis si c'est une arnaque et quelle question poser pour la démasquer.
> 🔒 Je ne garde pas ton message. Si tu signales une arnaque, je garde seulement : le type d'arnaque, la commune et la date. Ton numéro n'est gardé, chiffré, que si tu t'abonnes aux alertes.

Suivi de : « Écris **données** pour savoir exactement ce que je garde. Écris **aide** pour voir ce que je sais faire. »

Le texte complet de `données`, d'`aide`, des erreurs et du mode dégradé (#12) est dans le JSON.

## 3. Boutons

WhatsApp autorise **3 boutons maximum**, avec un titre de **20 caractères maximum**, emoji compris (à revérifier dans la doc Meta à jour).

| id | Titre | Longueur |
|---|---|---|
| `signaler` | Signaler l'arnaque | 18 |
| `ecouter_fongbe` | Écouter en fongbé | 17 |
| `abonner` | Alertes ma commune | 18 |

Les titres de l'issue (« Signaler cette arnaque », 22 caractères ; « M'abonner aux alertes », 21) dépassaient la limite. Je les ai donc raccourcis.

⚠️ **Pour #13 et #14 :** un message « liste » contient **10 lignes maximum**. On ne peut pas proposer les 77 communes dans une seule liste. On peut proposer les 9 communes principales de la démo, plus une ligne « Autre commune » qui demande d'écrire le nom.

## 4. Alerte (#14)

Modèle « utility » à soumettre à Meta. Les variables sont `{{1}}` pour la commune, `{{2}}` pour le type d'arnaque et `{{3}}` pour la question à poser :

> ⚠️ Alerte VigiBénin : une arnaque circule à {{1}} en ce moment ({{2}}). Si on te contacte, demande : « {{3}} ». Ne donne jamais ton code secret. Écris STOP pour ne plus recevoir d'alertes.

## 5. Lisibilité : règles d'écriture

- Une idée par phrase. Phrases courtes. On tutoie.
- Le verbe d'action en premier : « Ne donne pas », « Appelle », « Demande ».
- Pas de chiffres ni de pourcentages de confiance : seulement « très probable », « probable » ou « pas sûr ».
- On ne promet jamais : pas de « 100 % sûr », pas de « aucun risque ».

| À éviter | À écrire |
|---|---|
| phishing, hameçonnage | faux message |
| OTP, PIN | code secret |
| frauduleux | faux |
| usurpation d'identité | quelqu'un se fait passer pour… |
| URL | lien, adresse |
| données personnelles | ton nom, ton numéro, ta pièce d'identité |

## À valider en équipe

- [ ] Nom des catégories, une fois #4 fusionnée
- [ ] Faut-il citer des numéros officiels d'opérateurs dans « Fais : » ? Si oui, il faut les vérifier à la source, sans les inventer.
- [ ] Relecture par une personne qui parle fongbé, pour que les audios (#17) disent la même chose que le texte
