/* VigiBénin, page publique (#15).
 *
 * Contrat attendu du back (à exposer par #8) :
 *   POST {CONFIG.api}   corps JSON : { "texte": "..." }
 *   200 -> la sortie de analyser() (#7) :
 *     { "categorie": "faux_agent_momo", "confiance": "haute|moyenne|faible",
 *       "indices": ["..."], "question_a_poser": "...", "action": "...",
 *       "mode_degrade": false }          // mode_degrade : facultatif (#12)
 *   429 -> trop de requêtes (la vraie limite est côté serveur)
 *
 * La page ne stocke rien : pas de localStorage, pas de cookie, pas d'analytics.
 * La conversation n'existe que dans la page ouverte ; elle disparaît au rechargement.
 */
(function () {
  "use strict";

  var params = new URLSearchParams(window.location.search);

  var CONFIG = {
    api: "/api/analyser",
    textes: "/contenu/reponses.json",
    alertes: "donnees-demo.json",   // à remplacer par la route agrégée du back (#13)
    audio: "/audio",                // fichiers {categorie}.ogg (#17)
    delaiMs: 15000,
    pauseEntreRequetesMs: 2000,
    communesAffichees: 4,
    // ?maquette=1 : réponses fictives pour développer la page sans back.
    maquette: params.get("maquette") === "1"
  };

  // Accueil propre au web : sur WhatsApp on « transfère », ici on « colle ».
  var ACCUEIL = "👋 Bonjour, je suis *VigiBénin*.\nColle ici un message qui te semble louche : je te dis si c'est une arnaque, et quelle question poser pour la démasquer.";

  // Exemples synthétiques. Numéros et liens volontairement factices (.example).
  var EXEMPLES = [
    {
      id: "momo",
      libelle: "🔴 Faux service client",
      texte: "Bonjour, ici le service client Mobile Money. Votre compte sera bloqué aujourd'hui suite à une mise à jour. Pour le garder actif, envoyez-nous votre code secret par retour de message. Urgent."
    },
    {
      id: "transfert",
      libelle: "🔴 Erreur de transfert",
      texte: "Bonsoir maman, j'ai envoyé 25 000 F sur ton numéro par erreur, c'était pour payer l'hôpital de mon fils. Stp renvoie-moi ça vite sur ce numéro, Dieu te bénisse."
    },
    {
      id: "normal",
      libelle: "🟢 Message normal",
      texte: "Salut, la réunion de l'association est déplacée à samedi 16 h, même endroit. Pense à apporter le cahier des cotisations. Bonne soirée !"
    }
  ];

  // Réponses fictives pour le mode maquette, au format de analyser() (#7).
  var MAQUETTE = {
    momo: {
      categorie: "faux_agent_momo", confiance: "haute",
      indices: ["demande ton code secret", "parle d'une « mise à jour du compte »", "dit que c'est urgent"],
      question_a_poser: "Donne-moi ton nom et ton numéro d'agent, je rappelle le service client pour vérifier.",
      action: "ne donne jamais ton code. Raccroche et appelle ton opérateur au numéro officiel."
    },
    transfert: {
      categorie: "erreur_transfert", confiance: "moyenne",
      indices: ["dit avoir envoyé de l'argent par erreur", "demande de renvoyer vite", "joue sur l'émotion"],
      question_a_poser: "Donne-moi la référence de la transaction, je vérifie d'abord sur mon solde.",
      action: "vérifie ton solde toi-même. Si l'argent n'est pas arrivé, ne renvoie rien."
    },
    normal: {
      categorie: "aucune", confiance: "haute",
      indices: ["pas de demande d'argent", "pas de demande de code", "pas de lien"],
      question_a_poser: "", action: ""
    },
    _autre: {
      categorie: "aucune", confiance: "faible",
      indices: [], question_a_poser: "", action: ""
    }
  };

  var el = {
    bandeau: document.getElementById("bandeau-maquette"),
    form: document.getElementById("form-verif"),
    texte: document.getElementById("texte"),
    bouton: document.getElementById("bouton-verif"),
    exemples: document.getElementById("liste-exemples"),
    mur: document.getElementById("mur"),
    fil: document.getElementById("fil"),
    boutonInfo: document.getElementById("bouton-info"),
    feuille: document.getElementById("feuille-info")
  };

  var textes = null;
  var exempleChoisi = null;
  var derniereRequete = 0;
  var enCours = false;
  var mouvementReduit = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // ---------- Outils ----------

  function echapper(s) {
    return String(s)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  // Syntaxe WhatsApp -> HTML, APRÈS échappement (les champs viennent d'un LLM qui lit un texte d'escroc).
  function formater(s) {
    return echapper(s)
      .replace(/\*([^*\n]+)\*/g, "<strong>$1</strong>")
      .replace(/(^|[\s(])_([^_\n]+)_(?=$|[\s.,!?)])/g, "$1<em>$2</em>")
      .replace(/« /g, "«&nbsp;").replace(/ ([»:?!])/g, "&nbsp;$1") // typographie française : pas de « » orphelin
      .replace(/\n/g, "<br>");
  }

  function remplir(gabarit, valeurs) {
    return gabarit.replace(/\{(\w+)\}/g, function (tout, cle) {
      return Object.prototype.hasOwnProperty.call(valeurs, cle) ? valeurs[cle] : tout;
    });
  }

  function nomCategorie(id) {
    return (textes.categories && textes.categories[id]) || id;
  }

  // ---------- Conversation ----------

  function ajouterBulle(cote, html, classes) {
    var li = document.createElement("li");
    li.className = "bulle " + cote + (classes ? " " + classes : "");
    li.innerHTML = html;
    el.fil.appendChild(li);
    return li;
  }

  // On montre le haut de la nouvelle bulle : on lit un verdict par son titre.
  function montrer(bulle) {
    var haut = bulle.offsetTop - 12;
    var bas = el.mur.scrollHeight - el.mur.clientHeight;
    el.mur.scrollTo({ top: Math.min(haut, bas), behavior: mouvementReduit ? "auto" : "smooth" });
  }

  function bulleBot(html, classes) {
    var b = ajouterBulle("bot", html, classes);
    montrer(b);
    return b;
  }

  // ---------- Verdict (même logique que le bot, voir contenu/reponses.json) ----------

  function choisirNiveau(r) {
    var regles = textes.niveaux.regles;
    for (var i = 0; i < regles.length; i++) {
      var g = regles[i];
      var okCat = g.si_categorie === "*" || g.si_categorie === r.categorie;
      var okConf = g.si_confiance === "*" || g.si_confiance === r.confiance;
      if (okCat && okConf) return g.niveau;
    }
    return "orange";
  }

  function titreVerdict(niveau, r) {
    var n = textes.niveaux[niveau];
    var v = { categorie_nom: nomCategorie(r.categorie) };
    if (niveau === "rouge") return remplir(r.confiance === "haute" ? n.titre_haute : n.titre_moyenne, v);
    if (niveau === "orange") return remplir(r.categorie === "aucune" ? n.titre_aucune : n.titre, v);
    return n.titre;
  }

  // Renvoie { niveau, tete, corps[] } : la tête est la ligne colorée, le corps le reste.
  function construireVerdict(r) {
    var niveau = choisirNiveau(r);
    var indices = (r.indices || []).slice(0, textes.verdict.nombre_max_indices);
    var limite = textes.verdict.limite;

    // Incertitude assumée : pas d'indices, ou « aucune » sans confiance haute.
    if (niveau === "orange" && (r.categorie === "aucune" || indices.length === 0)) {
      var blocs = remplir(textes.incertain.texte, { limite: limite }).split("\n\n");
      return { niveau: niveau, tete: blocs[0], corps: blocs.slice(1), limite: limite };
    }

    var valeurs = {
      emoji: textes.niveaux[niveau].emoji,
      titre: titreVerdict(niveau, r),
      indices: indices.join(textes.verdict.separateur_indices),
      question_a_poser: r.question_a_poser || "",
      action: r.action || (niveau === "vert" ? textes.verdict.vert_action : "")
    };
    var cles = [null, "indices", "question_a_poser", "action"];
    var lignes = [];
    textes.verdict.lignes.forEach(function (g, i) {
      if (cles[i] && !valeurs[cles[i]]) return; // ligne sans contenu : on la saute
      lignes.push(remplir(g, valeurs));
    });
    lignes.push(limite);
    return { niveau: niveau, tete: lignes[0], corps: lignes.slice(1), limite: limite };
  }

  function htmlVerdict(r) {
    var v = construireVerdict(r);
    var html = '<div class="verdict-tete">' + formater(v.tete) + "</div><div class=\"verdict-corps\">";
    if (r.mode_degrade) html += '<p class="degrade">' + formater(textes.messages.mode_degrade) + "</p>";
    v.corps.forEach(function (ligne) {
      html += "<p" + (ligne === v.limite ? ' class="limite"' : "") + ">" + formater(ligne) + "</p>";
    });
    html += "</div>";
    if (r.categorie) {
      html += '<button type="button" class="bouton-audio">🔊 ' + echapper(textes.boutons.ecouter_fongbe.titre) + "</button>" +
        '<p class="note-audio" hidden></p>';
    }
    return { niveau: v.niveau, html: html };
  }

  function brancherAudio(bulle, categorie) {
    var bouton = bulle.querySelector(".bouton-audio");
    if (!bouton) return;
    var note = bulle.querySelector(".note-audio");
    function indisponible() {
      note.textContent = textes.fongbe.indisponible;
      note.hidden = false;
    }
    bouton.addEventListener("click", function () {
      var audio = new Audio(CONFIG.audio + "/" + encodeURIComponent(categorie) + ".ogg");
      audio.addEventListener("error", indisponible);
      audio.play().catch(indisponible);
    });
  }

  // ---------- Appel au vérificateur ----------

  function analyser(texte) {
    if (CONFIG.maquette) {
      var r = MAQUETTE[exempleChoisi] || MAQUETTE._autre;
      return new Promise(function (ok) { setTimeout(function () { ok(r); }, 900); });
    }
    var ctrl = new AbortController();
    var minuteur = setTimeout(function () { ctrl.abort(); }, CONFIG.delaiMs);
    return fetch(CONFIG.api, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ texte: texte }),
      signal: ctrl.signal
    }).then(function (rep) {
      clearTimeout(minuteur);
      if (rep.status === 429) throw new Error("trop_de_requetes");
      if (!rep.ok) throw new Error("http_" + rep.status);
      return rep.json();
    }, function (e) { clearTimeout(minuteur); throw e; });
  }

  function verrouiller(oui) {
    enCours = oui;
    el.bouton.disabled = oui;
    Array.prototype.forEach.call(el.exemples.children, function (b) { b.disabled = oui; });
  }

  function envoyer(texte) {
    texte = texte.trim();
    if (enCours) return;
    if (!texte) {
      bulleBot("<p>" + formater(textes.messages.message_vide) + "</p>");
      el.texte.focus();
      return;
    }

    var attente = CONFIG.pauseEntreRequetesMs - (Date.now() - derniereRequete);
    if (attente > 0) {
      bulleBot("<p>Patiente " + Math.ceil(attente / 1000) + " seconde(s) avant une nouvelle vérification.</p>");
      return;
    }
    derniereRequete = Date.now();

    ajouterBulle("moi", '<p class="citation">' + echapper(texte) + "</p>");
    el.texte.value = "";
    ajusterHauteur();
    verrouiller(true);

    var attenteBulle = bulleBot('<span class="points" role="img" aria-label="' +
      echapper(textes.messages.analyse_en_cours.replace(/^\W+/, "")) + '"><span></span><span></span><span></span></span>');

    analyser(texte)
      .then(function (r) {
        var v = htmlVerdict(r);
        attenteBulle.remove();
        var b = bulleBot(v.html, "verdict " + v.niveau);
        brancherAudio(b, r.categorie);
      })
      .catch(function (e) {
        attenteBulle.remove();
        var message = e && e.message === "trop_de_requetes"
          ? "Beaucoup de personnes utilisent le vérificateur en ce moment. Réessaie dans une minute."
          : textes.messages.erreur;
        bulleBot("<p>" + formater(message) + "</p>");
      })
      .then(function () {
        verrouiller(false);
        exempleChoisi = null;
      });
  }

  // ---------- Saisie ----------

  function ajusterHauteur() {
    el.texte.style.height = "auto";
    el.texte.style.height = Math.min(el.texte.scrollHeight, 152) + "px";
  }

  function brancherSaisie() {
    el.form.addEventListener("submit", function (evt) {
      evt.preventDefault();
      envoyer(el.texte.value);
    });
    el.texte.addEventListener("input", function () {
      exempleChoisi = null; // texte modifié : ce n'est plus l'exemple
      ajusterHauteur();
    });
    // Entrée garde son rôle (un message collé a souvent plusieurs lignes) ; Ctrl/Cmd + Entrée envoie.
    el.texte.addEventListener("keydown", function (evt) {
      if (evt.key === "Enter" && (evt.ctrlKey || evt.metaKey)) {
        evt.preventDefault();
        envoyer(el.texte.value);
      }
    });

    EXEMPLES.forEach(function (ex) {
      var b = document.createElement("button");
      b.type = "button";
      b.className = "suggestion";
      b.textContent = ex.libelle;
      b.addEventListener("click", function () {
        exempleChoisi = ex.id;
        envoyer(ex.texte);
      });
      el.exemples.appendChild(b);
    });

    el.boutonInfo.addEventListener("click", function () {
      if (typeof el.feuille.showModal === "function") el.feuille.showModal();
    });
    // Toucher le fond sombre ferme la feuille.
    el.feuille.addEventListener("click", function (evt) {
      if (evt.target === el.feuille) el.feuille.close();
    });
  }

  // ---------- Arnaques de la semaine (lecture seule, agrégé) ----------

  function bulleCommunes(donnees) {
    var lignes = donnees.communes.map(function (c) {
      var types = Object.keys(c.signalements).map(function (k) { return [k, c.signalements[k]]; })
        .sort(function (a, b) { return b[1] - a[1]; });
      var total = types.reduce(function (s, t) { return s + t[1]; }, 0);
      return { commune: c.commune, total: total, principal: types[0][0] };
    }).sort(function (a, b) { return b.total - a.total; }).slice(0, CONFIG.communesAffichees);

    var html = "<p>⚠️ <strong>Cette semaine, des arnaques circulent ici :</strong></p>" +
      '<ul class="communes">' + lignes.map(function (l) {
        return '<li class="commune"><span class="commune-nom">' + echapper(l.commune) + "</span>" +
          '<span class="commune-total">' + l.total + "</span>" +
          '<span class="commune-type">surtout : ' + echapper(nomCategorie(l.principal)) + "</span></li>";
      }).join("") + "</ul>" +
      '<p><span class="etiquette">Chiffres inventés</span> pour la démo.</p>';
    ajouterBulle("bot", html);
  }

  // ---------- Démarrage ----------

  function charger(url) {
    return fetch(url).then(function (r) {
      if (!r.ok) throw new Error(url + " : " + r.status);
      return r.json();
    });
  }

  if (CONFIG.maquette) el.bandeau.hidden = false;
  verrouiller(true);
  ajouterBulle("bot", "<p>" + formater(ACCUEIL) + "</p>");

  charger(CONFIG.textes).then(function (t) {
    textes = t;
    brancherSaisie();
    verrouiller(false);
    return charger(CONFIG.alertes).then(bulleCommunes).catch(function (e) {
      console.error("[VigiBénin]", e); // la liste des communes est secondaire : on n'affiche rien
    });
  }).catch(function (e) {
    console.error("[VigiBénin]", e);
    ajouterBulle("bot", "<p>La page n'a pas pu se charger. Recharge-la dans quelques minutes.</p>");
  });
})();
