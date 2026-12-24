"""Busca por aproximação: quantas posições são examinadas antes de um alvo e com que probabilidade se chega a ele."""
from math import exp, log1p

from .regras import SENTIDOS, indice, tamanho_universo


def conferir(sentido, primeiro="inferior", circular=False):
    """Recusa busca impossível: dar a volta já percorre tudo, então não sobra 'depois' para o outro lado."""
    if sentido not in SENTIDOS or primeiro not in ("inferior", "superior"):
        raise ValueError(f"sentido deve ser um de {SENTIDOS}, e primeiro, inferior ou superior")
    if circular and "_depois_" in sentido:
        raise ValueError(f"busca circular não combina com '{sentido}': escolha circular ou os dois sentidos em sequência")


def antes(n, i0, alvo, sentido, primeiro="inferior", circular=False):
    """Posições distintas examinadas antes de `alvo`, saindo de `i0` em [0, n). None se for inalcançável."""
    conferir(sentido, primeiro, circular)
    if not (0 <= i0 < n and 0 <= alvo < n):
        raise ValueError("posição fora do universo")
    if alvo == i0:
        return 0
    if circular:
        inf, sup = (i0 - alvo) % n, (alvo - i0) % n
        if sentido != "alternado":
            return inf if sentido == "inferior" else sup
        d = min(inf, sup)
        if inf == sup:
            return 1 + 2 * (d - 1)
        lado = "inferior" if inf < sup else "superior"
        return 1 + 2 * (d - 1) + (lado != primeiro)
    d, lado = abs(alvo - i0), "inferior" if alvo < i0 else "superior"
    if sentido == "superior_depois_inferior":
        return d if lado == "superior" else n - 1 - alvo
    if sentido == "inferior_depois_superior":
        return d if lado == "inferior" else alvo
    if sentido != "alternado":
        return d if lado == sentido else None
    abaixo, acima = i0, n - 1 - i0
    total = 1 + min(d - 1, abaixo) + min(d - 1, acima)
    if lado != primeiro and d <= (abaixo if primeiro == "inferior" else acima):
        total += 1
    return total


def posicoes_antes(regra, base, alvo, busca=None):
    b = busca or regra["busca"]
    arg = (b["sentido"], b.get("primeiro", "inferior"), b.get("circular", False))
    if b["unidade"] == "numero":
        return antes(tamanho_universo(regra), indice(regra, base), indice(regra, alvo), *arg)
    for c in regra["componentes"]:
        if c["nome"] != b["unidade"] and base[c["nome"]] != alvo[c["nome"]]:
            return None
    c = next(x for x in regra["componentes"] if x["nome"] == b["unidade"])
    lo, hi = c["faixa"]
    return antes(hi - lo + 1, base[c["nome"]] - lo, alvo[c["nome"]] - lo, *arg)


ESTADOS = ("elegivel", "desclassificado", "cancelado")


def determinar(regra, base, estados, ja_premiados=()):
    """Separa referência, distribuição, elegibilidade e contemplado.

    `estados` associa cada número distribuído (texto formatado) a um estado. O que não está nele não foi
    distribuído. Quando o regulamento não prevê a situação, devolve a lacuna em vez de escolher uma regra.
    """
    from .regras import formatar, ler_numero
    if any(e not in ESTADOS for e in estados.values()):
        raise ValueError(f"estado deve ser um de {ESTADOS}")
    ref = formatar(regra, base)
    situacao = estados.get(ref, "nao_distribuido")
    premiados = set(ja_premiados)
    r = {"referencia": ref, "situacao_referencia": situacao, "contemplado": None, "percurso": [], "lacuna": None}
    if situacao == "elegivel" and ref not in premiados:
        r["contemplado"] = ref
        return r
    campo = "busca" if situacao == "nao_distribuido" else "busca_desclassificado"
    b = regra.get(campo)
    if b is None:
        r["lacuna"] = f"o regulamento declarado não prevê regra ({campo}) para referência em situação '{situacao}'"
        return r
    fila = []
    for num, estado in estados.items():
        pos = posicoes_antes(regra, base, ler_numero(regra, num), b)
        if pos:
            fila.append((pos, num, estado))
    for pos, num, estado in sorted(fila):
        motivo = "ja_premiado" if num in premiados else estado
        r["percurso"].append({"numero": num, "posicoes_antes": pos, "estado": motivo})
        if motivo == "elegivel":
            r["contemplado"] = num
            break
    if r["contemplado"] is None:
        r["lacuna"] = "a busca declarada terminou sem número elegível"
    return r


def contemplado(regra, base, distribuidos):
    """Primeiro número elegível segundo a busca declarada, ou None."""
    melhor = None
    for v in distribuidos:
        p = posicoes_antes(regra, base, v)
        if p is not None and (melhor is None or p < melhor[0]):
            melhor = (p, v)
    return melhor[1] if melhor else None


def nenhum_na_faixa(total, faixa, sorteados):
    """C(total - faixa, sorteados) / C(total, sorteados), fator a fator.

    A conta com lgamma subtrai números enormes: errava na nona casa e dava outro algarismo em outro sistema.
    """
    a, b, ln, resto = min(faixa, sorteados), max(faixa, sorteados), 0.0, 0.0
    for i in range(a):
        x = log1p(-b / (total - i)) - resto  # soma compensada: igual em toda versão do Python
        s = ln + x
        ln, resto = s, (s - ln) - x
        if ln < -746:
            return 0.0
    return exp(ln)


def prob_nenhum_antes(universo, antes_do_alvo, n):
    """P(nenhuma das posições anteriores foi distribuída | alvo distribuído), com n números distintos e uniformes."""
    outros, livres = universo - 1, universo - 1 - antes_do_alvo
    k = n - 1
    if n < 1 or k > outros:
        raise ValueError("quantidade distribuída inválida")
    if antes_do_alvo == 0 or k == 0:
        return 1.0
    if k > livres:
        return 0.0
    return nenhum_na_faixa(outros, antes_do_alvo, k)
