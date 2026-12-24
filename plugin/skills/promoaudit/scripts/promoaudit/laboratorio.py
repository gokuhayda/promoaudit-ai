"""Laboratório: testes, intervalos e simulação com hipóteses ditas, semente fixa e efeito ao lado do valor-p.

Só biblioteca padrão. As contas exatas usam inteiros ou `math.comb`; as que sorteiam devolvem a semente e o erro de simulação.
"""
import random
from fractions import Fraction
from math import comb, fsum, inf, log  # fsum: a soma comum dá o último algarismo diferente antes do Python 3.12

from . import estatistica as E

MAX_N, MAX_SORTEIOS = 200_000, 200_000


class ErroLaboratorio(ValueError):
    pass


def _int(v, nome, lo=0, hi=MAX_N):
    if isinstance(v, bool) or not isinstance(v, int) or not lo <= v <= hi:
        raise ErroLaboratorio(f"{nome} deve ser inteiro de {lo} a {hi}")
    return v


def _prob(p, nome="p"):
    p = float(p)
    if not 0 <= p <= 1:
        raise ErroLaboratorio(f"{nome} deve ficar entre 0 e 1")
    return p


def _lista(v, nome, n=2):
    v = [float(x) for x in v]
    if len(v) < n or any(x != x or abs(x) == inf for x in v) or len(v) > MAX_N:
        raise ErroLaboratorio(f"{nome}: ao menos {n} valores, todos finitos")
    return v


def _pbinom(n, p):
    """Todas as probabilidades da binomial, por recorrência no logaritmo."""
    if p in (0, 1):
        return [float(k == (n if p else 0)) for k in range(n + 1)]
    from math import exp, lgamma
    a, b = log(p), log(1 - p)
    return [exp(lgamma(n + 1) - lgamma(k + 1) - lgamma(n - k + 1) + k * a + (n - k) * b) for k in range(n + 1)]


def _duas_pontas(ps, k):
    """Soma o que é tão ou mais raro que o observado (com folga para arredondamento)."""
    lim = ps[k] * (1 + 1e-9)
    return min(1.0, fsum(x for x in ps if x <= lim))


def binomial(sucessos, n, p0, lado="dois"):
    n, k, p0 = _int(n, "n", 1, 100_000), _int(sucessos, "sucessos"), _prob(p0, "p0")
    if k > n:
        raise ErroLaboratorio("sucessos maior que n")
    ps = _pbinom(n, p0)
    p = {"dois": lambda: _duas_pontas(ps, k), "maior": lambda: min(1.0, fsum(ps[k:])), "menor": lambda: min(1.0, fsum(ps[:k + 1]))}
    if lado not in p:
        raise ErroLaboratorio("lado: dois, maior ou menor")
    lo, hi = E.clopper_pearson(k, n)
    return {"p": p[lado](), "observada": k / n, "esperada": p0, "efeito": k / n - p0, "intervalo_95": [lo, hi], "hipotese": f"{n} tentativas independentes, cada uma com chance {p0}"}


def fisher(a, b, c, d):
    """Tabela 2x2 exata: [a, b] num grupo, [c, d] no outro."""
    a, b, c, d = (_int(x, "contagem") for x in (a, b, c, d))
    m, n, k = a + b, c + d, a + c
    if not m or not n:
        raise ErroLaboratorio("grupo vazio")
    tot = comb(m + n, k) if m + n <= 5000 else None
    if tot is None:
        raise ErroLaboratorio("tabela grande demais para a conta exata (até 5.000)")
    ws = {x: comb(m, x) * comb(n, k - x) for x in range(max(0, k - n), min(k, m) + 1)}
    p = Fraction(sum(w for w in ws.values() if w <= ws[a]), tot)
    return {"p": float(p), "proporcoes": [a / m, c / n], "diferenca": a / m - c / n, "razao_de_chances": a * d / (b * c) if b * c else None, "hipotese": "a chance é a mesma nos dois grupos; totais tidos como fixos"}


def mcnemar(so_a, so_b):
    """Pares discordantes: acertos só de A e só de B, nas mesmas tarefas."""
    a, b = _int(so_a, "so_a"), _int(so_b, "so_b")
    n = a + b
    p = 1.0 if not n else min(1.0, 2 * sum(comb(n, i) for i in range(min(a, b) + 1)) / 2 ** n) if n <= 5000 else None
    if p is None:
        raise ErroLaboratorio("pares demais para a conta exata (até 5.000)")
    return {"p": p, "discordantes": n, "saldo": b - a, "minimo_de_discordantes_para_5pct": 6, "hipotese": "sem diferença, cada par discordante cai para um lado como cara ou coroa"}


def permutacao(a, b, sorteios=20000, semente=1):
    """Diferença de médias entre dois grupos. Exato quando há poucas divisões possíveis; senão, por sorteio."""
    a, b, s = _lista(a, "a"), _lista(b, "b"), _int(sorteios, "sorteios", 100, MAX_SORTEIOS)
    junto, na, obs = a + b, len(a), abs(fsum(a) / len(a) - fsum(b) / len(b))
    tot, folga = fsum(junto), 1e-12 * max(1, max(map(abs, junto)))
    dif = lambda x: abs(x / na - (tot - x) / len(b))
    if len(junto) <= 60 and comb(len(junto), na) <= MAX_SORTEIOS:
        from itertools import combinations
        n = m = 0
        for c in combinations(junto, na):
            n += 1
            m += dif(fsum(c)) >= obs - folga
        p, modo = m / n, f"exato, {n} divisões"
    else:
        g = random.Random(semente)
        m = sum(dif(fsum(g.sample(junto, na))) >= obs - folga for _ in range(s))
        p, modo = (m + 1) / (s + 1), f"{s} sorteios, semente {semente}"
    return {"p": p, "diferenca_das_medias": fsum(a) / na - fsum(b) / len(b), "modo": modo, "hipotese": "sem diferença, os rótulos dos grupos poderiam ser trocados"}


ESTATISTICAS = {"media": lambda v: fsum(v) / len(v), "mediana": lambda v: (sorted(v)[(len(v) - 1) // 2] + sorted(v)[len(v) // 2]) / 2}


def bootstrap(valores, estatistica="media", confianca=.95, sorteios=5000, semente=1):
    v, s = _lista(valores, "valores", 5), _int(sorteios, "sorteios", 200, MAX_SORTEIOS)
    if estatistica not in ESTATISTICAS or not .5 <= confianca < 1:
        raise ErroLaboratorio(f"estatistica: {', '.join(ESTATISTICAS)}; confianca de 0,5 a 1")
    f, g = ESTATISTICAS[estatistica], random.Random(semente)
    r = sorted(f(g.choices(v, k=len(v))) for _ in range(s))
    q = lambda x: r[min(s - 1, max(0, int(x * s)))]
    return {"estimativa": f(v), "intervalo": [q((1 - confianca) / 2), q((1 + confianca) / 2)], "confianca": confianca, "semente": semente, "sorteios": s,
            "limite": "Método percentil: com menos de 20 valores o intervalo costuma sair estreito demais. Supõe valores independentes, o que preço diário não é."}


# OVO-03: com proporção de 50% e confiança de 95%, qual é o menor n em que o intervalo de Wilson tem margem de até um ponto?
def efeito_minimo(n, p0, alfa=.05, poder=.8):
    """Menor desvio acima de p0 que o teste enxerga com o poder pedido. Exato, pela binomial."""
    n, p0, alfa, poder = _int(n, "n", 1, 20000), _prob(p0, "p0"), _prob(alfa, "alfa"), _prob(poder, "poder")
    ps, cauda, corte = _pbinom(n, p0), 0.0, n + 1
    while corte > 0 and cauda + ps[corte - 1] <= alfa * (1 + 1e-9):  # empate exato conta
        corte -= 1
        cauda += ps[corte]
    if corte > n:
        return {"corte": None, "efeito_minimo": None, "leitura": "com este n nenhum resultado seria significativo"}
    lo, hi = p0, 1.0
    for _ in range(60):
        m = (lo + hi) / 2
        lo, hi = (lo, m) if fsum(_pbinom(n, m)[corte:]) >= poder else (m, hi)
    return {"corte": corte, "alfa_real": cauda, "p_detectavel": hi, "efeito_minimo": hi - p0, "leitura": "ausência de sinal só diz algo sobre desvios maiores que este"}


def tamanho_pareado(p01, p10, alfa=.05, poder=.8, limite=5000):
    """Quantas tarefas pareadas para o McNemar exato enxergar a diferença. p01: só o novo acerta; p10: só o antigo acerta."""
    p01, p10, alfa, poder = _prob(p01, "p01"), _prob(p10, "p10"), _prob(alfa, "alfa"), _prob(poder, "poder")
    if p01 + p10 > 1 or p01 == p10:
        raise ErroLaboratorio("p01 e p10 somam no máximo 1 e precisam ser diferentes")
    pd, r = p01 + p10, p01 / (p01 + p10)
    corte = {}

    def rejeita(d):
        if d not in corte:
            c, s, t = -1, 0, 2 ** d
            for i in range(d // 2 + 1):
                s += comb(d, i)
                if 2 * s / t > alfa:
                    break
                c = i
            corte[d] = c
        return corte[d]

    def pot(n):
        nd = _pbinom(n, pd)
        tot = 0.0
        for d, w in enumerate(nd):
            if w > 1e-12 and (c := rejeita(d)) >= 0:
                q = _pbinom(d, r)
                tot += w * (fsum(q[:c + 1]) + fsum(q[d - c:]))
        return tot
    n = 8
    while pot(n) < poder:
        n *= 2
        if n > limite:
            return {"n": None, "leitura": f"mais de {limite} tarefas"}
    lo, hi = n // 2, n
    while hi - lo > 1:
        m = (lo + hi) // 2
        lo, hi = (lo, m) if pot(m) >= poder else (m, hi)
    while any(pot(hi + j) < poder for j in range(1, 6)):  # o poder exato serrilha: exige que se mantenha
        hi += 1
    return {"n": hi, "poder": pot(hi), "alfa": alfa, "p01": p01, "p10": p10}


def calibracao(previsoes, faixas=10):
    """`previsoes`: [[chance dita, aconteceu 0/1], ...]. Brier e erro de calibração."""
    faixas = _int(faixas, "faixas", 1, 100)
    vs = [(_prob(p, "previsão"), int(bool(y))) for p, y in previsoes]
    if len(vs) < 10:
        raise ErroLaboratorio("ao menos 10 previsões já resolvidas")
    n, base = len(vs), sum(y for _, y in vs) / len(vs)
    br = fsum((p - y) ** 2 for p, y in vs) / n
    fx = {}
    for p, y in vs:
        fx.setdefault(min(faixas - 1, int(p * faixas)), []).append((p, y))
    t = [{"faixa": [k / faixas, (k + 1) / faixas], "n": len(x), "dito": fsum(p for p, _ in x) / len(x), "aconteceu": sum(y for _, y in x) / len(x)} for k, x in sorted(fx.items())]
    ref = base * (1 - base)
    return {"brier": br, "brier_de_quem_diz_sempre_a_media": ref, "ganho": 1 - br / ref if ref else None, "erro_de_calibracao": fsum(x["n"] / n * abs(x["dito"] - x["aconteceu"]) for x in t), "por_faixa": t, "limite": "Com poucas previsões por faixa, o erro de calibração sai maior do que é."}


def dispersao(contagens, simulacoes=5000, semente=1):
    """Contagens parecidas demais, ou espalhadas demais, para sorteios iguais e independentes."""
    c = [_int(int(x), "contagem", 0, 10 ** 7) for x in contagens]
    if len(c) < 3 or not sum(c):
        raise ErroLaboratorio("ao menos três contagens, com algum evento")
    if sum(c) * simulacoes > 3 * 10 ** 7:
        raise ErroLaboratorio("eventos demais para simular; reduza simulacoes")
    m = sum(c) / len(c)
    est = lambda v: fsum((x - m) ** 2 for x in v) / m
    g, o = random.Random(semente), est(c)
    menor = maior = 0
    for _ in range(simulacoes):
        v = [0] * len(c)
        for i in g.choices(range(len(c)), k=sum(c)):
            v[i] += 1
        s = est(v)
        menor += s <= o + 1e-9
        maior += s >= o - 1e-9
    return {"estatistica": o, "p_espalhadas_demais": (maior + 1) / (simulacoes + 1), "p_parecidas_demais": (menor + 1) / (simulacoes + 1), "semente": semente, "hipotese": "cada evento cai em qualquer grupo com a mesma chance", "limite": "Dois testes sobre o mesmo dado: compare cada p com metade do nível."}


# nome: (função, parâmetros, para que serve)
TESTES = {"binomial": (binomial, "sucessos, n, p0, lado", "uma proporção difere do prometido?"), "fisher": (fisher, "a, b, c, d", "dois grupos têm a mesma chance?"), "mcnemar": (mcnemar, "so_a, so_b", "dois métodos nas mesmas tarefas"),
          "permutacao": (permutacao, "a, b, sorteios, semente", "duas médias diferem?"), "bootstrap": (bootstrap, "valores, estatistica, confianca, sorteios, semente", "incerteza de média ou mediana"), "efeito_minimo": (efeito_minimo, "n, p0, alfa, poder", "que desvio este tamanho enxerga?"),
          "tamanho_pareado": (tamanho_pareado, "p01, p10, alfa, poder", "quantas tarefas comparar?"), "calibracao": (calibracao, "previsoes, faixas", "as chances ditas se cumpriram?"), "dispersao": (dispersao, "contagens, simulacoes, semente", "contagens regulares ou espalhadas demais?")}


def rodar(teste, dados):
    if teste not in TESTES:
        raise ErroLaboratorio(f"teste deve ser um de {', '.join(TESTES)}")
    f, ps, _ = TESTES[teste]
    aceita = ps.split(", ")
    if not isinstance(dados, dict) or set(dados) - set(aceita):
        raise ErroLaboratorio(f"{teste} aceita: {ps}")
    try:
        return f(**dados)
    except TypeError as x:
        raise ErroLaboratorio(f"{teste} precisa de: {ps}") from x
