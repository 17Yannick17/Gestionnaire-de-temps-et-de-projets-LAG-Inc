// Gestion des comptes par l'administrateur (carte J1 du Sprint 5, maquette v3, écrans 12 et 19 à 22).
// 1. Rôle dans la liste : le choix part dès qu'il change ; le bouton « Changer » (utile sans JavaScript) est caché.
// 2. Fenêtres 19 à 22 : le serveur les envoie déjà ouvertes ; ici elles deviennent modales (focus retenu dans la fenêtre).
//    Échap, clic sur le fond ou « Annuler » ramènent à la liste des comptes.
// Sans JavaScript : la fenêtre reste ouverte sur un fond assombri et « Annuler » est un lien vers la liste.

(function () {
  // 1. Rôle
  document.querySelectorAll("[data-role-auto]").forEach(function (formulaire) {
    var choix = formulaire.querySelector("select[name=role]");
    var bouton = formulaire.querySelector("[data-sans-js]");
    if (bouton) {
      bouton.hidden = true;
    }
    if (choix) {
      choix.addEventListener("change", function () {
        formulaire.submit();
      });
    }
  });

  // 2. Fenêtre ouverte par le serveur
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

  // Premier champ en erreur, sinon premier champ ; sur une confirmation, le bouton « Annuler » ou « Fermer ».
  var cible = dialogue.querySelector("[aria-invalid=true]") || dialogue.querySelector("input:not([type=hidden])") ||
    dialogue.querySelector("[data-fermer-modale]");
  if (cible) {
    cible.focus();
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
