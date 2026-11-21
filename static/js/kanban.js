// Kanban d'un projet (carte J2 du Sprint 4) : glisser une carte dans une autre colonne change le statut de la tâche.
// Le glisser-déposer remplit le formulaire « Déplacer » de la carte avec le code de la colonne d'arrivée,
// puis l'envoie : le serveur enregistre le statut et revient sur le Kanban (contrat des écrans, « Changer le statut »).
// Sans SortableJS (bibliothèque non chargée), les formulaires des cartes restent utilisables.

(function () {
  var tableau = document.querySelector('[data-kanban="modifiable"]');
  if (!tableau || typeof window.Sortable === "undefined") {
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
        choix.value = evenement.to.getAttribute("data-colonne");
        carte.classList.add("lag-kanban__carte--envoi");
        formulaire.submit();
      },
    });
  });
})();
