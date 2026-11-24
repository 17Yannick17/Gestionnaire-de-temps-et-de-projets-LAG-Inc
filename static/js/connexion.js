// Bouton « Afficher / Masquer » du mot de passe sur l'écran de connexion.
// Sans JavaScript, le bouton reste caché et le champ fonctionne normalement.
document.querySelectorAll("[data-afficher-mdp]").forEach(function (bouton) {
  var champ = document.getElementById(bouton.getAttribute("aria-controls"));
  if (!champ) {
    return;
  }
  bouton.hidden = false;
  bouton.addEventListener("click", function () {
    var visible = champ.type === "password";
    champ.type = visible ? "text" : "password";
    bouton.textContent = visible ? "Masquer" : "Afficher";
    bouton.setAttribute("aria-pressed", visible ? "true" : "false");
    champ.focus();
  });
});

// Critères du mot de passe (maquette v3, écran 02) : la pastille se coche dès qu'un critère vérifiable est respecté.
// Le serveur reste seul juge ; le critère « ni trop courant » ne peut se vérifier qu'au serveur et garde sa pastille vide.
document.querySelectorAll("[data-criteres]").forEach(function (liste) {
  var champ = document.getElementById(liste.getAttribute("data-criteres"));
  if (!champ) {
    return;
  }
  var regles = {
    longueur: function (valeur) { return valeur.length >= 8; },
    "pas-que-chiffres": function (valeur) { return valeur !== "" && !/^\d+$/.test(valeur); }
  };
  function verifier() {
    liste.querySelectorAll("[data-critere]").forEach(function (critere) {
      var regle = regles[critere.getAttribute("data-critere")];
      var respecte = regle ? regle(champ.value) : false;
      critere.classList.toggle("connexion__critere--ok", respecte);
      var etat = critere.querySelector(".visually-hidden");
      if (etat && regle) {
        etat.textContent = respecte ? " (respecté)" : " (non respecté)";
      }
    });
  }
  champ.addEventListener("input", verifier);
  verifier();
});
