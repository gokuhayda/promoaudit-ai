"""Mede se a investigação adaptativa gasta menos que um roteiro fixo, e se perde algo com isso.

  python -m harness.investigacao [--semente 7] [--n 4000]

Mundos sorteados: em cada um, uma explicação (ou nenhuma) existe e cada documento pode estar indisponível.
Os cenários de frequência são inventados de propósito e incluem um desfavorável. Os números valem para a
simulação, não para casos reais.
"""
import argparse
import json
import random
import statistics

from promoaudit import investigar as inv

CENARIOS = {  # peso de cada verdade
    "regular_predomina": {"coincide": 70, "revisar_transcricao": 8, "aditamento": 6, "elegibilidade": 12, "errata": 1, "captura_historica": 1, "nada": 2},
    "uniforme": dict.fromkeys(("coincide", "revisar_transcricao", "aditamento", "elegibilidade", "errata", "captura_historica", "nada"), 1),
    "desfavoravel": {"coincide": 5, "revisar_transcricao": 1, "aditamento": 1, "elegibilidade": 3, "errata": 20, "captura_historica": 20, "nada": 50}}
FIXO = [a for a in inv.ACOES if a != "selar"]


def mundo(r, pesos):
    v = r.choices(list(pesos), list(pesos.values()))[0]
    return {"incoerente": r.random() < .2, "verdade": v, "faltam": {a for a in inv.ACOES if a not in ("selar", "calcular", "revisar_transcricao", "coerencia") and r.random() < (.05 if a in inv.PORTOES else .25)}}


def olhar(m, a):
    if a in m["faltam"] or (a == "coerencia" and "regulamento" in m["faltam"]):
        return "indisponivel"
    if a in inv.PORTOES:
        return "obtido"
    if a == "coerencia":
        return "contraditorio" if m["incoerente"] else "coerente"
    if a == "calcular":
        return "coincide" if m["verdade"] == "coincide" else "difere"
    return "explica" if m["verdade"] == a else "nao_explica"


def adaptativa(m):
    e = inv.iniciar("simulação", 200)
    while (p := inv.proxima(e))["acao"]:
        inv.registrar(e, p["acao"], olhar(m, p["acao"]), "sim")
    c = inv.concluir(e)
    return e["gasto"], (c["classe"], "achados_independentes" in c), len(e["registros"])


def fixa(m):
    """Roteiro que cumpre a lista inteira, na ordem escrita."""
    e = inv.iniciar("simulação", 200)
    for a in FIXO:
        e["gasto"] += inv.ACOES[a][1]
        e["registros"].append({"acao": a, "resultado": olhar(m, a), "fonte": "sim", "nota": ""})
    c = inv.concluir(e)
    return e["gasto"], (c["classe"], "achados_independentes" in c), len(FIXO)


def medir(semente=7, n=4000):
    s = {}
    for nome, pesos in CENARIOS.items():
        r = random.Random(f"{semente}-{nome}")
        ms = [mundo(r, pesos) for _ in range(n)]
        a, f = [adaptativa(m) for m in ms], [fixa(m) for m in ms]
        ca, cf = statistics.mean(x[0] for x in a), statistics.mean(x[0] for x in f)
        s[nome] = {"mundos": n, "custo_adaptativa": round(ca, 2), "custo_fixa": round(cf, 2), "economia": round(1 - ca / cf, 3),
                   "mesma_conclusao": round(sum(x[1] == y[1] for x, y in zip(a, f)) / n, 4),
                   "acusacoes_indevidas": sum(x[1][0] == "INCONSISTENT_RULE" for x in a)}
    return {"semente": semente, "custo": "unidades declaradas em investigar.ACOES", "limite": "simulação com frequências inventadas; não estima desempenho em casos reais", "cenarios": s}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--semente", type=int, default=7)
    p.add_argument("--n", type=int, default=4000)
    a = p.parse_args()
    print(json.dumps(medir(a.semente, a.n), ensure_ascii=False, indent=2))
