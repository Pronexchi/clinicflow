from datetime import date, datetime, time, timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.patients import cpf
from apps.patients.models import Patient
from apps.scheduling.models import Appointment, AppointmentStatus, Professional, WorkingHours
from apps.users.models import Role

URL = "/api/appointments/"


def next_weekday(weekday):
    """Próxima data (a partir de amanhã) que cai no dia da semana pedido (segunda = 0)."""
    day = timezone.localdate() + timedelta(days=1)
    while day.weekday() != weekday:
        day += timedelta(days=1)
    return day


def at(day, hour, minute=0):
    return timezone.make_aware(datetime.combine(day, time(hour, minute)))


def booking(professional, patient, start, **extra):
    data = {"patient": patient.pk, "professional": professional.pk, "start": start.isoformat()}
    data.update(extra)
    return data


def make_professional(name, specialty, slot_minutes=30):
    professional = Professional.objects.create(
        name=name, specialty=specialty, slot_minutes=slot_minutes
    )
    WorkingHours.objects.create(
        professional=professional, weekday=0, start_time=time(8, 0), end_time=time(12, 0)
    )
    WorkingHours.objects.create(
        professional=professional, weekday=0, start_time=time(14, 0), end_time=time(18, 0)
    )
    return professional


@pytest.fixture
def monday():
    return next_weekday(0)


@pytest.fixture
def professional(db):
    return make_professional("Dra. Helena Prado", "Cardiologia")


@pytest.fixture
def other_professional(db):
    return make_professional("Dr. Rafael Menezes", "Dermatologia")


@pytest.fixture
def patient(db):
    return Patient.objects.create(name="Maria Souza", cpf=cpf.generate(1), birth_date=date(1990, 5, 20))


@pytest.fixture
def other_patient(db):
    return Patient.objects.create(name="João Lima", cpf=cpf.generate(2), birth_date=date(1985, 3, 10))


# ---------- agendamento ----------


@pytest.mark.django_db
def test_recepcionista_agenda_consulta(as_receptionist, professional, patient, monday):
    start = at(monday, 9)
    response = as_receptionist.post(URL, booking(professional, patient, start), format="json")
    assert response.status_code == 201
    assert response.data["status"] == AppointmentStatus.SCHEDULED
    assert response.data["patient_name"] == "Maria Souza"
    appointment = Appointment.objects.get()
    assert appointment.start == start
    assert appointment.end == start + timedelta(minutes=30)


@pytest.mark.django_db
def test_conflito_no_mesmo_horario_do_profissional(
    as_receptionist, professional, patient, other_patient, monday
):
    start = at(monday, 9)
    assert as_receptionist.post(URL, booking(professional, patient, start), format="json").status_code == 201
    response = as_receptionist.post(URL, booking(professional, other_patient, start), format="json")
    assert response.status_code == 400
    assert "start" in response.data
    assert Appointment.objects.count() == 1


@pytest.mark.django_db
def test_profissionais_diferentes_podem_atender_no_mesmo_horario(
    as_receptionist, professional, other_professional, patient, other_patient, monday
):
    start = at(monday, 9)
    assert as_receptionist.post(URL, booking(professional, patient, start), format="json").status_code == 201
    response = as_receptionist.post(URL, booking(other_professional, other_patient, start), format="json")
    assert response.status_code == 201


@pytest.mark.django_db
def test_paciente_nao_pode_ter_duas_consultas_ao_mesmo_tempo(
    as_receptionist, professional, other_professional, patient, monday
):
    start = at(monday, 9)
    assert as_receptionist.post(URL, booking(professional, patient, start), format="json").status_code == 201
    response = as_receptionist.post(URL, booking(other_professional, patient, start), format="json")
    assert response.status_code == 400
    assert "patient" in response.data


@pytest.mark.django_db
def test_horario_fora_da_grade_de_consultas(as_receptionist, professional, patient, monday):
    response = as_receptionist.post(URL, booking(professional, patient, at(monday, 9, 15)), format="json")
    assert response.status_code == 400
    assert "start" in response.data


@pytest.mark.django_db
@pytest.mark.parametrize("hour, minute", [(7, 0), (12, 0), (13, 0), (18, 0)])
def test_fora_do_expediente(as_receptionist, professional, patient, monday, hour, minute):
    response = as_receptionist.post(
        URL, booking(professional, patient, at(monday, hour, minute)), format="json"
    )
    assert response.status_code == 400
    assert "start" in response.data


@pytest.mark.django_db
def test_dia_sem_atendimento(as_receptionist, professional, patient):
    tuesday = next_weekday(1)
    response = as_receptionist.post(URL, booking(professional, patient, at(tuesday, 9)), format="json")
    assert response.status_code == 400


@pytest.mark.django_db
def test_horario_no_passado(as_receptionist, professional, patient, monday):
    past = at(monday - timedelta(days=14), 9)
    response = as_receptionist.post(URL, booking(professional, patient, past), format="json")
    assert response.status_code == 400
    assert "start" in response.data


@pytest.mark.django_db
def test_profissional_de_saude_nao_agenda(as_professional, professional, patient, monday):
    response = as_professional.post(URL, booking(professional, patient, at(monday, 9)), format="json")
    assert response.status_code == 403


@pytest.mark.django_db
def test_anonimo_nao_acessa_agenda(anon):
    assert anon.get(URL).status_code == 401


# ---------- cancelar e remarcar ----------


@pytest.mark.django_db
def test_cancelar_libera_o_horario(
    as_receptionist, professional, patient, other_patient, monday
):
    start = at(monday, 9)
    created = as_receptionist.post(URL, booking(professional, patient, start), format="json")
    cancel_url = f"{URL}{created.data['id']}/cancel/"

    response = as_receptionist.post(cancel_url, {"reason": "Paciente desmarcou"}, format="json")
    assert response.status_code == 200
    assert response.data["status"] == AppointmentStatus.CANCELLED
    assert response.data["cancel_reason"] == "Paciente desmarcou"

    again = as_receptionist.post(URL, booking(professional, other_patient, start), format="json")
    assert again.status_code == 201
    assert as_receptionist.post(cancel_url, format="json").status_code == 400


@pytest.mark.django_db
def test_remarcar_consulta(as_receptionist, professional, patient, monday):
    created = as_receptionist.post(URL, booking(professional, patient, at(monday, 9)), format="json")
    url = f"{URL}{created.data['id']}/reschedule/"

    response = as_receptionist.post(url, {"start": at(monday, 10).isoformat()}, format="json")
    assert response.status_code == 200
    assert Appointment.objects.get().start == at(monday, 10)


@pytest.mark.django_db
def test_remarcar_para_horario_ocupado_retorna_400(
    as_receptionist, professional, patient, other_patient, monday
):
    created = as_receptionist.post(URL, booking(professional, patient, at(monday, 9)), format="json")
    as_receptionist.post(URL, booking(professional, other_patient, at(monday, 11)), format="json")
    url = f"{URL}{created.data['id']}/reschedule/"

    response = as_receptionist.post(url, {"start": at(monday, 11).isoformat()}, format="json")
    assert response.status_code == 400
    assert Appointment.objects.get(pk=created.data["id"]).start == at(monday, 9)


@pytest.mark.django_db
def test_remarcar_consulta_cancelada_retorna_400(as_receptionist, professional, patient, monday):
    created = as_receptionist.post(URL, booking(professional, patient, at(monday, 9)), format="json")
    as_receptionist.post(f"{URL}{created.data['id']}/cancel/", format="json")
    response = as_receptionist.post(
        f"{URL}{created.data['id']}/reschedule/", {"start": at(monday, 10).isoformat()}, format="json"
    )
    assert response.status_code == 400


# ---------- horários livres ----------


@pytest.mark.django_db
def test_horarios_livres_do_dia(as_receptionist, professional, patient, monday):
    url = f"/api/professionals/{professional.pk}/slots/"

    response = as_receptionist.get(url, {"date": monday.isoformat()})
    assert response.status_code == 200
    starts = [datetime.fromisoformat(slot["start"]) for slot in response.data]
    assert len(starts) == 16  # 8 horários de manhã + 8 à tarde
    assert at(monday, 9) in starts
    assert at(monday, 12) not in starts  # intervalo de almoço

    as_receptionist.post(URL, booking(professional, patient, at(monday, 9)), format="json")
    starts = [
        datetime.fromisoformat(slot["start"])
        for slot in as_receptionist.get(url, {"date": monday.isoformat()}).data
    ]
    assert len(starts) == 15
    assert at(monday, 9) not in starts


@pytest.mark.django_db
def test_horarios_livres_exigem_data(as_receptionist, professional):
    response = as_receptionist.get(f"/api/professionals/{professional.pk}/slots/")
    assert response.status_code == 400


@pytest.mark.django_db
def test_horarios_livres_de_dia_passado_vem_vazios(as_receptionist, professional, monday):
    past = monday - timedelta(days=14)
    response = as_receptionist.get(
        f"/api/professionals/{professional.pk}/slots/", {"date": past.isoformat()}
    )
    assert response.status_code == 200
    assert response.data == []


# ---------- consulta de agenda ----------


@pytest.mark.django_db
def test_profissional_so_ve_as_proprias_consultas(
    as_receptionist, make_user, professional, other_professional, patient, other_patient, monday
):
    user = make_user(Role.PROFESSIONAL, "dra_helena")
    professional.user = user
    professional.save()
    as_receptionist.post(URL, booking(professional, patient, at(monday, 9)), format="json")
    as_receptionist.post(URL, booking(other_professional, other_patient, at(monday, 9)), format="json")

    client = APIClient()
    client.force_authenticate(user=user)
    response = client.get(URL)
    assert response.status_code == 200
    assert response.data["count"] == 1
    assert response.data["results"][0]["professional"] == professional.pk


@pytest.mark.django_db
def test_filtro_por_data(as_receptionist, professional, patient, monday):
    as_receptionist.post(URL, booking(professional, patient, at(monday, 9)), format="json")
    next_week = monday + timedelta(days=7)
    as_receptionist.post(URL, booking(professional, patient, at(next_week, 9)), format="json")

    response = as_receptionist.get(URL, {"date": monday.isoformat()})
    assert response.data["count"] == 1
    assert as_receptionist.get(URL).data["count"] == 2


@pytest.mark.django_db
def test_filtro_com_data_invalida_retorna_400(as_receptionist):
    assert as_receptionist.get(URL, {"date": "amanha"}).status_code == 400


# ---------- profissionais e horários de atendimento ----------


@pytest.mark.django_db
def test_admin_cadastra_profissional(as_admin):
    payload = {"name": "Dr. Paulo Nunes", "specialty": "Ortopedia", "slot_minutes": 30}
    response = as_admin.post("/api/professionals/", payload, format="json")
    assert response.status_code == 201
    assert Professional.objects.filter(name="Dr. Paulo Nunes").exists()


@pytest.mark.django_db
def test_recepcionista_lista_mas_nao_cadastra_profissional(as_receptionist, professional):
    payload = {"name": "Dr. Paulo Nunes", "specialty": "Ortopedia", "slot_minutes": 30}
    assert as_receptionist.post("/api/professionals/", payload, format="json").status_code == 403
    assert as_receptionist.get("/api/professionals/").status_code == 200


@pytest.mark.django_db
def test_busca_de_profissional_por_especialidade(as_receptionist, professional, other_professional):
    response = as_receptionist.get("/api/professionals/", {"search": "cardio"})
    assert response.data["count"] == 1
    assert response.data["results"][0]["name"] == "Dra. Helena Prado"


@pytest.mark.django_db
def test_usuario_vinculado_precisa_ter_perfil_de_profissional(as_admin, make_user):
    receptionist = make_user(Role.RECEPTIONIST, "rec_extra")
    payload = {"name": "Dr. Paulo Nunes", "specialty": "Ortopedia", "user": receptionist.pk}
    response = as_admin.post("/api/professionals/", payload, format="json")
    assert response.status_code == 400
    assert "user" in response.data


@pytest.mark.django_db
def test_remover_profissional_e_logico(as_admin, professional):
    assert as_admin.delete(f"/api/professionals/{professional.pk}/").status_code == 204
    professional.refresh_from_db()
    assert professional.is_active is False
    assert as_admin.get("/api/professionals/").data["count"] == 0


@pytest.mark.django_db
def test_admin_cadastra_horario_de_atendimento(as_admin, professional):
    payload = {"professional": professional.pk, "weekday": 1, "start_time": "08:00", "end_time": "12:00"}
    assert as_admin.post("/api/working-hours/", payload, format="json").status_code == 201


@pytest.mark.django_db
def test_horario_de_atendimento_sobreposto_retorna_400(as_admin, professional):
    payload = {"professional": professional.pk, "weekday": 0, "start_time": "11:00", "end_time": "13:00"}
    assert as_admin.post("/api/working-hours/", payload, format="json").status_code == 400


@pytest.mark.django_db
def test_horario_de_atendimento_com_fim_antes_do_inicio_retorna_400(as_admin, professional):
    payload = {"professional": professional.pk, "weekday": 2, "start_time": "12:00", "end_time": "08:00"}
    response = as_admin.post("/api/working-hours/", payload, format="json")
    assert response.status_code == 400
    assert "end_time" in response.data


@pytest.mark.django_db
def test_recepcionista_nao_altera_horarios_de_atendimento(as_receptionist, professional):
    payload = {"professional": professional.pk, "weekday": 3, "start_time": "08:00", "end_time": "12:00"}
    assert as_receptionist.post("/api/working-hours/", payload, format="json").status_code == 403


@pytest.mark.django_db
def test_lista_de_horarios_filtra_por_profissional(as_receptionist, professional, other_professional):
    response = as_receptionist.get("/api/working-hours/", {"professional": professional.pk})
    assert response.status_code == 200
    assert response.data["count"] == 2
