// Écran Utilisateurs de l'administrateur (maquette v3, écrans 13 à 16).
// 1. « Approuver et activer » ouvre une confirmation (écran 14) avec le rôle choisi ; la fenêtre envoie le formulaire.
// 2. « Refuser la demande… » ouvre une confirmation (écran 15) ; la fenêtre envoie son propre formulaire.
// 3. Liste des demandes : flèches haut et bas pour parcourir, Entrée pour ouvrir (le lien s'ouvre normalement).
// 4. Bouton « Fermer » du message affiché sous les onglets (écran 16).
// Sans JavaScript : l'approbation et le refus partent directement, la liste reste une suite de liens.

(function () {
  function brancherDialogue(dialogue, retour) {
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
      if (retour && document.body.contains(retour)) {
        retour.focus();
      }
    });
  }

  // Confirmation du refus (écran 15)
  document.querySelectorAll("[data-ouvrir-refus]").forEach(function (bouton) {
    var dialogue = document.getElementById(bouton.getAttribute("data-ouvrir-refus"));
    if (!dialogue || typeof dialogue.showModal !== "function") {
      return;
    }
    bouton.addEventListener("click", function (evenement) {
      evenement.preventDefault();
      dialogue.showModal();
    });
    brancherDialogue(dialogue, bouton);
  });

  // Confirmation de l'approbation (écran 14)
  var formulaire = document.querySelector("[data-approuver]");
  var approbation = formulaire ? document.getElementById(formulaire.getAttribute("data-approuver")) : null;
  if (formulaire && approbation && typeof approbation.showModal === "function") {
    var declencheur = formulaire.querySelector(".lag-bouton-orange[type=submit]");
    var confirmer = approbation.querySelector("[data-confirmer-approbation]");

    formulaire.addEventListener("submit", function (evenement) {
      // Le bouton « Refuser la demande… » a sa propre confirmation ; seul « Approuver et activer » passe ici.
      if (formulaire.hasAttribute("data-confirme") || (evenement.submitter && evenement.submitter !== declencheur)) {
        return;
      }
      evenement.preventDefault();
      var choix = formulaire.querySelector("input[name=role]:checked");
      approbation.querySelector("[data-role-choisi]").textContent = choix ? choix.getAttribute("data-libelle") : "";
      approbation.querySelector("[data-alerte-admin]").hidden = !choix || choix.value !== "ADMIN";
      approbation.showModal();
    });

    confirmer.addEventListener("click", function () {
      formulaire.setAttribute("data-confirme", "");
      confirmer.disabled = true;
      formulaire.submit();
    });
    brancherDialogue(approbation, declencheur);
  }

  // Liste des demandes : flèches haut et bas
  var liste = document.querySelector("[data-liste-demandes]");
  if (liste) {
    var liens = Array.prototype.slice.call(liste.querySelectorAll("a"));
    liste.addEventListener("keydown", function (evenement) {
      var position = liens.indexOf(document.activeElement);
      if (position === -1 || (evenement.key !== "ArrowDown" && evenement.key !== "ArrowUp")) {
        return;
      }
      evenement.preventDefault();
      var suivant = evenement.key === "ArrowDown" ? Math.min(position + 1, liens.length - 1) : Math.max(position - 1, 0);
      liens[suivant].focus();
    });
  }

  // Fermer le message sous les onglets
  document.querySelectorAll(".lag-adm-message [data-fermer-message]").forEach(function (bouton) {
    bouton.addEventListener("click", function () {
      bouton.closest(".lag-adm-message").remove();
    });
  });
})();
