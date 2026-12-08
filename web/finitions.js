/* VigiBénin : finitions de mouvement hors de la scène d'accueil.
 * - les blocs apparaissent en glissant quand ils entrent à l'écran (une seule fois) ;
 * - l'en-tête prend une ombre quand le contenu passe dessous.
 * Rien si « réduire les animations » est activé : tout reste affiché normalement.
 */
(function () {
  "use strict";

  var entete = document.querySelector(".entete");
  var scene = document.getElementById("scene");
  if (entete) {
    var marque = function () {
      // Sur la scène d'accueil : en-tête transparent, texte clair. Ensuite : verre clair.
      var surScene = !!scene && scene.classList.contains("scene-active") &&
        window.scrollY < scene.offsetTop + scene.offsetHeight - window.innerHeight * 0.6;
      entete.classList.toggle("sur-scene", surScene);
      entete.classList.toggle("defile", !surScene && window.scrollY > 8);
    };
    window.addEventListener("scroll", marque, { passive: true });
    marque();
  }

  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches || !("IntersectionObserver" in window)) return;

  // Ce qui apparaît : titres, textes d'intro, cartes, puis les éléments d'une même rangée en cascade.
  var SEULS = ".section .surtitre, .titre-section, .chapo, .discussion, .telephone, .carte-figure, .partage";
  var EN_CASCADE = [".cartes-trois > *", ".tuiles > *", ".filtres > *", ".vision-points > li", ".liste-claire > li"];

  var elements = Array.prototype.slice.call(document.querySelectorAll(SEULS));
  EN_CASCADE.forEach(function (sel) {
    Array.prototype.forEach.call(document.querySelectorAll(sel), function (e, i) {
      e.style.setProperty("--rang", Math.min(i, 8));
      elements.push(e);
    });
  });

  var obs = new IntersectionObserver(function (entrees) {
    entrees.forEach(function (e) {
      if (!e.isIntersecting) return;
      e.target.classList.add("vu");
      obs.unobserve(e.target);
    });
  }, { rootMargin: "0px 0px -8% 0px", threshold: 0.12 });

  elements.forEach(function (e) {
    // Déjà à l'écran au chargement (lien direct vers #carte, par exemple) : on n'anime pas.
    var r = e.getBoundingClientRect();
    if (r.top < window.innerHeight && r.bottom > 0) return;
    e.classList.add("revele");
    obs.observe(e);
  });
})();
