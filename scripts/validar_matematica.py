"""Compara o motor com contas refeitas por outro caminho: enumeração, frações exatas e laços simples.

  python scripts/validar_matematica.py [--n 20000] [--semente 1]
As contas de referência ficam aqui e em tests/oraculo.py, e não usam nada do pacote. Divergência derruba o programa.
"""
import argparse
import json
import random
import sys
import time
from datetime import date
from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal
from fractions import Fraction as F
from itertools import combinations, permutations
from math import comb
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RAIZ), str(RAIZ / "plugin/skills/promoaudit/scripts")]
from promoaudit import busca, estatistica as est, logica_comercial as lc, mecanismo as mec, ofertas, precos, regras  # noqa: E402
from tests import oraculo  # noqa: E402

SENT = ("alternado", "inferior", "superior", "superior_depois_inferior", "inferior_depois_superior")


def regra(r, pequeno=False):
    cs = []
    for k in range(r.randint(1, 2 if pequeno else 3)):
        nd = r.randint(1, 1 if pequeno else 4)
        lo = r.choice([0, 0, 1, r.randint(0, 5)])
        hi = lo + (r.randint(1, 8) if pequeno else r.randint(1, 10 ** nd))
        cs.append({"nome": f"c{k}", "digitos": [{"premio": r.randint(1, 5), "posicao": r.randint(1, 5)} for _ in range(nd)], "faixa": [lo, hi], "ajuste": r.choice(["nenhum", "subtrair_ate_caber", "somar_ou_subtrair_ate_caber"]), "largura": max(nd, len(str(hi)))})
    return {"componentes": cs}


def bilhetes(r):
    return [f"{r.randrange(10 ** 6):0{r.choice([5, 6])}d}"[-6:] for _ in range(5)]


def apuracao(r):
    g, b = regra(r), bilhetes(r)
    esp = oraculo.numero(g["componentes"], b)
    try:
        v = regras.apurar(g, b)["valores"]
        obt = [v[c["nome"]] for c in g["componentes"]]
    except regras.ErroRegra:
        obt = None
    return esp, obt


def aproximacao(r):
    g = regra(r, True)
    cs = g["componentes"]
    u = r.choice(["numero"] + [c["nome"] for c in cs])

    def b():
        s = r.choice(SENT)
        return {"unidade": u, "sentido": s, "primeiro": r.choice(["inferior", "superior"]), "circular": "_depois_" not in s and r.random() < .5}
    g["busca"], g["busca_desclassificado"] = r.choice([b(), b(), None]), r.choice([b(), None])
    sorte = lambda: [r.randint(*c["faixa"]) for c in cs]
    base = sorte()
    est_ = {tuple(sorte()): r.choice(["elegivel", "elegivel", "desclassificado", "cancelado"]) for _ in range(r.randint(1, 6))}
    esp = oraculo.contemplado(cs, base, g["busca"], g["busca_desclassificado"], est_)
    d = lambda v: {c["nome"]: x for c, x in zip(cs, v)}
    f = lambda v: regras.formatar(g, d(v))
    return f(esp) if esp else None, busca.determinar(g, d(base), {f(k): e for k, e in est_.items()})["contemplado"]


def distancia(r):
    n = r.randint(2, 40)
    i, a, s, p = r.randrange(n), r.randrange(n), r.choice(SENT), r.choice(["inferior", "superior"])
    c = "_depois_" not in s and r.random() < .5
    cs = [{"nome": "n", "faixa": [0, n - 1]}]
    o = oraculo.percurso(cs, [i], {"unidade": "n", "sentido": s, "primeiro": p, "circular": c})
    return o.index([a]) if [a] in o else None, busca.antes(n, i, a, s, p, c)


def chance(r):
    u = r.randint(3, 40)
    ns, s, p = r.sample(range(u), r.randint(1, min(7, u))), r.choice(SENT), r.choice(["inferior", "superior"])
    c = "_depois_" not in s and r.random() < .5
    conta = dict.fromkeys(ns, 0)
    for i in range(u):
        o = oraculo.percurso([{"nome": "n", "faixa": [0, u - 1]}], [i], {"unidade": "n", "sentido": s, "primeiro": p, "circular": c})
        x = next((v[0] for v in o if v[0] in conta), None)
        if x is not None:
            conta[x] += 1
    return conta, est.chance_do_contemplado(u, ns, s, p, c)["_peso"]


def perto(a, b, tol=1e-9):
    return abs(float(a) - float(b)) <= tol * max(1e-12, abs(float(a))) + 1e-12


def probabilidade(r):
    """Hipergeométrica, espaçamento e 'nenhum antes' contra frações exatas."""
    t = r.randint(2, 400)
    m, s = r.randint(0, t), r.randint(0, t)
    k = r.randint(0, s)
    exato = F(sum(comb(m, i) * comb(t - m, s - i) for i in range(k, min(m, s) + 1) if 0 <= s - i <= t - m), comb(t, s))
    a = perto(exato, est.hipergeometrica_cauda(t, m, s, k), 1e-7)
    n, d = r.randint(1, t), r.randint(0, t - 1)
    b = perto(F(comb(t - 1 - d, n - 1), comb(t - 1, n - 1)), busca.prob_nenhum_antes(t, d, n), 1e-7)
    e = perto(F(comb(t - d, n), comb(t, n)), est.espacamento(t, n, d), 1e-7)
    return [True] * 3, [a, b, e]


def vies(r):
    v = r.randint(1, 3000)
    s = r.randint(1, min(v, 1500))
    conta = [0] * s
    for x in range(v):
        conta[x % s] += 1
    e = est.vies_modulo(v, s)
    return ([min(conta), max(conta), True], [e["minimo_de_valores_por_serie"], e["maximo_de_valores_por_serie"], perto(sum(abs(F(c, v) - F(1, s)) for c in conta) / 2, e["distancia_da_uniforme"])])


def desconto(r):
    h, a, p, x, y = (r.randint(1, 300000), r.randint(1, 300000), r.randint(0, 300000), r.randint(0, 5000), r.randint(0, 5000))
    q = lambda n, d: float((Decimal(n) * 100 / Decimal(d)).quantize(Decimal("0.1"), ROUND_HALF_EVEN)) + 0.0
    f = lambda c: f"{c // 100}.{c % 100:02d}"
    d = precos.desconto_real(f(h), f(a), f(p), f(x), f(y))
    return [q(a - p, a), q(h - p, h), q(h + x - p - y, h + x)], [d["desconto_anunciado"], d["desconto_real"], d["desconto_real_com_frete"]]


def carrinho(r):
    """Cupons somáveis, percentual antes do valor fixo, por um cálculo escrito à parte."""
    cs = [{"codigo": f"C{i}", "empresa": "X", "tipo": r.choice(["percentual", "valor"]), "valor": str(r.randint(1, 40)), "teto": None if r.random() < .6 else str(r.randint(1, 30)), "minimo": None if r.random() < .5 else str(r.randint(10, 200)),
           "acumula_com": [f"C{j}" for j in range(3) if j != i]} for i in range(r.randint(1, 3))]
    for c in cs:
        if c["tipo"] == "valor":
            c["teto"] = None
    itens = [(r.randint(1, 20000), r.randint(1, 3)) for _ in range(r.randint(1, 3))]
    frete, tot = r.choice([0, 990, 1500]), sum(v * q for v, q in itens)
    resto = tot
    for c in sorted((c for c in cs if not c["minimo"] or tot >= int(c["minimo"]) * 100), key=lambda c: (c["tipo"] != "percentual", c["codigo"])):
        d = int((Decimal(resto) * int(c["valor"]) / 100).quantize(Decimal(1), ROUND_HALF_UP)) if c["tipo"] == "percentual" else int(c["valor"]) * 100
        if c["teto"]:
            d = min(d, int(c["teto"]) * 100)
        resto -= min(d, resto)
    p = lc.politica({"cupons": [{k: v for k, v in c.items() if v is not None} for c in cs]})
    s = lc.simular(p, lc.cenario({"data": "2030-01-15", "itens": [{"preco": f"{v / 100:.2f}", "quantidade": q} for v, q in itens], "frete": f"{frete / 100:.2f}", "cupons": [c["codigo"] for c in cs]}))
    return resto + frete, s["total"]


def melhor_combinacao(r):
    """Vale a combinação permitida com o menor total na pior ordem de aplicação; no empate, a com menos cupons."""
    cs = [{"codigo": f"C{i}", "empresa": "X", "tipo": r.choice(["percentual", "valor"]), "valor": str(r.randint(1, 40)), "acumula_com": [f"C{j}" for j in range(3) if j != i and r.random() < .7], "fonte": "https://x.test/"} for i in range(r.randint(1, 3))]
    sub, ops = r.randint(100, 50000), []
    aceita = lambda a, b: b["codigo"] in a["acumula_com"] and a["codigo"] in b["acumula_com"]
    for k in range(1, len(cs) + 1):
        for g in combinations(cs, k):
            if all(aceita(a, b) for a, b in combinations(g, 2)):
                ts = []
                for o in permutations(g):
                    t = sub
                    for c in o:
                        t -= min(t, int((Decimal(t) * int(c["valor"]) / 100).quantize(Decimal(1), ROUND_HALF_UP)) if c["tipo"] == "percentual" else int(c["valor"]) * 100)
                    ts.append(t)
                ops.append((max(ts), k, min(ts)))
    certos = {m for p, k, m in ops if (p, k) == min(ops)[:2]}
    obt = ofertas.centavos(ofertas.otimizar(cs, f"{sub / 100:.2f}", "0", date(2030, 1, 15))["melhor"]["total"])
    return True, obt in certos or (obt, certos)


def _busca(r, unidade="n"):
    s = r.choice(SENT)
    return {"unidade": unidade, "sentido": s, "primeiro": r.choice(["inferior", "superior"]), "circular": "_depois_" not in s and r.random() < .5}


def faixa_examinada(r):
    """Os intervalos deduzidos são exatamente as casas que a busca visita antes do alvo."""
    n = r.randint(1, 45)
    i, a, b = r.randrange(n), r.randrange(n), _busca(r)
    o = [x[0] for x in oraculo.percurso([{"nome": "n", "faixa": [0, n - 1]}], [i], b)]
    v = mec.examinados(n, i, a, b["sentido"], b["primeiro"], b["circular"])
    return set(o[:o.index(a)]) if a in o else None, None if v is None else {x for p, q in v for x in range(p, q + 1)}


def necessaria_e_suficiente(r):
    """Para qualquer distribuição: a busca para no alvo se, e só se, a condição deduzida vale."""
    n = r.randint(2, 30)
    g = {"componentes": [{"nome": "n", "digitos": [{"premio": 1, "posicao": 2}, {"premio": 1, "posicao": 1}], "faixa": [0, n - 1]}]}
    b = {**_busca(r), "unidade": "numero"}
    ns = r.sample(range(n), r.randint(1, min(6, n)))
    i, a = r.randrange(n), r.choice(ns)
    o = next((x[0] for x in oraculo.percurso(g["componentes"], [i], b) if x[0] in ns), None)
    return o == a, mec.compativel(g, {"n": i}, {"n": a}, b, {"numeros": ns})["compativel"]


def regioes(r):
    """Pesos, medidas de equidade e referências perdidas contra a contagem de cada referência, com e sem grupos."""
    s, t = r.randint(1, 4), r.randint(2, 9)
    cs = [{"nome": "s", "digitos": [{"premio": 1, "posicao": 1}], "faixa": [0, s - 1]}, {"nome": "n", "digitos": [{"premio": 2, "posicao": 1}], "faixa": [0, t - 1]}]
    b = _busca(r, r.choice(["numero", "n"]))
    ns = r.sample(range(s * t), r.randint(1, min(8, s * t)))
    conta, sem = dict.fromkeys(ns, 0), 0
    for i in range(s * t):
        x = next((v[0] * t + v[1] for v in oraculo.percurso(cs, [i // t, i % t], b) if v[0] * t + v[1] in conta), None)
        if x is None:
            sem += 1
        else:
            conta[x] += 1
    tot, n = sum(conta.values()), len(ns)
    ps = [F(v, tot) for v in conta.values()]
    gini = sum(abs(p - q) for p in ps for q in ps) / (2 * n)
    e = mec.equidade({"componentes": cs}, {"numeros": ns}, b)
    return [True] * 6, [perto(max(ps), e["chance_maxima"]), perto(min(ps), e["chance_minima"]), perto(gini, e["gini"]), perto(sum(abs(p - F(1, n)) for p in ps) / 2, e["variacao_total"]), perto(1 / sum(p * p for p in ps), e["participantes_efetivos_simpson"]), perto(F(sem, s * t), e["sem_contemplado"])]


def formacao_do_numero(r):
    """Chance de cada valor, com algarismo repetido, contra a contagem de todos os finais possíveis de dois bilhetes."""
    c = {"nome": "c", "digitos": [{"premio": r.randint(1, 2), "posicao": 1} for _ in range(r.randint(1, 3))], "ajuste": r.choice(["nenhum", "subtrair_ate_caber", "somar_ou_subtrair_ate_caber"])}
    lo = r.randint(0, 4)
    c["faixa"], c["largura"] = [lo, lo + r.randint(1, 10 ** len(c["digitos"]))], 4
    conta, fora = {}, 0
    for a in range(10):
        for z in range(10):
            v = oraculo.numero([c], [f"0000{a}", f"0000{z}"])
            if v is None:
                fora += 1
            else:
                conta[v[0]] = conta.get(v[0], 0) + 1
    qs = [conta.get(v, 0) for v in range(c["faixa"][0], c["faixa"][1] + 1)]
    f = mec.formacao({"componentes": [c]})["partes"][0]
    return [qs.count(0), True, True, True], [f["nunca_saem"], perto(F(fora, 100), f["sem_regra_para_o_resultado"]), perto(F(min(qs), 100), f["chance_menor"]), perto(F(max(qs), 100), f["chance_maior"])]


TESTES = {"apuracao": (apuracao, 1), "aproximacao": (aproximacao, 1), "distancia": (distancia, 1), "chance_do_contemplado": (chance, .1), "probabilidade": (probabilidade, .05), "vies_de_modulo": (vies, .05), "desconto": (desconto, 1), "carrinho": (carrinho, .5), "melhor_combinacao": (melhor_combinacao, .1),
          "faixa_examinada": (faixa_examinada, 1), "necessaria_e_suficiente": (necessaria_e_suficiente, 1), "regioes_e_equidade": (regioes, .3), "formacao_do_numero": (formacao_do_numero, .05)}


def main(argv=None):
    a = argparse.ArgumentParser()
    a.add_argument("--n", type=int, default=20000)
    a.add_argument("--semente", type=int, default=1)
    a.add_argument("--json")
    a = a.parse_args(argv)
    saida, erros = {}, 0
    for nome, (f, fr) in TESTES.items():
        r, ini, falhas, k = random.Random(f"{a.semente}-{nome}"), time.time(), [], max(50, int(a.n * fr))
        for i in range(k):
            e, o = f(r)
            if e != o and len(falhas) < 5:
                falhas.append({"caso": i, "esperado": str(e), "obtido": str(o)})
            erros += e != o
        saida[nome] = {"comparacoes": k, "falhas": falhas, "segundos": round(time.time() - ini, 1)}
    saida["total"] = sum(v["comparacoes"] for v in saida.values())
    saida["divergencias"] = erros
    t = json.dumps(saida, ensure_ascii=False, indent=1)
    print(t)
    if a.json:
        Path(a.json).write_text(t + "\n", encoding="utf-8")
    return 1 if erros else 0


if __name__ == "__main__":
    sys.exit(main())
