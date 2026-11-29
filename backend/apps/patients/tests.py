from datetime import date, timedelta

import pytest

from apps.patients import cpf
from apps.patients.models import Patient

URL = "/api/patients/"
VALID_CPF = "52998224725"


def payload(**overrides):
    data = {
        "name": "Maria Souza",
        "cpf": VALID_CPF,
        "birth_date": "1990-05-20",
        "phone": "(85) 99999-0000",
        "email": "maria@exemplo.com",
    }
    data.update(overrides)
    return data


def create_patients(total):
    Patient.objects.bulk_create(
        Patient(name=f"Paciente {i:02d}", cpf=cpf.generate(i), birth_date=date(1990, 1, 1))
        for i in range(1, total + 1)
    )


@pytest.mark.django_db
def test_anonimo_nao_acessa_pacientes(anon):
    assert anon.get(URL).status_code == 401


@pytest.mark.django_db
def test_recepcionista_cria_paciente(as_receptionist):
    response = as_receptionist.post(URL, payload(), format="json")
    assert response.status_code == 201
    assert response.data["cpf"] == VALID_CPF
    assert Patient.objects.count() == 1


@pytest.mark.django_db
def test_cpf_com_mascara_e_normalizado(as_receptionist):
    response = as_receptionist.post(URL, payload(cpf="529.982.247-25"), format="json")
    assert response.status_code == 201
    assert Patient.objects.get().cpf == VALID_CPF


@pytest.mark.django_db
@pytest.mark.parametrize("invalid", ["111.111.111-11", "123.456.789-00", "123", ""])
def test_cpf_invalido_retorna_400(as_receptionist, invalid):
    response = as_receptionist.post(URL, payload(cpf=invalid), format="json")
    assert response.status_code == 400
    assert "cpf" in response.data


@pytest.mark.django_db
def test_cpf_duplicado_retorna_400(as_receptionist):
    assert as_receptionist.post(URL, payload(), format="json").status_code == 201
    response = as_receptionist.post(URL, payload(name="Outra Pessoa"), format="json")
    assert response.status_code == 400
    assert "cpf" in response.data


@pytest.mark.django_db
def test_nascimento_no_futuro_retorna_400(as_receptionist):
    future = (date.today() + timedelta(days=1)).isoformat()
    response = as_receptionist.post(URL, payload(birth_date=future), format="json")
    assert response.status_code == 400
    assert "birth_date" in response.data


@pytest.mark.django_db
def test_profissional_lista_mas_nao_cria_nem_edita(as_professional, as_receptionist):
    created = as_receptionist.post(URL, payload(), format="json")
    assert as_professional.get(URL).status_code == 200
    assert as_professional.post(URL, payload(cpf="11144477735"), format="json").status_code == 403
    detail = f"{URL}{created.data['id']}/"
    assert as_professional.patch(detail, {"phone": "1"}, format="json").status_code == 403


@pytest.mark.django_db
def test_recepcionista_atualiza_paciente(as_receptionist):
    created = as_receptionist.post(URL, payload(), format="json")
    detail = f"{URL}{created.data['id']}/"
    response = as_receptionist.patch(detail, {"phone": "(85) 98888-7777"}, format="json")
    assert response.status_code == 200
    assert response.data["phone"] == "(85) 98888-7777"


@pytest.mark.django_db
def test_atualizar_mantendo_o_proprio_cpf_nao_da_duplicidade(as_receptionist):
    created = as_receptionist.post(URL, payload(), format="json")
    detail = f"{URL}{created.data['id']}/"
    response = as_receptionist.patch(detail, {"name": "Maria S. Souza", "cpf": VALID_CPF}, format="json")
    assert response.status_code == 200


@pytest.mark.django_db
def test_somente_admin_remove_e_a_remocao_e_logica(as_admin, as_receptionist):
    created = as_receptionist.post(URL, payload(), format="json")
    detail = f"{URL}{created.data['id']}/"

    assert as_receptionist.delete(detail).status_code == 403
    assert as_admin.delete(detail).status_code == 204

    patient = Patient.objects.get(pk=created.data["id"])
    assert patient.is_active is False
    assert as_admin.get(URL).data["count"] == 0
    assert as_admin.get(detail).status_code == 404


@pytest.mark.django_db
def test_busca_por_nome(as_receptionist):
    as_receptionist.post(URL, payload(), format="json")
    as_receptionist.post(
        URL, payload(name="João Lima", cpf="11144477735", email="joao@exemplo.com"), format="json"
    )
    response = as_receptionist.get(URL, {"search": "maria"})
    assert response.data["count"] == 1
    assert response.data["results"][0]["name"] == "Maria Souza"


@pytest.mark.django_db
def test_busca_por_cpf_com_mascara(as_receptionist):
    as_receptionist.post(URL, payload(), format="json")
    as_receptionist.post(
        URL, payload(name="João Lima", cpf="11144477735", email="joao@exemplo.com"), format="json"
    )
    response = as_receptionist.get(URL, {"search": "529.982.247-25"})
    assert response.data["count"] == 1
    assert response.data["results"][0]["cpf"] == VALID_CPF


@pytest.mark.django_db
def test_paginacao(as_receptionist):
    create_patients(25)
    first = as_receptionist.get(URL)
    assert first.data["count"] == 25
    assert len(first.data["results"]) == 20
    assert first.data["next"] is not None
    assert len(as_receptionist.get(URL, {"page": 2}).data["results"]) == 5
    assert len(as_receptionist.get(URL, {"page_size": 10}).data["results"]) == 10