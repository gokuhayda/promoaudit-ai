"""Raciocínio inverso sobre a regra: o que teria de ser verdade para o número divulgado ter saído dela.

Trabalha com intervalos e inteiros, então o resultado é exato em universo de qualquer tamanho. Nada aqui diz se a
condição aconteceu, nem mede intenção. Condição necessária é a que não pode faltar; suficiente, a que basta.
"""
import random
from bisect import bisect_left
from fractions import Fraction
from math import log

from . import busca, regras

SENTIDOS = {"superior": "só para cima", "inferior": "só para baixo", "alternado": "alternada", "superior_depois_inferior": "para cima até o fim e depois para baixo", "inferior_depois_superior": "para baixo até o fim e depois para cima"}
LIMITE = ("Condição matemática da regra declarada. Não diz se ela aconteceu, não é probabilidade de fraude e não é conclusão jurídica.")


class ErroMecanismo(ValueError):
    pass


# ---------- intervalos
def _normal(ivs):
    r = []
    for a, b in sorted((a, b) for a, b in ivs if a <= b):
        if r and a <= r[-1][1] + 1:
            r[-1] = (r[-1][0], max(b, r[-1][1]))
        else:
            r.append((a, b))
    return r


def _anel(a, k, n):
    """k posições a partir de `a`, dando a volta em n."""
    if k <= 0:
        return []
    a %= n
    return [(a, a + k - 1)] if a + k <= n else [(a, n - 1), (0, a + k - 1 - n)]


def examinados(n, i0, alvo, sentido, primeiro="inferior", circular=False):
    """Intervalos examinados antes do alvo, incluindo a própria referência. None se a busca nunca chega a ele."""
    q = busca.antes(n, i0, alvo, sentido, primeiro, circular)
    if q is None:
        return None
    if q == 0:
        return []
    if circular:
        if sentido != "alternado":
            return _normal(_anel(i0, q, n) if sentido == "superior" else _anel(i0 - q + 1, q, n))
        d = min((i0 - alvo) % n, (alvo - i0) % n)
        r = _anel(i0 - d + 1, 2 * d - 1, n)
        if q > 2 * d - 1:  # o outro lado, à mesma distância, veio primeiro
            r += [((2 * i0 - alvo) % n,) * 2]
        return _normal(r)
    d = abs(alvo - i0)
    if sentido == "alternado":
        lo, hi = max(0, i0 - d + 1), min(n - 1, i0 + d - 1)
        r = [(lo, hi)]
        if q > hi - lo + 1:
            r.append((2 * i0 - alvo,) * 2)
        return _normal(r)
    if (sentido.startswith("superior") and alvo > i0) or (sentido.startswith("inferior") and alvo < i0):
        return [(min(i0, alvo + 1), max(i0, alvo - 1))] if alvo > i0 else [(alvo + 1, i0)]
    return [(alvo + 1, n - 1)] if sentido == "superior_depois_inferior" else [(0, alvo - 1)]


def _espaco(regra, base, unidade):
    """Tamanho e posição da busca, e a função que volta da posição ao número escrito."""
    if unidade == "numero":
        cs = regra["componentes"]

        def volta(i):
            v = {}
            for c in reversed(cs):
                t = c["faixa"][1] - c["faixa"][0] + 1
                v[c["nome"]] = c["faixa"][0] + i % t
                i //= t
            return regras.formatar(regra, v)
        return regras.tamanho_universo(regra), lambda v: regras.indice(regra, v), volta
    c = next((c for c in regra["componentes"] if c["nome"] == unidade), None)
    if c is None:
        raise ErroMecanismo(f"unidade deve ser 'numero' ou uma de {[c['nome'] for c in regra['componentes']]}")
    lo, hi = c["faixa"]
    return hi - lo + 1, lambda v: v[unidade] - lo, lambda i: regras.formatar(regra, {**base, unidade: lo + i})


def condicoes(regra, base, alvo, b):
    """O que a busca `b` exige para sair de `base` e parar em `alvo`."""
    busca.conferir(b["sentido"], b.get("primeiro", "inferior"), b.get("circular", False))
    n, pos, volta = _espaco(regra, base, b["unidade"])
    if b["unidade"] != "numero" and any(base[c["nome"]] != alvo[c["nome"]] for c in regra["componentes"] if c["nome"] != b["unidade"]):
        return {"alcanca": False, "porque": f"esta busca só muda '{b['unidade']}', e o divulgado difere da referência em outra parte"}
    ivs = examinados(n, pos(base), pos(alvo), b["sentido"], b.get("primeiro", "inferior"), b.get("circular", False))
    if ivs is None:
        return {"alcanca": False, "porque": "a busca não passa pelo número divulgado"}
    q, a = sum(y - x + 1 for x, y in ivs), pos(alvo)
    r = {"alcanca": True, "examinados_antes": q, "universo_da_busca": n, "sem_elegivel": [{"de": volta(x), "ate": volta(y), "quantidade": y - x + 1} for x, y in ivs],
         "maximo_de_elegiveis_possivel": n - q, "faixa_que_sobra_pct": float(round(Fraction((n - q) * 100, n), 4)),
         "divulgado_seria_o_maior": bool(ivs) and any(x <= a + 1 and y == n - 1 for x, y in ivs), "divulgado_seria_o_menor": bool(ivs) and any(x == 0 and y >= a - 1 for x, y in ivs), "_ivs": ivs, "_n": n, "_a": a}
    r["necessarias"] = ["o número divulgado foi distribuído e era elegível"] + ([f"nenhum dos {q:,} números examinados antes dele era elegível".replace(",", ".")] if q else [])
    r["suficiente"] = "juntas, essas condições bastam para a busca parar no divulgado. Não dizem por que os outros números não eram elegíveis: não distribuídos, inelegíveis desde o início ou desclassificados depois são situações diferentes"
    return r


def _limpo(d):
    return {k: v for k, v in d.items() if not k.startswith("_")}


# ---------- distribuição e regiões de atração
def blocos(d, universo):
    """Números distribuídos como intervalos. Aceita {'sequencial': n, 'inicio': i}, {'intervalos': [[a, b]]} ou {'numeros': [...]}, em posição de 0 a universo-1."""
    if not isinstance(d, dict) or len(set(d) & {"sequencial", "intervalos", "numeros"}) != 1 or set(d) - {"sequencial", "inicio", "intervalos", "numeros"}:
        raise ErroMecanismo("distribuicao deve ter um destes: sequencial (com inicio opcional), intervalos ou numeros")
    try:
        if "sequencial" in d:
            i, n = int(d.get("inicio", 0)), int(d["sequencial"])
            ivs = [(i, i + n - 1)]
        elif "intervalos" in d:
            ivs = [(int(a), int(b)) for a, b in d["intervalos"]]
        else:
            ivs = [(int(x), int(x)) for x in d["numeros"]]
    except (TypeError, ValueError) as e:
        raise ErroMecanismo("distribuicao com valor inválido") from e
    if not ivs or len(ivs) > 200_000 or any(a > b for a, b in ivs):
        raise ErroMecanismo("distribuicao vazia, invertida ou grande demais")
    ivs = _normal(ivs)
    if ivs[0][0] < 0 or ivs[-1][1] >= universo:
        raise ErroMecanismo(f"distribuicao fora do universo de 0 a {universo - 1}")
    return ivs


def atracao(universo, ivs, sentido, primeiro="inferior", circular=False):
    """Quantas referências levam a cada número. Só as bordas dos blocos herdam vazios; o miolo fica com 1 cada.

    Devolve (peso das bordas, quantos do miolo, referências sem contemplado).
    """
    busca.conferir(sentido, primeiro, circular)
    p, miolo = {}, 0
    for a, b in ivs:
        p[a] = p[b] = 1
        miolo += max(0, b - a - 1)
    antes, depois = ivs[0][0], universo - 1 - ivs[-1][1]
    prim, ult, sem = ivs[0][0], ivs[-1][1], 0

    def vazio(esq, dir_, g):
        if sentido.startswith("superior"):
            p[dir_] += g
        elif sentido.startswith("inferior"):
            p[esq] += g
        else:
            m = g // 2 + (1 if g % 2 and primeiro == "inferior" else 0)
            p[esq] += m
            p[dir_] += g - m
    for (_, b), (c, _) in zip(ivs, ivs[1:]):
        vazio(b, c, c - b - 1)
    if circular:
        vazio(ult, prim, antes + depois)
    else:
        if sentido == "inferior":
            sem += antes
        else:
            p[prim] += antes
        if sentido == "superior":
            sem += depois
        else:
            p[ult] += depois
    return p, miolo, sem


def metricas(classes):
    """Equidade a partir de {peso: quantos números têm esse peso}. Contas em inteiros; só logaritmo e exponencial são aproximados."""
    itens = sorted((w, q) for w, q in classes.items() if q)
    n, t = sum(q for _, q in itens), sum(w * q for w, q in itens)
    if not n or not t:
        raise ErroMecanismo("ninguém pode ser contemplado nessa distribuição")
    h = -sum(q * (w / t) * log(w / t, 2) for w, q in itens if w)
    tv = sum(q * abs(Fraction(w, t) - Fraction(1, n)) for w, q in itens) / 2
    # Gini pela curva de Lorenz: soma dos trapézios entre classes de peso igual
    acum = area = 0
    curva = [(0.0, 0.0)]
    feitos = 0
    for w, q in itens:
        area += q * (2 * acum + w * q)
        acum += w * q
        feitos += q
        curva.append((feitos / n, acum / t))
    gini = 1 - Fraction(area, n * t)
    topo, falta, soma = max(1, n // 100), max(1, n // 100), 0
    for w, q in reversed(itens):
        k = min(q, falta)
        soma += w * k
        falta -= k
        if not falta:
            break
    if len(curva) > 40:
        passo = len(curva) / 39
        curva = [curva[int(i * passo)] for i in range(39)] + [curva[-1]]
    return {"participantes": n, "chance_maxima": itens[-1][0] / t, "chance_minima": itens[0][0] / t, "razao_maior_menor": float(Fraction(itens[-1][0], itens[0][0])) if itens[0][0] else None, "chance_se_fosse_igual": 1 / n,
            "variacao_total": float(tv), "gini": float(gini), "entropia_bits": max(0.0, h), "entropia_normalizada": min(1.0, max(0.0, h) / log(n, 2)) if n > 1 else 1.0, "participantes_efetivos": 2 ** h, "participantes_efetivos_simpson": float(1 / sum(q * Fraction(w, t) ** 2 for w, q in itens)),
            "parte_do_1pct_mais_favorecido": {"numeros": topo, "chance_somada": soma / t}, "curva_de_lorenz": [[round(a, 6), round(b, 6)] for a, b in curva]}


SIGNIFICADO = {
    "variacao_total": "0 é igualdade; perto de 1, quase toda a chance está fora do lugar. É a maior diferença possível entre as chances reais e as iguais, para qualquer grupo.",
    "gini": "0 é igualdade; perto de 1, concentração. Com poucos participantes, o máximo fica abaixo de 1.",
    "entropia_normalizada": "1 é igualdade; perto de 0, resultado quase certo.",
    "participantes_efetivos": "quantos participantes com chances iguais dariam a mesma incerteza.",
    "limite": "Medem a chance que o mecanismo dá a cada número na distribuição informada. Chance desigual não é, por si, irregularidade, e nenhuma delas é probabilidade de fraude."}


def equidade(regra, distribuicao, b=None, simulacoes=0, semente=1, topo=5):
    """Regiões de atração e equidade para uma distribuição informada. Em busca por componente, cada grupo é tratado em separado."""
    regras.validar_regra(regra)
    b = b or regra.get("busca")
    if not b:
        raise ErroMecanismo("a regra não declara busca; informe 'busca' para estudar uma hipótese")
    s, pr, ci = b["sentido"], b.get("primeiro", "inferior"), b.get("circular", False)
    u = regras.tamanho_universo(regra)
    ivs = blocos(distribuicao, u)
    volta = _espaco(regra, {}, "numero")[2]
    if b["unidade"] == "numero":
        grupos = [(0, u, ivs)]
    else:
        cs = regra["componentes"]
        if cs[-1]["nome"] != b["unidade"]:
            raise ErroMecanismo("para busca por componente, só há solução pronta quando ele é o último do número; reordene ou estude o número inteiro")
        t = cs[-1]["faixa"][1] - cs[-1]["faixa"][0] + 1
        por = {}
        for x, y in ivs:
            while x <= y:
                g = x // t
                fim = min(y, (g + 1) * t - 1)
                por.setdefault(g, []).append((x - g * t, fim - g * t))
                if len(por) > 20_000:
                    raise ErroMecanismo("grupos demais para este cálculo")
                x = fim + 1
        grupos = [(g * t, t, i) for g, i in sorted(por.items())]
    classes, maiores, sem, cobertos = {}, [], 0, 0
    for desl, tam, i in grupos:
        p, miolo, fora = atracao(tam, i, s, pr, ci)
        sem, cobertos = sem + fora, cobertos + tam
        classes[1] = classes.get(1, 0) + miolo
        for x, w in p.items():
            classes[w] = classes.get(w, 0) + 1
            maiores.append((w, x + desl))
    sem += u - cobertos  # grupo sem número nenhum: a referência cai ali e ninguém ganha
    maiores.sort(key=lambda x: (-x[0], x[1]))
    m = metricas(classes)
    r = {"busca": {k: b[k] for k in ("unidade", "sentido", "primeiro", "circular") if k in b}, "sem_contemplado": sem / u, **m,
         "mais_favorecidos": [{"numero": volta(x), "referencias_que_levam_a_ele": w, "chance": w / u} for w, x in maiores[:topo]], "significado": SIGNIFICADO,
         "hipoteses": ["referência igualmente provável em todo o universo", "a distribuição é a informada; só a promotora conhece a real", "todos os números distribuídos são elegíveis"]}
    if simulacoes:
        r["simulacao"] = _simular(u, grupos, b, simulacoes, semente, dict((x, w) for w, x in maiores[:1]))
    return r


def _simular(u, grupos, b, n, semente, esperado):
    """Conferência por sorteio, que não usa as regiões: acha o vizinho por busca binária a cada referência."""
    if not 100 <= n <= 200_000:
        raise ErroMecanismo("use de 100 a 200.000 simulações")
    r = random.Random(semente)
    alvo, w = next(iter(esperado.items()))
    tam = grupos[0][1]
    por = {d // tam if len(grupos) > 1 or tam != u else 0: (d, i, [a for a, _ in i]) for d, _, i in grupos}
    s, pr, ci = b["sentido"], b.get("primeiro", "inferior"), b.get("circular", False)
    k = 0
    for _ in range(n):
        x = r.randrange(u)
        g = por.get(x // tam)
        if not g:
            continue
        d, ivs, ini = g
        y = x - d
        j = bisect_left(ini, y + 1) - 1
        if j >= 0 and ivs[j][1] >= y:
            k += x == alvo
            continue
        cand = {ivs[j][1] if j >= 0 else ivs[-1][1], ivs[j + 1][0] if j + 1 < len(ivs) else ivs[0][0], ivs[0][0], ivs[-1][1]}
        melhor = min(((p, c) for c in cand if (p := busca.antes(tam, y, c, s, pr, ci)) is not None), default=None)
        k += melhor is not None and melhor[1] + d == alvo
    p = w / u
    erro = (p * (1 - p) / n) ** .5
    return {"sorteios": n, "semente": semente, "frequencia_do_mais_favorecido": k / n, "exato": p, "dentro_de_4_erros": abs(k / n - p) <= 4 * erro + 1 / n}


def sensibilidade(regra, b=None, quantidades=None):
    """Como a concentração muda com a quantidade distribuída em sequência, para a busca dada."""
    u = regras.tamanho_universo(regra)
    if quantidades is None:
        quantidades = sorted({max(1, u * k // 1000) for k in (1, 5, 10, 50, 100, 250, 500, 750, 1000)} | {min(u, x) for x in (10, 100, 1000)})
    if not 1 <= len(quantidades) <= 50:
        raise ErroMecanismo("use de 1 a 50 quantidades")
    linhas = []
    for q in quantidades:
        e = equidade(regra, {"sequencial": q}, b)
        linhas.append({"distribuidos": q, "ocupacao": q / u, "chance_maxima": e["mais_favorecidos"][0]["chance"], "gini": e["gini"], "participantes_efetivos": e["participantes_efetivos"], "sem_contemplado": e["sem_contemplado"]})
    return {"hipotese": "números entregues em sequência desde o primeiro", "linhas": linhas, "leitura": "Se a chance máxima quase não muda entre as linhas, a conclusão não depende da quantidade exata. A emissão em sequência é hipótese até a promotora ou o órgão confirmar.", "limite": SIGNIFICADO["limite"]}


def formacao(regra):
    """Chance exata de cada valor na formação do número, contando algarismos usados mais de uma vez. Supõe algarismos uniformes."""
    regras.validar_regra(regra)
    saida, fontes = [], {}
    for c in regra["componentes"]:
        ds = [(d["premio"], d["posicao"]) for d in c["digitos"]]
        for x in set(ds):
            fontes.setdefault(x, []).append(c["nome"])
        us = sorted(set(ds))
        if len(us) > 5:
            saida.append({"parte": c["nome"], "conferida": False, "porque": "mais de cinco algarismos diferentes"})
            continue
        lo, hi = c["faixa"]
        t, conta, fora = hi - lo + 1, {}, 0
        for k in range(10 ** len(us)):
            a = dict(zip(us, f"{k:0{len(us)}d}"))
            v = int("".join(a[x] for x in ds))
            if c.get("ajuste", "nenhum") != "nenhum" and v > hi:
                v -= -(-(v - hi) // t) * t
            elif c.get("ajuste") == "somar_ou_subtrair_ate_caber" and v < lo:
                v -= (v - lo) // t * t
            if lo <= v <= hi:
                conta[v] = conta.get(v, 0) + 1
            else:
                fora += 1
        z = 10 ** len(us)
        qs = sorted({conta.get(v, 0) for v in range(lo, hi + 1)}) if t <= 200_000 else sorted({0, *conta.values()} if len(conta) < t else set(conta.values()))
        saida.append({"parte": c["nome"], "conferida": True, "valores_possiveis": t, "nunca_saem": t - len(conta), "exemplos_que_nunca_saem": [v for v in range(lo, min(hi, lo + 200_000) + 1) if v not in conta][:5], "sem_regra_para_o_resultado": fora / z,
                      "chance_menor": qs[0] / z, "chance_maior": qs[-1] / z, "igual_para_todos": len(qs) == 1})
    rep = {f"{p}º prêmio, algarismo {q} da direita": v for (p, q), v in fontes.items() if len(set(v)) > 1}
    return {"partes": saida, "algarismo_usado_em_duas_partes": rep, "nota": "Se um algarismo alimenta duas partes, elas deixam de ser independentes e parte das combinações nunca sai."}


# ---------- cenários concorrentes
DOCUMENTOS = {
    # id: (o que pedir, custo, dado pessoal, o que decide)
    "maior_menor": ("maior e menor número elegível na data da apuração", 1, False), "contagem_faixa": ("quantidade de números elegíveis dentro da faixa indicada", 1, False),
    "total": ("quantidade de números distribuídos e de elegíveis, por série", 1, False), "metodo": ("como os números foram atribuídos (sequência, sorteio, por série) e a posição do divulgado nessa ordem", 2, False),
    "extracao": ("extração usada, com data e concurso", 1, False), "aditamento": ("aditamentos ao regulamento e datas de aprovação", 1, False), "ata": ("ata de apuração, com dados pessoais ocultos", 2, True),
    "desclassificados": ("quantidade de desclassificados, momento e motivo, sem identificar pessoas", 2, False), "lista_hash": ("data de entrega da lista de participantes ao órgão e o hash do arquivo", 2, False),
    "logs": ("registro de execução e versão do programa que localizou o número", 4, False), "homologacao": ("data e alcance da homologação da prestação de contas", 1, False)}


def documentos(c=None, extra=()):
    """Transforma a condição matemática no pedido mais barato que a confirma ou derruba."""
    r = []

    def pede(k, decide, nota=None):
        d = DOCUMENTOS[k]
        r.append({"id": k, "pedir": d[0], "custo": d[1], "tem_dado_pessoal": d[2], "decide": decide, **({"faixa": nota} if nota else {})})
    if c and c.get("alcanca") and c["examinados_antes"]:
        fx = c["sem_elegivel"]
        if c["divulgado_seria_o_maior"] and not c["divulgado_seria_o_menor"]:
            pede("maior_menor", "se o maior número elegível for maior que o divulgado, esta busca não foi aplicada como escrita")
        elif c["divulgado_seria_o_menor"] and not c["divulgado_seria_o_maior"]:
            pede("maior_menor", "se o menor número elegível for menor que o divulgado, esta busca não foi aplicada como escrita")
        pede("contagem_faixa", "qualquer quantidade acima de zero derruba esta explicação", fx)
        pede("total", f"mais de {c['maximo_de_elegiveis_possivel']:,} elegíveis é incompatível com esta explicação".replace(",", "."))
        pede("desclassificados", "mostra se os números da faixa nunca existiram ou foram excluídos depois")
        pede("metodo", "mostra se a concentração vem do jeito de entregar os números")
        pede("lista_hash", "mostra se a lista estava fechada antes da extração")
    for k, d in extra:
        pede(k, d)
    pede("ata", "registra a referência, a busca e as substituições")
    pede("logs", "só se os dados acima não bastarem")
    vistos, s = set(), []
    for x in r:
        if x["pedir"] not in vistos:
            vistos.add(x["pedir"])
            s.append(x)
    return sorted(s, key=lambda x: (x["custo"], x["tem_dado_pessoal"]))


def _hipoteses_de_busca(regra):
    """A declarada e as leituras que mudam uma coisa de cada vez."""
    b = regra.get("busca")
    vistos, r = [], []

    def por(x, nome, origem):
        k = {"unidade": x["unidade"], "sentido": x["sentido"], "circular": bool(x.get("circular")), **({"primeiro": x.get("primeiro", "inferior")} if x["sentido"] == "alternado" else {})}
        if k["circular"] and "_depois_" in k["sentido"] or k in vistos:
            return
        vistos.append(k)
        r.append((nome, origem, k))
    if b:
        por(b, "regra declarada", "declarada")
    if regra.get("busca_desclassificado"):  # antes das alternativas: igual a uma delas, ela é que ficaria escondida
        por(regra["busca_desclassificado"], "regra declarada para desclassificado", "declarada, se a referência existia e foi desclassificada")
    if b:
        for s in SENTIDOS:
            por({**b, "sentido": s, "circular": False if "_depois_" in s else b.get("circular", False)}, f"busca {SENTIDOS[s]}", "alternativa")
        por({**b, "circular": not b.get("circular", False)}, "busca com a volta" if not b.get("circular") else "busca sem a volta", "alternativa")
        if b["sentido"] == "alternado":
            por({**b, "primeiro": "superior" if b.get("primeiro", "inferior") == "inferior" else "inferior"}, "começando pelo outro lado", "alternativa")
        for u in ["numero"] + [c["nome"] for c in regra["componentes"] if len(regra["componentes"]) > 1]:
            por({**b, "unidade": u}, f"busca que muda {'o número inteiro' if u == 'numero' else 'só ' + u}", "alternativa")
    else:
        for u in ["numero"] + [c["nome"] for c in regra["componentes"] if len(regra["componentes"]) > 1]:
            for s in ("superior", "inferior", "alternado"):
                por({"unidade": u, "sentido": s}, f"busca {SENTIDOS[s]}, mudando {'o número inteiro' if u == 'numero' else 'só ' + u}", "hipótese: o regulamento não declara busca")
    return r


def cenarios(regra, bilhetes, publicado, quantidades=(3, 10, 100, 1000)):
    """Matriz de hipóteses que coexistem. `bilhetes`: lista, ou {nome da extração: lista} quando o regulamento cita mais de uma."""
    regras.validar_regra(regra)
    ext = bilhetes if isinstance(bilhetes, dict) else {"extração informada": bilhetes}
    if not 1 <= len(ext) <= 6:
        raise ErroMecanismo("informe de 1 a 6 extrações")
    alvo = regras.ler_numero(regra, publicado)
    u, pub = regras.tamanho_universo(regra), regras.formatar(regra, alvo)
    linhas, bases = [], {}
    for nome, bs in ext.items():
        base = bases[nome] = regras.apurar(regra, bs)["valores"]
        if base == alvo:
            linhas.append({"hipotese": f"o divulgado é a própria referência ({nome})", "tipo": "regularidade", "estado": "compatível", "pressupostos": ["o número foi distribuído e era elegível"], "necessarias": ["o número divulgado foi distribuído e era elegível"], "suficiente": True, "a_favor": ["o cálculo dá o número divulgado"], "contra": [], "documentos": documentos()[:3]})
            continue
        for rot, origem, b in _hipoteses_de_busca(regra):
            c = condicoes(regra, base, alvo, b)
            x = {"hipotese": f"{rot} ({nome})", "tipo": "regularidade" if origem.startswith("declarada") else "erro ou outra leitura", "origem": origem, "regra_aplicada": b, "referencia": regras.formatar(regra, base)}
            if not c["alcanca"]:
                linhas.append({**x, "estado": "incompatível", "contra": [c["porque"]]})
                continue
            q = c["examinados_antes"]
            n = c["_n"]
            if "desclassificada" in origem:
                c["necessarias"] = ["o número de referência foi distribuído e depois desclassificado", *c["necessarias"]]
            pr = {str(k): busca.prob_nenhum_antes(n, q, k) for k in quantidades if k <= n}
            linhas.append({**x, "estado": "compatível só se a condição for confirmada", "examinados_antes": q, "necessarias": c["necessarias"], "sem_elegivel": c["sem_elegivel"], "maximo_de_elegiveis_possivel": c["maximo_de_elegiveis_possivel"], "suficiente": True,
                           "chance_de_a_faixa_estar_vazia_se_entregues_ao_acaso": pr, "a_favor": ["é o que o regulamento declara"] if origem == "declarada" else [], "contra": [] if origem == "declarada" else ["não é a regra declarada"], "documentos": documentos(c)[:4]})
    if len(ext) > 1:
        linhas.append({"hipotese": "o regulamento cita mais de uma extração e só uma vale", "tipo": "erro material", "estado": "a esclarecer", "referencias": {k: regras.formatar(regra, v) for k, v in bases.items()}, "documentos": documentos(None, [("extracao", "define qual referência vale"), ("aditamento", "mostra se a data foi corrigida")])[:3]})
    res = []
    for nome, base in bases.items():
        for c in regra["componentes"]:
            v = base[c["nome"]] - alvo[c["nome"]]
            if v > 0:
                t = c["faixa"][1] - c["faixa"][0] + 1
                ks = [k for k in range(alvo[c["nome"]] + 1, min(t, 100_000) + 1) if v % k == 0]
                res.append((nome, c["nome"], len(ks)))
    linhas.append({"hipotese": "o programa reduziu o número por outro divisor", "tipo": "falha de programa", "estado": "não testável sem o programa ou a quantidade emitida", "contra": ["quase sempre existe algum divisor que serve: achar um não é evidência"], "divisores_que_serviriam": [{"extracao": a, "parte": b, "quantos": k} for a, b, k in res], "documentos": documentos(None, [("total", "só interessa se a quantidade emitida for um desses divisores"), ("logs", "mostra a conta executada")])[:2]})
    linhas.append({"hipotese": "a entrega dos números concentrou a chance em poucos", "tipo": "desequilíbrio probabilístico", "estado": "não avaliável sem a distribuição", "documentos": documentos(None, [("metodo", "sequência com pouca ocupação concentra quase toda a chance numa ponta"), ("total", "permite medir a concentração")])[:3], "medir_com": "equidade, com a distribuição real"})
    linhas.append({"hipotese": "intervenção deliberada no resultado", "tipo": "eventual manipulação", "estado": "não avaliável por cálculo", "contra": ["nenhum cálculo sobre números públicos distingue intenção de erro", "as explicações acima precisam ser verificadas antes"], "documentos": documentos(None, [("lista_hash", "mostra se a lista mudou depois da extração")])[:2]})
    decl = [x for x in linhas if str(x.get("origem", "")).startswith("declarada") and x.get("examinados_antes") is not None]
    comuns = None
    if decl:
        comuns = [f"em todas as extrações informadas, a regra declarada exige que ao menos {min(x['examinados_antes'] for x in decl):,} números não fossem elegíveis".replace(",", ".").replace("a regra declarada exige", "a regra declarada exige" if len({x["hipotese"].rsplit(" (", 1)[0] for x in decl}) == 1 else "qualquer das regras declaradas exige")]
    pedidos = {}
    for x in linhas:  # cada pedido aparece uma vez; a linha cita só o nome dele
        for d in x.get("documentos", []):
            y = pedidos.setdefault(d["id"], {"pedir": d["pedir"], "custo": d["custo"], "tem_dado_pessoal": d["tem_dado_pessoal"], "decide": d["decide"]})
            if str(x.get("origem", "")).startswith("declarada"):
                y["decide"] = d["decide"]
        if "documentos" in x:
            x["documentos"] = [d["id"] for d in x["documentos"]]
    pedidos = dict(sorted(pedidos.items(), key=lambda kv: (kv[1]["custo"], kv[1]["tem_dado_pessoal"])))
    return {"divulgado": pub, "universo": u, "cenarios": linhas, "vale_para_toda_extracao_informada": comuns, "documentos_por_custo": pedidos, "pressupostos": ["bilhetes transcritos corretamente", "em cada linha, a regra indicada foi a aplicada", "a chance da faixa vazia supõe aquela quantidade de números entregues ao acaso, incluindo o divulgado"], "como_ler": "Hipóteses coexistem. 'Compatível' quer dizer que a conta permite, não que aconteceu. Nenhuma linha recebe probabilidade de ser a verdadeira.", "limite": LIMITE}


def compativel(regra, base, alvo, b, distribuicao):
    """Diz se uma distribuição informada leva da referência ao divulgado."""
    c = condicoes(regra, base, alvo, b)
    if not c["alcanca"]:
        return {"compativel": False, "porque": c["porque"]}
    if b["unidade"] != "numero":
        raise ErroMecanismo("a conferência de distribuição usa a busca no número inteiro")
    ivs = blocos(distribuicao, c["_n"])
    if not any(a <= c["_a"] <= z for a, z in ivs):
        return {"compativel": False, "porque": "o divulgado não está na distribuição informada"}
    choca = [(max(a, x), min(z, y)) for a, z in ivs for x, y in c["_ivs"] if max(a, x) <= min(z, y)]
    volta = _espaco(regra, base, "numero")[2]
    return {"compativel": not choca, **({"porque": "há números distribuídos na faixa que precisava estar vazia", "exemplo": [volta(choca[0][0]), volta(choca[0][1])], "quantos": sum(y - x + 1 for x, y in choca)} if choca else {})}
