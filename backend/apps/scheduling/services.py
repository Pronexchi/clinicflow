"""Regras de negócio da agenda (reserva, remarcação, cancelamento e horários livres)."""
from datetime import date, datetime, time, timedelta
from time import time_ns

from django.core.cache import cache
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import Appointment, AppointmentStatus, Professional

SLOTS_CACHE_SECONDS = 60


def _scheduled():
    return Appointment.objects.filter(status=AppointmentStatus.SCHEDULED)


def _fits_working_hours(professional: Professional, start: datetime, end: datetime) -> bool:
    """O horário precisa caber numa janela de atendimento e respeitar a grade de consultas."""
    local_start = timezone.localtime(start)
    local_end = timezone.localtime(end)
    if local_start.date() != local_end.date():
        return False
    if local_start.second or local_start.microsecond:
        return False

    windows = professional.working_hours.filter(weekday=local_start.weekday())
    start_minutes = local_start.hour * 60 + local_start.minute
    for window in windows:
        window_start = window.start_time.hour * 60 + window.start_time.minute
        if (
            window.start_time <= local_start.time()
            and local_end.time() <= window.end_time
            and (start_minutes - window_start) % professional.slot_minutes == 0
        ):
            return True
    return False


def _validate_slot(*, professional, patient, start, end, exclude_id=None):
    if not professional.is_active:
        raise ValidationError({"professional": "Este profissional está inativo."})
    if not patient.is_active:
        raise ValidationError({"patient": "Este paciente está inativo."})
    if start <= timezone.now():
        raise ValidationError({"start": "O horário precisa estar no futuro."})
    if not _fits_working_hours(professional, start, end):
        raise ValidationError(
            {"start": "Horário fora do expediente ou fora da grade de consultas do profissional."}
        )

    overlapping = _scheduled().filter(start__lt=end, end__gt=start)
    if exclude_id is not None:
        overlapping = overlapping.exclude(pk=exclude_id)

    if overlapping.filter(professional=professional).exists():
        raise ValidationError({"start": "O profissional já tem uma consulta neste horário."})
    if overlapping.filter(patient=patient).exists():
        raise ValidationError({"patient": "O paciente já tem uma consulta neste horário."})


# ----------------------------- cache dos horários livres -----------------------------
#
# Cada profissional tem uma "versão" no Redis. A chave de cada dia inclui essa versão,
# então invalidar tudo do profissional é só trocar a versão (as chaves antigas expiram
# sozinhas pelo TTL). Assim não é preciso saber quais datas estão em cache.


def _version_key(professional_id: int) -> str:
    return f"slots:version:{professional_id}"


def _slots_version(professional_id: int):
    key = _version_key(professional_id)
    version = cache.get(key)
    if version is None:
        cache.add(key, time_ns(), timeout=None)
        version = cache.get(key) or 0
    return version


def slots_cache_key(professional_id: int, day: date) -> str:
    return f"slots:{professional_id}:v{_slots_version(professional_id)}:{day.isoformat()}"


def invalidate_slots(professional_id: int) -> None:
    cache.set(_version_key(professional_id), time_ns(), timeout=None)


def cached_free_slots(professional: Professional, day: date) -> list[tuple[datetime, datetime]]:
    key = slots_cache_key(professional.pk, day)
    cached = cache.get(key)
    if cached is not None:
        return [(datetime.fromisoformat(s), datetime.fromisoformat(e)) for s, e in cached]
    slots = free_slots(professional, day)
    cache.set(key, [(s.isoformat(), e.isoformat()) for s, e in slots], SLOTS_CACHE_SECONDS)
    return slots


# ------------------------------------ operações ------------------------------------


def book_appointment(*, patient, professional, start, notes="", created_by=None) -> Appointment:
    with transaction.atomic():
        # Trava a linha do profissional: duas reservas simultâneas dele são processadas
        # uma de cada vez, então a checagem de conflito abaixo não sofre corrida.
        Professional.objects.select_for_update().get(pk=professional.pk)
        end = start + timedelta(minutes=professional.slot_minutes)
        _validate_slot(professional=professional, patient=patient, start=start, end=end)
        appointment = Appointment.objects.create(
            patient=patient,
            professional=professional,
            start=start,
            end=end,
            notes=notes,
            created_by=created_by,
        )
    # Depois do commit, para ninguém recachear o estado antigo.
    invalidate_slots(professional.pk)
    return appointment


def reschedule_appointment(appointment: Appointment, start: datetime) -> Appointment:
    if appointment.status != AppointmentStatus.SCHEDULED:
        raise ValidationError({"detail": "Somente consultas agendadas podem ser remarcadas."})
    with transaction.atomic():
        professional = Professional.objects.select_for_update().get(pk=appointment.professional_id)
        end = start + timedelta(minutes=professional.slot_minutes)
        _validate_slot(
            professional=professional,
            patient=appointment.patient,
            start=start,
            end=end,
            exclude_id=appointment.pk,
        )
        appointment.start = start
        appointment.end = end
        appointment.save(update_fields=["start", "end", "updated_at"])
    invalidate_slots(appointment.professional_id)
    return appointment


def cancel_appointment(appointment: Appointment, reason: str = "") -> Appointment:
    if appointment.status == AppointmentStatus.CANCELLED:
        raise ValidationError({"detail": "Esta consulta já foi cancelada."})
    appointment.status = AppointmentStatus.CANCELLED
    appointment.cancel_reason = reason
    appointment.save(update_fields=["status", "cancel_reason", "updated_at"])
    invalidate_slots(appointment.professional_id)
    return appointment


def free_slots(professional: Professional, day: date) -> list[tuple[datetime, datetime]]:
    """Horários livres do profissional em um dia (somente no futuro)."""
    tz = timezone.get_current_timezone()
    now = timezone.now()
    step = timedelta(minutes=professional.slot_minutes)

    day_start = timezone.make_aware(datetime.combine(day, time.min), tz)
    day_end = timezone.make_aware(datetime.combine(day + timedelta(days=1), time.min), tz)
    busy = list(
        _scheduled()
        .filter(professional=professional, start__lt=day_end, end__gt=day_start)
        .values_list("start", "end")
    )

    slots = []
    windows = professional.working_hours.filter(weekday=day.weekday()).order_by("start_time")
    for window in windows:
        cursor = timezone.make_aware(datetime.combine(day, window.start_time), tz)
        limit = timezone.make_aware(datetime.combine(day, window.end_time), tz)
        while cursor + step <= limit:
            slot_end = cursor + step
            is_free = not any(b_start < slot_end and b_end > cursor for b_start, b_end in busy)
            if cursor > now and is_free:
                slots.append((cursor, slot_end))
            cursor = slot_end
    return slots
