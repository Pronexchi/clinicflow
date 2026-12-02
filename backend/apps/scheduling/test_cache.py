from datetime import datetime, time, timedelta

import pytest
from django.core.cache import cache
from django.utils import timezone

from apps.patients import cpf
from apps.patients.models import Patient
from apps.scheduling.models import Professional, WorkingHours
from apps.scheduling.services import slots_cache_key


def next_weekday(weekday):
    day = timezone.localdate() + timedelta(days=1)
    while day.weekday() != weekday:
        day += timedelta(days=1)
    return day


def at(day, hour, minute=0):
    return timezone.make_aware(datetime.combine(day, time(hour, minute)))


@pytest.fixture
def monday():
    return next_weekday(0)


@pytest.fixture
def professional(db):
    prof = Professional.objects.create(name="Dra. Helena Prado", specialty="Cardiologia")
    WorkingHours.objects.create(professional=prof, weekday=0, start_time=time(8, 0), end_time=time(12, 0))
    WorkingHours.objects.create(professional=prof, weekday=0, start_time=time(14, 0), end_time=time(18, 0))
    return prof


@pytest.fixture
def patient(db):
    return Patient.objects.create(name="Maria Souza", cpf=cpf.generate(1), birth_date="1990-05-20")


def slots_url(professional):
    return f"/api/professionals/{professional.pk}/slots/"


def book(client, professional, patient, start):
    payload = {"patient": patient.pk, "professional": professional.pk, "start": start.isoformat()}
    return client.post("/api/appointments/", payload, format="json")


@pytest.mark.django_db
def test_horarios_livres_ficam_no_cache(as_receptionist, professional, monday):
    assert cache.get(slots_cache_key(professional.pk, monday)) is None
    as_receptionist.get(slots_url(professional), {"date": monday.isoformat()})
    cached = cache.get(slots_cache_key(professional.pk, monday))
    assert cached is not None
    assert len(cached) == 16


@pytest.mark.django_db
def test_endpoint_le_do_cache(as_receptionist, professional, monday):
    key = slots_cache_key(professional.pk, monday)
    cache.set(key, [(at(monday, 9).isoformat(), at(monday, 9, 30).isoformat())], 60)
    response = as_receptionist.get(slots_url(professional), {"date": monday.isoformat()})
    assert len(response.data) == 1


@pytest.mark.django_db
def test_agendar_invalida_o_cache(as_receptionist, professional, patient, monday):
    as_receptionist.get(slots_url(professional), {"date": monday.isoformat()})
    assert cache.get(slots_cache_key(professional.pk, monday)) is not None

    assert book(as_receptionist, professional, patient, at(monday, 9)).status_code == 201
    assert cache.get(slots_cache_key(professional.pk, monday)) is None

    response = as_receptionist.get(slots_url(professional), {"date": monday.isoformat()})
    assert len(response.data) == 15


@pytest.mark.django_db
def test_cancelar_invalida_o_cache(as_receptionist, professional, patient, monday):
    created = book(as_receptionist, professional, patient, at(monday, 9))
    as_receptionist.get(slots_url(professional), {"date": monday.isoformat()})
    assert cache.get(slots_cache_key(professional.pk, monday)) is not None

    as_receptionist.post(f"/api/appointments/{created.data['id']}/cancel/", format="json")
    assert cache.get(slots_cache_key(professional.pk, monday)) is None
    response = as_receptionist.get(slots_url(professional), {"date": monday.isoformat()})
    assert len(response.data) == 16


@pytest.mark.django_db
def test_remarcar_invalida_o_cache(as_receptionist, professional, patient, monday):
    created = book(as_receptionist, professional, patient, at(monday, 9))
    as_receptionist.get(slots_url(professional), {"date": monday.isoformat()})

    url = f"/api/appointments/{created.data['id']}/reschedule/"
    assert as_receptionist.post(url, {"start": at(monday, 10).isoformat()}, format="json").status_code == 200
    assert cache.get(slots_cache_key(professional.pk, monday)) is None


@pytest.mark.django_db
def test_novo_horario_de_atendimento_invalida_o_cache(as_admin, professional):
    tuesday = next_weekday(1)
    response = as_admin.get(slots_url(professional), {"date": tuesday.isoformat()})
    assert response.data == []

    payload = {"professional": professional.pk, "weekday": 1, "start_time": "08:00", "end_time": "12:00"}
    assert as_admin.post("/api/working-hours/", payload, format="json").status_code == 201

    response = as_admin.get(slots_url(professional), {"date": tuesday.isoformat()})
    assert len(response.data) == 8
