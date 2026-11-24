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
    pauseEntreRequetesMs: 3000,
    // ?maquette=1 : réponses fictives pour développer la page sans back.
    maquette: params.get("maquette") === "1"
  };

  // Exemples synthétiques. Numéros et liens volontairement factices (.example).
  var EXEMPLES = [
    {
      id: "momo",
      libelle: "Faux service client",
      texte: "Bonjour, ici le service client Mobile Money. Votre compte sera bloqué aujourd'hui suite à une mise à jour. Pour le garder actif, envoyez-nous votre code secret par retour de message. Urgent."
    },
    {
      id: "transfert",
      libelle: "« Erreur de transfert »",
      texte: "Bonsoir maman, j'ai envoyé 25 000 F sur ton numéro par erreur, c'était pour payer l'hôpital de mon fils. Stp renvoie-moi ça vite sur ce numéro, Dieu te bénisse."
    },
    {
      id: "normal",
      libelle: "Message normal",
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
    resultat: document.getElementById("resultat"),
    communes: document.getElementById("liste-communes")
  };

  var textes = null;
  var exempleChoisi = null;
  var derniereRequete = 0;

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

  function construireVerdict(r) {
    var niveau = choisirNiveau(r);
    var indices = (r.indices || []).slice(0, textes.verdict.nombre_max_indices);

    // Incertitude assumée : pas d'indices, ou « aucune » sans confiance haute.
    if (niveau === "orange" && (r.categorie === "aucune" || indices.length === 0)) {
      return { niveau: niveau, lignes: [remplir(textes.incertain.texte, { limite: textes.verdict.limite })] };
    }

    var action = r.action || (niveau === "vert" ? textes.verdict.vert_action : "");
    var valeurs = {
      emoji: textes.niveaux[niveau].emoji,
      titre: titreVerdict(niveau, r),
      indices: indices.join(textes.verdict.separateur_indices),
      question_a_poser: r.question_a_poser || "",
      action: action
    };
    var cles = [null, "indices", "question_a_poser", "action"];
    var lignes = [];
    textes.verdict.lignes.forEach(function (g, i) {
      if (cles[i] && !valeurs[cles[i]]) return; // ligne sans contenu : on la saute
      lignes.push(remplir(g, valeurs));
    });
    lignes.push(textes.verdict.limite);
    return { niveau: niveau, lignes: lignes };
  }

  // ---------- Affichage ----------

  function afficher(html, classe) {
    el.resultat.className = "resultat " + (classe || "");
    el.resultat.innerHTML = html;
    el.resultat.hidden = false;
  }

  function afficherVerdict(r) {
    var v = construireVerdict(r);
    var html = "";
    if (r.mode_degrade) html += '<p class="degrade">' + formater(textes.messages.mode_degrade) + "</p>";
    v.lignes.forEach(function (ligne, i) {
      var classe = i === 0 ? "titre-verdict" : (ligne === textes.verdict.limite ? "limite" : "");
      html += '<p class="' + classe + '">' + formater(ligne) + "</p>";
    });
    if (r.categorie) {
      html += '<div class="actions-verdict">' +
        '<button type="button" class="bouton-secondaire" id="bouton-audio">🔊 ' +
        echapper(textes.boutons.ecouter_fongbe.titre) + "</button></div>" +
        '<p class="note" id="note-audio" hidden></p>';
    }
    afficher(html, v.niveau);

    var b = document.getElementById("bouton-audio");
    if (b) b.addEventListener("click", function () { jouerAudio(r.categorie); });
  }

  function jouerAudio(categorie) {
    var note = document.getElementById("note-audio");
    var audio = new Audio(CONFIG.audio + "/" + encodeURIComponent(categorie) + ".ogg");
    audio.addEventListener("error", function () {
      note.textContent = textes.fongbe.indisponible;
      note.hidden = false;
    });
    audio.play().catch(function () {
      note.textContent = textes.fongbe.indisponible;
      note.hidden = false;
    });
  }

  function afficherErreur(message) {
    afficher("<p>" + formater(message) + "</p>", "erreur");
  }

  // ---------- Appel au vérificateur ----------

  function analyser(texte) {
    if (CONFIG.maquette) {
      var r = MAQUETTE[exempleChoisi] || MAQUETTE._autre;
      return new Promise(function (ok) { setTimeout(function () { ok(r); }, 600); });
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

  function surEnvoi(evt) {
    evt.preventDefault();
    var texte = el.texte.value.trim();
    if (!texte) { afficherErreur(textes.messages.message_vide); el.texte.focus(); return; }

    var attente = CONFIG.pauseEntreRequetesMs - (Date.now() - derniereRequete);
    if (attente > 0) {
      afficherErreur("Patiente " + Math.ceil(attente / 1000) + " seconde(s) avant une nouvelle vérification.");
      return;
    }
    derniereRequete = Date.now();

    el.bouton.disabled = true;
    afficher("<p>" + formater(textes.messages.analyse_en_cours) + "</p>", "");

    analyser(texte)
      .then(afficherVerdict)
      .catch(function (e) {
        if (e && e.message === "trop_de_requetes") {
          afficherErreur("Beaucoup de personnes utilisent le vérificateur en ce moment. Réessaie dans une minute.");
        } else {
          afficherErreur(textes.messages.erreur);
        }
      })
      .then(function () { el.bouton.disabled = false; });
  }

  // ---------- Exemples ----------

  function afficherExemples() {
    EXEMPLES.forEach(function (ex) {
      var b = document.createElement("button");
      b.type = "button";
      b.className = "exemple";
      b.textContent = ex.libelle;
      b.addEventListener("click", function () {
        el.texte.value = ex.texte;
        exempleChoisi = ex.id;
        el.texte.focus();
      });
      el.exemples.appendChild(b);
    });
    // Si l'utilisateur modifie le texte, ce n'est plus l'exemple.
    el.texte.addEventListener("input", function () { exempleChoisi = null; });
  }

  // ---------- Communes (lecture seule, agrégé) ----------

  function afficherCommunes(donnees) {
    var lignes = donnees.communes.map(function (c) {
      var types = Object.keys(c.signalements).map(function (k) { return [k, c.signalements[k]]; })
        .sort(function (a, b) { return b[1] - a[1]; });
      var total = types.reduce(function (s, t) { return s + t[1]; }, 0);
      return { commune: c.commune, total: total, types: types };
    }).sort(function (a, b) { return b.total - a.total; });

    var max = lignes.length ? lignes[0].total : 1;
    el.communes.innerHTML = lignes.map(function (l) {
      var detail = l.types.map(function (t) { return echapper(nomCategorie(t[0])) + " (" + t[1] + ")"; }).join(" · ");
      return '<li class="commune">' +
        '<div class="commune-ligne"><span>' + echapper(l.commune) + "</span><span>" + l.total +
        " signalement" + (l.total > 1 ? "s" : "") + "</span></div>" +
        '<div class="commune-barre" aria-hidden="true"><span style="width:' + Math.round(100 * l.total / max) + '%"></span></div>' +
        '<p class="commune-detail">' + detail + "</p></li>";
    }).join("");
  }

  // ---------- Démarrage ----------

  function charger(url) {
    return fetch(url).then(function (r) {
      if (!r.ok) throw new Error(url + " : " + r.status);
      return r.json();
    });
  }

  if (CONFIG.maquette) el.bandeau.hidden = false;
  el.bouton.disabled = true;
  afficherExemples();

  charger(CONFIG.textes).then(function (t) {
    textes = t;
    el.form.addEventListener("submit", surEnvoi);
    el.bouton.disabled = false;
    return charger(CONFIG.alertes).then(afficherCommunes);
  }).catch(function (e) {
    console.error("[VigiBénin]", e);
    el.communes.innerHTML = '<li class="commune">Impossible de charger les données pour le moment.</li>';
    if (!textes) afficher("<p>La page n'a pas pu se charger. Réessaie dans quelques minutes.</p>", "erreur");
  });
})();
