/* VigiBénin : maquette cliquable du « coupe-circuit » de l'opérateur (#43).
 *
 * Vision (docs/vision-et-recherche.md, section 3) : pendant un appel avec un numéro inconnu,
 * la personne lance un transfert Mobile Money par USSD. L'opérateur met une pause avant le code secret.
 *
 * C'est une MAQUETTE : aucun appel réseau, aucun vrai code USSD, aucun nom d'opérateur.
 * Le code, les numéros et les montants sont fictifs. Seul fichier chargé : l'audio en fon, s'il existe.
 *
 * Clavier : Tab jusqu'aux touches, ou focus sur l'écran puis 0-9, *, #, Entrée (touche verte),
 * Retour arrière (touche rouge).
 */
(function () {
  "use strict";

  var racine = document.getElementById("ussd");
  if (!racine) return;

  var CODE = "*000#";                       // code fictif, présenté comme tel
  var DESTINATAIRE = "0100000001";          // numéro fictif dicté par l'escroc
  var MONTANT = "50000";                    // montant fictif
  var PAUSE_S = 30;
  var AUDIO = "/audio/alerte_ussd.ogg";     // enregistré par Shalom (#17), voir devpost/video-et-audios.md
  // Question à poser pour un faux agent Mobile Money : data/taxonomie.json (faux_agent_momo).
  var QUESTION = "« Donnez-moi votre nom et votre matricule : je rappelle le service client au numéro officiel pour vérifier. »";

  var el = {
    telephone: document.getElementById("telephone"),
    ecran: document.getElementById("ussd-ecran"),
    texte: document.getElementById("ussd-texte"),
    compte: document.getElementById("ussd-compte"),
    saisie: document.getElementById("ussd-saisie"),
    duree: document.getElementById("ussd-duree"),
    consigne: document.getElementById("ussd-consigne"),
    rejouer: document.getElementById("ussd-rejouer")
  };

  // Chaque étape : texte de l'écran, consigne sous le téléphone, et ce que fait la saisie.
  //   saisie : "libre" (on tape puis touche verte), "menu" (un chiffre suffit), "aucune"
  var ETAPES = {
    composer: {
      ecran: "",
      consigne: "L'appelant : « Ici le service client. Tape " + CODE + " pour débloquer ton compte. »<br>" +
        "<strong>Compose " + CODE + "</strong> (code fictif), puis la touche verte.",
      saisie: "libre", valeur: ""
    },
    menu: {
      ecran: "Mobile Money (fictif)\n1. Transfert\n2. Retrait\n3. Solde",
      consigne: "L'appelant : « Choisis Transfert. » <strong>Tape 1.</strong>",
      saisie: "menu"
    },
    destinataire: {
      ecran: "Transfert\nNuméro du destinataire :",
      consigne: "L'appelant te dicte un numéro (fictif), déjà saisi ici. <strong>Appuie sur la touche verte.</strong>",
      saisie: "libre", valeur: DESTINATAIRE
    },
    montant: {
      ecran: "Transfert\nMontant (FCFA) :",
      consigne: "L'appelant : « Mets 50 000, c'est pour les frais. » <strong>Appuie sur la touche verte.</strong>",
      saisie: "libre", valeur: MONTANT
    },
    pause: {
      ecran: "⚠ Tu es en appel avec un numéro inconnu.\nUn vrai agent ne demande jamais ton code.\n\n" +
        "1. Écouter l'alerte en fon\n2. Annuler\n3. Continuer dans " + PAUSE_S + " s",
      consigne: "<strong>Au lieu de demander le code, l'opérateur met une pause.</strong> Tape 1, 2 ou 3.",
      saisie: "menu"
    },
    audio: {
      ecran: "🔊 Alerte en fon\nDemande-lui :\n" + QUESTION + "\n\n2. Annuler\n3. Continuer dans " + PAUSE_S + " s",
      consigne: "Dans la vraie vie, un appel vocal automatique te le dit en fon. Tape 2 ou 3.",
      saisie: "menu"
    },
    attente: {
      ecran: "Le code te sera demandé dans " + PAUSE_S + " secondes.\nSi on te presse, raccroche.\n\n2. Annuler",
      consigne: "Ces 30 secondes laissent le temps de réfléchir, loin de la voix de l'escroc. Tape 2 pour annuler.",
      saisie: "menu"
    },
    code: {
      ecran: "Transfert de 50 000 FCFA\nCode secret :",
      consigne: "Le code est enfin demandé. Tape quelques chiffres au hasard puis la touche verte : rien n'est envoyé.",
      saisie: "libre", valeur: "", masque: true
    },
    fin: {
      ecran: "Fin de la maquette.\nAucun transfert n'a été fait.",
      consigne: "La pause n'empêche rien : elle donne 30 secondes pour réfléchir. <strong>Recommence</strong> pour essayer « Annuler ».",
      saisie: "aucune"
    },
    annule: {
      ecran: "Transfert annulé.\nAucun argent n'est parti.\n\nTu peux signaler ce numéro à VigiBénin.",
      consigne: "Bien joué : le transfert est annulé. <a href=\"#verifier\">Vérifier un message sur VigiBénin</a>",
      saisie: "aucune"
    }
  };

  var etat = { nom: "composer", valeur: "", compte: 0 };
  var minuteurPause = null;
  var audio = null;
  var secondesAppel = 72;

  // ---------- Affichage ----------

  function afficherSaisie() {
    var e = ETAPES[etat.nom];
    if (e.saisie !== "libre") {
      el.saisie.hidden = true;
      return;
    }
    el.saisie.hidden = false;
    var v = e.masque ? etat.valeur.replace(/./g, "•") : etat.valeur;
    el.saisie.textContent = v;
    el.saisie.classList.toggle("ecran-grand", etat.nom === "composer");
  }

  function aller(nom, consigneEnPlus) {
    arreterPause();
    arreterAudio();
    var e = ETAPES[nom];
    etat.nom = nom;
    etat.valeur = e.valeur || "";
    el.texte.textContent = e.ecran;
    el.texte.hidden = !e.ecran;
    el.compte.hidden = true;
    el.consigne.innerHTML = e.consigne + (consigneEnPlus ? "<br>" + consigneEnPlus : "");
    el.ecran.setAttribute("data-etape", nom);
    afficherSaisie();
    if (nom === "attente") demarrerPause();
  }

  // ---------- Pause de 30 s ----------

  function demarrerPause() {
    etat.compte = PAUSE_S;
    el.compte.hidden = false;
    el.compte.textContent = etat.compte + " s";
    minuteurPause = setInterval(function () {
      etat.compte -= 1;
      el.compte.textContent = etat.compte + " s";
      if (etat.compte <= 0) aller("code");
    }, 1000);
  }

  function arreterPause() {
    if (minuteurPause) clearInterval(minuteurPause);
    minuteurPause = null;
  }

  // ---------- Audio en fon (s'il est enregistré) ----------

  function jouerAudio() {
    aller("audio");
    var a = new Audio(AUDIO);
    audio = a;
    function indisponible() {
      if (audio !== a) return; // on a déjà quitté l'étape
      el.consigne.innerHTML = "L'audio en fon n'est pas encore enregistré : voici le texte. Tape 2 ou 3.";
    }
    a.addEventListener("error", indisponible);
    a.play().catch(indisponible);
  }

  function arreterAudio() {
    if (!audio) return;
    audio.pause();
    audio = null;
  }

  // ---------- Touches ----------

  function valider() {
    var v = etat.valeur;
    switch (etat.nom) {
      case "composer":
        if (/^\*\d+#$/.test(v)) aller("menu");
        else aller("composer", v ? "Un code de menu commence par * et finit par #. Essaie " + CODE + "." : "");
        break;
      case "destinataire":
        if (v.length >= 8) aller("montant");
        else el.consigne.innerHTML = "Le numéro est trop court. Touche rouge pour effacer, ou <strong>Recommence</strong>.";
        break;
      case "montant":
        if (+v > 0) aller("pause");
        break;
      case "code":
        if (v) aller("fin");
        break;
    }
  }

  function choisir(chiffre) {
    var choix = {
      menu: { "1": "destinataire" },
      pause: { "1": "audio", "2": "annule", "3": "attente" },
      audio: { "2": "annule", "3": "attente" },
      attente: { "2": "annule" }
    }[etat.nom] || {};
    var suite = choix[chiffre];
    if (!suite) {
      el.consigne.innerHTML = ETAPES[etat.nom].consigne + "<br><em>Ce choix n'existe pas dans la maquette.</em>";
      return;
    }
    if (suite === "audio") jouerAudio();
    else aller(suite);
  }

  function appuyer(touche) {
    var e = ETAPES[etat.nom];
    if (touche === "ok") {
      if (e.saisie === "libre") valider();
      return;
    }
    if (touche === "effacer") {
      if (e.saisie === "libre") etat.valeur = etat.valeur.slice(0, -1);
      afficherSaisie();
      return;
    }
    if (e.saisie === "menu") {
      choisir(touche);
    } else if (e.saisie === "libre" && etat.valeur.length < 16) {
      if (etat.nom !== "composer" && !/\d/.test(touche)) return; // * et # seulement dans le code
      etat.valeur += touche;
      afficherSaisie();
    }
  }

  el.telephone.addEventListener("click", function (evt) {
    var b = evt.target.closest("[data-touche]");
    if (b) appuyer(b.getAttribute("data-touche"));
  });

  // Les touches du clavier physique marchent partout dans le téléphone.
  // Entrée garde son rôle natif sur un bouton ; sur l'écran, c'est la touche verte.
  el.telephone.addEventListener("keydown", function (evt) {
    if (evt.ctrlKey || evt.metaKey || evt.altKey) return;
    var k = evt.key;
    var touche = null;
    if (/^[0-9*#]$/.test(k)) touche = k;
    else if (k === "Backspace" || k === "Delete") touche = "effacer";
    else if (k === "Enter" && evt.target === el.ecran) touche = "ok";
    if (!touche) return;
    evt.preventDefault();
    appuyer(touche);
    var b = el.telephone.querySelector('[data-touche="' + touche + '"]');
    if (b) { // retour visuel, comme un appui
      b.classList.add("appuyee");
      setTimeout(function () { b.classList.remove("appuyee"); }, 150);
    }
  });

  el.rejouer.addEventListener("click", function () {
    aller("composer");
    el.ecran.focus();
  });

  // Durée de l'appel : un repère de plus que l'appel est en cours (hors zone lue par les lecteurs d'écran).
  setInterval(function () {
    if (document.hidden) return;
    secondesAppel += 1;
    var m = Math.floor(secondesAppel / 60), s = secondesAppel % 60;
    el.duree.textContent = (m < 10 ? "0" : "") + m + ":" + (s < 10 ? "0" : "") + s;
  }, 1000);

  aller("composer");
})();
