from django.utils import timezone
from rest_framework import serializers

from . import cpf as cpf_utils
from .models import Patient


class PatientSerializer(serializers.ModelSerializer):
    # Aceita com ou sem máscara (14 caracteres); o banco guarda só os 11 dígitos.
    cpf = serializers.CharField(max_length=14)

    class Meta:
        model = Patient
        fields = ["id", "name", "cpf", "birth_date", "phone", "email", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_cpf(self, value):
        digits = cpf_utils.normalize(value)
        if not cpf_utils.is_valid(digits):
            raise serializers.ValidationError("CPF inválido.")
        duplicated = Patient.objects.filter(cpf=digits)
        if self.instance is not None:
            duplicated = duplicated.exclude(pk=self.instance.pk)
        if duplicated.exists():
            raise serializers.ValidationError("Já existe um paciente com este CPF.")
        return digits

    def validate_birth_date(self, value):
        if value > timezone.localdate():
            raise serializers.ValidationError("A data de nascimento não pode estar no futuro.")
        return value
