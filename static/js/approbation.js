// Détail d'une feuille de temps, côté gestionnaire (carte J3 du Sprint 4, maquette v3 écrans 35 et 36).
// 1. « Approuver et verrouiller » ouvre une confirmation ; la fenêtre envoie le formulaire d'approbation.
// 2. Le formulaire de refus reste caché jusqu'au clic sur « Refuser la feuille », qui place le curseur dans le motif.
// Sans JavaScript : l'approbation part directement et le formulaire de refus est toujours visible.

(function () {
  var approbation = document.querySelector("[data-confirmer]");
  var dialogue = approbation ? document.getElementById(approbation.getAttribute("data-confirmer")) : null;

  if (approbation && dialogue && typeof dialogue.showModal === "function") {
    var bouton = approbation.querySelector("button[type=submit]");
    var confirmer = dialogue.querySelector("[data-confirmer-dialogue]");

    approbation.addEventListener("submit", function (evenement) {
      if (approbation.hasAttribute("data-confirme")) {
        return;
      }
      evenement.preventDefault();
      dialogue.showModal();
    });

    confirmer.addEventListener("click", function () {
      approbation.setAttribute("data-confirme", "");
      confirmer.disabled = true;
      approbation.submit();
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
    dialogue.addEventListener("close", function () {
      if (!approbation.hasAttribute("data-confirme")) {
        bouton.focus();
      }
    });
  }

  var ouvrirRefus = document.querySelector("[data-ouvrir-refus]");
  var refus = document.getElementById("refus");
  if (ouvrirRefus && refus) {
    var motif = refus.querySelector("textarea");
    refus.hidden = true;
    ouvrirRefus.setAttribute("aria-expanded", "false");
    ouvrirRefus.setAttribute("aria-controls", "refus");
    ouvrirRefus.addEventListener("click", function (evenement) {
      evenement.preventDefault();
      var ouvert = !refus.hidden;
      refus.hidden = ouvert;
      ouvrirRefus.setAttribute("aria-expanded", ouvert ? "false" : "true");
      if (!ouvert) {
        motif.focus();
      }
    });
  }
})();
