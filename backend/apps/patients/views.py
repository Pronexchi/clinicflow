import re

from rest_framework import viewsets
from rest_framework.filters import OrderingFilter, SearchFilter

from . import cpf as cpf_utils
from .models import Patient
from .permissions import PatientPermission
from .serializers import PatientSerializer

MASKED_CPF = re.compile(r"^\d{3}\.\d{3}\.\d{3}-\d{2}$")


class PatientSearchFilter(SearchFilter):
    """Busca por nome, CPF, telefone ou e-mail; CPF com máscara também funciona."""

    def get_search_terms(self, request):
        terms = super().get_search_terms(request)
        return [cpf_utils.normalize(t) if MASKED_CPF.match(t) else t for t in terms]


class PatientViewSet(viewsets.ModelViewSet):
    queryset = Patient.objects.filter(is_active=True)
    serializer_class = PatientSerializer
    permission_classes = [PatientPermission]
    filter_backends = [PatientSearchFilter, OrderingFilter]
    search_fields = ["name", "cpf", "phone", "email"]
    ordering_fields = ["name", "birth_date", "created_at"]
    ordering = ["name"]

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save(update_fields=["is_active", "updated_at"])
