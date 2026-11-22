// Kanban d'un projet (cartes J2 et J3 du Sprint 4, maquette v3 écran 41).
// 1. Filtres par statut : chaque bouton montre ou masque les cartes d'une colonne ; « Réinitialiser » les remet toutes.
// 2. Glisser une carte dans une autre colonne change le statut de la tâche : le glisser-déposer remplit le
//    formulaire « Déplacer » de la carte avec le code de la colonne d'arrivée, puis l'envoie ; le serveur enregistre
//    le statut et revient sur le Kanban (contrat des écrans, « Changer le statut »).
// Sans JavaScript, toutes les colonnes restent visibles et les formulaires des cartes suffisent.

(function () {
  var tableau = document.querySelector("[data-kanban]");
  if (!tableau) {
    return;
  }

  // ---- Filtres par statut ----
  var filtres = document.querySelector("[data-filtres]");
  if (filtres) {
    var boutons = filtres.querySelectorAll("[data-filtre]");

    function appliquer() {
      boutons.forEach(function (bouton) {
        var visible = bouton.getAttribute("aria-pressed") === "true";
        var colonne = tableau.querySelector('[data-colonne-statut="' + bouton.getAttribute("data-filtre") + '"]');
        if (!colonne) {
          return;
        }
        colonne.classList.toggle("lag-kanban__colonne--masquee", !visible);
        colonne.querySelector("[data-colonne]").hidden = !visible;
        colonne.querySelector("[data-colonne-masquee]").hidden = visible;
        var ajouter = colonne.querySelector("[data-ajouter]");
        if (ajouter) {
          ajouter.hidden = !visible;
        }
      });
    }

    boutons.forEach(function (bouton) {
      bouton.addEventListener("click", function () {
        bouton.setAttribute("aria-pressed", bouton.getAttribute("aria-pressed") === "true" ? "false" : "true");
        appliquer();
      });
    });
    filtres.querySelector("[data-reinitialiser]").addEventListener("click", function () {
      boutons.forEach(function (bouton) {
        bouton.setAttribute("aria-pressed", "true");
      });
      appliquer();
    });
    filtres.hidden = false;
  }

  // ---- Glisser-déposer ----
  if (tableau.getAttribute("data-kanban") !== "modifiable" || typeof window.Sortable === "undefined") {
    return;
  }
  tableau.classList.add("lag-kanban--glisser");

  tableau.querySelectorAll("[data-colonne]").forEach(function (liste) {
    window.Sortable.create(liste, {
      group: "kanban",
      animation: 150,
      draggable: ".lag-kanban__carte",
      filter: "a, select, button, input, label",
      preventOnFilter: false,
      ghostClass: "lag-kanban__carte--fantome",
      onAdd: function (evenement) {
        var carte = evenement.item;
        var formulaire = carte.querySelector(".lag-kanban__deplacer");
        var choix = carte.querySelector(".lag-kanban__choix");
        if (!formulaire || !choix) {
          return;
        }
        // La colonne d'arrivée n'est plus vide : son message disparaît pendant l'envoi.
        var vide = evenement.to.querySelector(".lag-kanban__vide");
        if (vide) {
          vide.hidden = true;
        }
        choix.value = evenement.to.getAttribute("data-colonne");
        carte.classList.add("lag-kanban__carte--envoi");
        formulaire.submit();
      },
    });
  });
})();
