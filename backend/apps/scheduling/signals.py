"""Qualquer mudança que altere os horários livres derruba o cache do profissional.

As operações do `services.py` já invalidam depois do commit; estes sinais cobrem as
demais portas de entrada (painel admin, API de horários de atendimento, shell).
"""
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from . import services
from .models import Appointment, Professional, WorkingHours


@receiver([post_save, post_delete], sender=WorkingHours)
def invalidate_on_working_hours_change(sender, instance, **kwargs):
    services.invalidate_slots(instance.professional_id)


@receiver([post_save, post_delete], sender=Appointment)
def invalidate_on_appointment_change(sender, instance, **kwargs):
    services.invalidate_slots(instance.professional_id)


@receiver(post_save, sender=Professional)
def invalidate_on_professional_change(sender, instance, **kwargs):
    services.invalidate_slots(instance.pk)
