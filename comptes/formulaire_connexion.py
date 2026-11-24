"""
Formulaire de connexion des écrans 06 à 08 de la maquette v3.

Il garde le comportement de Django (champs username et password, message général en cas d'échec),
et ajoute l'état d'une demande de compte : en attente (écran 07) ou refusée (écran 08).
Cet état n'est donné que si le mot de passe est le bon : un visiteur qui ne connaît pas le mot de passe
ne peut pas savoir si un courriel a un compte (même message que pour un courriel inconnu, écran 06).
"""

from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm
from django.core.exceptions import ValidationError


class FormulaireConnexion(AuthenticationForm):
    # « en_attente » ou « refusee » quand la demande de compte n'est pas approuvée ; sinon None.
    etat_demande = None
    compte_demande = None

    def clean(self):
        try:
            return super().clean()
        except ValidationError:
            self._lire_demande()
            raise

    def _lire_demande(self):
        courriel = (self.cleaned_data.get("username") or "").strip()
        mot_de_passe = self.cleaned_data.get("password") or ""
        if not courriel or not mot_de_passe:
            return
        Utilisateur = get_user_model()
        compte = Utilisateur.objects.filter(email__iexact=courriel, is_active=False).first()
        if compte is None or not compte.check_password(mot_de_passe):
            return
        statut = getattr(compte, "statut_demande", None)
        if statut == Utilisateur.StatutDemande.EN_ATTENTE:
            self.etat_demande = "en_attente"
        elif statut == Utilisateur.StatutDemande.REFUSEE:
            self.etat_demande = "refusee"
        else:
            return
        self.compte_demande = compte
