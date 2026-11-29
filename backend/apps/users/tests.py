import pytest

from apps.users.models import Role, User

PASSWORD = "Senha-forte-123"
LOGIN_URL = "/api/auth/token/"


@pytest.mark.django_db
def test_login_retorna_tokens_e_dados_do_usuario(anon, make_user):
    make_user(Role.RECEPTIONIST, "rita")
    response = anon.post(LOGIN_URL, {"username": "rita", "password": PASSWORD}, format="json")
    assert response.status_code == 200
    assert response.data["access"] and response.data["refresh"]
    assert response.data["user"]["role"] == Role.RECEPTIONIST
    assert "password" not in response.data["user"]


@pytest.mark.django_db
def test_login_com_senha_errada_retorna_401(anon, make_user):
    make_user(Role.RECEPTIONIST, "rita")
    response = anon.post(LOGIN_URL, {"username": "rita", "password": "errada"}, format="json")
    assert response.status_code == 401


@pytest.mark.django_db
def test_me_exige_autenticacao(anon):
    assert anon.get("/api/auth/me/").status_code == 401


@pytest.mark.django_db
def test_me_retorna_o_usuario_logado(as_professional):
    response = as_professional.get("/api/auth/me/")
    assert response.status_code == 200
    assert response.data["role"] == Role.PROFESSIONAL


@pytest.mark.django_db
def test_somente_admin_lista_usuarios(as_admin, as_receptionist):
    assert as_receptionist.get("/api/users/").status_code == 403
    assert as_admin.get("/api/users/").status_code == 200


@pytest.mark.django_db
def test_admin_cria_usuario_e_a_senha_fica_criptografada(as_admin):
    payload = {
        "username": "nova",
        "email": "nova@clinica.com",
        "role": Role.PROFESSIONAL,
        "password": PASSWORD,
    }
    response = as_admin.post("/api/users/", payload, format="json")
    assert response.status_code == 201
    assert "password" not in response.data
    user = User.objects.get(username="nova")
    assert user.check_password(PASSWORD)
    assert user.password != PASSWORD


@pytest.mark.django_db
def test_criar_usuario_sem_senha_retorna_400(as_admin):
    response = as_admin.post("/api/users/", {"username": "semsenha"}, format="json")
    assert response.status_code == 400
    assert "password" in response.data


@pytest.mark.django_db
def test_superusuario_nasce_com_perfil_admin():
    user = User.objects.create_superuser("root", "root@clinica.com", PASSWORD)
    assert user.role == Role.ADMIN
    assert user.is_admin_role
