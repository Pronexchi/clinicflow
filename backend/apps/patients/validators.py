from django.core.exceptions import ValidationError

from . import cpf


def validate_cpf(value):
    if not cpf.is_valid(value):
        raise ValidationError("CPF inválido.")
