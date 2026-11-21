// Arborescence d'un projet (carte J2 du Sprint 4) : replier ou déplier une branche, ou tout l'arbre.
// Chaque ligne porte data-noeud (sa tâche) et data-ancetres (les tâches au-dessus d'elle).
// Les branches repliées sont gardées dans le navigateur, par projet, pour être retrouvées après un rechargement (US-11).
// Sans JavaScript, tout l'arbre reste déplié.

(function () {
  var tableau = document.querySelector("[data-arbre]");
  if (!tableau) {
    return;
  }
  var cle = "lag-arbre-replies-" + tableau.getAttribute("data-arbre");
  var lignes = Array.prototype.slice.call(tableau.querySelectorAll("tr[data-noeud]"));
  var boutons = Array.prototype.slice.call(tableau.querySelectorAll("[data-basculer]"));

  function lire() {
    try {
      return JSON.parse(window.localStorage.getItem(cle)) || [];
    } catch (e) {
      return [];
    }
  }

  function ecrire(replies) {
    try {
      window.localStorage.setItem(cle, JSON.stringify(replies));
    } catch (e) {
      // Stockage indisponible (navigation privée) : l'arbre fonctionne, sans mémoire entre deux visites.
    }
  }

  var replies = lire();

  function appliquer() {
    lignes.forEach(function (ligne) {
      var ancetres = (ligne.getAttribute("data-ancetres") || "").split(" ").filter(Boolean);
      ligne.hidden = ancetres.some(function (id) { return replies.indexOf(id) !== -1; });
    });
    boutons.forEach(function (bouton) {
      bouton.setAttribute("aria-expanded", replies.indexOf(bouton.getAttribute("data-basculer")) === -1 ? "true" : "false");
    });
  }

  boutons.forEach(function (bouton) {
    bouton.addEventListener("click", function () {
      var id = bouton.getAttribute("data-basculer");
      var position = replies.indexOf(id);
      if (position === -1) {
        replies.push(id);
      } else {
        replies.splice(position, 1);
      }
      ecrire(replies);
      appliquer();
    });
  });

  document.querySelectorAll("[data-tout]").forEach(function (bouton) {
    bouton.addEventListener("click", function () {
      replies = bouton.getAttribute("data-tout") === "replier"
        ? boutons.map(function (b) { return b.getAttribute("data-basculer"); })
        : [];
      ecrire(replies);
      appliquer();
    });
  });

  appliquer();
})();
