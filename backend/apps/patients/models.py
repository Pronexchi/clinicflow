from django.db import models

from .validators import validate_cpf


class Patient(models.Model):
    name = models.CharField("nome", max_length=200)
    cpf = models.CharField("CPF", max_length=11, unique=True, validators=[validate_cpf])
    birth_date = models.DateField("data de nascimento")
    phone = models.CharField("telefone", max_length=20, blank=True)
    email = models.EmailField("e-mail", blank=True)
    # Remoção lógica: o registro é desativado, não apagado (rastreabilidade/LGPD).
    is_active = models.BooleanField("ativo", default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "paciente"
        verbose_name_plural = "pacientes"

    def __str__(self):
        return self.name
