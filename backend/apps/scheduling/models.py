from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import F, Q


class Professional(models.Model):
    name = models.CharField("nome", max_length=200)
    specialty = models.CharField("especialidade", max_length=100)
    registration = models.CharField("registro no conselho", max_length=30, blank=True)
    slot_minutes = models.PositiveSmallIntegerField(
        "duração da consulta (min)",
        default=30,
        validators=[MinValueValidator(10), MaxValueValidator(120)],
    )
    # Opcional: liga o profissional a um usuário do sistema (para ver a própria agenda).
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="professional_profile",
    )
    is_active = models.BooleanField("ativo", default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "profissional"
        verbose_name_plural = "profissionais"

    def __str__(self):
        return f"{self.name} ({self.specialty})"


class Weekday(models.IntegerChoices):
    # Mesma numeração do Python: segunda = 0.
    MONDAY = 0, "Segunda-feira"
    TUESDAY = 1, "Terça-feira"
    WEDNESDAY = 2, "Quarta-feira"
    THURSDAY = 3, "Quinta-feira"
    FRIDAY = 4, "Sexta-feira"
    SATURDAY = 5, "Sábado"
    SUNDAY = 6, "Domingo"


class WorkingHours(models.Model):
    """Janela de atendimento de um profissional em um dia da semana."""

    professional = models.ForeignKey(
        Professional, on_delete=models.CASCADE, related_name="working_hours"
    )
    weekday = models.PositiveSmallIntegerField("dia da semana", choices=Weekday.choices)
    start_time = models.TimeField("início")
    end_time = models.TimeField("fim")

    class Meta:
        ordering = ["weekday", "start_time"]
        verbose_name = "horário de atendimento"
        verbose_name_plural = "horários de atendimento"
        constraints = [
            models.CheckConstraint(
                condition=Q(start_time__lt=F("end_time")),
                name="working_hours_start_before_end",
            )
        ]

    def __str__(self):
        return f"{self.professional.name} · {self.get_weekday_display()} {self.start_time:%H:%M}-{self.end_time:%H:%M}"


class AppointmentStatus(models.TextChoices):
    SCHEDULED = "scheduled", "Agendada"
    CANCELLED = "cancelled", "Cancelada"


class Appointment(models.Model):
    patient = models.ForeignKey(
        "patients.Patient", on_delete=models.PROTECT, related_name="appointments"
    )
    professional = models.ForeignKey(
        Professional, on_delete=models.PROTECT, related_name="appointments"
    )
    start = models.DateTimeField("início")
    end = models.DateTimeField("fim")
    status = models.CharField(
        max_length=20, choices=AppointmentStatus.choices, default=AppointmentStatus.SCHEDULED
    )
    notes = models.TextField("observações", blank=True)
    cancel_reason = models.CharField("motivo do cancelamento", max_length=255, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["start"]
        verbose_name = "consulta"
        verbose_name_plural = "consultas"
        indexes = [models.Index(fields=["professional", "start"])]
        constraints = [
            models.CheckConstraint(
                condition=Q(start__lt=F("end")), name="appointment_start_before_end"
            )
        ]

    def __str__(self):
        return f"{self.patient} com {self.professional.name} em {self.start:%d/%m/%Y %H:%M}"
