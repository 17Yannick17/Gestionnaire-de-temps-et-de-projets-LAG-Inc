from datetime import timedelta
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import F, Prefetch, Sum
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import redirect, render
from django.utils import timezone

from comptes.decorateurs import role_requis
from comptes.models import Role
from temps.models import FeuilleTemps, SaisieTemps

from . import modeles as regles_modeles
from .forms import ProjetCreerForm
from .models import Affectation, Projet, Tache
from .vues_taches import _reporter_erreurs


@login_required
def taches_liste(request):
    if request.user.role.code_role != Role.Code.DEVELOPPEUR:
        raise PermissionDenied

    taches = (
        Tache.objects
        .filter(
            affectations__utilisateur=request.user,
            affectations__est_active=True,
        )
        .select_related("projet", "tache_parente")
        .prefetch_related(
            Prefetch(
                "affectations",
                queryset=Affectation.objects.filter(
                    est_active=True
                ).select_related("utilisateur"),
                to_attr="affectations_actives"
            )
        )
        # Maquette v3, écran 29 : la tâche à l'échéance la plus proche en premier, les tâches sans échéance à la fin.
        .order_by(F("date_echeance").asc(nulls_last=True), "projet__code_projet", "nom_tache")
    )
    taches = list(taches)

    # Heures réelles de l'utilisateur par tâche, lues dans ses feuilles de temps (lecture seule, carte J3).
    reel_par_tache = dict(
        SaisieTemps.objects
        .filter(feuille__employe=request.user, tache__in=taches)
        .values_list("tache")
        .annotate(total=Sum("heures_travaillees"))
    )
    for tache in taches:
        tache.heures_reelles = reel_par_tache.get(tache.pk, Decimal("0"))
        if tache.heures_estimees:
            tache.avancement = round(tache.heures_reelles * 100 / tache.heures_estimees)
        else:
            tache.avancement = None
        tache.depasse = tache.avancement is not None and tache.avancement > 100

    return render(
        request,
        "projets/taches_liste.html",
        {
            "taches": taches,
            # Écran 29 : tâches ouvertes à la saisie, puis tâches terminées en consultation seulement.
            "taches_actives": [t for t in taches if t.statut_tache != Tache.Statut.TERMINEE],
            "taches_fermees": [t for t in taches if t.statut_tache == Tache.Statut.TERMINEE],
            "semaine": _ma_semaine(request.user),
        },
    )


HEURES_PAR_SEMAINE = Decimal("40")


def _ma_semaine(utilisateur):
    """
    Carte « Ma semaine » de l'écran 29 (lecture seule) : semaine ISO en cours, statut des feuilles de temps,
    heures saisies sur 40 h et jours ouvrables déjà passés sans saisie.
    La saisie elle-même viendra avec l'écran de feuille de temps.
    """
    aujourdhui = timezone.localdate()
    annee, numero, _ = aujourdhui.isocalendar()
    lundi = aujourdhui - timedelta(days=aujourdhui.weekday())
    dimanche = lundi + timedelta(days=6)

    feuilles = FeuilleTemps.objects.filter(employe=utilisateur, annee=annee, semaine_numero=numero)
    statuts = set(feuilles.values_list("statut", flat=True))
    # Une semaine peut avoir une feuille par projet : on affiche le statut qui demande le plus d'attention.
    for statut in (FeuilleTemps.Statut.REFUSEE, FeuilleTemps.Statut.BROUILLON,
                   FeuilleTemps.Statut.SOUMISE, FeuilleTemps.Statut.APPROUVEE):
        if statut in statuts:
            statut_semaine = statut
            break
    else:
        statut_semaine = None

    saisies = SaisieTemps.objects.filter(feuille__employe=utilisateur, date_saisie__range=(lundi, dimanche))
    total = saisies.aggregate(total=Sum("heures_travaillees"))["total"] or Decimal("0")
    jours_saisis = set(saisies.values_list("date_saisie", flat=True))
    jours_vides = [
        lundi + timedelta(days=i) for i in range(5)
        if lundi + timedelta(days=i) <= aujourdhui and lundi + timedelta(days=i) not in jours_saisis
    ]

    return {
        "numero": numero,
        "lundi": lundi,
        "dimanche": dimanche,
        "aujourdhui": aujourdhui,
        "statut": statut_semaine,
        "statut_libelle": FeuilleTemps.Statut(statut_semaine).label if statut_semaine else "Aucune feuille",
        "total": total,
        "objectif": HEURES_PAR_SEMAINE,
        "pourcentage": min(100, round(total * 100 / HEURES_PAR_SEMAINE)),
        "jours_vides": jours_vides,
    }


@role_requis(
    Role.Code.ADMIN,
    Role.Code.GESTIONNAIRE,
    message="Le tableau de bord est réservé aux administrateurs et aux gestionnaires de projet."
)
def tableau_de_bord(request):
    """
    Tableau de bord du gestionnaire (carte A1 ; écran 40 de la maquette v3).
    Variable « projets » : les projets du gestionnaire connecté, sans les modèles, triés par échéance
    (les projets sans échéance à la fin), puis par code. Ils alimentent le choix du projet affiché.
    Variable « projet » : le projet affiché, choisi par ?projet=<id> parmi « projets », sinon le premier.
    Variable « bilan » : budget et calendrier, tâches en dépassement, lots et avancement (projets/bilan.py).
    Gabarit : projets/tableau_de_bord.html.
    """
    from .bilan import bilan_projet

    projets = Projet.objects.filter(est_template=False)

    if request.user.role.code_role != Role.Code.ADMIN:
        projets = projets.filter(gestionnaire=request.user)

    projets = list(
        projets.order_by(
            F("date_echeance").asc(nulls_last=True),
            "code_projet"
        )
    )
    demande = request.GET.get("projet", "")
    projet = next((p for p in projets if str(p.pk) == demande), projets[0] if projets else None)
    contexte = {"projets": projets, "projet": projet, "maintenant": timezone.localtime()}
    if projet is not None:
        contexte["bilan"] = bilan_projet(projet, timezone.localdate())
    return render(request, "projets/tableau_de_bord.html", contexte)


@login_required
def projets_liste(request):
    """
    Écran Projets (PNG 23 de la maquette v3) : tous les projets de LAG Inc., en cartes.
    Gestionnaire : « Mes projets » (il en est le gestionnaire) puis « Autres gestionnaires » (lecture seule).
    Administrateur : tous les projets, accès complet.
    Chaque projet porte heures_reelles (somme des saisies de ses tâches) et pourcentage du budget d'heures.
    """
    from django.db.models import DecimalField, Value
    from django.db.models.functions import Coalesce

    from .acces import est_admin, est_gestionnaire, exiger

    exiger(est_admin(request.user) or est_gestionnaire(request.user), "L'écran Projets est réservé aux gestionnaires et à l'administrateur.")
    projets = list(
        Projet.objects.filter(est_template=False)
        .select_related("gestionnaire")
        .annotate(heures_reelles=Coalesce(Sum("taches__saisies_temps__heures_travaillees"), Value(Decimal("0")),
                                          output_field=DecimalField()))
        .order_by("pk")
    )
    for projet in projets:
        budget = projet.heures_estimees_totales or 0
        projet.pourcentage = round(projet.heures_reelles * 100 / budget) if budget else 0
    administrateur = est_admin(request.user)
    return render(request, "projets/projets_liste.html", {
        "administrateur": administrateur,
        "mes_projets": projets if administrateur else [p for p in projets if p.gestionnaire_id == request.user.pk],
        "autres_projets": [] if administrateur else [p for p in projets if p.gestionnaire_id != request.user.pk],
        "nombre_projets": len(projets),
    })


def _responsable(gestionnaire):
    """Fin du message de création quand l'administrateur a choisi le gestionnaire du projet."""
    if gestionnaire is None:
        return ""
    nom = f"{gestionnaire.first_name} {gestionnaire.last_name}".strip() or gestionnaire.email
    return f" Gestionnaire responsable : {nom}."


@role_requis(
    Role.Code.GESTIONNAIRE, Role.Code.ADMIN, message="Seuls un gestionnaire et l'administrateur peuvent créer un projet."
)
def projet_creer(request):
    """
    Création d'un projet par un gestionnaire ou par l'administrateur (cartes A1 et A2 du Sprint 2, A3 et A4 du Sprint 5).
    Variable « form » : ProjetCreerForm, les six champs du contrat C0 (section 5) plus la section 4 « Modèle » :
    liste « modele » (vide : aucun modèle) et case « enregistrer_modele ». Variable « modeles » : la liste des modèles.
    Gestionnaire du projet : l'utilisateur connecté ; pour l'administrateur, la personne choisie dans la liste
    « gestionnaire » (US-65, D7), qui n'existe que dans son formulaire.
    Après l'enregistrement : message et retour au tableau de bord (à la liste des projets pour l'administrateur,
    qui n'a pas de tableau de bord) ; si la case est cochée, écran « Enregistrer
    comme modèle » pour choisir le code du modèle (un code unique : il n'est pas inventé par l'application).
    Gabarit : projets/projet_creer.html (écran : cartes J2 et J3).
    """
    if request.method == "POST":
        form = ProjetCreerForm(request.POST, utilisateur=request.user)
        if form.is_valid():
            donnees = form.cleaned_data
            modele = donnees["modele"]
            # Choisi par l'administrateur ; None pour un gestionnaire, qui devient lui-même responsable.
            gestionnaire = donnees.get("gestionnaire")
            projet = None
            if modele is None:
                projet = form.save(commit=False)
                projet.gestionnaire = gestionnaire or request.user
                projet.save()
                messages.success(request, f"Projet {projet.code_projet} créé.{_responsable(gestionnaire)}")
            else:
                try:
                    # Règles Y3 : le projet reprend l'arbre des tâches et les estimations du modèle,
                    # statuts « En attente », sans affectations ni heures. Le modèle n'est pas modifié.
                    projet = regles_modeles.creer_projet_depuis_modele(
                        acteur=request.user,
                        modele=modele,
                        code_projet=donnees["code_projet"],
                        titre=donnees["titre"],
                        # Laissée vide, la description reprend celle du modèle.
                        description=donnees["description"] or None,
                        heures_estimees_totales=donnees["heures_estimees_totales"],
                        date_debut=donnees["date_debut"],
                        date_echeance=donnees["date_echeance"],
                        gestionnaire=gestionnaire,
                    )
                except ValidationError as erreur:
                    _reporter_erreurs(form, erreur)
                else:
                    nombre = projet.taches.count()
                    copiees = f"{nombre} tâche{'s' if nombre > 1 else ''} copiée{'s' if nombre > 1 else ''}"
                    messages.success(
                        request,
                        f"Projet {projet.code_projet} créé à partir du modèle {modele.code_projet} ({copiees}).{_responsable(gestionnaire)}",
                    )
            if projet is not None:
                # Redirection après l'envoi : un rechargement ne recrée pas le projet.
                if donnees["enregistrer_modele"]:
                    messages.info(request, "Choisissez maintenant le code et le nom du modèle.")
                    return redirect("projet_modele", projet_id=projet.pk)
                return redirect("tableau_de_bord" if gestionnaire is None else "projets_liste")
    else:
        form = ProjetCreerForm(utilisateur=request.user)

    modeles = Projet.objects.filter(est_template=True).select_related("gestionnaire").order_by("code_projet", "pk")
    return render(request, "projets/projet_creer.html", {"form": form, "modeles": modeles})
