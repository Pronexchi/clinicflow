from rest_framework import serializers

from apps.users.models import Role, User

from .models import Appointment, Professional, WorkingHours


class ProfessionalSerializer(serializers.ModelSerializer):
    user = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(role=Role.PROFESSIONAL), allow_null=True, required=False
    )

    class Meta:
        model = Professional
        fields = ["id", "name", "specialty", "registration", "slot_minutes", "user"]
        read_only_fields = ["id"]

    def validate_user(self, value):
        if value is None:
            return value
        taken = Professional.objects.filter(user=value)
        if self.instance is not None:
            taken = taken.exclude(pk=self.instance.pk)
        if taken.exists():
            raise serializers.ValidationError("Este usuário já está ligado a outro profissional.")
        return value


class WorkingHoursSerializer(serializers.ModelSerializer):
    class Meta:
        model = WorkingHours
        fields = ["id", "professional", "weekday", "start_time", "end_time"]
        read_only_fields = ["id"]

    def validate(self, attrs):
        current = self.instance
        professional = attrs.get("professional", getattr(current, "professional", None))
        weekday = attrs.get("weekday", getattr(current, "weekday", None))
        start = attrs.get("start_time", getattr(current, "start_time", None))
        end = attrs.get("end_time", getattr(current, "end_time", None))

        if start >= end:
            raise serializers.ValidationError(
                {"end_time": "O horário final precisa ser maior que o inicial."}
            )

        overlapping = WorkingHours.objects.filter(
            professional=professional, weekday=weekday, start_time__lt=end, end_time__gt=start
        )
        if current is not None:
            overlapping = overlapping.exclude(pk=current.pk)
        if overlapping.exists():
            raise serializers.ValidationError(
                "Este horário se sobrepõe a outro já cadastrado para o mesmo dia."
            )
        return attrs


class AppointmentSerializer(serializers.ModelSerializer):
    patient_name = serializers.CharField(source="patient.name", read_only=True)
    professional_name = serializers.CharField(source="professional.name", read_only=True)
    specialty = serializers.CharField(source="professional.specialty", read_only=True)

    class Meta:
        model = Appointment
        fields = [
            "id",
            "patient",
            "patient_name",
            "professional",
            "professional_name",
            "specialty",
            "start",
            "end",
            "status",
            "notes",
            "cancel_reason",
            "created_at",
        ]
        # O fim é calculado pela duração da consulta do profissional.
        read_only_fields = ["id", "end", "status", "cancel_reason", "created_at"]


class CancelSerializer(serializers.Serializer):
    reason = serializers.CharField(required=False, allow_blank=True, max_length=255, default="")


class RescheduleSerializer(serializers.Serializer):
    start = serializers.DateTimeField()


class SlotSerializer(serializers.Serializer):
    start = serializers.DateTimeField()
    end = serializers.DateTimeField()
