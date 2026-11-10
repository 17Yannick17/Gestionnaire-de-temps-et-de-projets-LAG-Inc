from django.urls import path
from django.contrib.auth import views as auth_views

urlpatterns = [
    path(
        "connexion/",
        auth_views.LoginView.as_view(
            template_name="registration/login.html"
        ),
        name="connexion"
    ),
]