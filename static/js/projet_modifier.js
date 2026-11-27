// Modifier le projet (carte J2 du Sprint 5, maquette v3, écrans 42 à 44).
// Les fenêtres 43 et 44 arrivent déjà ouvertes du serveur, par-dessus l'écran 42 ; ici elles deviennent modales
// (focus retenu dans la fenêtre). Échap, clic sur le fond, « Annuler » ou « Fermer » ramènent à l'écran 42.
// Sans JavaScript : la fenêtre reste ouverte sur un fond assombri, et « Annuler » est un lien vers l'écran 42.

(function () {
  var dialogue = document.querySelector("[data-modale-serveur]");
  if (!dialogue || typeof dialogue.showModal !== "function") {
    return;
  }
  var retour = dialogue.getAttribute("data-retour");
  var fond = document.querySelector("[data-fond-modale]");

  function revenir() {
    if (retour) {
      window.location.assign(retour);
    }
  }

  dialogue.close();
  dialogue.showModal();
  if (fond) {
    fond.remove();
  }
  var annuler = dialogue.querySelector("[data-fermer-modale]");
  if (annuler) {
    annuler.focus();
  }

  dialogue.addEventListener("cancel", function (evenement) {
    evenement.preventDefault();
    revenir();
  });
  // Clic sur le fond : hors du cadre de la fenêtre (un clic dans sa marge intérieure ne ferme rien).
  dialogue.addEventListener("click", function (evenement) {
    if (evenement.target !== dialogue) {
      return;
    }
    var cadre = dialogue.getBoundingClientRect();
    var dedans = evenement.clientX >= cadre.left && evenement.clientX <= cadre.right &&
      evenement.clientY >= cadre.top && evenement.clientY <= cadre.bottom;
    if (!dedans) {
      revenir();
    }
  });
})();
