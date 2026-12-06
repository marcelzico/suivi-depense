from django.urls import path
from . import views

app_name = "depenses"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("cheques/", views.cheque_list, name="cheque_list"),
    path("cheques/nouveau/", views.cheque_create, name="cheque_create"),
    path("cheques/<int:pk>/", views.cheque_detail, name="cheque_detail"),
    path("cheques/<int:pk>/modifier/", views.cheque_update, name="cheque_update"),
    path("cheques/<int:pk>/supprimer/", views.cheque_delete, name="cheque_delete"),
    path("rapports/", views.rapports, name="rapports"),
    
    # depenses/urls.py
    path("depenses/<int:pk>/images/", views.depense_image_manage, name="depense_image_manage"),
    path("images/<int:pk>/supprimer/", views.depense_image_delete, name="depense_image_delete"),
    
    path("versements/", views.versement_list, name="versement_list"),
    path("versements/nouveau/", views.versement_create, name="versement_create"),
    path("versements/<int:pk>/", views.versement_detail, name="versement_detail"),
    path("versements/<int:pk>/modifier/", views.versement_update, name="versement_update"),
    path("versements/<int:pk>/supprimer/", views.versement_delete, name="versement_delete"),
]

