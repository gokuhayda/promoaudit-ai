"""CNPJ numérico e alfanumérico (IN RFB 2.229/2024): módulo 11 com valor ASCII - 48."""
import re

PESOS = (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)


def limpar(texto):
    return re.sub(r"[.\-/\s]", "", str(texto)).upper()


def _dv(base):
    soma = sum((ord(c) - 48) * p for c, p in zip(base, PESOS[-len(base):]))
    r = soma % 11
    return "0" if r < 2 else str(11 - r)


def valido(texto):
    c = limpar(texto)
    if not re.fullmatch(r"[0-9A-Z]{12}[0-9]{2}", c) or len(set(c)) == 1:
        return False
    d1 = _dv(c[:12])
    return c[12:] == d1 + _dv(c[:12] + d1)
