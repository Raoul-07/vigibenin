# Décisions

Chaque décision d'équipe est notée ici : date, décision, pourquoi.

## À prendre (suivi dans l'issue #1)

- [ ] Nom définitif du projet (« VigiBénin » est provisoire)
- [x] Canal : WhatsApp ou Telegram ? → **WhatsApp** (23 nov.)
- [ ] Stack backend et hébergement
- [ ] Voix fongbé : synthèse vocale utilisable ou audios enregistrés ? Quel locuteur fongbé ?
- [ ] Représentant Devpost
- [ ] Heure du point quotidien
- [ ] Licence du code et partage d'un éventuel prix

## Journal

| Date | Décision | Pourquoi |
|---|---|---|
| 23 nov. 2026 | Date limite SafeSpace Hacks repoussée au **9 déc. 2026, 23 h (heure du Bénin)**. Objectif interne : soumettre le 7 déc. | Nouvelle date affichée sur Devpost ; on garde 2 jours de marge. |
| 23 nov. 2026 | Canal : **WhatsApp**, via l'API officielle WhatsApp Cloud API de Meta. Aucune bibliothèque non officielle (whatsapp-web.js, Baileys…). | C'est l'application que les gens utilisent déjà et celle où circulent les arnaques. Les bibliothèques non officielles violent les conditions de WhatsApp et exposent à un bannissement. |
| 23 nov. 2026 | Cœur (classifieur, signalements, alertes) indépendant du canal ; WhatsApp n'est qu'un adaptateur. Plan B Telegram (#23) si WhatsApp ne fonctionne pas au **26 nov.** | Les démarches Meta peuvent bloquer ; on doit pouvoir changer de canal en une journée. |
| 23 nov. 2026 | Le jury teste via la page web « Essayer le vérificateur » (#15), la vidéo montre WhatsApp. | Le numéro de test Meta n'écrit qu'à quelques numéros enregistrés : le jury ne peut pas tester le bot directement. |
