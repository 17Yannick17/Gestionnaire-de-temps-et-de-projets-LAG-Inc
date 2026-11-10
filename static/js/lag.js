// Comportements communs à toutes les pages du gabarit.

// Bouton « Fermer » des messages : retire le message et rend le focus au contenu.
document.querySelectorAll("[data-fermer-message]").forEach(function (bouton) {
  bouton.addEventListener("click", function () {
    var message = bouton.closest(".lag-message");
    var zone = message && message.parentElement;
    if (message) {
      message.remove();
    }
    if (zone && !zone.children.length) {
      zone.remove();
    }
    var contenu = document.getElementById("contenu");
    if (contenu) {
      contenu.focus();
    }
  });
});
