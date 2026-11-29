import pytest

from apps.patients import cpf


@pytest.mark.parametrize("valid", ["52998224725", "529.982.247-25", "11144477735"])
def test_cpfs_validos(valid):
    assert cpf.is_valid(valid)


@pytest.mark.parametrize("invalid", ["", "123", "11111111111", "12345678900", "52998224726"])
def test_cpfs_invalidos(invalid):
    assert not cpf.is_valid(invalid)


def test_normalize_remove_mascara():
    assert cpf.normalize("529.982.247-25") == "52998224725"


def test_generate_gera_cpfs_validos_e_distintos():
    generated = [cpf.generate(n) for n in range(1, 200)]
    assert all(cpf.is_valid(c) for c in generated)
    assert len(set(generated)) == len(generated)
