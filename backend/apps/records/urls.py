from django.urls import path

from .views import EvolutionListCreateView

urlpatterns = [
    path(
        "patients/<int:patient_id>/evolutions/",
        EvolutionListCreateView.as_view(),
        name="patient-evolutions",
    ),
]
