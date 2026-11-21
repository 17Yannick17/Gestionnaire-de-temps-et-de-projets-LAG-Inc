// Feuille de temps de la semaine (carte J3 du Sprint 4).
// 1. Pendant la saisie : recalcule les totaux (ligne, jour, semaine), la couleur des cases et le point « note manquante ».
//    Le serveur refait tous les calculs à l'enregistrement : ces totaux ne servent qu'à l'affichage.
// 2. Les notes de chaque ligne se replient derrière un bouton « Notes » (visibles sans JavaScript).
// 3. « Soumettre la semaine » ouvre une confirmation ; elle prévient si des heures ne sont pas enregistrées.

(function () {
  var formulaire = document.querySelector("[data-feuille]");

  function lireHeures(texte) {
    var valeur = parseFloat(String(texte || "").trim().replace(",", "."));
    return isNaN(valeur) || valeur <= 0 ? 0 : valeur;
  }

  function afficher(nombre) {
    // 2.5 donne « 2,5 h » ; 8 donne « 8 h ».
    var arrondi = Math.round(nombre * 100) / 100;
    return String(arrondi).replace(".", ",") + " h";
  }

  if (formulaire) {
    var lignes = formulaire.querySelectorAll("[data-ligne]");
    var modifie = document.querySelector("[data-modifie]");

    function colorer(champ) {
      var case_ = champ.closest("td");
      var heures = lireHeures(champ.value);
      // Valeur refusée par le serveur (texte, 0, plus de 24 h) : case en rouge, comme le message d'erreur.
      var texte = champ.value.trim().replace(",", ".");
      var invalide = texte !== "" && (!/^\d+(\.\d{1,2})?$/.test(texte) || heures === 0 || heures > 24);
      case_.classList.toggle("lag-grille__case--invalide", invalide);
      if (invalide) {
        champ.setAttribute("aria-invalid", "true");
      } else {
        champ.removeAttribute("aria-invalid");
      }
      case_.classList.toggle("lag-grille__case--faible", heures > 0 && heures <= 2);
      case_.classList.toggle("lag-grille__case--moyenne", heures > 2 && heures < 4);
      case_.classList.toggle("lag-grille__case--forte", heures >= 4);
      var ligne = case_.closest("tr");
      var notes = document.getElementById("notes-" + ligne.id.replace("ligne-", ""));
      var note = notes ? notes.querySelectorAll("input")[Number(champ.getAttribute("data-jour"))] : null;
      case_.classList.toggle("lag-grille__case--sans-note", heures > 0 && note !== null && note.value.trim() === "");
    }

    function recalculer() {
      var jours = [0, 0, 0, 0, 0, 0, 0];
      var semaine = 0;
      lignes.forEach(function (ligne) {
        var total = 0;
        ligne.querySelectorAll("[data-jour]").forEach(function (element) {
          var heures = lireHeures(element.tagName === "INPUT" ? element.value : element.getAttribute("data-heures"));
          jours[Number(element.getAttribute("data-jour"))] += heures;
          total += heures;
        });
        ligne.querySelector("[data-total-ligne]").textContent = afficher(total);
        semaine += total;
      });
      jours.forEach(function (heures, indice) {
        var cellule = formulaire.querySelector('[data-total-jour="' + indice + '"]');
        if (!cellule) {
          return;
        }
        cellule.querySelector(".lag-grille__jour-valeur").textContent = afficher(heures);
        cellule.querySelector(".lag-grille__barre span").style.width = Math.min(100, (heures / 8) * 100) + "%";
        cellule.classList.toggle("lag-grille__jour-total--depasse", heures > 8);
      });
      ["[data-total-semaine]", "[data-total-semaine-resume]", "[data-total-semaine-dialogue]"].forEach(function (selecteur) {
        var element = document.querySelector(selecteur);
        if (element) {
          element.textContent = afficher(semaine);
        }
      });
      var barre = document.querySelector("[data-barre-semaine]");
      if (barre) {
        barre.style.width = Math.min(100, (semaine / 40) * 100) + "%";
      }
    }

    // Au chargement (par exemple après une erreur), les cases prennent leur couleur réelle.
    formulaire.querySelectorAll(".lag-grille__heures").forEach(colorer);

    formulaire.addEventListener("input", function (evenement) {
      var champ = evenement.target;
      if (champ.classList.contains("lag-grille__heures")) {
        colorer(champ);
        recalculer();
      } else if (champ.closest(".lag-grille__notes")) {
        var ligne = document.getElementById(champ.closest("tr").id.replace("notes-", "ligne-"));
        ligne.querySelectorAll(".lag-grille__heures").forEach(colorer);
      }
      formulaire.setAttribute("data-modifie", "");
      if (modifie) {
        modifie.hidden = false;
      }
    });

    // Avant de quitter la page avec des heures non enregistrées, le navigateur demande confirmation.
    window.addEventListener("beforeunload", function (evenement) {
      if (formulaire.hasAttribute("data-modifie")) {
        evenement.preventDefault();
        evenement.returnValue = "";
      }
    });
    formulaire.addEventListener("submit", function () {
      formulaire.removeAttribute("data-modifie");
    });

    // Notes repliées : le bouton « Notes » de chaque ligne les montre ou les cache.
    formulaire.querySelectorAll("[data-basculer-notes]").forEach(function (bouton) {
      var rangee = document.getElementById(bouton.getAttribute("aria-controls"));
      if (!rangee) {
        return;
      }
      // Une ligne qui a une note manquante ou une erreur garde ses notes ouvertes.
      var ouvrir = bouton.closest("tr").querySelector(".lag-grille__case--sans-note") !== null;
      bouton.hidden = false;
      bouton.setAttribute("aria-expanded", ouvrir ? "true" : "false");
      rangee.hidden = !ouvrir;
      bouton.addEventListener("click", function () {
        var ouvert = bouton.getAttribute("aria-expanded") === "true";
        bouton.setAttribute("aria-expanded", ouvert ? "false" : "true");
        rangee.hidden = ouvert;
        if (!ouvert) {
          rangee.querySelector("input").focus();
        }
      });
    });
  }

  // Confirmation avant de soumettre la semaine.
  var soumission = document.querySelector("[data-soumettre]");
  var dialogue = soumission ? document.getElementById(soumission.getAttribute("data-soumettre")) : null;
  if (soumission && dialogue && typeof dialogue.showModal === "function") {
    var confirmer = dialogue.querySelector("[data-confirmer-soumission]");
    var alerte = dialogue.querySelector("[data-alerte-modifie]");
    var declencheur = soumission.querySelector("button[type=submit]");

    soumission.addEventListener("submit", function (evenement) {
      if (soumission.hasAttribute("data-confirme")) {
        return;
      }
      evenement.preventDefault();
      var nonEnregistre = formulaire !== null && formulaire.hasAttribute("data-modifie");
      alerte.hidden = !nonEnregistre;
      confirmer.disabled = nonEnregistre;
      dialogue.showModal();
    });

    confirmer.addEventListener("click", function () {
      soumission.setAttribute("data-confirme", "");
      confirmer.disabled = true;
      soumission.submit();
    });

    dialogue.querySelectorAll("[data-fermer-dialogue]").forEach(function (fermer) {
      fermer.addEventListener("click", function () {
        dialogue.close();
      });
    });
    dialogue.addEventListener("click", function (evenement) {
      if (evenement.target === dialogue) {
        dialogue.close();
      }
    });
    dialogue.addEventListener("close", function () {
      if (!soumission.hasAttribute("data-confirme")) {
        declencheur.focus();
      }
    });
  }
})();
