"""
Vues des approbations du gestionnaire (Sprint 4). Contrat : docs/sprint4/contrat_ecrans.md.

Carte A1 : adresses et droits d'accès. Carte A3 : listes des feuilles, détail, approbation et refus,
branchés sur les règles de temps/services.py (carte Y2). Les services revérifient les droits.
"""

from datetime import date, timedelta
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db.models import DecimalField, Sum, Value
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from projets.acces import est_admin, exiger

from . import services
from .acces import peut_consulter_feuille, peut_traiter_feuille, peut_voir_approbations
from .models import FeuilleTemps, SaisieTemps

HORS_PERIMETRE = "Vous ne pouvez traiter que les feuilles des projets dont vous êtes responsable."


def _feuille(feuille_id):
    # select_related : lit la feuille, l'employé, le projet et l'approbateur en une seule requête.
    return get_object_or_404(
        FeuilleTemps.objects.select_related("employe", "projet", "projet__gestionnaire", "approbateur"), pk=feuille_id
    )


def _description(feuille):
    return f"{feuille.employe} ({feuille.projet.code_projet}, semaine {feuille.semaine_numero})"


def _perimetre(utilisateur):
    """Feuilles que l'utilisateur peut traiter, avec leur total : ses projets, ou tout pour l'admin (énoncé 2.2, US-71)."""
    feuilles = (
        FeuilleTemps.objects.select_related("employe", "projet", "projet__gestionnaire", "approbateur")
        # Total de chaque feuille calculé par la base, en une seule requête pour toute la liste.
        .annotate(
            total_heures=Coalesce(Sum("saisies__heures_travaillees"), Value(Decimal("0")), output_field=DecimalField())
        )
    )
    if not est_admin(utilisateur):
        feuilles = feuilles.filter(projet__gestionnaire=utilisateur)
    return feuilles


def _semaine(texte, defaut):
    """Semaine demandée par ?semaine=AAAA-SS (ex. 2026-45) ; sinon la semaine par défaut."""
    try:
        annee, numero = (int(partie) for partie in str(texte).split("-"))
        date.fromisocalendar(annee, numero, 1)
    except (TypeError, ValueError):
        return defaut
    return annee, numero


def _navigation(annee, semaine):
    """Semaine affichée et ses voisines, pour la pastille « ‹ Semaine 45 › » du bandeau (PNG 35)."""
    lundi = date.fromisocalendar(annee, semaine, 1)
    precedente = (lundi - timedelta(days=7)).isocalendar()
    suivante = (lundi + timedelta(days=7)).isocalendar()
    return {
        "annee": annee,
        "semaine": semaine,
        "lundi": lundi,
        "dimanche": lundi + timedelta(days=6),
        "precedente": f"{precedente[0]}-{precedente[1]}",
        "suivante": f"{suivante[0]}-{suivante[1]}",
    }


def _file(perimetre, annee, semaine):
    """File de révision d'une semaine (PNG 35, à gauche) : feuilles à réviser, puis feuilles traitées."""
    de_la_semaine = perimetre.filter(annee=annee, semaine_numero=semaine)
    a_reviser = list(de_la_semaine.filter(statut=FeuilleTemps.Statut.SOUMISE).order_by("date_soumission", "pk"))
    traitees = list(
        de_la_semaine.filter(statut__in=[FeuilleTemps.Statut.APPROUVEE, FeuilleTemps.Statut.REFUSEE])
        .order_by("-date_decision", "-pk")
    )
    return {"a_reviser": a_reviser, "traitees": traitees, "total": len(a_reviser) + len(traitees)}


def _detail(feuille, saisies):
    """
    Données de la feuille choisie (PNG 35, à droite) : chiffres, points à vérifier, étapes,
    heures par jour (une couleur par tâche), tableau par tâche et notes de saisie.
    """
    from projets.templatetags.projet_vues import code_wbs

    from .templatetags.heures import heures

    lundi = date.fromisocalendar(feuille.annee, feuille.semaine_numero, 1)

    # Tâches dans l'ordre de leur première saisie de la semaine ; une couleur chacune.
    taches = {}
    for saisie in saisies:
        ligne = taches.setdefault(saisie.tache_id, {"tache": saisie.tache, "semaine": Decimal("0")})
        ligne["semaine"] += saisie.heures_travaillees
    cumuls = {
        ligne["tache_id"]: ligne["total"]
        for ligne in SaisieTemps.objects.filter(tache_id__in=list(taches)).values("tache_id").annotate(total=Sum("heures_travaillees"))
    }
    for rang, ligne in enumerate(taches.values()):
        tache = ligne["tache"]
        estime = tache.heures_estimees or Decimal("0")
        reel = cumuls.get(tache.pk, Decimal("0"))
        ligne.update(
            couleur=rang % 5,
            code=code_wbs(tache),
            reel=reel,
            estime=estime,
            pourcentage=round(reel * 100 / estime) if estime else 0,
            depasse=reel > estime,
            ecart=reel - estime,
        )

    # Heures par jour, empilées par tâche.
    jours = []
    for decalage in range(7):
        jour = lundi + timedelta(days=decalage)
        segments = []
        for ligne in taches.values():
            heures_jour = sum(
                (s.heures_travaillees for s in saisies if s.date_saisie == jour and s.tache_id == ligne["tache"].pk),
                Decimal("0"),
            )
            if heures_jour:
                segments.append({"couleur": ligne["couleur"], "heures": heures_jour})
        jours.append({
            "date": jour,
            "total": sum((segment["heures"] for segment in segments), Decimal("0")),
            "segments": segments,
        })
    # Hauteur de chaque segment en pixels, sur une piste de 168 px (8 h = 168 px, comme la maquette).
    echelle = max([Decimal("8")] + [jour["total"] for jour in jours])
    for jour in jours:
        for segment in jour["segments"]:
            segment["hauteur"] = max(round(segment["heures"] * 168 / echelle) - 2, 2)

    # Points à vérifier (PNG 35) : d'abord ce qui demande un regard, puis ce qui est conforme.
    from django.utils.formats import date_format

    alertes = []
    for jour in jours:
        if jour["total"] > 8:
            alertes.append({
                "titre": f"{date_format(jour['date'], 'l j N').capitalize()} : {heures(jour['total'])} h.",
                "detail": f"{heures(jour['total'] - 8)} h au-dessus du maximum de 8 h.",
            })
    for ligne in taches.values():
        if ligne["depasse"]:
            alertes.append({
                "titre": f"{ligne['code']} {ligne['tache'].nom_tache} dépasse son estimé de {heures(ligne['ecart'])} h.",
                "detail": f"{heures(ligne['reel'])} h réelles sur {heures(ligne['estime'])} h estimées, "
                          f"dont {heures(ligne['semaine'])} h cette semaine.",
            })
    sans_note = [s for s in saisies if not s.commentaire.strip()]
    for saisie in sans_note:
        alertes.append({
            "titre": f"Saisie sans note : {date_format(saisie.date_saisie, 'D. j N')} · {code_wbs(saisie.tache)}.",
            "detail": f"{heures(saisie.heures_travaillees)} h sans description.",
        })
    conformes = []
    maximum = max([jour["total"] for jour in jours] + [Decimal("0")])
    if maximum <= 8:
        conformes.append({"titre": "Aucun jour au-dessus de 8 h.", "detail": f"Maximum de la semaine : {heures(maximum) or '0'} h."})
    if not any(ligne["depasse"] for ligne in taches.values()):
        conformes.append({"titre": "Aucune tâche au-delà de son estimé.", "detail": ""})
    if not sans_note:
        conformes.append({"titre": "Toutes les saisies ont une note.", "detail": f"{len(saisies)} saisies sur {len(saisies)}."})
    # Rien à signaler : la maquette affiche une seule phrase, sans liste.
    points = [dict(point, alerte=True) for point in alertes] + [dict(point, alerte=False) for point in conformes] if alertes else []

    dates = sorted({s.date_saisie for s in saisies})
    return {
        "taches": list(taches.values()),
        "jours": jours,
        "points": points,
        "nombre_alertes": len(alertes),
        "nombre_jours": len(dates),
        "premiere_date": dates[0] if dates else None,
        "derniere_date": dates[-1] if dates else None,
        "notes": [s for s in saisies if s.commentaire.strip()],
        "lundi": lundi,
        "dimanche": lundi + timedelta(days=6),
    }


def _ecran(request, perimetre, annee, semaine, feuille):
    """Contexte commun de l'écran d'approbation (PNG 35 à 37) : file de la semaine et feuille choisie."""
    contexte = {
        # Contrat des écrans (A3) : toutes les feuilles à traiter et traitées, toutes semaines confondues.
        "a_traiter": list(perimetre.filter(statut=FeuilleTemps.Statut.SOUMISE).order_by("date_soumission", "pk")),
        "traitees": list(
            perimetre.filter(statut__in=[FeuilleTemps.Statut.APPROUVEE, FeuilleTemps.Statut.REFUSEE])
            .order_by("-date_decision", "-pk")
        ),
        "navigation": _navigation(annee, semaine),
        "file": _file(perimetre, annee, semaine),
        "feuille": feuille,
    }
    if feuille is not None:
        saisies = list(
            feuille.saisies.select_related("tache", "tache__tache_parente", "tache__projet")
            .order_by("date_saisie", "tache__nom_tache", "pk")
        )
        contexte.update(
            saisies=saisies,
            total_heures=sum((s.heures_travaillees for s in saisies), Decimal("0")),
            detail=_detail(feuille, saisies),
            # Les boutons Approuver / Refuser n'apparaissent que si l'utilisateur a le droit ET que la feuille est à traiter.
            peut_decider=peut_traiter_feuille(request.user, feuille) and feuille.statut == FeuilleTemps.Statut.SOUMISE,
        )
    return contexte


@login_required
def approbations(request):
    """
    Écran d'approbation d'une semaine (US-39, PNG 35) : file de révision à gauche, feuille choisie à droite.
    ?semaine=AAAA-SS choisit la semaine ; par défaut, celle de la plus ancienne feuille à réviser, sinon la semaine en cours.
    """
    exiger(peut_voir_approbations(request.user), "Les approbations sont réservées aux gestionnaires.")
    perimetre = _perimetre(request.user)
    plus_ancienne = (
        perimetre.filter(statut=FeuilleTemps.Statut.SOUMISE).order_by("annee", "semaine_numero", "date_soumission").first()
    )
    if plus_ancienne:
        defaut = (plus_ancienne.annee, plus_ancienne.semaine_numero)
    else:
        defaut = tuple(date.today().isocalendar()[:2])
    annee, semaine = _semaine(request.GET.get("semaine"), defaut)
    file = _file(perimetre, annee, semaine)
    choisie = (file["a_reviser"] or file["traitees"] or [None])[0]
    return render(request, "temps/approbations.html", _ecran(request, perimetre, annee, semaine, choisie))


@login_required
def feuille_detail(request, feuille_id):
    """
    Une feuille dans l'écran d'approbation (US-40, US-42, PNG 35 à 37), avec la file de sa semaine.
    Le développeur qui consulte sa propre feuille la voit seule, sans file de révision.
    """
    feuille = _feuille(feuille_id)
    exiger(peut_consulter_feuille(request.user, feuille), HORS_PERIMETRE)
    gestion = peut_traiter_feuille(request.user, feuille) and peut_voir_approbations(request.user)
    if gestion:
        perimetre = _perimetre(request.user)
    else:
        perimetre = FeuilleTemps.objects.filter(pk=feuille.pk)
    contexte = _ecran(request, perimetre, feuille.annee, feuille.semaine_numero, feuille)
    if not gestion:
        contexte["file"] = None
    return render(request, "temps/feuille_detail.html", contexte)


@login_required
@require_POST
def feuille_approuver(request, feuille_id):
    """Approuver une feuille soumise (US-41, US-42, US-71). La feuille devient définitive (US-44)."""
    feuille = _feuille(feuille_id)
    # Droit revérifié ici : un bouton caché n'empêche pas d'envoyer la requête à la main.
    exiger(peut_traiter_feuille(request.user, feuille), HORS_PERIMETRE)
    try:
        services.approuver(acteur=request.user, feuille=feuille)
    except ValidationError as erreur:
        # Par exemple une feuille déjà traitée depuis une autre fenêtre : on revient sur son détail.
        messages.error(request, " ".join(erreur.messages))
        return redirect("feuille_detail", feuille_id=feuille.pk)
    messages.success(request, f"Feuille de {_description(feuille)} approuvée.")
    # PNG 37 : la feuille approuvée reste affichée, verrouillée et sans boutons ; la file de gauche propose la suivante.
    # (Revenir sur la semaine affichait la feuille suivante, souvent du même développeur : on croyait que rien n'avait changé.)
    return redirect("feuille_detail", feuille_id=feuille.pk)


@login_required
@require_POST
def feuille_refuser(request, feuille_id):
    """Refuser une feuille soumise avec un motif (US-41, US-43). Champ : motif. La feuille redevient modifiable."""
    feuille = _feuille(feuille_id)
    exiger(peut_traiter_feuille(request.user, feuille), HORS_PERIMETRE)
    try:
        services.refuser(acteur=request.user, feuille=feuille, motif=request.POST.get("motif", ""))
    except ValidationError as erreur:
        # Motif vide ou feuille déjà traitée : on revient sur le détail, au formulaire de refus.
        messages.error(request, " ".join(erreur.messages))
        return redirect(reverse("feuille_detail", args=[feuille.pk]) + "#refus")
    messages.success(request, f"Feuille de {_description(feuille)} refusée. Le développeur verra votre motif.")
    # Comme pour l'approbation : la feuille refusée reste affichée, avec son motif.
    return redirect("feuille_detail", feuille_id=feuille.pk)
