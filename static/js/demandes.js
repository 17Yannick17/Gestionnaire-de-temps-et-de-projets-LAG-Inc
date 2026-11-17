// Écran Demandes de compte (carte J3, maquette v3 écran 15) : confirmation avant de refuser.
// Sans JavaScript, le bouton « Refuser la demande… » envoie directement le refus (formaction).
// Avec ce script, il ouvre d'abord une fenêtre de confirmation ; la fenêtre envoie son propre formulaire.

document.querySelectorAll("[data-ouvrir-refus]").forEach(function (bouton) {
  var dialogue = document.getElementById(bouton.getAttribute("data-ouvrir-refus"));
  if (!dialogue || typeof dialogue.showModal !== "function") {
    return;
  }

  bouton.addEventListener("click", function (evenement) {
    evenement.preventDefault();
    dialogue.showModal();
  });

  dialogue.querySelectorAll("[data-fermer-dialogue]").forEach(function (fermer) {
    fermer.addEventListener("click", function () {
      dialogue.close();
    });
  });

  // Clic sur le fond assombri : ferme la fenêtre, comme la touche Échap.
  dialogue.addEventListener("click", function (evenement) {
    if (evenement.target === dialogue) {
      dialogue.close();
    }
  });

  // Le focus revient sur le bouton qui a ouvert la fenêtre.
  dialogue.addEventListener("close", function () {
    bouton.focus();
  });
});
