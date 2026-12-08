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
    alertes: "/api/signalements",       // vrais signalements agrégés par commune (#13, #35)
    alertesDemo: "donnees-demo.json",   // exemple aux chiffres inventés, si le back n'a encore rien
    communes: "donnees/communes.json",  // tracés geoBoundaries (domaine public)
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
    { min: 0,  couleur: "#dfe7e2", libelle: "aucun" }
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
    legende: document.getElementById("legende")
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

  function dessinerCarte(geo) {
    var z = CONFIG.zoneSud;
    var svg = svgEl("svg", { viewBox: geo.viewBox });
    var groupe = svgEl("g");
    var reperes = svgEl("g");
    svg.appendChild(groupe);
    // Cadre pointillé : la zone agrandie à côté.
    svg.appendChild(svgEl("rect", { x: z.x, y: z.y, width: z.l, height: z.h, "class": "zone-zoom" }));
    svg.appendChild(reperes);

    var svgSud = svgEl("svg", { viewBox: [z.x, z.y, z.l, z.h].join(" "), "class": "encart" });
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
      return '<span><i style="background:' + p.couleur + '"></i>' + p.libelle + "</span>";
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

  // Vrais signalements s'il y en a ; sinon l'exemple, toujours étiqueté « Chiffres inventés ».
  function nbVrais() {
    var v = carte.sources.vrais;
    return v ? v.communes.length : 0;
  }

  function afficherSource(source) {
    var d = carte.sources[source];
    carte.source = source;
    carte.periode = d.periode_jours || 7;
    carte.signalements = {};
    d.communes.forEach(function (c) { carte.signalements[c.id] = c.signalements || {}; });

    var html, bascule = null;
    if (source === "vrais") {
      html = '<span class="etiquette etiquette-vraie">Vrais signalements</span> ' +
        "Envoyés au bot sans nom ni numéro, sur les " + carte.periode + " derniers jours.";
      if (carte.sources.demo) bascule = { vers: "demo", libelle: "Voir l'exemple de démo" };
    } else {
      html = '<span class="etiquette">Chiffres inventés</span> ';
      if (CONFIG.maquette) html += "pour la démo. Aucun vrai signalement n'est affiché.";
      else if (!carte.sources.vrais) html += "pour la démo. Les vrais signalements ne sont pas disponibles pour le moment.";
      else if (!nbVrais()) html += "Pas encore de vrai signalement " + periode() + " : voici un exemple pour la démo.";
      else {
        html += "Exemple pour la démo.";
        bascule = { vers: "vrais", libelle: "Revenir aux vrais signalements" };
      }
    }
    el.carteSource.innerHTML = html;
    if (bascule) {
      var b = document.createElement("button");
      b.type = "button";
      b.className = "bouton-lien";
      b.textContent = bascule.libelle;
      b.addEventListener("click", function () { afficherSource(bascule.vers); colorerCarte(); });
      el.carteSource.appendChild(document.createTextNode(" "));
      el.carteSource.appendChild(b);
    }
  }

  function chargerSignalements() {
    function vrais() {
      if (CONFIG.maquette) return Promise.resolve(null);
      return charger(CONFIG.alertes).then(function (d) {
        return d && Array.isArray(d.communes) ? d : null;
      }, function (e) {
        console.warn("[VigiBénin] signalements indisponibles, exemple affiché :", e.message);
        return null;
      });
    }
    function demo() {
      return charger(CONFIG.alertesDemo).catch(function () { return null; });
    }
    return Promise.all([vrais(), demo()]).then(function (res) {
      carte.sources = { vrais: res[0], demo: res[1] };
      if (!res[0] && !res[1]) throw new Error("aucune source de signalements");
    });
  }

  function chargerCarte() {
    return Promise.all([charger(CONFIG.communes), chargerSignalements()]).then(function (res) {
      afficherSource(nbVrais() || !carte.sources.demo ? "vrais" : "demo");
      dessinerCarte(res[0]);
      dessinerFiltres();
      colorerCarte();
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
    return chargerCarte();
  }).catch(function (e) {
    console.error("[VigiBénin]", e);
    ajouterBulle("bot", "<p>Le vérificateur n'a pas pu se charger. Recharge la page dans quelques minutes.</p>");
  });
})();
