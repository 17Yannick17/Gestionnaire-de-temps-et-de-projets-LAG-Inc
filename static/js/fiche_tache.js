// Fiche d'une tâche (PNG 28) : « Enregistrer » n'envoie que le statut (route tache_statut).
// Les deux boutons « Enregistrer » (en-tête et pied de la carte) restent grisés tant que le statut coché est celui
// déjà enregistré : après un enregistrement, la page revient avec le nouveau statut et les boutons se grisent,
// ce qui montre que le changement a été pris en compte.
// Sans JavaScript, les boutons restent actifs et le serveur accepte le même statut.

(function () {
  var formulaire = document.getElementById("formulaire-fiche");
  if (!formulaire) {
    return;
  }
  var boutons = document.querySelectorAll(
    "#formulaire-fiche button[type=submit], button[type=submit][form=formulaire-fiche]"
  );
  var choix = formulaire.querySelectorAll("input[name=statut]");
  var aide = document.getElementById("aide-enregistrer-fiche");

  function cochee() {
    var valeur = "";
    choix.forEach(function (bouton) {
      if (bouton.checked) {
        valeur = bouton.value;
      }
    });
    return valeur;
  }

  // Statut enregistré : celui que le serveur a coché (attribut checked), pas l'état que le navigateur
  // peut restaurer après un rechargement ou un retour arrière.
  var enregistre = "";
  choix.forEach(function (bouton) {
    if (bouton.defaultChecked) {
      enregistre = bouton.value;
    }
  });

  function actualiser() {
    var inchange = cochee() === enregistre;
    boutons.forEach(function (bouton) {
      bouton.disabled = inchange;
      if (inchange) {
        bouton.setAttribute("aria-describedby", "aide-enregistrer-fiche");
      } else {
        bouton.removeAttribute("aria-describedby");
      }
    });
    if (aide) {
      aide.hidden = !inchange;
    }
  }

  choix.forEach(function (bouton) {
    bouton.addEventListener("change", actualiser);
  });
  actualiser();
})();
