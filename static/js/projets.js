// Écran Projets (PNG 23 de la maquette v3) : recherche par code ou par nom, filtre Tous / Mes projets / Autres.
// Sans JavaScript, toutes les cartes restent visibles.

(function () {
  var recherche = document.querySelector("[data-projets-recherche]");
  if (!recherche) {
    return;
  }
  var filtre = document.querySelector("[data-projets-filtre]");
  var groupes = document.querySelectorAll("[data-groupe]");
  var aucun = document.querySelector("[data-projets-aucun]");
  var choix = "tous";

  function appliquer() {
    var texte = recherche.value.trim().toLowerCase();
    var visibles = 0;
    groupes.forEach(function (groupe) {
      var dansLeFiltre = choix === "tous" || choix === groupe.getAttribute("data-groupe");
      var cartes = groupe.querySelectorAll("[data-projet]");
      var trouvees = 0;
      cartes.forEach(function (carte) {
        var garde = dansLeFiltre && (!texte || carte.getAttribute("data-projet").indexOf(texte) !== -1);
        carte.hidden = !garde;
        if (garde) {
          trouvees += 1;
        }
      });
      // Un groupe disparaît s'il est filtré, ou si la recherche n'y trouve rien.
      groupe.hidden = !dansLeFiltre || (texte !== "" && trouvees === 0);
      visibles += trouvees;
    });
    aucun.hidden = !(texte !== "" && visibles === 0);
    aucun.querySelector("[data-projets-saisie]").textContent = recherche.value.trim();
  }

  recherche.addEventListener("input", appliquer);
  if (filtre) {
    filtre.hidden = false;
    filtre.querySelectorAll("[data-filtre]").forEach(function (bouton) {
      bouton.addEventListener("click", function () {
        choix = bouton.getAttribute("data-filtre");
        filtre.querySelectorAll("[data-filtre]").forEach(function (autre) {
          autre.setAttribute("aria-pressed", autre === bouton ? "true" : "false");
        });
        appliquer();
      });
    });
  }
})();
