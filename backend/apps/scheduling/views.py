from datetime import date

from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.filters import SearchFilter
from rest_framework.response import Response

from apps.users.models import Role

from . import services
from .models import Appointment, Professional, WorkingHours
from .permissions import AdminWritesStaffReads, AppointmentPermission
from .serializers import (
    AppointmentSerializer,
    CancelSerializer,
    ProfessionalSerializer,
    RescheduleSerializer,
    SlotSerializer,
    WorkingHoursSerializer,
)


def parse_date(value, name, required=False):
    if not value:
        if required:
            raise ValidationError({name: "Informe a data no formato AAAA-MM-DD."})
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ValidationError({name: "Data inválida. Use o formato AAAA-MM-DD."})


def parse_int(value, name):
    try:
        return int(value)
    except (TypeError, ValueError):
        raise ValidationError({name: "Valor inválido."})


class ProfessionalViewSet(viewsets.ModelViewSet):
    queryset = Professional.objects.filter(is_active=True)
    serializer_class = ProfessionalSerializer
    permission_classes = [AdminWritesStaffReads]
    filter_backends = [SearchFilter]
    search_fields = ["name", "specialty"]

    def perform_destroy(self, instance):
        # Remoção lógica: o histórico de consultas continua íntegro.
        instance.is_active = False
        instance.save(update_fields=["is_active", "updated_at"])

    @action(detail=True, methods=["get"])
    def slots(self, request, pk=None):
        """Horários livres do profissional em um dia: ?date=AAAA-MM-DD."""
        professional = self.get_object()
        day = parse_date(request.query_params.get("date"), "date", required=True)
        data = [{"start": s, "end": e} for s, e in services.cached_free_slots(professional, day)]
        return Response(SlotSerializer(data, many=True).data)


class WorkingHoursViewSet(viewsets.ModelViewSet):
    serializer_class = WorkingHoursSerializer
    permission_classes = [AdminWritesStaffReads]

    def get_queryset(self):
        queryset = WorkingHours.objects.all()
        professional = self.request.query_params.get("professional")
        if self.action == "list" and professional:
            queryset = queryset.filter(professional_id=parse_int(professional, "professional"))
        return queryset


class AppointmentViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = AppointmentSerializer
    permission_classes = [AppointmentPermission]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Appointment.objects.none()

        queryset = Appointment.objects.select_related("patient", "professional")
        user = self.request.user
        # O profissional de saúde só enxerga a própria agenda.
        if user.role == Role.PROFESSIONAL and not user.is_admin_role:
            queryset = queryset.filter(professional__user=user)

        if self.action != "list":
            return queryset

        params = self.request.query_params
        if params.get("professional"):
            queryset = queryset.filter(
                professional_id=parse_int(params["professional"], "professional")
            )
        if params.get("patient"):
            queryset = queryset.filter(patient_id=parse_int(params["patient"], "patient"))
        if params.get("status"):
            queryset = queryset.filter(status=params["status"])
        day = parse_date(params.get("date"), "date")
        if day:
            queryset = queryset.filter(start__date=day)
        date_from = parse_date(params.get("date_from"), "date_from")
        if date_from:
            queryset = queryset.filter(start__date__gte=date_from)
        date_to = parse_date(params.get("date_to"), "date_to")
        if date_to:
            queryset = queryset.filter(start__date__lte=date_to)
        return queryset

    def perform_create(self, serializer):
        data = serializer.validated_data
        serializer.instance = services.book_appointment(
            patient=data["patient"],
            professional=data["professional"],
            start=data["start"],
            notes=data.get("notes", ""),
            created_by=self.request.user,
        )

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        appointment = self.get_object()
        payload = CancelSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        services.cancel_appointment(appointment, payload.validated_data["reason"])
        return Response(AppointmentSerializer(appointment).data)

    @action(detail=True, methods=["post"])
    def reschedule(self, request, pk=None):
        appointment = self.get_object()
        payload = RescheduleSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        services.reschedule_appointment(appointment, payload.validated_data["start"])
        return Response(AppointmentSerializer(appointment).data)
