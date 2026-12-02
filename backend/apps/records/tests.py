import logging
from datetime import date, timedelta

import pytest
from django.utils import timezone
from pymongo.errors import ServerSelectionTimeoutError
from rest_framework.test import APIClient

from apps.patients import cpf
from apps.patients.models import Patient
from apps.records import mongo
from apps.scheduling.models import Appointment, AppointmentStatus, Professional
from apps.users.models import Role


def url(patient):
    return f"/api/patients/{patient.pk}/evolutions/"


@pytest.fixture(autouse=True)
def clean_mongo(settings):
    """Usa um banco de testes no MongoDB e o limpa antes e depois de cada teste."""
    settings.MONGO_DB = "clinicflow_test"
    mongo.get_collection().delete_many({})
    yield
    mongo.get_collection().delete_many({})


@pytest.fixture
def patient(db):
    return Patient.objects.create(name="Maria Souza", cpf=cpf.generate(1), birth_date=date(1990, 5, 20))


@pytest.fixture
def other_patient(db):
    return Patient.objects.create(name="João Lima", cpf=cpf.generate(2), birth_date=date(1985, 3, 10))


@pytest.fixture
def doctor(make_user):
    user = make_user(Role.PROFESSIONAL, "dr_marcos")
    professional = Professional.objects.create(
        name="Dr. Marcos Almeida", specialty="Clínica geral", user=user
    )
    return user, professional


@pytest.fixture
def doctor_client(doctor):
    client = APIClient()
    client.force_authenticate(user=doctor[0])
    return client


def book(professional, patient, status=AppointmentStatus.SCHEDULED):
    start = timezone.now() + timedelta(days=1)
    return Appointment.objects.create(
        patient=patient,
        professional=professional,
        start=start,
        end=start + timedelta(minutes=30),
        status=status,
    )


def post_text(client, patient, text, **extra):
    return client.post(url(patient), {"text": text, **extra}, format="json")


# ---------- quem pode acessar ----------


@pytest.mark.django_db
def test_anonimo_nao_acessa_prontuario(anon, patient):
    assert anon.get(url(patient)).status_code == 401


@pytest.mark.django_db
def test_recepcionista_nao_acessa_prontuario(as_receptionist, patient):
    assert as_receptionist.get(url(patient)).status_code == 403
    assert post_text(as_receptionist, patient, "x").status_code == 403


@pytest.mark.django_db
def test_profissional_com_consulta_registra_e_le_evolucao(doctor, doctor_client, patient):
    book(doctor[1], patient)
    response = post_text(doctor_client, patient, "Paciente estável, sem queixas.")
    assert response.status_code == 201
    assert response.data["text"] == "Paciente estável, sem queixas."
    assert response.data["professional_name"] == "Dr. Marcos Almeida"
    assert response.data["author_name"] == "dr_marcos"

    listed = doctor_client.get(url(patient))
    assert listed.status_code == 200
    assert listed.data["count"] == 1
    assert listed.data["results"][0]["id"] == response.data["id"]


@pytest.mark.django_db
def test_profissional_sem_consulta_com_o_paciente_nao_acessa(doctor_client, patient):
    assert doctor_client.get(url(patient)).status_code == 403
    assert post_text(doctor_client, patient, "x").status_code == 403


@pytest.mark.django_db
def test_consulta_cancelada_nao_da_acesso(doctor, doctor_client, patient):
    book(doctor[1], patient, status=AppointmentStatus.CANCELLED)
    assert doctor_client.get(url(patient)).status_code == 403


@pytest.mark.django_db
def test_admin_le_mas_nao_escreve(as_admin, doctor, doctor_client, patient):
    book(doctor[1], patient)
    post_text(doctor_client, patient, "Retorno em 30 dias.")
    assert as_admin.get(url(patient)).data["count"] == 1
    assert post_text(as_admin, patient, "x").status_code == 403


@pytest.mark.django_db
def test_evolucoes_de_um_paciente_nao_aparecem_em_outro(doctor, doctor_client, patient, other_patient):
    book(doctor[1], patient)
    book(doctor[1], other_patient)
    post_text(doctor_client, patient, "Anotação só da Maria.")
    assert doctor_client.get(url(other_patient)).data["count"] == 0


@pytest.mark.django_db
def test_paciente_inexistente_retorna_404(doctor_client):
    assert doctor_client.get("/api/patients/999999/evolutions/").status_code == 404


# ---------- o histórico é imutável ----------


@pytest.mark.django_db
def test_evolucao_nao_pode_ser_editada_nem_apagada(doctor, doctor_client, patient):
    book(doctor[1], patient)
    post_text(doctor_client, patient, "Registro original.")
    assert doctor_client.put(url(patient), {"text": "x"}, format="json").status_code == 405
    assert doctor_client.patch(url(patient), {"text": "x"}, format="json").status_code == 405
    assert doctor_client.delete(url(patient)).status_code == 405


# ---------- listagem ----------


@pytest.mark.django_db
def test_lista_vem_da_mais_recente_para_a_mais_antiga(doctor, doctor_client, patient):
    book(doctor[1], patient)
    for text in ["primeira", "segunda", "terceira"]:
        post_text(doctor_client, patient, text)
    texts = [item["text"] for item in doctor_client.get(url(patient)).data["results"]]
    assert texts == ["terceira", "segunda", "primeira"]


@pytest.mark.django_db
def test_paginacao_do_prontuario(doctor, doctor_client, patient):
    book(doctor[1], patient)
    for index in range(5):
        post_text(doctor_client, patient, f"Evolução {index}")
    first = doctor_client.get(url(patient), {"page_size": 2})
    assert first.data["count"] == 5
    assert len(first.data["results"]) == 2
    assert len(doctor_client.get(url(patient), {"page_size": 2, "page": 3}).data["results"]) == 1


@pytest.mark.django_db
def test_parametro_de_pagina_invalido_retorna_400(doctor, doctor_client, patient):
    book(doctor[1], patient)
    assert doctor_client.get(url(patient), {"page": "abc"}).status_code == 400
    assert doctor_client.get(url(patient), {"page_size": 0}).status_code == 400


# ---------- validação ----------


@pytest.mark.django_db
@pytest.mark.parametrize("text", ["", "   ", "x" * 5001])
def test_texto_invalido_retorna_400(doctor, doctor_client, patient, text):
    book(doctor[1], patient)
    response = post_text(doctor_client, patient, text)
    assert response.status_code == 400
    assert "text" in response.data


@pytest.mark.django_db
def test_vinculo_com_a_propria_consulta(doctor, doctor_client, patient):
    appointment = book(doctor[1], patient)
    response = post_text(doctor_client, patient, "Retorno.", appointment=appointment.pk)
    assert response.status_code == 201
    assert response.data["appointment_id"] == appointment.pk


@pytest.mark.django_db
def test_vinculo_com_consulta_de_outro_paciente_retorna_400(doctor, doctor_client, patient, other_patient):
    book(doctor[1], patient)
    foreign = book(doctor[1], other_patient)
    response = post_text(doctor_client, patient, "x", appointment=foreign.pk)
    assert response.status_code == 400
    assert "appointment" in response.data


# ---------- resiliência e auditoria ----------


@pytest.mark.django_db
def test_mongo_fora_do_ar_retorna_503(monkeypatch, doctor, doctor_client, patient):
    book(doctor[1], patient)

    def broken():
        raise ServerSelectionTimeoutError("sem conexão")

    monkeypatch.setattr("apps.records.services.get_collection", broken)
    assert doctor_client.get(url(patient)).status_code == 503
    assert post_text(doctor_client, patient, "x").status_code == 503


@pytest.mark.django_db
def test_leitura_e_escrita_geram_log_de_auditoria(caplog, doctor, doctor_client, patient):
    book(doctor[1], patient)
    logger = logging.getLogger("clinicflow.audit")
    logger.addHandler(caplog.handler)
    try:
        post_text(doctor_client, patient, "Primeira evolução.")
        doctor_client.get(url(patient))
    finally:
        logger.removeHandler(caplog.handler)
    assert "action=record_write" in caplog.text
    assert "action=record_read" in caplog.text
