"""Controles sintéticos: promoções inventadas, corretas e com erro injetado. Mede falsos positivos e negativos.

Uso: python harness/controles.py [--casos 500] [--semente 1]
Os números medem o motor e a classificação, não a leitura de regulamentos por IA.
"""
import argparse
import json
import random
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent.parent / x) for x in ("", "plugin/skills/promoaudit/scripts")]

from promoaudit.busca import contemplado  # noqa: E402
from promoaudit.cli import classificar  # noqa: E402
from promoaudit.regras import apurar, formatar  # noqa: E402


def promocao(r):
    grupos, itens = r.choice([5, 20, 60, 300]), r.choice([10, 100, 1000])
    lo = r.choice([0, 1])
    ndig = len(str(lo + grupos - 1)) + r.choice([0, 1])
    di = len(str(itens - 1))
    premios = [r.randint(1, 5) for _ in range(ndig)]
    regra = {
        "componentes": [
            {"nome": "grupo", "digitos": [{"premio": p, "posicao": r.randint(1, 3)} for p in premios],
             "faixa": [lo, lo + grupos - 1], "ajuste": "subtrair_ate_caber"},
            {"nome": "item", "digitos": [{"premio": r.randint(1, 5), "posicao": r.randint(1, 3)} for _ in range(di)],
             "faixa": [0, itens - 1], "ajuste": "nenhum"}],
        "busca": {"unidade": r.choice(["numero", "grupo", "item"]), "sentido": r.choice(["alternado", "inferior", "superior"]),
                  "primeiro": r.choice(["inferior", "superior"]), "circular": True}}
    bilhetes = [f"{r.randrange(100000):06d}" for _ in range(5)]
    return regra, bilhetes


def rodar(casos, semente):
    r = random.Random(semente)
    m = {"corretos": 0, "falsos_positivos": 0, "com_erro": 0, "falsos_negativos": 0,
         "sem_lista": 0, "abstencao_correta": 0}
    while m["corretos"] < casos:
        regra, bilhetes = promocao(r)
        try:
            base = apurar(regra, bilhetes)["valores"]
        except ValueError:
            continue
        faixas = {c["nome"]: c["faixa"] for c in regra["componentes"]}
        lista = [{k: r.randint(*f) for k, f in faixas.items()} for _ in range(r.randint(2, 60))]
        certo = contemplado(regra, base, lista)
        if certo is None:
            continue
        pub = formatar(regra, certo)
        m["corretos"] += 1
        m["falsos_positivos"] += classificar(regra, base, pub, lista)[0] != "CONSISTENT"
        outros = [v for v in lista if v != certo]
        if outros:
            m["com_erro"] += 1
            errado = formatar(regra, r.choice(outros))
            m["falsos_negativos"] += classificar(regra, base, errado, lista)[0] != "INCONSISTENT_RULE"
        if certo != base:
            m["sem_lista"] += 1
            m["abstencao_correta"] += classificar(regra, base, pub, None)[0] == "REQUIRES_CLARIFICATION"
    return m


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--casos", type=int, default=500)
    p.add_argument("--semente", type=int, default=1)
    a = p.parse_args()
    m = rodar(a.casos, a.semente)
    print(json.dumps(m, indent=2))
    sys.exit(bool(m["falsos_positivos"] or m["falsos_negativos"] or m["abstencao_correta"] != m["sem_lista"]))
