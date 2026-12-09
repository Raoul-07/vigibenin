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
 * Autres routes utilisées :
 *   POST /api/signaler  { "categorie": "...", "commune": "..." }   signalement anonyme
 *   GET  /api/alertes?commune=...                                  ce qui circule dans une commune
 *   GET  /api/sante                                                voyants d'état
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
    alertes: "/api/signalements",       // vrais signalements agrégés par commune (#13, #35)
    alertesDemo: "donnees-demo.json",   // exemple aux chiffres inventés, seulement avec ?maquette=1
    signaler: "/api/signaler",
    alertesCommune: "/api/alertes",
    sante: "/api/sante",
    rafraichirMs: 60000,                // la carte se met à jour seule, quand la page est visible
    communes: "donnees/communes.json",  // tracés geoBoundaries (domaine public)
    // Fonds NASA Blue Marble (domaine public), calés sur le cadre de communes.json (voir web/README.md)
    satellite: "images/benin-satellite.jpg",
    voisins: { href: "images/benin-voisins.jpg", x: -60, y: -30, l: 420, h: 700 },
    cadre: "-40 -22 380 662",           // le Bénin et un peu de ses voisins, sur la carte principale
    audio: "/audio",                    // fichiers {categorie}.ogg (#17)
    delaiMs: 15000,
    pauseEntreRequetesMs: 2000,
    reperes: 4,                         // communes nommées sur la carte
    // Zoom sur le sud : la côte concentre la population et les signalements.
    zoneSud: { x: 74, y: 528, l: 134, h: 86 },
    // ?maquette=1 : réponses fictives pour développer la page sans back.
    maquette: params.get("maquette") === "1"
  };

  // Accueil propre au web : sur WhatsApp on « transfère », ici on « colle ».
  var ACCUEIL = "👋 Bonjour, je suis *VigiBénin*.\nColle ici un message qui te semble louche : je te dis si c'est une arnaque, et quelle question poser pour la démasquer.";

  // Pictogramme par catégorie (symboles définis dans index.html).
  var ICONES = {
    tout: "i-tout",
    faux_agent_momo: "i-tel",
    erreur_transfert: "i-echange",
    fausse_offre: "i-diplome",
    faux_gain: "i-cadeau",
    investissement_miracle: "i-courbe",
    usurpation_proche: "i-proche"
  };

  // Exemples synthétiques. Numéros et liens volontairement factices (.example).
  var EXEMPLES = [
    {
      id: "momo", icone: "i-tel",
      libelle: "Faux service client",
      texte: "Bonjour, ici le service client Mobile Money. Votre compte sera bloqué aujourd'hui suite à une mise à jour. Pour le garder actif, envoyez-nous votre code secret par retour de message. Urgent."
    },
    {
      id: "transfert", icone: "i-echange",
      libelle: "Erreur de transfert",
      texte: "Bonsoir maman, j'ai envoyé 25 000 F sur ton numéro par erreur, c'était pour payer l'hôpital de mon fils. Stp renvoie-moi ça vite sur ce numéro, Dieu te bénisse."
    },
    {
      id: "normal", icone: "i-loupe",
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

  // Échelle de la carte : nombre de signalements -> couleur (du calme au danger).
  var PALIERS = [
    { min: 10, couleur: "#c0322a", libelle: "10 et +" },
    { min: 6,  couleur: "#e0791c", libelle: "6 à 9" },
    { min: 3,  couleur: "#f7cf3c", libelle: "3 à 5" },
    { min: 1,  couleur: "#a8d8bc", libelle: "1 à 2" },
    { min: 0,  couleur: "#dfe7e2", libelle: "aucun", legende: "#4d6b38" }
  ];

  var el = {
    bandeau: document.getElementById("bandeau-maquette"),
    form: document.getElementById("form-verif"),
    texte: document.getElementById("texte"),
    bouton: document.getElementById("bouton-verif"),
    exemples: document.getElementById("liste-exemples"),
    mur: document.getElementById("mur"),
    fil: document.getElementById("fil"),
    filtres: document.getElementById("filtres"),
    carte: document.getElementById("carte-benin"),
    encart: document.getElementById("carte-encart"),
    carteInfo: document.getElementById("carte-info"),
    carteSource: document.getElementById("carte-source"),
    legende: document.getElementById("legende"),
    statutBot: document.getElementById("statut-bot"),
    etatService: document.getElementById("etat-service"),
    listeCommunes: document.getElementById("liste-communes"),
    signaler: document.getElementById("signaler"),
    signalerTypes: document.getElementById("signaler-types"),
    signalerCommune: document.getElementById("signaler-commune"),
    signalerEnvoyer: document.getElementById("signaler-envoyer"),
    signalerRetour: document.getElementById("signaler-retour"),
    formCommune: document.getElementById("form-commune"),
    communeCherchee: document.getElementById("commune-cherchee"),
    resultatCommune: document.getElementById("resultat-commune")
  };

  var SVG_NS = "http://www.w3.org/2000/svg";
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
    return (textes && textes.categories && textes.categories[id]) || id;
  }

  function icone(id, taille) {
    return '<svg width="' + taille + '" height="' + taille + '" aria-hidden="true"><use href="#' + id + '"/></svg>';
  }

  function charger(url) {
    return fetch(url).then(function (r) {
      if (!r.ok) throw new Error(url + " : " + r.status);
      return r.json();
    });
  }

  function envoyerJson(url, corps) {
    return fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(corps)
    }).then(function (r) {
      if (r.status === 429) throw new Error("trop_de_requetes");
      if (!r.ok) throw new Error("http_" + r.status);
      return r.json();
    });
  }

  // ---------- Communes (les 77, mêmes identifiants que le back) ----------

  // Façons courantes d'écrire une commune (copie courte de backend/communes.py).
  var ALIAS = { calavi: "abomey-calavi", godomey: "abomey-calavi", seme: "seme-kpodji", porto: "porto-novo",
    pn: "porto-novo", dassa: "dassa-zoume", cotonu: "cotonou", ndali: "n-dali" };
  var indexCommunes = {};
  var promesseCommunes = null;

  function cle(t) {
    return String(t).toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "")
      .replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "");
  }

  function chargerCommunes() {
    if (!promesseCommunes) {
      promesseCommunes = charger(CONFIG.communes).then(function (geo) {
        var tri = geo.communes.slice().sort(function (a, b) { return a.nom.localeCompare(b.nom, "fr"); });
        el.listeCommunes.innerHTML = tri.map(function (c) {
          return '<option value="' + echapper(c.nom) + '"></option>';
        }).join("");
        geo.communes.forEach(function (c) { indexCommunes[cle(c.nom)] = c; indexCommunes[c.id] = c; });
        Object.keys(ALIAS).forEach(function (a) { if (indexCommunes[ALIAS[a]]) indexCommunes[a] = indexCommunes[ALIAS[a]]; });
        return geo;
      });
    }
    return promesseCommunes;
  }

  function trouverCommune(texte) {
    return indexCommunes[cle(texte || "")] || null;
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
    var haut = bulle.offsetTop - el.fil.offsetTop - 12;
    var bas = el.mur.scrollHeight - el.mur.clientHeight;
    el.mur.scrollTo({ top: Math.max(0, Math.min(haut, bas)), behavior: mouvementReduit ? "auto" : "smooth" });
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

  // Renvoie { niveau, tete, corps[], limite } : la tête est la ligne colorée, le corps le reste.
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
    var html = '<div class="verdict-tete">' + formater(v.tete) + '</div><div class="verdict-corps">';
    if (r.mode_degrade) html += '<p class="degrade">' + formater(textes.messages.mode_degrade) + "</p>";
    v.corps.forEach(function (ligne) {
      html += "<p" + (ligne === v.limite ? ' class="limite"' : "") + ">" + formater(ligne) + "</p>";
    });
    html += "</div>";
    if (r.categorie) {
      html += '<button type="button" class="bouton-audio" hidden>🔊 ' + echapper(textes.boutons.ecouter_fongbe.titre) + "</button>" +
        '<p class="note-audio" hidden></p>';
    }
    if (r.categorie && r.categorie !== "aucune" && v.niveau !== "vert") {
      html += '<button type="button" class="bouton-signaler">🚩 ' + echapper(textes.boutons.signaler.titre) + "</button>";
    }
    return { niveau: v.niveau, html: html };
  }

  // On ne propose l'audio en fongbé que s'il existe vraiment sur le serveur (#17).
  var audiosConnus = {};
  function audioDisponible(categorie) {
    if (!(categorie in audiosConnus)) {
      audiosConnus[categorie] = fetch(CONFIG.audio + "/" + encodeURIComponent(categorie) + ".ogg", { method: "HEAD" })
        .then(function (r) { return r.ok; }, function () { return false; });
    }
    return audiosConnus[categorie];
  }

  function brancherAudio(bulle, categorie) {
    var bouton = bulle.querySelector(".bouton-audio");
    if (!bouton) return;
    audioDisponible(categorie).then(function (ok) { bouton.hidden = !ok; });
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
        brancherSignalement(b, r.categorie);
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

  // ---------- Signaler depuis la conversation (comme le bouton du bot) ----------

  function brancherSignalement(bulle, categorie) {
    var bouton = bulle.querySelector(".bouton-signaler");
    if (!bouton) return;
    bouton.addEventListener("click", function () {
      bouton.disabled = true;
      var question = textes.signalement.choisir_commune;
      var idChamp = "commune-" + Date.now();
      var b = bulleBot('<p>' + formater(question) + '</p>' +
        '<form novalidate><label class="visuellement-cache" for="' + idChamp + '">Ta commune</label>' +
        '<input id="' + idChamp + '" class="saisie-commune" list="liste-communes" autocomplete="off" placeholder="Ta commune" required>' +
        '<button type="submit">Envoyer</button></form>', "bulle-commune");
      var form = b.querySelector("form");
      var champ = b.querySelector("input");
      champ.focus({ preventScroll: true });
      form.addEventListener("submit", function (evt) {
        evt.preventDefault();
        var commune = trouverCommune(champ.value);
        if (!commune) {
          champ.setAttribute("aria-invalid", "true");
          bulleBot("<p>" + formater(textes.signalement.autre_commune) + "</p>");
          return;
        }
        champ.removeAttribute("aria-invalid");
        Array.prototype.forEach.call(form.elements, function (x) { x.disabled = true; });
        enregistrerSignalement(categorie, commune.id).then(function (rep) {
          bulleBot("<p>" + formater(messageSignalement(rep)) + "</p>");
        }, function (e) {
          Array.prototype.forEach.call(form.elements, function (x) { x.disabled = false; });
          bulleBot("<p>" + formater(erreurSignalement(e)) + "</p>");
        });
      });
    });
  }

  function enregistrerSignalement(categorie, commune) {
    var envoi = CONFIG.maquette
      ? Promise.resolve({ ok: true, deja_signale: false, categorie_nom: nomCategorie(categorie),
          commune_nom: (indexCommunes[commune] || {}).nom || commune })
      : envoyerJson(CONFIG.signaler, { categorie: categorie, commune: commune });
    return envoi.then(function (rep) {
      if (!rep.deja_signale) rafraichirCarte(commune);
      return rep;
    });
  }

  function messageSignalement(rep) {
    if (rep.deja_signale) return textes.signalement.deja_signale;
    return remplir(textes.signalement.merci, { categorie_nom: rep.categorie_nom, commune: rep.commune_nom });
  }

  function erreurSignalement(e) {
    if (e && e.message === "trop_de_requetes") return "Trop de signalements d'un coup. Réessaie dans une minute.";
    if (e && e.message === "http_503") return "Les signalements sont fermés pour le moment. Réessaie plus tard.";
    return "Le signalement n'est pas parti. Vérifie ta connexion et réessaie.";
  }

  // ---------- Section « Signaler une arnaque » ----------

  function brancherSectionSignaler() {
    var choisi = null;
    Object.keys(textes.categories).filter(function (k) { return k !== "aucune"; }).forEach(function (id) {
      var b = document.createElement("button");
      b.type = "button";
      b.className = "choix-type";
      b.setAttribute("aria-pressed", "false");
      b.textContent = nomCategorie(id).replace(/^./, function (c) { return c.toUpperCase(); });
      b.addEventListener("click", function () {
        Array.prototype.forEach.call(el.signalerTypes.children, function (x) { x.setAttribute("aria-pressed", "false"); });
        b.setAttribute("aria-pressed", "true");
        choisi = id;
      });
      el.signalerTypes.appendChild(b);
    });

    function retour(texte, classe) {
      el.signalerRetour.className = "retour " + classe;
      el.signalerRetour.innerHTML = formater(texte);
    }

    el.signaler.addEventListener("submit", function (evt) {
      evt.preventDefault();
      if (!choisi) return retour("Choisis d'abord le type d'arnaque.", "erreur");
      var commune = trouverCommune(el.signalerCommune.value);
      if (!commune) {
        el.signalerCommune.setAttribute("aria-invalid", "true");
        el.signalerCommune.focus();
        return retour("Commune introuvable : choisis-la dans la liste.", "erreur");
      }
      el.signalerCommune.removeAttribute("aria-invalid");
      el.signalerEnvoyer.disabled = true;
      enregistrerSignalement(choisi, commune.id).then(function (rep) {
        retour(messageSignalement(rep), "ok");
        afficherCommune(commune.id);
      }, function (e) {
        retour(erreurSignalement(e), "erreur");
      }).then(function () { el.signalerEnvoyer.disabled = false; });
    });
  }

  // ---------- Section « Ce qui circule dans ta commune » ----------

  function brancherSectionCommune() {
    el.formCommune.addEventListener("submit", function (evt) {
      evt.preventDefault();
      var commune = trouverCommune(el.communeCherchee.value);
      if (!commune) {
        el.communeCherchee.setAttribute("aria-invalid", "true");
        el.resultatCommune.innerHTML = '<p class="panneau-texte">Commune introuvable : choisis-la dans la liste.</p>';
        return;
      }
      el.communeCherchee.removeAttribute("aria-invalid");
      afficherCommune(commune.id);
    });
  }

  function afficherCommune(id) {
    var c = indexCommunes[id];
    if (!c) return;
    el.communeCherchee.value = c.nom;
    if (CONFIG.maquette) {
      el.resultatCommune.innerHTML = '<p class="panneau-texte">Mode maquette : pas de données en direct.</p>';
      return;
    }
    el.resultatCommune.innerHTML = '<p class="panneau-texte">Chargement…</p>';
    charger(CONFIG.alertesCommune + "?commune=" + encodeURIComponent(id)).then(function (d) {
      var html = "<h3>" + echapper(d.nom) + "</h3>";
      if (d.alertes.length) {
        d.alertes.forEach(function (a) {
          html += '<div class="alerte-commune"><p><strong>⚠️ Alerte : ' + echapper(a.nom) + "</strong><br>" +
            a.signalements + " signalements ces dernières " + d.fenetre_h + " h.</p>" +
            (a.question_a_poser ? '<p class="question">Si on te contacte, demande : <em>« ' + echapper(a.question_a_poser) + " »</em></p>" : "") +
            "</div>";
        });
      } else {
        html += '<p class="calme-commune">Aucune alerte en ce moment. Une alerte s\'affiche dès que ' + d.seuil +
          " personnes signalent la même arnaque en " + d.fenetre_h + " h.</p>";
      }
      var cles = Object.keys(d.semaine).sort(function (a, b) { return d.semaine[b] - d.semaine[a]; });
      if (cles.length) {
        html += "<p>Ces 7 derniers jours :</p><ul class=\"semaine-commune\">" + cles.map(function (k) {
          return "<li><span>" + echapper(nomCategorie(k)) + "</span><b>" + d.semaine[k] + "</b></li>";
        }).join("") + "</ul>";
      } else {
        html += "<p>Aucun signalement ces 7 derniers jours.</p>";
      }
      html += '<p><button type="button" class="bouton-lien" data-voir-carte>Voir sur la carte</button></p>';
      el.resultatCommune.innerHTML = html;
      el.resultatCommune.querySelector("[data-voir-carte]").addEventListener("click", function () {
        if (carte.parId[id]) choisirCommune(id);
        document.getElementById("carte").scrollIntoView({ behavior: mouvementReduit ? "auto" : "smooth" });
      });
    }, function (e) {
      el.resultatCommune.innerHTML = '<p class="panneau-texte">' + (e && /503/.test(e.message)
        ? "Les signalements ne sont pas disponibles pour le moment."
        : "Impossible de charger ta commune. Vérifie ta connexion et réessaie.") + "</p>";
    });
  }

  // ---------- Voyants d'état ----------

  function voyant(noeud, etat, texte) {
    if (!noeud) return;
    noeud.classList.remove("etat-ok", "etat-degrade", "etat-panne");
    noeud.classList.add("etat-" + etat);
    noeud.lastElementChild.textContent = texte;
  }

  function verifierSante() {
    if (CONFIG.maquette) { voyant(el.etatService, "degrade", "Mode maquette : rien n'est envoyé au serveur"); return; }
    charger(CONFIG.sante).then(function (s) {
      voyant(el.statutBot, s.ia ? "ok" : "degrade", s.ia ? "en ligne" : "en ligne · mode simple, sans IA");
      if (s.ia && s.signalements) voyant(el.etatService, "ok", "Tous les services fonctionnent");
      else if (!s.signalements) voyant(el.etatService, "degrade", "Vérification en ligne · signalements fermés pour le moment");
      else voyant(el.etatService, "degrade", "En ligne · vérification en mode simple (sans IA)");
    }, function () {
      voyant(el.statutBot, "panne", "hors ligne");
      voyant(el.etatService, "panne", "Service injoignable pour le moment");
    });
  }

  function ajusterHauteur() {
    el.texte.style.height = "auto";
    el.texte.style.height = Math.min(el.texte.scrollHeight, 144) + "px";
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
      b.className = "tuile";
      b.innerHTML = '<span class="tuile-icone">' + icone(ex.icone, 20) + "</span>" + echapper(ex.libelle);
      b.addEventListener("click", function () {
        exempleChoisi = ex.id;
        envoyer(ex.texte);
      });
      el.exemples.appendChild(b);
    });
  }

  // ---------- Carte des arnaques (lecture seule, agrégée) ----------

  // sources : { vrais, demo } ; vrais = réponse de /api/signalements, ou null si elle a échoué.
  var carte = { communes: [], parId: {}, signalements: {}, filtre: "tout", choisie: null,
    sources: {}, source: "demo", periode: 7 };

  function periode() {
    return carte.periode === 7 ? "cette semaine" : "ces " + carte.periode + " derniers jours";
  }

  function compter(id, filtre) {
    var s = carte.signalements[id];
    if (!s) return 0;
    if (filtre !== "tout") return +s[filtre] || 0;
    return Object.keys(s).reduce(function (t, k) { return t + (+s[k] || 0); }, 0);
  }

  function palier(n) {
    for (var i = 0; i < PALIERS.length; i++) if (n >= PALIERS[i].min) return PALIERS[i];
    return PALIERS[PALIERS.length - 1];
  }

  function principale(id) {
    var s = carte.signalements[id] || {};
    var cles = Object.keys(s).sort(function (a, b) { return s[b] - s[a]; });
    return cles[0];
  }

  function decrire(id) {
    var c = carte.parId[id];
    var n = compter(id, carte.filtre);
    var html = "<strong>" + echapper(c.nom) + "</strong><br>";
    if (!n) {
      html += (carte.filtre === "tout" ? "Aucun signalement " : "Aucun signalement de ce type ") + periode() + ".";
    } else {
      html += n + " signalement" + (n > 1 ? "s" : "") + " " + periode();
      if (carte.filtre === "tout") html += ", surtout : " + echapper(nomCategorie(principale(id)));
      html += ".";
    }
    el.carteInfo.innerHTML = html;
  }

  function choisirCommune(id) {
    if (carte.choisie) carte.parId[carte.choisie].traces.forEach(function (t) { t.classList.remove("choisie"); });
    carte.choisie = id;
    carte.parId[id].traces.forEach(function (t) { t.classList.add("choisie"); });
    decrire(id);
  }

  function svgEl(nom, attrs) {
    var n = document.createElementNS(SVG_NS, nom);
    Object.keys(attrs || {}).forEach(function (k) { n.setAttribute(k, attrs[k]); });
    return n;
  }

  function dansEncart(c) {
    var z = CONFIG.zoneSud;
    return c.cx >= z.x && c.cx <= z.x + z.l && c.cy >= z.y && c.cy <= z.y + z.h;
  }

  function tracerCommunes(parent, c) {
    var p = svgEl("path", { d: c.d, "class": "commune-trace" });
    p.addEventListener("click", function () { choisirCommune(c.id); });
    p.addEventListener("mouseenter", function () { decrire(c.id); });
    p.addEventListener("focus", function () { choisirCommune(c.id); });
    p.addEventListener("keydown", function (evt) {
      if (evt.key === "Enter" || evt.key === " ") { evt.preventDefault(); choisirCommune(c.id); }
    });
    parent.appendChild(p);
    return p;
  }

  // Fond de carte : les voisins pâlis, puis le Bénin en image satellite, découpé sur ses frontières.
  function poserFond(svg, geo, id, avecNoms) {
    var vb = geo.viewBox.split(" ").map(Number);
    var silhouette = geo.communes.map(function (c) { return c.d; }).join("");
    var defs = svgEl("defs");
    var clip = svgEl("clipPath", { id: id });
    clip.appendChild(svgEl("path", { d: silhouette }));
    defs.appendChild(clip);
    svg.appendChild(defs);
    var v = CONFIG.voisins;
    svg.appendChild(svgEl("rect", { x: v.x, y: v.y, width: v.l, height: v.h, "class": "fond-uni" }));
    svg.appendChild(svgEl("image", { href: v.href, x: v.x, y: v.y, width: v.l, height: v.h, preserveAspectRatio: "none" }));
    if (avecNoms) {
      var noms = svgEl("g", { "class": "pays", "aria-hidden": "true" });
      [["Burkina Faso", -32, 52], ["Niger", 228, 14], ["Togo", -32, 430], ["Nigeria", 222, 455]].forEach(function (n) {
        var t = svgEl("text", { x: n[1], y: n[2] });
        t.textContent = n[0];
        noms.appendChild(t);
      });
      var mer = svgEl("text", { x: 214, y: 634, "class": "mer" });
      mer.textContent = "Golfe de Guinée";
      noms.appendChild(mer);
      svg.appendChild(noms);
    }
    svg.appendChild(svgEl("path", { d: silhouette, "class": "benin-ombre" }));
    svg.appendChild(svgEl("path", { d: silhouette, "class": "benin-sol" }));
    svg.appendChild(svgEl("image", { href: CONFIG.satellite, x: vb[0], y: vb[1], width: vb[2], height: vb[3],
      preserveAspectRatio: "none", "clip-path": "url(#" + id + ")" }));
  }

  function dessinerCarte(geo) {
    var z = CONFIG.zoneSud;
    var svg = svgEl("svg", { viewBox: CONFIG.cadre, "class": "carte-principale" });
    poserFond(svg, geo, "decoupe-benin", true);
    var groupe = svgEl("g");
    var reperes = svgEl("g");
    svg.appendChild(groupe);
    // Cadre pointillé : la zone agrandie à côté.
    svg.appendChild(svgEl("rect", { x: z.x, y: z.y, width: z.l, height: z.h, "class": "zone-zoom" }));
    svg.appendChild(reperes);

    var svgSud = svgEl("svg", { viewBox: [z.x, z.y, z.l, z.h].join(" "), "class": "encart" });
    poserFond(svgSud, geo, "decoupe-benin-sud", false);
    var merSud = svgEl("text", { x: z.x + z.l / 2, y: z.y + z.h - 4, "class": "mer mer-encart", "text-anchor": "middle", "aria-hidden": "true" });
    merSud.textContent = "Golfe de Guinée";
    svgSud.appendChild(merSud);
    var groupeSud = svgEl("g");
    var reperesSud = svgEl("g", { "class": "reperes-encart" });
    svgSud.appendChild(groupeSud);
    svgSud.appendChild(reperesSud);

    geo.communes.forEach(function (c) {
      c.traces = [tracerCommunes(groupe, c)];
      if (c.cy > z.y - 25) c.traces.push(tracerCommunes(groupeSud, c));
      carte.parId[c.id] = c;
    });
    [svg, svgSud].forEach(function (s) {
      s.addEventListener("mouseleave", function () { if (carte.choisie) decrire(carte.choisie); });
    });

    carte.communes = geo.communes;
    carte.reperes = reperes;
    carte.reperesEncart = reperesSud;
    el.carte.innerHTML = "";
    el.carte.appendChild(svg);
    el.encart.innerHTML = "";
    el.encart.appendChild(svgSud);

    el.legende.innerHTML = PALIERS.slice().reverse().map(function (p) {
      return '<span><i style="background:' + (p.legende || p.couleur) + '"></i>' + p.libelle + "</span>";
    }).join("");
  }

  // Étiquette à droite du point, sauf dans la moitié est (on la met à gauche pour ne pas sortir du cadre).
  // Les étiquettes d'un même côté trop proches sont décalées vers le bas.
  function poserRepere(groupe, c, placees, taille, milieu) {
    var r = taille * 0.42, ecart = taille * 1.15;
    var droite = c.cx < milieu;
    var ty = c.cy + taille * 0.37;
    placees.forEach(function (p) { if (p.droite === droite && Math.abs(p.y - ty) < ecart) ty = p.y + ecart; });
    placees.push({ y: ty, droite: droite });
    var g = svgEl("g", { "class": "repere" });
    g.appendChild(svgEl("circle", { cx: c.cx, cy: c.cy, r: r }));
    var t = svgEl("text", {
      x: droite ? c.cx + r + 2 : c.cx - r - 2, y: ty,
      "text-anchor": droite ? "start" : "end", "font-size": taille
    });
    t.textContent = c.nom;
    g.appendChild(t);
    groupe.appendChild(g);
  }

  function colorerCarte() {
    var classement = [];
    carte.communes.forEach(function (c) {
      var n = compter(c.id, carte.filtre);
      c.traces.forEach(function (t) {
        t.setAttribute("fill", palier(n).couleur);
        // Sans signalement : on voit le satellite. Avec : la couleur du palier, un peu transparente.
        t.setAttribute("fill-opacity", n > 0 ? "0.82" : "0");
        // Seules les communes avec des signalements sont focalisables : pas 77 arrêts au clavier.
        t.classList.toggle("active", n > 0);
        if (n > 0) {
          t.setAttribute("role", "button");
          t.setAttribute("aria-label", c.nom + " : " + n + " signalement" + (n > 1 ? "s" : ""));
        } else {
          t.removeAttribute("role");
          t.removeAttribute("aria-label");
        }
        t.removeAttribute("tabindex");
      });
      // Une seule cible clavier par commune : celle de l'encart si elle existe (plus grande).
      if (n > 0) c.traces[c.traces.length - 1].setAttribute("tabindex", "0");
      if (n > 0) classement.push({ c: c, n: n });
    });

    // Repères nommés pour les communes les plus touchées, dans l'encart si elles y sont.
    classement.sort(function (a, b) { return b.n - a.n; });
    carte.reperes.innerHTML = "";
    carte.reperesEncart.innerHTML = "";
    var placees = [], placeesEncart = [];
    classement.slice(0, CONFIG.reperes).forEach(function (r) {
      var z = CONFIG.zoneSud;
      if (dansEncart(r.c)) poserRepere(carte.reperesEncart, r.c, placeesEncart, 5.2, z.x + z.l / 2);
      else poserRepere(carte.reperes, r.c, placees, 15, 200);
    });

    if (carte.choisie) choisirCommune(carte.choisie);
    else if (classement.length) choisirCommune(classement[0].c.id);
    else el.carteInfo.textContent = (carte.filtre === "tout" ? "Aucun signalement " : "Aucun signalement de ce type ") + periode() + ".";
  }

  function dessinerFiltres() {
    var ids = ["tout"].concat(Object.keys(textes.categories).filter(function (k) { return k !== "aucune"; }));
    ids.forEach(function (id) {
      var b = document.createElement("button");
      b.type = "button";
      b.className = "filtre";
      b.setAttribute("aria-pressed", id === "tout" ? "true" : "false");
      var libelle = id === "tout" ? "Toutes les arnaques" : nomCategorie(id);
      b.innerHTML = '<span class="tuile-icone">' + icone(ICONES[id] || "i-tout", 18) + "</span>" + echapper(libelle);
      b.addEventListener("click", function () {
        Array.prototype.forEach.call(el.filtres.children, function (x) { x.setAttribute("aria-pressed", "false"); });
        b.setAttribute("aria-pressed", "true");
        carte.filtre = id;
        colorerCarte();
      });
      el.filtres.appendChild(b);
    });
  }

  // Vrais signalements, même quand il n'y en a encore aucun. L'exemple aux chiffres inventés
  // n'apparaît qu'en mode maquette (?maquette=1), toujours étiqueté.
  function heure(d) {
    return d.toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" });
  }

  function afficherSource() {
    var source = CONFIG.maquette ? "demo" : "vrais";
    var d = carte.sources[source] || { communes: [] };
    carte.source = source;
    carte.periode = d.periode_jours || 7;
    carte.signalements = {};
    d.communes.forEach(function (c) { carte.signalements[c.id] = c.signalements || {}; });

    var html;
    if (source === "demo") {
      html = '<span class="etiquette">Chiffres inventés</span> Mode maquette : aucun vrai signalement n\'est affiché.';
    } else if (!carte.sources.vrais) {
      html = "Les signalements ne sont pas disponibles pour le moment. La carte se mettra à jour toute seule.";
    } else {
      var total = d.communes.reduce(function (t, c) {
        return t + Object.keys(c.signalements || {}).reduce(function (u, k) { return u + (+c.signalements[k] || 0); }, 0);
      }, 0);
      html = '<span class="en-direct"><span class="pastille-etat" aria-hidden="true"></span>En direct</span> ';
      if (!total) {
        html += "Aucun signalement " + periode() + " pour l'instant. " +
          '<a href="#signaler">Signale une arnaque</a> : elle apparaîtra ici.';
      } else {
        var nc = d.communes.length;
        html += total + " signalement" + (total > 1 ? "s" : "") + " dans " + nc + " commune" + (nc > 1 ? "s" : "") +
          " " + periode() + ", sans nom ni numéro. Mis à jour à " + heure(new Date()) + ".";
      }
    }
    el.carteSource.innerHTML = html;
  }

  function chargerSignalements() {
    if (CONFIG.maquette) {
      return charger(CONFIG.alertesDemo).then(function (d) { carte.sources = { demo: d }; });
    }
    return charger(CONFIG.alertes).then(function (d) {
      carte.sources = { vrais: d && Array.isArray(d.communes) ? d : null };
    }, function (e) {
      console.warn("[VigiBénin] signalements indisponibles :", e.message);
      carte.sources = { vrais: null };
    });
  }

  // Après un signalement, ou toutes les minutes : nouvelles couleurs, même commune choisie.
  function rafraichirCarte(communeAMontrer) {
    if (!carte.communes.length) return Promise.resolve();
    return chargerSignalements().then(function () {
      afficherSource();
      if (communeAMontrer && carte.parId[communeAMontrer]) carte.choisie = communeAMontrer;
      colorerCarte();
    });
  }

  function chargerCarte() {
    return Promise.all([chargerCommunes(), chargerSignalements()]).then(function (res) {
      afficherSource();
      dessinerCarte(res[0]);
      dessinerFiltres();
      colorerCarte();
      if (!CONFIG.maquette) {
        setInterval(function () { if (!document.hidden) rafraichirCarte(); }, CONFIG.rafraichirMs);
      }
    }).catch(function (e) {
      console.error("[VigiBénin]", e);
      el.carteInfo.textContent = "La carte n'a pas pu se charger. Recharge la page dans quelques minutes.";
    });
  }

  // ---------- Démarrage ----------

  if (CONFIG.maquette) el.bandeau.hidden = false;
  verrouiller(true);
  ajouterBulle("bot", "<p>" + formater(ACCUEIL) + "</p>");

  charger(CONFIG.textes).then(function (t) {
    textes = t;
    brancherSaisie();
    verrouiller(false);
    brancherSectionSignaler();
    brancherSectionCommune();
    verifierSante();
    return chargerCarte();
  }).catch(function (e) {
    console.error("[VigiBénin]", e);
    ajouterBulle("bot", "<p>Le vérificateur n'a pas pu se charger. Recharge la page dans quelques minutes.</p>");
  });
})();
