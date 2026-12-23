"""Estatística com pressupostos explícitos. Nenhuma função daqui conclui sobre intenção ou fraude."""
import random
from math import comb, erf, exp, lgamma, log, sqrt

from .busca import conferir

AVISO = ("Resultado condicionado às hipóteses informadas. Distância ou probabilidade baixa não demonstra "
         "irregularidade: pode indicar que a hipótese usada está errada.")


def _lncomb(n, k):
    return lgamma(n + 1) - lgamma(k + 1) - lgamma(n - k + 1)


def clopper_pearson(k, n, conf=0.95):
    """Intervalo exato para uma proporção. Conservador: cobre ao menos a confiança pedida."""
    if n < 1 or not 0 <= k <= n:
        raise ValueError("use 0 <= sucessos <= n, com n positivo")
    a = (1 - conf) / 2

    def acha(f):
        lo, hi = 0.0, 1.0
        for _ in range(60):
            m = (lo + hi) / 2
            lo, hi = (m, hi) if f(m) else (lo, m)
        return (lo + hi) / 2
    if n > 100_000:
        raise ValueError("use até 100.000 observações")
    cauda = lambda p, r: sum(exp(_lncomb(n, i) + i * log(p) + (n - i) * log(1 - p)) for i in r) if 0 < p < 1 else float(0 in r if p <= 0 else n in r)
    return (acha(lambda p: cauda(p, range(k, n + 1)) < a) if k else 0.0, acha(lambda p: cauda(p, range(k + 1)) > a) if k < n else 1.0)


def espacamento(universo, distribuidos, distancia):
    """P(nenhum dos `distribuidos` números uniformes caiu nas `distancia` primeiras posições)."""
    if not 0 < distribuidos <= universo or not 0 <= distancia <= universo:
        raise ValueError("parâmetros fora do universo")
    if distancia + distribuidos > universo:
        return 0.0
    return min(1.0, exp(_lncomb(universo - distancia, distribuidos) - _lncomb(universo, distribuidos)))


def sensibilidade_quantidade(universo, distancia, limiar=0.05):
    """Maior quantidade distribuída para a qual a distância ainda tem probabilidade >= limiar."""
    lo, hi = 0, universo
    while lo < hi:
        meio = (lo + hi + 1) // 2
        if espacamento(universo, meio, distancia) >= limiar:
            lo = meio
        else:
            hi = meio - 1
    return lo


def vies_modulo(valores, series):
    """Quantos dos `valores` brutos (0 a valores-1) caem em cada série depois de subtrair até caber."""
    if not 0 < series <= valores:
        raise ValueError("séries deve ficar entre 1 e a quantidade de valores brutos")
    q, r = divmod(valores, series)
    alto = q + 1 if r else q
    return {"minimo_de_valores_por_serie": q, "maximo_de_valores_por_serie": alto, "series_favorecidas": r, "razao": alto / q,
            "distancia_da_uniforme": r * (series - r) / (valores * series), "leitura": "sem viés" if not r else f"as {r} primeiras séries têm {100 * (alto / q - 1):.2f}% mais chance que as outras"}


def digito_por_emissao(emissao, posicao):
    """Chance de cada algarismo numa posição (1 = unidade) se os bilhetes vão de 0 a emissao-1."""
    if emissao < 1 or not 1 <= posicao <= 6:
        raise ValueError("parâmetros inválidos")
    b = 10 ** posicao
    conta = [emissao // b * (b // 10) + min(max(emissao % b - d * (b // 10), 0), b // 10) for d in range(10)]
    return [c / emissao for c in conta]


def chance_do_contemplado(universo, distribuidos, sentido="alternado", primeiro="inferior", circular=False):
    """Fração do universo que leva a cada número distribuído, quando a regra manda buscar o vizinho.

    O número de referência pode ser equiprovável e a chance de cada participante, não: quem está na borda de
    um vazio herda o vazio inteiro.
    """
    xs = sorted(set(distribuidos))
    if not xs or xs[0] < 0 or xs[-1] >= universo:
        raise ValueError("números fora do universo")
    conferir(sentido, primeiro, circular)
    peso = {x: 1 for x in xs}
    antes, depois = xs[0], universo - 1 - xs[-1]

    def vazio(a, b, g):
        if sentido.startswith("superior"):
            peso[b] += g
        elif sentido.startswith("inferior"):
            peso[a] += g
        else:
            meio = g // 2 + (g % 2 and primeiro == "inferior")
            peso[a] += meio
            peso[b] += g - meio
    for a, b in zip(xs, xs[1:]):
        vazio(a, b, b - a - 1)
    sem = 0
    if circular:
        vazio(xs[-1], xs[0], antes + depois)
    else:
        if sentido == "inferior":
            sem += antes
        else:
            peso[xs[0]] += antes
        if sentido == "superior":
            sem += depois
        else:
            peso[xs[-1]] += depois
    maior = max(xs, key=peso.get)
    return {"participantes": len(xs), "sem_contemplado": sem / universo, "chance_media": sum(peso.values()) / universo / len(xs), "maior": {"numero": maior, "chance": peso[maior] / universo},
            "menor": min(peso.values()) / universo, "razao_maior_menor": max(peso.values()) / min(peso.values()), "_peso": peso}


def hipergeometrica_cauda(total, marcados, sorteados, ao_menos):
    """P(ao menos k marcados em sorteio sem reposição)."""
    if not (0 <= marcados <= total and 0 <= sorteados <= total) or ao_menos < 0:
        raise ValueError("parâmetros inválidos")
    lo, hi = max(0, sorteados - (total - marcados)), min(marcados, sorteados)
    if ao_menos <= lo:
        return 1.0
    d = _lncomb(total, sorteados)
    return min(1.0, sum(exp(_lncomb(marcados, i) + _lncomb(total - marcados, sorteados - i) - d)
                        for i in range(ao_menos, hi + 1)))


def concentracao_minima(total, sorteados, vitorias, limiar=0.01):
    """Menor quantidade de números de uma pessoa que torna `vitorias` plausível."""
    lo, hi = vitorias, total
    while lo < hi:
        meio = (lo + hi) // 2
        if hipergeometrica_cauda(total, meio, sorteados, vitorias) >= limiar:
            hi = meio
        else:
            lo = meio + 1
    return lo


def bonferroni(ps, alfa=0.05):
    return [p <= alfa / len(ps) for p in _ps(ps)]


def holm(ps, alfa=0.05):
    ps, ok, r = _ps(ps), True, [False] * len(ps)
    for i, j in enumerate(sorted(range(len(ps)), key=ps.__getitem__)):
        ok = ok and ps[j] <= alfa / (len(ps) - i)
        r[j] = ok
    return r


def fdr(ps, alfa=0.05, dependencia=False):
    """Benjamini-Hochberg; com dependencia=True, Benjamini-Yekutieli (dependência arbitrária)."""
    ps = _ps(ps)
    m = len(ps)
    c = sum(1 / i for i in range(1, m + 1)) if dependencia else 1
    ordem, corte = sorted(range(m), key=ps.__getitem__), 0
    for i, j in enumerate(ordem, 1):
        if ps[j] <= alfa * i / (m * c):
            corte = i
    r = [False] * m
    for j in ordem[:corte]:
        r[j] = True
    return r


def _ps(ps):
    ps = list(ps)
    if not ps or any(not 0 <= p <= 1 for p in ps):
        raise ValueError("informe p-valores entre 0 e 1")
    return ps


def wilson(sucessos, n, z=1.959963984540054):
    if not 0 <= sucessos <= n or n == 0:
        raise ValueError("contagens inválidas")
    p, d = sucessos / n, 1 + z * z / n
    c, m = (p + z * z / (2 * n)) / d, z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - m), min(1.0, c + m)


def uniformidade(contagens, simulacoes=20000, semente=1):
    """Qui-quadrado com p-valor por Monte Carlo, válido também para contagens pequenas."""
    n, k = sum(contagens), len(contagens)
    if k < 2 or n == 0 or min(contagens) < 0:
        raise ValueError("contagens inválidas")
    if n * simulacoes > 50_000_000:
        raise ValueError("amostra grande demais para esta simulação; reduza simulacoes")
    esp = n / k

    def q(c):
        return sum((x - esp) ** 2 for x in c) / esp

    obs, r, maiores = q(contagens), random.Random(semente), 0
    for _ in range(simulacoes):
        c = [0] * k
        for x in r.choices(range(k), k=n):
            c[x] += 1
        maiores += q(c) >= obs - 1e-12
    return {"qui_quadrado": obs, "p": (maiores + 1) / (simulacoes + 1), "simulacoes": simulacoes, "n": n,
            "poder": "baixo: menos de 5 esperados por categoria" if esp < 5 else "verifique antes de concluir ausência de efeito"}


def poder_binomial(n, p0, p1, alfa=0.05):
    """Poder exato do teste unilateral p > p0 quando a taxa real é p1."""
    def cauda(p, k):
        return sum(comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k, n + 1))
    if not (0 < p0 < p1 < 1 and 0 < n <= 1000):
        raise ValueError("use 0 < p0 < p1 < 1 e n até 1000")
    k = next((k for k in range(n + 2) if cauda(p0, k) <= alfa))
    return {"rejeita_a_partir_de": k if k <= n else None, "poder": cauda(p1, k), "nivel_real": cauda(p0, k)}


def tendencia(valores):
    """Mann-Kendall com aproximação normal; exige ao menos 8 períodos."""
    n = len(valores)
    if n < 8:
        return {"conclusao": "poucos períodos para testar tendência", "n": n}
    s = sum((b > a) - (b < a) for i, a in enumerate(valores) for b in valores[i + 1:])
    empates = sum(t * (t - 1) * (2 * t + 5) for t in (valores.count(v) for v in set(valores)))
    var = (n * (n - 1) * (2 * n + 5) - empates) / 18
    if var == 0:
        return {"s": 0, "p": 1.0, "n": n}
    z = (s - (s > 0) + (s < 0)) / sqrt(var)
    return {"s": s, "p": 1 - erf(abs(z) / sqrt(2)), "n": n}


def bayes_sensibilidade(verossimilhancas, prioris):
    """Posteriores sob várias prioris. Hipóteses tratadas como exaustivas e exclusivas: diga se não forem."""
    saida = []
    for nome, pr in prioris.items():
        if set(pr) != set(verossimilhancas) or abs(sum(pr.values()) - 1) > 1e-9 or min(pr.values()) < 0:
            raise ValueError(f"priori {nome} inválida")
        z = sum(pr[h] * verossimilhancas[h] for h in pr)
        if z <= 0:
            raise ValueError("nenhuma hipótese explica o dado")
        saida.append({"priori": nome, "posterior": {h: pr[h] * verossimilhancas[h] / z for h in pr}})
    return saida
