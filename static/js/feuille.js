// Feuille de temps de la semaine (PNG 30 à 34 de la maquette v3).
// 1. Pendant la saisie : totaux (ligne, jour, semaine), couleur des cases, point « note manquante », case invalide.
//    Le serveur refait tous les calculs à l'enregistrement : ces totaux ne servent qu'à l'affichage.
// 2. Bulle « Note » : Entrée dans une case ouvre la note ; « Ajouter plus tard » passe au jour suivant.
//    Tab passe au jour suivant (la note est hors de l'ordre de tabulation, comme l'indique l'aide de la grille).
// 3. « Avant de soumettre » : jours de semaine vides, notes manquantes, jours au-dessus de 8 h, avec des liens vers les cases.
// 4. « Soumettre pour approbation » ouvre une confirmation ; elle prévient si des heures ne sont pas enregistrées.

(function () {
  var formulaire = document.querySelector("[data-feuille]");

  function lireHeures(texte) {
    var valeur = parseFloat(String(texte || "").trim().replace(",", "."));
    return isNaN(valeur) || valeur <= 0 ? 0 : valeur;
  }

  function afficher(nombre) {
    var arrondi = Math.round(nombre * 100) / 100;
    return String(arrondi).replace(".", ",") + " h";
  }

  if (formulaire) {
    var lignes = formulaire.querySelectorAll("[data-ligne]");
    var champs = Array.prototype.slice.call(formulaire.querySelectorAll(".lag-grille__heures"));
    var modifie = document.querySelector("[data-modifie]");

    function noteDe(champ) {
      return champ.closest("td").querySelector(".lag-bulle__saisie");
    }

    function colorer(champ) {
      var case_ = champ.closest("td");
      var heures = lireHeures(champ.value);
      var texte = champ.value.trim().replace(",", ".");
      var invalide = texte !== "" && (!/^\d+(\.\d{1,2})?$/.test(texte) || heures === 0 || heures > 24);
      case_.classList.toggle("lag-grille__case--invalide", invalide);
      if (invalide) {
        champ.setAttribute("aria-invalid", "true");
      } else {
        champ.removeAttribute("aria-invalid");
      }
      case_.classList.toggle("lag-grille__case--rempli", heures > 0);
      case_.classList.toggle("lag-grille__case--faible", heures > 0 && heures <= 2);
      case_.classList.toggle("lag-grille__case--moyenne", heures > 2 && heures < 4);
      case_.classList.toggle("lag-grille__case--forte", heures >= 4);
      var note = noteDe(champ);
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
      verifier(jours);
    }

    // « Avant de soumettre » (PNG 31)
    function lien(texte, cible) {
      var item = document.createElement("li");
      var a = document.createElement("a");
      a.href = "#" + cible.id;
      a.textContent = texte;
      a.addEventListener("click", function (evenement) {
        evenement.preventDefault();
        cible.focus();
      });
      item.appendChild(a);
      return item;
    }

    function groupe(titre, classe, elements, siVide) {
      var bloc = document.createElement("div");
      bloc.className = "lag-avant__groupe lag-avant__groupe--" + classe;
      var entete = document.createElement("p");
      entete.className = "lag-avant__groupe-titre";
      entete.textContent = titre;
      bloc.appendChild(entete);
      if (elements.length) {
        var liste = document.createElement("ul");
        elements.forEach(function (element) { liste.appendChild(element); });
        bloc.appendChild(liste);
      } else {
        var texte = document.createElement("p");
        texte.className = "lag-avant__ok";
        texte.textContent = siVide;
        bloc.appendChild(texte);
      }
      return bloc;
    }

    function verifier(jours) {
      var zone = document.querySelector("[data-avant-liste]");
      if (!zone || !champs.length) {
        return;
      }
      var vides = [];
      var notes = [];
      var trop = [];
      // Jours de semaine (lundi à vendredi) sans aucune heure : lien vers la première case modifiable du jour.
      for (var jour = 0; jour < 5; jour += 1) {
        var premier = champs.filter(function (c) { return Number(c.getAttribute("data-jour")) === jour; })[0];
        if (premier && jours[jour] === 0) {
          vides.push(lien(premier.getAttribute("data-date") + " : aucune heure", premier));
        }
        if (premier && jours[jour] > 8) {
          trop.push(lien(premier.getAttribute("data-date") + " : " + afficher(jours[jour]), premier));
        }
      }
      champs.forEach(function (champ) {
        var note = noteDe(champ);
        var heures = lireHeures(champ.value);
        if (heures > 0 && note && note.value.trim() === "") {
          notes.push(lien(champ.getAttribute("data-date-courte") + " · " + champ.closest("tr").getAttribute("data-libelle") + " (" + afficher(heures) + ")", champ));
        }
      });
      zone.textContent = "";
      zone.appendChild(groupe("Jours de semaine vides", vides.length ? "alerte" : "ok", vides, "Aucun jour vide du lundi au vendredi."));
      zone.appendChild(groupe("Notes manquantes", notes.length ? "erreur" : "ok", notes, "Toutes les saisies ont une note."));
      zone.appendChild(groupe("Jours au-dessus de 8 h", trop.length ? "alerte" : "ok", trop, "Aucun jour au-dessus de 8 h."));
      var nombre = vides.length + notes.length + trop.length;
      document.querySelector("[data-avant-nombre]").textContent = nombre === 0 ? "Tout est prêt" : nombre + " point" + (nombre > 1 ? "s" : "");
    }

    // Au chargement (par exemple après une erreur), les cases prennent leur couleur réelle.
    champs.forEach(colorer);
    recalculer();

    formulaire.addEventListener("input", function (evenement) {
      var cible = evenement.target;
      if (cible.classList.contains("lag-grille__heures")) {
        colorer(cible);
      } else if (cible.classList.contains("lag-bulle__saisie")) {
        colorer(cible.closest("td").querySelector(".lag-grille__heures"));
      }
      recalculer();
      formulaire.setAttribute("data-modifie", "");
      if (modifie) {
        modifie.hidden = false;
      }
    });

    // Entrée dans une case : ouvre la note ; « Ajouter plus tard » : jour suivant.
    formulaire.addEventListener("keydown", function (evenement) {
      var cible = evenement.target;
      if (evenement.key === "Enter" && cible.classList.contains("lag-grille__heures")) {
        evenement.preventDefault();
        if (lireHeures(cible.value) > 0) {
          noteDe(cible).focus();
        }
      } else if (evenement.key === "Escape" && cible.classList.contains("lag-bulle__saisie")) {
        cible.closest("td").querySelector(".lag-grille__heures").focus();
      }
    });
    formulaire.addEventListener("click", function (evenement) {
      var bouton = evenement.target.closest("[data-plus-tard]");
      if (!bouton) {
        return;
      }
      var champ = bouton.closest("td").querySelector(".lag-grille__heures");
      var suivant = champs[champs.indexOf(champ) + 1];
      (suivant || champ).focus();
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
  }

  // Confirmation avant de soumettre la semaine.
  var soumission = document.querySelector("[data-soumettre]");
  var dialogue = soumission ? document.getElementById(soumission.getAttribute("data-soumettre")) : null;
  if (soumission && dialogue && typeof dialogue.showModal === "function") {
    var confirmer = dialogue.querySelector("[data-confirmer-soumission]");
    var alerte = dialogue.querySelector("[data-alerte-modifie]");
    var declencheur = document.querySelector('[form="' + soumission.id + '"]');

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
      if (!soumission.hasAttribute("data-confirme") && declencheur) {
        declencheur.focus();
      }
    });
  }
})();
