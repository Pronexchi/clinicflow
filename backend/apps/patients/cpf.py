"""Utilitários de CPF (sem dependência do Django, fácil de testar)."""
import re


def normalize(value: str) -> str:
    """Remove tudo que não é dígito: '529.982.247-25' -> '52998224725'."""
    return re.sub(r"\D", "", value or "")


def _check_digit(digits: str) -> int:
    weight = len(digits) + 1
    total = sum(int(d) * (weight - i) for i, d in enumerate(digits))
    return (total * 10 % 11) % 10


def is_valid(value: str) -> bool:
    digits = normalize(value)
    if len(digits) != 11 or digits == digits[0] * 11:
        return False
    first = _check_digit(digits[:9])
    second = _check_digit(digits[:9] + str(first))
    return digits[9:] == f"{first}{second}"


def generate(seed: int) -> str:
    """Gera um CPF válido e determinístico (apenas para dados de demonstração e testes)."""
    while True:
        base = f"{100_000_000 + (seed * 7_919) % 899_999_999:09d}"
        if base != base[0] * 9:
            break
        seed += 1
    first = _check_digit(base)
    second = _check_digit(base + str(first))
    return f"{base}{first}{second}"
