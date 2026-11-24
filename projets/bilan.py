"""
Chiffres du tableau de bord d'un projet (maquette v3, écran 40), calculés à la volée depuis les saisies.

bilan_projet(projet) renvoie un dictionnaire prêt pour le gabarit projets/tableau_de_bord.html :
  budget    : heures consommées et calendrier écoulé, phrase de synthèse, pastille (dans le budget ou non) ;
  depassements : tâches de dernier niveau au-delà de leur estimé, avec résumé et note sur les tâches parentes ;
  lots      : tâches de premier niveau (lots), estimé et réel de toute leur branche, sur une même échelle ;
  avancement : tâches de dernier niveau par statut.
Les heures d'une branche additionnent les saisies de toutes ses tâches ; son estimé additionne les estimés
de ses tâches de dernier niveau (celui de la tâche elle-même si elle n'a pas de sous-tâche).
"""

from datetime import date
from decimal import Decimal

from django.db.models import DecimalField, Prefetch, Sum, Value
from django.db.models.functions import Coalesce

from .models import Affectation, Tache
from .templatetags.projet_vues import codes_wbs

ZERO = Decimal("0")


def _h(valeur):
    """Heures à la française, sans zéros inutiles : 148,5 ; 8 ; 9,25."""
    from temps.templatetags.heures import heures

    return heures(valeur) or "0"


def _css(valeur):
    """Nombre pour un style CSS (largeur, flex-grow) : point décimal, jamais la virgule du format français."""
    return f"{float(valeur):.2f}"


def _pour_cent(partie, tout):
    return round(partie * 100 / tout) if tout else 0


def _taches(projet):
    affectations = Affectation.objects.filter(est_active=True).select_related("utilisateur").order_by("pk")
    return list(
        Tache.objects.filter(projet=projet)
        .annotate(heures_saisies=Coalesce(Sum("saisies_temps__heures_travaillees"), Value(ZERO), output_field=DecimalField()))
        .prefetch_related(Prefetch("affectations", queryset=affectations, to_attr="affectations_actives"))
        .order_by("pk")
    )


def _budget(projet, reel, estime_taches, aujourdhui):
    budget = projet.heures_estimees_totales or estime_taches
    consomme = _pour_cent(reel, budget)
    calendrier = None
    if projet.date_debut and projet.date_echeance and projet.date_echeance > projet.date_debut:
        duree = (projet.date_echeance - projet.date_debut).days
        ecoules = min(max((aujourdhui - projet.date_debut).days, 0), duree)
        calendrier = {"pourcent": _pour_cent(ecoules, duree), "ecoules": ecoules, "duree": duree}

    if not budget:
        pastille, classe = "Sans budget", "attente"
        phrase = "Aucun budget d'heures n'est défini pour ce projet : ajoutez des estimés à ses tâches."
    elif reel > budget:
        pastille, classe = "Hors budget", "hors"
        phrase = f"Le projet a dépassé son budget de {_h(reel - budget)} h : il a utilisé {consomme} % des heures"
        phrase += f" pour {calendrier['pourcent']} % du calendrier écoulé." if calendrier else "."
    else:
        pastille, classe = "Dans le budget", "ok"
        if calendrier and consomme > calendrier["pourcent"]:
            phrase = ("Le projet reste dans son budget, mais consomme plus vite que le temps passe. "
                      f"Il a utilisé {consomme} % des heures pour {calendrier['pourcent']} % du calendrier écoulé.")
        elif calendrier and consomme < calendrier["pourcent"] - 5:
            phrase = ("Le projet reste dans son budget et consomme moins vite que le temps passe. "
                      f"Il a utilisé {consomme} % des heures pour {calendrier['pourcent']} % du calendrier écoulé.")
        elif calendrier:
            phrase = (f"Le projet avance au rythme prévu : {consomme} % des heures "
                      f"pour {calendrier['pourcent']} % du calendrier écoulé.")
        else:
            phrase = f"Le projet reste dans son budget : il a utilisé {consomme} % des heures."

    if projet.date_echeance:
        jours = (projet.date_echeance - aujourdhui).days
        jours_restants = f"{jours} jour{'s' if jours > 1 else ''}" if jours >= 0 else "Échéance passée"
    else:
        jours_restants = "Non définie"

    return {
        "budget": budget,
        "reel": reel,
        "consomme": consomme,
        "largeur_budget": min(consomme, 100),
        "calendrier": calendrier,
        "pastille": pastille,
        "classe": classe,
        "phrase": phrase,
        "restantes": f"{_h(budget - reel)} h" if reel <= budget else f"Dépassé de {_h(reel - budget)} h",
        "jours_restants": jours_restants,
    }


def bilan_projet(projet, aujourdhui=None):
    aujourdhui = aujourdhui or date.today()
    taches = _taches(projet)
    codes = codes_wbs(projet)
    enfants = {}
    for tache in taches:
        enfants.setdefault(tache.tache_parente_id, []).append(tache)

    # Estimé et réel de chaque branche, et tâches de dernier niveau qu'elle contient.
    branche = {}

    def calculer(tache):
        sous = enfants.get(tache.pk, [])
        reel, estime, feuilles = tache.heures_saisies, ZERO, []
        for enfant in sous:
            r, e, f = calculer(enfant)
            reel, estime, feuilles = reel + r, estime + e, feuilles + f
        if not sous:
            estime, feuilles = tache.heures_estimees or ZERO, [tache]
        branche[tache.pk] = (reel, estime, feuilles)
        return reel, estime, feuilles

    lots = enfants.get(None, [])
    for lot in lots:
        calculer(lot)
    feuilles = [t for t in taches if not enfants.get(t.pk)]

    # Tâches de dernier niveau au-delà de leur estimé, du plus grand écart au plus petit.
    depassements = []
    for tache in feuilles:
        estime = tache.heures_estimees or ZERO
        if tache.heures_saisies > estime:
            personnes = [a.utilisateur for a in tache.affectations_actives]
            depassements.append({
                "tache": tache,
                "code": codes.get(tache.pk, ""),
                "personne": personnes[0] if personnes else None,
                "autres": len(personnes) - 1 if personnes else 0,
                "ecart": tache.heures_saisies - estime,
                "reel": tache.heures_saisies,
                "estime": estime,
            })
    # Du plus grand écart au plus petit ; à écart égal, du code le plus haut au plus bas (maquette : 2.1.1 puis 1.1).
    depassements.sort(key=lambda ligne: [int(n) for n in ligne["code"].split(".") if n], reverse=True)
    depassements.sort(key=lambda ligne: ligne["ecart"], reverse=True)
    for ligne in depassements:
        # Part de l'estimé et part du dépassement dans la barre « Réel sur estimé ».
        part = ligne["estime"] * 100 / ligne["reel"]
        ligne["part_estime"], ligne["part_ecart"] = _css(part), _css(100 - part)
    en_depassement = {ligne["tache"].pk for ligne in depassements}

    # Tâches parentes en dépassement : leur écart vient de leurs sous-tâches, déjà listées.
    notes = []
    for tache in taches:
        if not enfants.get(tache.pk):
            continue
        reel, estime, sous = branche.get(tache.pk, (ZERO, ZERO, []))
        venues = [codes.get(t.pk, "") for t in sous if t.pk in en_depassement]
        if reel > estime and venues:
            origine = venues[0] if len(venues) == 1 else ", ".join(venues[:-1]) + " et " + venues[-1]
            notes.append(f"{codes.get(tache.pk, '')} {tache.nom_tache} (+{_h(reel - estime)} h) n'est pas comptée à part : "
                         f"son écart vient de {origine}.")

    # Lots : même échelle pour tous (la piste la plus longue vaut le plus grand estimé ou réel).
    lignes_lots = []
    for lot in lots:
        reel, estime, _ = branche[lot.pk]
        lignes_lots.append({"tache": lot, "code": codes.get(lot.pk, ""), "reel": reel, "estime": estime,
                            "consomme": _pour_cent(reel, estime)})
    echelle = max([ligne["estime"] for ligne in lignes_lots] + [ligne["reel"] for ligne in lignes_lots] + [ZERO])
    for ligne in lignes_lots:
        ligne["largeur_estime"] = _css(ligne["estime"] * 100 / echelle if echelle else 0)
        ligne["largeur_reel"] = _css(ligne["reel"] * 100 / echelle if echelle else 0)

    # Avancement : tâches de dernier niveau par statut, dans l'ordre de la maquette.
    ordre = [Tache.Statut.TERMINEE, Tache.Statut.EN_REVISION, Tache.Statut.ACTIVE, Tache.Statut.EN_ATTENTE]
    nombres = [sum(1 for t in feuilles if t.statut_tache == statut) for statut in ordre]
    plus_grand = max(nombres + [1])
    avancement = [
        {"code": statut.value, "libelle": statut.label, "nombre": n, "largeur": _css(max(n * 100 / plus_grand, 2))}
        for statut, n in zip(ordre, nombres)
    ]

    reel_total = sum((t.heures_saisies for t in taches), ZERO)
    estime_taches = sum((t.heures_estimees or ZERO for t in feuilles), ZERO)
    return {
        "budget": _budget(projet, reel_total, estime_taches, aujourdhui),
        "depassements": depassements,
        "ecart_total": sum((ligne["ecart"] for ligne in depassements), ZERO),
        "notes_depassement": notes,
        "lots": lignes_lots,
        "echelle": echelle,
        "avancement": avancement,
        "nombre_feuilles": len(feuilles),
        "pourcent_terminees": _pour_cent(nombres[0], len(feuilles)),
    }
