// Modèles de projets (carte J3 du Sprint 5, maquette v3, écrans 24 et 25).
// 1. Fenêtre de suppression (écran 24) : envoyée ouverte par le serveur, elle devient modale ; Échap, clic sur le fond
//    ou « Annuler » ramènent à la liste. « Supprimer définitivement » ne s'active que si le code saisi correspond exactement.
// 2. Écran 25 : l'aperçu de droite suit le modèle choisi dans la liste « Créer à partir d'un modèle ».
// 3. Arborescence : « Enregistrer comme modèle » ouvre sa fenêtre au lieu de changer de page.
// Sans JavaScript : la fenêtre de suppression reste ouverte (le serveur vérifie le code), l'aperçu montre le modèle
// envoyé par l'adresse, et « Enregistrer comme modèle » ouvre la page projet_modele.

(function () {
  function surFond(dialogue, evenement) {
    if (evenement.target !== dialogue) {
      return false;
    }
    var cadre = dialogue.getBoundingClientRect();
    return evenement.clientX < cadre.left || evenement.clientX > cadre.right ||
      evenement.clientY < cadre.top || evenement.clientY > cadre.bottom;
  }

  // 1. Fenêtre ouverte par le serveur
  var dialogue = document.querySelector("[data-modale-serveur]");
  if (dialogue && typeof dialogue.showModal === "function") {
    var retour = dialogue.getAttribute("data-retour");
    var revenir = function () {
      if (retour) {
        window.location.assign(retour);
      }
    };
    var fond = document.querySelector("[data-fond-modale]");
    dialogue.close();
    dialogue.showModal();
    if (fond) {
      fond.remove();
    }
    dialogue.addEventListener("cancel", function (evenement) {
      evenement.preventDefault();
      revenir();
    });
    dialogue.addEventListener("click", function (evenement) {
      if (surFond(dialogue, evenement)) {
        revenir();
      }
    });
  }

  // Code à saisir avant de supprimer un modèle
  var formulaire = document.querySelector("[data-confirmer-code]");
  if (formulaire) {
    var attendu = formulaire.getAttribute("data-confirmer-code");
    var saisie = formulaire.querySelector("input[name=code]");
    var bouton = formulaire.querySelector("[data-bouton-supprimer]");
    var verifier = function () {
      bouton.disabled = saisie.value.trim() !== attendu;
    };
    saisie.addEventListener("input", verifier);
    verifier();
    saisie.focus();
  }

  // 2. Aperçu du modèle choisi (écran 25)
  var choix = document.querySelector("[data-choix-modele]");
  if (choix) {
    var blocs = document.querySelectorAll("[data-apercu-modele]");
    var montrer = function () {
      blocs.forEach(function (bloc) {
        bloc.hidden = bloc.getAttribute("data-apercu-modele") !== choix.value;
      });
    };
    choix.addEventListener("change", montrer);
    montrer();
  }

  // 3. Enregistrer comme modèle (arborescence)
  document.querySelectorAll("[data-ouvrir-modele]").forEach(function (lien) {
    var fenetre = document.getElementById(lien.getAttribute("data-ouvrir-modele"));
    if (!fenetre || typeof fenetre.showModal !== "function") {
      return;
    }
    lien.addEventListener("click", function (evenement) {
      evenement.preventDefault();
      fenetre.showModal();
      var champ = fenetre.querySelector("input[name=code_projet]");
      if (champ) {
        champ.focus();
      }
    });
    fenetre.querySelectorAll("[data-fermer-modale]").forEach(function (annuler) {
      annuler.addEventListener("click", function (evenement) {
        evenement.preventDefault();
        fenetre.close();
      });
    });
    fenetre.addEventListener("click", function (evenement) {
      if (surFond(fenetre, evenement)) {
        fenetre.close();
      }
    });
    fenetre.addEventListener("close", function () {
      lien.focus();
    });
  });
})();
