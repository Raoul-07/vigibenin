/* VigiBénin : scène d'accueil en 3D, pilotée par le défilement.
 *
 * Le défilement est une tête de lecture, de 0 (haut de la scène) à 1 (fin) :
 *   0,00–0,30  le zem roule (vidéo Flow, ou la rue dessinée en code)
 *   0,22–0,40  la caméra monte au ciel
 *   0,34–0,58  le globe descend
 *   0,58–0,76  zoom sur le Bénin
 *   0,70–0,92  le Bénin se détache en relief, avec les signalements de la carte
 *
 * Vidéo : web/video/zem.mp4. Elle est prioritaire si elle est entièrement chargée moins de 5 s après
 * le début du chargement de la page ; sinon la rue dessinée en code prend le relais pour toute la visite.
 * Pas de vidéo si « réduire les animations » ou « économiser les données » est activé.
 *
 * Mouvement : seulement transform et opacity, écrits dans des variables CSS à chaque image.
 * La tête de lecture suit le défilement 1 pour 1 (un léger lissage absorbe les à-coups de la molette).
 * Rien n'est enregistré, rien n'est envoyé : seules requêtes, la vidéo et les données de la carte.
 */
(function () {
  "use strict";

  var scene = document.getElementById("scene");
  if (!scene) return;

  var CONFIG = {
    video: "video/zem.mp4",              // paysage, 1280 px
    videoPortrait: "video/zem-portrait.mp4", // recadrée au centre pour les écrans en hauteur
    // Suite de la vidéo du zem (Flow, à partir de sa dernière image) : la caméra monte jusqu'à l'espace.
    ciel: "video/ciel.mp4",
    cielPortrait: "video/ciel-portrait.mp4",
    // Où est le Bénin sur la dernière image de la vidéo du ciel (en pixels de l'image), et sa hauteur apparente.
    // La vidéo portrait est la même, recadrée au centre (480 px de large à partir de x = 400).
    beninDansCiel: { x: 552, y: 545, h: 34, l: 1280, hImage: 720, recadrage: 400, lPortrait: 480 },
    delaiVideoMs: 5000,                 // compté depuis le début du chargement de la page
    globe: "donnees/globe.json",
    communes: "donnees/communes.json",
    alertes: "/api/signalements",
    alertesDemo: "donnees-demo.json",
    // Image satellite NASA Blue Marble (domaine public), calée sur le cadre de communes.json
    satellite: "images/benin-satellite.jpg",
    terrain: "images/benin-terrain.jpg",  // les voisins, assombris : le sol d'où le Bénin se soulève
    reperes: 5
  };
  var PALIERS = [
    { min: 10, couleur: "#c0322a" }, { min: 6, couleur: "#e0791c" },
    { min: 3, couleur: "#f7cf3c" }, { min: 1, couleur: "#a8d8bc" }, { min: 0, couleur: "#dfe7e2" }
  ];
  var SVG = "http://www.w3.org/2000/svg";

  var reduit = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var economie = !!(navigator.connection && navigator.connection.saveData);
  if (reduit) return; // image fixe : le titre, la rue, le zem à l'arrêt (CSS par défaut)

  var el = {
    colle: scene.querySelector(".scene-colle"),
    zem: scene.querySelector(".zem"),
    video: scene.querySelector(".scene-video"),
    ciel: scene.querySelector(".scene-ciel"),
    globe: scene.querySelector(".globe-svg"),
    plan: scene.querySelector(".benin-plan"),
    source: document.getElementById("scene-source"),
    credit: scene.querySelector(".scene-credit"),
    etapes: [scene.querySelector(".etape-1"), scene.querySelector(".etape-2"), scene.querySelector(".etape-3")]
  };
  var etat = { cible: 0, actuel: 0, video: false, ciel: false, image: 0, intro: true };
  var large = true;

  scene.classList.add("scene-active");
  document.documentElement.classList.add("avec-scene");
  el.zem.classList.add("demarre"); // le zem démarre à l'arrivée sur la page

  // ---------- Outils ----------

  function borne(x) { return x < 0 ? 0 : x > 1 ? 1 : x; }
  function phase(p, a, b) { return borne((p - a) / (b - a)); }
  function doux(t) { return t * t * (3 - 2 * t); }               // départ et arrivée en douceur
  function sortie(t) { return 1 - Math.pow(1 - t, 3); }          // décélère, comme un objet qui se pose
  function mix(a, b, t) { return a + (b - a) * t; }
  function charger(url) {
    return fetch(url).then(function (r) { if (!r.ok) throw new Error(url + " : " + r.status); return r.json(); });
  }
  function svgEl(nom, attrs) {
    var n = document.createElementNS(SVG, nom);
    Object.keys(attrs).forEach(function (k) { n.setAttribute(k, attrs[k]); });
    return n;
  }

  // ---------- Vidéo prioritaire, si prête en 5 s ----------

  function chargerVideo() {
    if (economie || !el.video.canPlayType("video/mp4")) return;
    var reste = CONFIG.delaiVideoMs - performance.now();
    if (reste <= 0) return;
    var ctrl = new AbortController();
    var minuteur = setTimeout(function () { ctrl.abort(); }, reste);
    var portrait = window.innerWidth < window.innerHeight;
    fetch(portrait ? CONFIG.videoPortrait : CONFIG.video, { signal: ctrl.signal })
      .then(function (r) { if (!r.ok) throw new Error("vidéo absente (" + r.status + ")"); return r.blob(); })
      .then(function (fichier) {
        // Fichier entier en mémoire : on peut se placer à n'importe quel instant sans attendre le réseau.
        el.video.src = URL.createObjectURL(fichier);
        el.video.addEventListener("loadeddata", function () {
          clearTimeout(minuteur);
          if (performance.now() > CONFIG.delaiVideoMs + 500) return; // trop tard : on garde le code
          etat.video = true;
          el.video.hidden = false;
          el.credit.hidden = false;
          scene.classList.add("avec-video");
          introVideo();
          chargerCiel(portrait);
        }, { once: true });
        el.video.load();
      })
      .catch(function (e) {
        clearTimeout(minuteur);
        console.info("[VigiBénin] scène en code :", e.name === "AbortError" ? "vidéo pas prête en 5 s" : e.message);
      });
  }

  // La suite (le ciel jusqu'à l'espace) : chargée en arrière-plan, elle sert seulement si elle est prête
  // avant qu'on arrive à son passage (sinon la nuit et le globe dessinés en code restent).
  function chargerCiel(portrait) {
    if (!el.ciel) return;
    fetch(portrait ? CONFIG.cielPortrait : CONFIG.ciel)
      .then(function (r) { if (!r.ok) throw new Error("vidéo du ciel absente (" + r.status + ")"); return r.blob(); })
      .then(function (fichier) {
        el.ciel.src = URL.createObjectURL(fichier);
        el.ciel.addEventListener("loadeddata", function () {
          var activer = function () {
            if (etat.actuel > 0.36) return false;
            etat.ciel = true;
            mesurerAncre();
            el.ciel.hidden = false;
            scene.classList.add("avec-ciel");
            demander();
            return true;
          };
          if (!activer()) {
            var attendre = function () { if (activer()) window.removeEventListener("scroll", attendre); };
            window.addEventListener("scroll", attendre, { passive: true });
          }
        }, { once: true });
        el.ciel.load();
      })
      .catch(function (e) { console.info("[VigiBénin] ciel en code :", e.message); });
  }

  var rechercheCiel = { enCours: false, cible: null };
  function cielA(t) {
    rechercheCiel.cible = t;
    if (!rechercheCiel.enCours) lancerCiel();
  }
  function lancerCiel() {
    var t = rechercheCiel.cible;
    rechercheCiel.cible = null;
    if (t === null || Math.abs(el.ciel.currentTime - t) < 0.02) return;
    rechercheCiel.enCours = true;
    el.ciel.currentTime = t;
  }
  if (el.ciel) el.ciel.addEventListener("seeked", function () { rechercheCiel.enCours = false; lancerCiel(); });

  // Une seule recherche à la fois : on demande la position suivante quand la précédente est affichée.
  // (Sinon les demandes s'empilent, le décodeur prend du retard et l'image saute.)
  var recherche = { enCours: false, cible: null };
  function allerA(t) {
    recherche.cible = t;
    if (!recherche.enCours) lancerRecherche();
  }
  function lancerRecherche() {
    var t = recherche.cible;
    recherche.cible = null;
    if (t === null || Math.abs(el.video.currentTime - t) < 0.02) return;
    recherche.enCours = true;
    el.video.currentTime = t;
  }
  el.video.addEventListener("seeked", function () { recherche.enCours = false; lancerRecherche(); });

  // Le zem démarre tout seul (1,2 s), puis le défilement prend la main.
  var INTRO_S = 1.2;
  function introVideo() {
    if (etat.actuel > 0.01) { etat.intro = false; return; }
    el.video.currentTime = 0;
    var p = el.video.play();
    if (p && p.catch) p.catch(function () { etat.intro = false; });
    setTimeout(function () { if (etat.intro) el.video.pause(); etat.intro = false; demander(); }, INTRO_S * 1000);
  }

  // ---------- Globe ----------

  function dessinerGlobe(g) {
    var defs = svgEl("defs", {});
    var grad = svgEl("radialGradient", { id: "globe-mer", cx: "38%", cy: "32%", r: "75%" });
    grad.appendChild(svgEl("stop", { offset: "0", "stop-color": "#1d6b52" }));
    grad.appendChild(svgEl("stop", { offset: "1", "stop-color": "#082f24" }));
    defs.appendChild(grad);
    el.globe.appendChild(defs);
    el.globe.appendChild(svgEl("circle", { r: g.r + 6, "class": "halo" }));
    el.globe.appendChild(svgEl("circle", { r: g.r, "class": "mer" }));
    el.globe.appendChild(svgEl("path", { d: g.graticule, "class": "graticule" }));
    el.globe.appendChild(svgEl("path", { d: g.terres, "class": "terres" }));
    el.globe.appendChild(svgEl("path", { d: g.benin, "class": "benin" }));
    // Le zoom part du Bénin : origine de la transformation, en % du globe (viewBox de -215 à 215).
    scene.style.setProperty("--globe-ox", ((g.benin_centre[0] + 215) / 430 * 100).toFixed(2) + "%");
    scene.style.setProperty("--globe-oy", ((g.benin_centre[1] + 215) / 430 * 100).toFixed(2) + "%");
  }

  // ---------- Le Bénin en relief, avec les signalements ----------

  function palier(n) {
    for (var i = 0; i < PALIERS.length; i++) if (n >= PALIERS[i].min) return PALIERS[i].couleur;
    return PALIERS[PALIERS.length - 1].couleur;
  }

  function total(s) {
    return Object.keys(s || {}).reduce(function (t, k) { return t + (+s[k] || 0); }, 0);
  }

  // L'argent circule (traits jaunes entre les villes) ; les arnaques signalées pulsent en rouge.
  var LIAISONS = [
    ["cotonou", "parakou"], ["porto-novo", "cotonou"], ["cotonou", "bohicon"], ["abomey-calavi", "djougou"],
    ["parakou", "kandi"], ["kandi", "malanville"], ["bohicon", "savalou"], ["lokossa", "cotonou"],
    ["parakou", "natitingou"], ["djougou", "natitingou"], ["cotonou", "nikki"], ["ouidah", "abomey-calavi"],
    ["natitingou", "tanguieta"], ["save", "parakou"], ["pobe", "porto-novo"], ["come", "ouidah"]
  ];

  function dessinerFlux(svg, geo, parId) {
    var c = {};
    geo.communes.forEach(function (x) { c[x.id] = x; });
    var routes = svgEl("g", { "class": "routes" });
    var flux = svgEl("g", { "class": "flux" });
    LIAISONS.forEach(function (l, i) {
      var a = c[l[0]], b = c[l[1]];
      if (!a || !b) return;
      // Courbe légère : point de contrôle décalé perpendiculairement au trajet.
      var mx = (a.cx + b.cx) / 2, my = (a.cy + b.cy) / 2, dx = b.cx - a.cx, dy = b.cy - a.cy;
      var k = (i % 2 ? 0.18 : -0.18);
      var d = "M" + a.cx + " " + a.cy + "Q" + (mx - dy * k).toFixed(1) + " " + (my + dx * k).toFixed(1) + " " + b.cx + " " + b.cy;
      routes.appendChild(svgEl("path", { d: d }));
      var trait = svgEl("path", { d: d, pathLength: 100, "class": "trait" });
      trait.style.animationDelay = (-(i * 0.73) % 4).toFixed(2) + "s";
      trait.style.animationDuration = (2.6 + (i % 4) * 0.5) + "s";
      flux.appendChild(trait);
    });
    svg.appendChild(routes);
    svg.appendChild(flux);
    // Villes reliées : un point lumineux.
    var villes = svgEl("g", { "class": "villes" });
    var vues = {};
    LIAISONS.forEach(function (l) { l.forEach(function (id) {
      if (vues[id] || !c[id]) return;
      vues[id] = true;
      villes.appendChild(svgEl("circle", { cx: c[id].cx, cy: c[id].cy, r: 2.2 }));
    }); });
    svg.appendChild(villes);
    // Communes signalées : une onde rouge, plus fréquente là où il y a plus de signalements.
    var ondes = svgEl("g", { "class": "ondes" });
    Object.keys(parId).sort(function (x, y) { return parId[y] - parId[x]; }).slice(0, 8).forEach(function (id, i) {
      if (!c[id]) return;
      [0, 1].forEach(function (j) {
        var o = svgEl("circle", { cx: c[id].cx, cy: c[id].cy, r: 16, "class": "onde" });
        o.style.animationDelay = (i * 0.37 + j * 1.2).toFixed(2) + "s";
        ondes.appendChild(o);
      });
    });
    svg.appendChild(ondes);
  }

  function dessinerBenin(geo, donnees, fictif) {
    var vb = geo.viewBox.split(" ").map(Number);
    var silhouette = geo.communes.map(function (c) { return c.d; }).join("");
    // Épaisseur : la même silhouette, empilée vers le bas, de plus en plus sombre.
    var EPAISSEUR = 9;
    // Le sol : le satellite des voisins (même cadre que la carte : x −60..360, y −30..670), fondu sur les bords.
    var sol = document.createElement("div");
    sol.className = "benin-terrain";
    sol.style.backgroundImage = "url(" + CONFIG.terrain + ")";
    el.plan.appendChild(sol);
    for (var i = EPAISSEUR; i >= 1; i--) {
      var couche = svgEl("svg", { viewBox: geo.viewBox, "class": "benin-couche" });
      couche.style.transform = "translateZ(" + (-i * 2) + "px)";
      // Couche du bas = ombre portée (pleine et translucide : pas de flou, trop cher à chaque image).
      // Tranche en terre rouge (latérite), plus sombre vers le bas : un bloc de terrain.
      couche.appendChild(svgEl("path", { d: silhouette, fill: i === EPAISSEUR ? "rgba(9,58,44,.22)" : (i > 5 ? "#5a2d19" : "#86472a") }));
      el.plan.appendChild(couche);
    }
    var parId = {};
    donnees.communes.forEach(function (c) { parId[c.id] = total(c.signalements); });
    var dessus = svgEl("svg", { viewBox: geo.viewBox, "class": "benin-couche benin-dessus" });
    // Dessus : l'image satellite découpée sur le Bénin ; les communes signalées colorées par-dessus.
    var defs = svgEl("defs", {});
    var clip = svgEl("clipPath", { id: "benin-decoupe-scene" });
    clip.appendChild(svgEl("path", { d: silhouette }));
    defs.appendChild(clip);
    dessus.appendChild(defs);
    dessus.appendChild(svgEl("path", { d: silhouette, fill: "#3d5a2c" })); // le temps que l'image arrive
    var vb2 = geo.viewBox.split(" ").map(Number);
    var image = svgEl("image", { href: CONFIG.satellite, x: vb2[0], y: vb2[1], width: vb2[2], height: vb2[3],
      preserveAspectRatio: "none", "clip-path": "url(#benin-decoupe-scene)" });
    dessus.appendChild(image);
    geo.communes.forEach(function (c) {
      var n = parId[c.id] || 0;
      dessus.appendChild(svgEl("path", { d: c.d, "class": "commune", fill: palier(n), "fill-opacity": n ? 0.82 : 0 }));
    });
    dessinerFlux(dessus, geo, parId);
    el.plan.appendChild(dessus);

    // Les communes les plus touchées : une colonne qui monte, et leur nom.
    var classement = geo.communes.filter(function (c) { return parId[c.id]; })
      .sort(function (a, b) { return parId[b.id] - parId[a.id]; }).slice(0, CONFIG.reperes);
    var max = classement.length ? parId[classement[0].id] : 1;
    var nommees = [];
    classement.forEach(function (c) {
      var r = document.createElement("span");
      r.className = "repere3d";
      r.style.left = ((c.cx - vb[0]) / vb[2] * 100) + "%";
      r.style.top = ((c.cy - vb[1]) / vb[3] * 100) + "%";
      r.style.setProperty("--h", Math.round(18 + 62 * parId[c.id] / max));
      r.style.setProperty("--c", palier(parId[c.id]));
      var nom = document.createElement("b");
      nom.textContent = c.nom + " · " + parId[c.id];
      r.appendChild(document.createElement("i"));
      // Un nom seulement si aucune commune nommée n'est trop proche (le sud est serré).
      var libre = nommees.every(function (n) { return Math.hypot(n.cx - c.cx, n.cy - c.cy) > 60; });
      if (libre && nommees.length < 3) { r.appendChild(nom); nommees.push(c); }
      el.plan.appendChild(r);
    });

    // Le Bénin montre toujours les vrais signalements ; l'exemple n'existe qu'en ?maquette=1.
    var n = donnees.communes.reduce(function (t, c) { return t + total(c.signalements); }, 0);
    if (fictif) {
      el.source.innerHTML = '<span class="etiquette">Exemple</span> Chiffres inventés (mode maquette).';
    } else if (n) {
      el.source.textContent = n + " signalement" + (n > 1 ? "s" : "") + " ces " + (donnees.periode_jours || 7) +
        " derniers jours, dans " + donnees.communes.length + " commune" + (donnees.communes.length > 1 ? "s" : "") +
        ". Sans nom ni numéro.";
    } else {
      el.source.textContent = "Pas encore de signalement cette semaine. Le tien peut être le premier.";
    }
  }

  function chargerDonnees() {
    if (/[?&]maquette=1\b/.test(window.location.search)) {
      return charger(CONFIG.alertesDemo).then(function (d) { return { donnees: d, fictif: true }; });
    }
    return charger(CONFIG.alertes).then(function (d) {
      return { donnees: d && Array.isArray(d.communes) ? d : { communes: [] }, fictif: false };
    }, function () { return { donnees: { communes: [] }, fictif: false }; });
  }

  // ---------- Tête de lecture ----------

  function mesurer() {
    var r = scene.getBoundingClientRect();
    var course = r.height - el.colle.offsetHeight;
    etat.cible = course > 0 ? borne(-r.top / course) : 0;
    if (etat.cible > 0.01) etat.intro = false;
    large = window.innerWidth >= 800;
    mesurerAncre();
  }

  // Position du Bénin de la vidéo à l'écran (la vidéo est en « object-fit: cover », centrée),
  // par rapport au centre de la scène, là où le Bénin en relief se pose. Et l'échelle qui lui donne la même taille.
  var ancre = { x: 0, y: 0, s: 0.25 };
  function mesurerAncre() {
    var b = CONFIG.beninDansCiel;
    var W = el.colle.offsetWidth, H = el.colle.offsetHeight;
    var portrait = el.ciel && el.ciel.videoWidth ? el.ciel.videoWidth < el.ciel.videoHeight : W < H;
    var lImage = portrait ? b.lPortrait : b.l;
    var x = portrait ? b.x - b.recadrage : b.x;
    var c = Math.max(W / lImage, H / b.hImage);
    var hPlan = Math.min(0.74 * H, 608); // .benin-plan : height: min(74%, 38rem)
    ancre.x = (W - lImage * c) / 2 + x * c - W / 2;
    ancre.y = (H - b.hImage * c) / 2 + b.y * c - H / 2;
    // Couché comme le sol de la Terre (rotateX 62°) : sa hauteur apparente est réduite de moitié.
    ancre.s = (b.h * c) / (hPlan * Math.cos(62 * Math.PI / 180));
  }

  function poser(nom, valeur) { scene.style.setProperty(nom, valeur); }

  function dessiner(p) {
    // 1. Le zem roule vers l'horizon, la rue défile, les maisons s'écartent.
    var rouler = phase(p, 0, 0.30);
    poser("--zem-s", (1 - 0.8 * doux(rouler)).toFixed(4));
    poser("--zem-y", (-110 * doux(rouler)).toFixed(2) + "%");
    poser("--route", (rouler * 4200).toFixed(1) + "px");
    poser("--pres", (1 + 0.9 * doux(rouler)).toFixed(4));
    poser("--loin", (1 + 0.15 * rouler).toFixed(4));

    // 2. La caméra monte : la rue descend hors de l'écran.
    var grue = doux(phase(p, 0.22, 0.40));
    poser("--grue", (grue * 100).toFixed(2) + "%");

    // Vidéo : son temps suit la tête de lecture sur la même plage.
    if (etat.video && !etat.intro && el.video.duration) {
      var t = mix(INTRO_S, el.video.duration, phase(p, 0, 0.40));
      allerA(Math.min(t, el.video.duration - 0.1));
      poser("--video-o", (1 - phase(p, 0.38, 0.46)).toFixed(3));
    }

    // Vidéo du ciel : elle prend le relais du zem quand la caméra regarde les nuages, puis monte jusqu'à l'espace.
    if (etat.ciel && el.ciel.duration) {
      cielA(mix(0, el.ciel.duration - 0.05, phase(p, 0.39, 0.70)));
      poser("--ciel-o", phase(p, 0.37, 0.40).toFixed(3));
      // À la fin, l'image s'assombrit un peu : le Bénin en relief ressort par-dessus.
      poser("--ciel-sombre", (0.45 * doux(phase(p, 0.76, 0.88))).toFixed(3));
    }

    // Le ciel du coucher de soleil glisse vers la nuit : le globe et le Bénin s'y détachent.
    poser("--nuit", doux(phase(p, 0.33, 0.50)).toFixed(3));

    // 3. Le globe descend du ciel et se redresse.
    var descente = sortie(phase(p, 0.34, 0.56));
    var zoom = phase(p, 0.58, 0.76);
    // Il se pose sous le texte, puis revient au centre pendant le zoom, pour que le Bénin
    // du globe tombe exactement là où le Bénin en relief prend le relais.
    poser("--globe-y", (mix(-140, 12, descente) - 12 * doux(zoom)).toFixed(2) + "vh");
    poser("--globe-rx", mix(24, 0, descente).toFixed(2) + "deg");
    poser("--globe-s", (mix(0.7, 1, descente) * Math.pow(6, doux(zoom))).toFixed(4));
    poser("--globe-o", (borne(descente * 3) * (1 - phase(p, 0.72, 0.77))).toFixed(3));

    // 4. Le Bénin se détache. Avec la vidéo du ciel, il part de sa vraie place sur la Terre :
    //    d'abord un point lumineux, puis le pays se soulève (couché comme le sol), grandit, vient au centre
    //    et se redresse presque face à l'utilisateur. Sans la vidéo, il sort du globe dessiné, déjà au centre.
    var depart = etat.ciel ? ancre : { x: 0, y: 0, s: 0.25 };
    var rx0 = etat.ciel ? 62 : 0;
    var finS = large ? 0.95 : 0.66;
    var envol = doux(phase(p, 0.745, 0.90));     // trajet jusqu'au centre
    var croissance = sortie(phase(p, 0.745, 0.89));
    poser("--benin-o", (etat.ciel ? phase(p, 0.72, 0.745) : phase(p, 0.71, 0.76)).toFixed(3));
    // Il grandit vite au début (il « sort » de la Terre), puis ralentit en arrivant.
    poser("--benin-s", (depart.s * Math.pow(finS / depart.s, croissance)).toFixed(4));
    poser("--benin-rx", mix(rx0, 12, doux(phase(p, 0.76, 0.92))).toFixed(2) + "deg");
    poser("--benin-rz", "0deg");
    poser("--benin-x", mix(depart.x, 0, envol).toFixed(1) + "px");
    poser("--benin-y", "calc(" + mix(depart.y, 0, envol).toFixed(1) + "px + " + (mix(0, large ? 2 : -3, envol)).toFixed(2) + "vh)");
    // Le point de départ : une lueur qui pulse sur la côte, là où il va se soulever.
    poser("--point-x", depart.x.toFixed(1) + "px");
    poser("--point-y", depart.y.toFixed(1) + "px");
    poser("--point-o", etat.ciel ? (phase(p, 0.69, 0.72) * (1 - phase(p, 0.76, 0.82))).toFixed(3) : "0");
    poser("--reperes-o", phase(p, 0.84, 0.88).toFixed(3));
    poser("--sol-o", doux(phase(p, 0.78, 0.92)).toFixed(3));
    // Animations du fond et des flux : seulement quand on les voit (économise la batterie).
    var fin = p > 0.84;
    if (fin !== etat.fin) { etat.fin = fin; scene.classList.toggle("fin", fin); }
    var vivant = p > 0.66;
    if (vivant !== etat.vivant) { etat.vivant = vivant; scene.classList.toggle("vivant", vivant); }
    poser("--reperes-h", sortie(phase(p, 0.85, 0.95)).toFixed(3));

    // Textes : un à la fois.
    poser("--t1", (1 - phase(p, 0.06, 0.14)).toFixed(3));
    poser("--t1-y", (-40 * phase(p, 0.06, 0.14)).toFixed(1) + "px");
    poser("--t2", (phase(p, 0.42, 0.48) * (1 - phase(p, 0.58, 0.64))).toFixed(3));
    poser("--t3", phase(p, 0.88, 0.94).toFixed(3));
    accessibilite(p);
  }

  // Seul le texte visible est lu par les lecteurs d'écran et atteignable au clavier.
  var visibleAvant = -1;
  function accessibilite(p) {
    var visible = p < 0.12 ? 0 : p > 0.9 ? 2 : (p > 0.44 && p < 0.62) ? 1 : -1;
    if (visible === visibleAvant) return;
    visibleAvant = visible;
    el.etapes.forEach(function (e, i) {
      if (i === 0) return; // le titre reste dans l'arbre d'accessibilité
      e.setAttribute("aria-hidden", i === visible ? "false" : "true");
      Array.prototype.forEach.call(e.querySelectorAll("a"), function (a) { a.tabIndex = i === visible ? 0 : -1; });
    });
  }

  // Amortissement critique (sans rebond), calculé sur le temps réel écoulé :
  // même ressenti à 60 Hz, 120 Hz ou si une image saute. Constante de temps : 90 ms.
  var TAU = 0.09, avant = 0;
  function image(ts) {
    etat.image = 0;
    var dt = avant ? Math.min(0.05, (ts - avant) / 1000) : 1 / 60;
    var ecart = etat.cible - etat.actuel;
    etat.actuel = Math.abs(ecart) < 0.0003 ? etat.cible : etat.actuel + ecart * (1 - Math.exp(-dt / TAU));
    dessiner(etat.actuel);
    if (etat.actuel !== etat.cible) { avant = ts; demander(); } else { avant = 0; }
  }
  function demander() { if (!etat.image) etat.image = requestAnimationFrame(image); }

  window.addEventListener("scroll", function () { mesurer(); demander(); }, { passive: true });
  window.addEventListener("resize", function () { mesurer(); demander(); });

  // ---------- Démarrage ----------

  mesurer();
  etat.actuel = etat.cible;
  dessiner(etat.actuel);
  chargerVideo();
  charger(CONFIG.globe).then(dessinerGlobe).catch(function (e) { console.warn("[VigiBénin] globe :", e.message); });
  Promise.all([charger(CONFIG.communes), chargerDonnees()]).then(function (r) {
    dessinerBenin(r[0], r[1].donnees, r[1].fictif);
  }).catch(function (e) { console.warn("[VigiBénin] Bénin en relief :", e.message); });
})();
