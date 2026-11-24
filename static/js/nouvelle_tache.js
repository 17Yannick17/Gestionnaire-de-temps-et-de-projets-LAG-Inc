// Nouvelle tâche (PNG 27 de la maquette v3) : pendant la saisie, met à jour le code WBS, l'aperçu Kanban
// et la carte « Impact sur le lot ». Ces valeurs servent seulement à l'affichage : le serveur refait tout à l'envoi.

(function () {
  var formulaire = document.querySelector("[data-nouvelle-tache]");
  if (!formulaire) {
    return;
  }
  var lot = formulaire.querySelector("[data-lot]");
  var nom = formulaire.querySelector("[data-nom-tache]");
  var heures = formulaire.querySelector("[data-heures]");

  function nombre(texte) {
    var valeur = parseFloat(String(texte || "").replace(",", "."));
    return isNaN(valeur) ? 0 : valeur;
  }

  function afficher(valeur) {
    return String(Math.round(valeur * 10) / 10).replace(".", ",");
  }

  function mettreAJour() {
    var option = lot.options[lot.selectedIndex];
    var code = option.getAttribute("data-code") || "";
    var h = nombre(heures.value);

    document.querySelector("[data-code]").textContent = code;
    document.querySelector("[data-apercu-code]").textContent = code;
    document.querySelector("[data-apercu-nom]").textContent = nom.value.trim() || "Nom de la tâche";
    document.querySelector("[data-apercu-heures]").textContent = "0 / " + afficher(h) + " h";

    var statut = formulaire.querySelector("input[name=statut_tache]:checked");
    var zoneStatut = document.querySelector("[data-apercu-statut]");
    if (statut) {
      var icone = zoneStatut.querySelector(".lag-icone-statut");
      icone.className = "lag-icone-statut lag-icone-statut--" + statut.value.toLowerCase();
      zoneStatut.lastChild.textContent = statut.getAttribute("data-statut");
    }

    // Équipe : avatars et noms courts, comme sur le Kanban
    var gens = document.querySelector("[data-apercu-gens]");
    var choisis = Array.prototype.slice.call(formulaire.querySelectorAll("input[name=developpeurs]:checked"));
    gens.textContent = "";
    if (!choisis.length) {
      gens.textContent = "Non affectée";
    } else {
      choisis.slice(0, 3).forEach(function (c) {
        var avatar = document.createElement("span");
        avatar.className = "lag-avatar lag-avatar--" + c.getAttribute("data-couleur");
        avatar.setAttribute("aria-hidden", "true");
        avatar.textContent = c.getAttribute("data-initiales");
        gens.appendChild(avatar);
      });
      gens.appendChild(document.createTextNode(choisis.map(function (c) { return c.getAttribute("data-court"); }).join(", ")));
    }

    // Impact sur le lot (sous-tâche seulement)
    var impact = document.querySelector("[data-impact]");
    impact.hidden = !lot.value;
    if (lot.value) {
      var estime = nombre(option.getAttribute("data-estime"));
      var reel = nombre(option.getAttribute("data-reel"));
      document.querySelector("[data-impact-nom]").textContent = option.getAttribute("data-nom");
      document.querySelector("[data-impact-estime]").textContent = afficher(estime) + " h";
      document.querySelector("[data-impact-reel]").textContent = afficher(reel) + " h";
      document.querySelector("[data-impact-tache]").textContent = "+ " + afficher(h) + " h";
      document.querySelector("[data-impact-reste]").textContent = afficher(estime - reel - h) + " h";
      var base = Math.max(estime, reel + h, 1);
      document.querySelector("[data-impact-barre-reel]").style.width = (reel / base) * 100 + "%";
      document.querySelector("[data-impact-barre-tache]").style.width = (h / base) * 100 + "%";
    }
  }

  formulaire.addEventListener("input", mettreAJour);
  formulaire.addEventListener("change", mettreAJour);
  mettreAJour();
})();
