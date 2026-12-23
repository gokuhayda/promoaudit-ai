"""Oráculo independente: refaz a apuração por laços e texto. NÃO importa o pacote, de propósito."""


def numero(componentes, bilhetes):
    partes = []
    for c in componentes:
        txt = "".join(list(reversed(bilhetes[d["premio"] - 1]))[d["posicao"] - 1] for d in c["digitos"])
        v, (lo, hi) = int(txt), c["faixa"]
        if c.get("ajuste") in ("subtrair_ate_caber", "somar_ou_subtrair_ate_caber"):
            while v > hi:
                v -= hi - lo + 1
        if c.get("ajuste") == "somar_ou_subtrair_ate_caber":
            while v < lo:
                v += hi - lo + 1
        if v < lo:
            return None
        if v > hi:
            return None
        partes.append(v)
    return partes


def percurso(componentes, base, b):
    """Lista, em ordem, todas as posições examinadas. Só para universos pequenos."""
    if b["unidade"] == "numero":
        grade = [[]]
        for c in componentes:
            grade = [g + [v] for g in grade for v in range(c["faixa"][0], c["faixa"][1] + 1)]
    else:
        k = [c["nome"] for c in componentes].index(b["unidade"])
        grade = [base[:k] + [v] + base[k + 1:] for v in range(componentes[k]["faixa"][0], componentes[k]["faixa"][1] + 1)]
    i, n, s = grade.index(base), len(grade), b["sentido"]
    baixo = list(range(i - 1, -1, -1)) + (list(range(n - 1, i, -1)) if b.get("circular") else [])
    cima = list(range(i + 1, n)) + (list(range(0, i)) if b.get("circular") else [])
    if s == "inferior":
        ordem = baixo
    elif s == "superior":
        ordem = cima
    elif s == "superior_depois_inferior":
        ordem = cima + baixo
    elif s == "inferior_depois_superior":
        ordem = baixo + cima
    else:
        a, z = (baixo, cima) if b["primeiro"] == "inferior" else (cima, baixo)
        ordem = [x for j in range(n) for x in a[j:j + 1] + z[j:j + 1]]
    vistos = [i]
    for x in ordem:
        if x not in vistos:
            vistos.append(x)
    return [grade[x] for x in vistos]


def contemplado(componentes, base, busca, busca_desc, estados):
    e = estados.get(tuple(base))
    if e == "elegivel":
        return base
    b = busca if e is None else busca_desc
    if b is None:
        return None
    for p in percurso(componentes, base, b)[1:]:
        if estados.get(tuple(p)) == "elegivel":
            return p
    return None
