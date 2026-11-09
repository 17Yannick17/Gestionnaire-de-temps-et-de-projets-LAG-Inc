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
