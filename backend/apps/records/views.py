from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.patients.models import Patient
from apps.scheduling.models import Appointment

from . import access, services
from .serializers import EvolutionCreateSerializer


def parse_positive_int(value, name, default, maximum):
    if not value:
        return default
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise ValidationError({name: "Valor inválido."})
    if number < 1:
        raise ValidationError({name: "Informe um número maior que zero."})
    return min(number, maximum)


class EvolutionListCreateView(APIView):
    """Evoluções clínicas do paciente. Somente leitura e inclusão: o histórico é imutável."""

    def get(self, request, patient_id):
        patient = get_object_or_404(Patient, pk=patient_id, is_active=True)
        access.ensure_can_read(request.user, patient)
        page = parse_positive_int(request.query_params.get("page"), "page", 1, 100_000)
        page_size = parse_positive_int(request.query_params.get("page_size"), "page_size", 20, 50)
        return Response(
            services.list_evolutions(patient=patient, user=request.user, page=page, page_size=page_size)
        )

    def post(self, request, patient_id):
        patient = get_object_or_404(Patient, pk=patient_id, is_active=True)
        professional = access.ensure_can_write(request.user, patient)

        payload = EvolutionCreateSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        appointment_id = payload.validated_data.get("appointment")
        if appointment_id is not None and not Appointment.objects.filter(
            pk=appointment_id, patient=patient, professional=professional
        ).exists():
            raise ValidationError(
                {"appointment": "Consulta não encontrada para este paciente e profissional."}
            )

        document = services.add_evolution(
            patient=patient,
            author=request.user,
            professional=professional,
            text=payload.validated_data["text"],
            appointment_id=appointment_id,
        )
        return Response(services.serialize(document), status=status.HTTP_201_CREATED)
