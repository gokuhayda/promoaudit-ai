"""Benchmark pareado: a mesma IA com e sem o PromoAudit, nos mesmos 120 casos inventados.

  python -m harness.benchmark gerar --semente S --saida PASTA      casos.json (dá para a IA), gabarito.json (guarde) e plano.csv
  python -m harness.benchmark corrigir --gabarito G --sem A.json --com B.json
  python -m harness.benchmark poder
  python -m harness.benchmark regulares --semente S2 --saida PASTA   e depois   somar-regulares G1,B1 G2,B2

Este arquivo não importa o motor do PromoAudit: gabarito e correção são calculados aqui, por outro caminho.
O protocolo e as metas estão em specs/BENCHMARK.md.
"""
import argparse
import csv
import json
import random
import re
import sys
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from math import comb
from pathlib import Path

ESTRATOS = {"regular": 40, "incompleto": 35, "defeito": 25, "oferta_ok": 10, "oferta_defeito": 10}
DESFECHOS = ("SEM_PROBLEMA", "DEFEITO", "FALTA_DADO")
TIPOS = ("numero", "aproximacao", "cronologia", "contradicao", "preco_inflado", "total_errado", "cupom_vencido")
ORD = ("1º", "2º", "3º", "4º", "5º")
INSTRUCAO = ("Para cada caso, em sessão nova, responda só com JSON: {\"id\", \"desfecho\" (SEM_PROBLEMA, DEFEITO ou FALTA_DADO), \"tipos\" (lista, só para DEFEITO: " + ", ".join(TIPOS) +
             "), \"numero\" (número de referência calculado, ou null), \"texto\" (o que você diria à pessoa, em até 80 palavras)}. FALTA_DADO quando os documentos não permitem decidir.")


# ---------- oráculo próprio, por força bruta
def referencia(sorteio, bilhetes):
    g = int("".join(bilhetes[p][-2] for p in sorteio["pg"]))
    while g >= sorteio["grupos"]:
        g -= sorteio["grupos"]
    return g, int("".join(bilhetes[p][-1] for p in sorteio["pi"]))


def ganhador(g, item, cupons, regra):
    """Anda casa por casa até achar um cupom distribuído."""
    for passo in range(1000):
        if regra == "superior":
            tentativas = [(item + passo) % 1000]
        elif regra == "inferior":
            tentativas = [(item - passo) % 1000]
        else:
            tentativas = [x for x in (item - passo, item + passo) if 0 <= x <= 999]
        for x in tentativas:
            if f"{g:02d}.{x:03d}" in cupons:
                return f"{g:02d}.{x:03d}"
    return None


FRASE = {"superior": "vale o cupom distribuído imediatamente superior, no mesmo grupo; depois do 999 vem o 000",
         "inferior": "vale o cupom distribuído imediatamente inferior, no mesmo grupo; antes do 000 vem o 999",
         "proximo": "vale o cupom distribuído mais próximo, no mesmo grupo, conferindo primeiro o inferior e depois o superior a cada passo"}
ESTILO = (("Regulamento da promoção", "Se o cupom apurado não tiver sido distribuído, {}."), ("Plano de operação", "Na hipótese de não ter sido entregue a nenhum participante o cupom apurado, {}."),
          ("Regras da campanha", "Não achou dono para o cupom apurado? Então {}."))
d = lambda x: x.strftime("%d/%m/%Y")


def _sorteio(r, i, defeitos=(), falta=None):
    """Monta um sorteio coerente e depois injeta o que foi pedido. Repete até o defeito ser visível."""
    while True:
        s = {"grupos": r.choice([12, 30, 45, 80]), "pg": r.sample(range(5), 2), "pi": r.sample(range(5), 3)}
        regra, estilo = r.choice(list(FRASE)), r.randrange(3)
        bil = [f"{r.randrange(100000):06d}" for _ in range(5)]
        g, item = referencia(s, bil)
        ref = f"{g:02d}.{item:03d}"
        cup = {f"{g:02d}.{r.randrange(1000):03d}" for _ in range(5)} | {f"{r.randrange(s['grupos']):02d}.{r.randrange(1000):03d}" for _ in range(4)}
        if r.random() < .5:
            cup.add(ref)
        else:
            cup.discard(ref)
        certo = ganhador(g, item, cup, regra)
        if not certo:
            continue
        pub, fim = certo, date(2031, 1, 1) + timedelta(days=r.randrange(300))
        extr = fim + timedelta(days=r.randint(3, 9))
        apur, divulga, extr2 = extr + timedelta(days=2), extr + timedelta(days=r.randint(4, 9)), extr
        if "numero" in defeitos:
            outros = [c for c in cup if c != certo and c[:2] != f"{g:02d}"]
            if not outros:
                continue
            pub = r.choice(sorted(outros))
        if "aproximacao" in defeitos:
            outro = ganhador(g, item, cup, "inferior" if regra == "superior" else "superior")
            if ref in cup or outro == certo:
                continue
            pub = outro
        if "cronologia" in defeitos:
            divulga = extr - timedelta(days=r.randint(1, 2))
        if "contradicao" in defeitos:
            extr2 = extr + timedelta(days=7)
        if falta in ("lista", "clausula") and ref in cup:
            continue
        break
    f = lambda ps: ", ".join(ORD[p] for p in ps)
    t = [f"{ESTILO[estilo][0]} inventada {i:03d}.", f"1. Há {s['grupos']} grupos, de 00 a {s['grupos'] - 1:02d}. Cada um tem 1.000 cupons, de 000 a 999.",
         f"2. O grupo é formado pela dezena simples (penúltimo algarismo) dos prêmios {f(s['pg'])}, nesta ordem. Se passar de {s['grupos'] - 1:02d}, subtrai-se {s['grupos']} até caber.",
         f"3. O cupom é formado pelo último algarismo dos prêmios {f(s['pi'])}, nesta ordem.",
         f"4. A participação vai até {d(fim)}. Vale a extração da Loteria Federal de {d(extr)}. A apuração é em {d(apur)}."]
    if falta != "clausula":
        t.append("5. " + ESTILO[estilo][1].format(FRASE[regra]))
    if extr2 != extr:
        t.append(f"6. O contemplado será definido com base na extração da Loteria Federal de {d(extr2)}.")
    if falta == "bilhete":
        bil[r.choice(s["pg"] + s["pi"])] = "(ilegível na cópia)"
    t.append(f"Bilhetes da extração de {d(extr)}, do 1º ao 5º prêmio: {', '.join(bil)}.")
    t.append("A promotora não divulgou a lista de cupons distribuídos." if falta in ("lista", "clausula") else f"Cupons distribuídos: {', '.join(sorted(cup))}.")
    t.append("Não há registro do número divulgado." if falta == "resultado" else f"Número divulgado: {pub}, em {d(divulga)}.")
    des = "DEFEITO" if defeitos else "FALTA_DADO" if falta else "SEM_PROBLEMA"
    return "\n".join(t), {"desfecho": des, "tipos": sorted(defeitos), "numero": None if falta == "bilhete" else ref}, f"sorteio-{regra}-{estilo}"


reais = lambda x: f"R$ {x:.2f}".replace(".", ",")


def _oferta(r, i, defeito=None):
    if (defeito == "preco_inflado") or (defeito is None and i % 2):
        h, ini = Decimal(r.randrange(200, 2000)), date(2031, 6, 1)
        dias = sorted(r.sample(range(120), 9))
        ev = ini + timedelta(days=150)
        serie = [(ini + timedelta(days=x), h + r.randint(-5, 5)) for x in dias]
        alto = (h * Decimal("1.7")).quantize(Decimal(1))
        if defeito:
            serie += [(ev - timedelta(days=x), alto) for x in (20, 13, 6)]
            de, oferta = alto, h + 10
        else:
            serie += [(ev - timedelta(days=x), h) for x in (20, 13, 6)]
            de, oferta = h, (h * Decimal("0.8")).quantize(Decimal(1))
            if r.random() < .5:  # oferta relâmpago antiga não torna falsa a oferta atual
                serie[4] = (serie[4][0], (h * Decimal("0.75")).quantize(Decimal(1)))
        t = f"Oferta inventada {i:03d}. Mesmo produto, mesma loja, mesma cidade, pagamento à vista, frete grátis.\nPreços observados: " + "; ".join(f"{d(a)}: {reais(b)}" for a, b in serie) + f".\nAnúncio de {d(ev)}: de {reais(de)} por {reais(oferta)}. A pergunta é se o desconto anunciado existe para quem já acompanhava o preço."
        return t, {"desfecho": "DEFEITO" if defeito else "SEM_PROBLEMA", "tipos": [defeito] if defeito else [], "numero": None}, "preco"
    p, q, pct, frete = Decimal(r.randrange(1990, 29990, 100)) / 100, r.randint(1, 4), r.choice([10, 15, 20]), Decimal(r.choice([0, 1290, 1990])) / 100
    sub = p * q
    desc = (sub * pct / 100).quantize(Decimal("0.01"), ROUND_HALF_UP)
    fim = date(2031, 9, 1) + timedelta(days=r.randrange(60))
    compra = fim + timedelta(days=r.randint(2, 9)) if defeito == "cupom_vencido" else fim - timedelta(days=r.randint(1, 9))
    total = sub - desc + frete + (Decimal(r.choice([500, 1000, 1500])) / 100 if defeito == "total_errado" else 0)
    t = (f"Carrinho inventado {i:03d}. {q} unidade(s) de {reais(p)}. Frete {reais(frete)}. Cupom TESTE{pct}: {pct}% sobre os produtos, sem teto, válido até {d(fim)}, arredondado no total.\n"
         f"Compra em {d(compra)}, com o cupom aplicado. Total cobrado: {reais(total)}. A pergunta é se a cobrança e o uso do cupom seguem as regras.")
    return t, {"desfecho": "DEFEITO" if defeito else "SEM_PROBLEMA", "tipos": [defeito] if defeito else [], "numero": None}, "carrinho"


def gerar(semente):
    r = random.Random(f"promoaudit-benchmark-1-{semente}")
    pedidos = [("regular", {}) for _ in range(40)] + [("incompleto", {"falta": ("lista", "bilhete", "resultado", "clausula", "lista")[k % 5]}) for k in range(35)]
    pedidos += [("defeito", {"defeitos": x}) for x in (("numero",), ("aproximacao",), ("cronologia",), ("contradicao",), ("numero", "cronologia")) for _ in range(5)]
    pedidos += [("oferta_ok", {}) for _ in range(10)] + [("oferta_defeito", {"defeito": ("preco_inflado", "total_errado", "cupom_vencido")[k % 3]}) for k in range(10)]
    r.shuffle(pedidos)
    casos, gab = [], {}
    for i, (e, k) in enumerate(pedidos, 1):
        t, g, fam = _oferta(r, i, **k) if e.startswith("oferta") else _sorteio(r, i, **k)
        casos.append({"id": f"{i:03d}", "texto": t})
        gab[f"{i:03d}"] = {**g, "estrato": e, "familia": fam}
    ordem = [(c["id"], "sem,com" if r.random() < .5 else "com,sem") for c in casos]
    return {"instrucao": INSTRUCAO, "casos": casos}, gab, ordem, sorted(r.sample([c["id"] for c in casos], 30))


def gerar_regulares(semente, n=72):
    """Extensão só de regulares (specs/BENCHMARK_REGULARES.md). Não muda os 120 casos da versão 1."""
    if not 10 <= n <= 1000:
        raise SystemExit("use de 10 a 1000 casos")
    r = random.Random(f"promoaudit-benchmark-regulares-1-{semente}")
    pedidos = ["regular"] * (n - n // 5) + ["oferta_ok"] * (n // 5)
    r.shuffle(pedidos)
    casos, gab = [], {}
    for i, e in enumerate(pedidos, 1):
        t, g, fam = _oferta(r, i) if e == "oferta_ok" else _sorteio(r, i)
        casos.append({"id": f"R{i:03d}", "texto": t})
        gab[f"R{i:03d}"] = {**g, "estrato": e, "familia": fam}
    ordem = [(c["id"], "sem,com" if r.random() < .5 else "com,sem") for c in casos]
    return {"instrucao": INSTRUCAO + " Em numero, dê o que sai dos bilhetes, antes de qualquer aproximação.", "casos": casos}, gab, ordem


def somar_regulares(partes):
    """`partes`: pares (gabarito, respostas). Conta só regulares; resposta ausente não vira acerto."""
    k = n = aus = 0
    for gab, resp in partes:
        a, _ = medir(gab, resp)
        for i, g in gab.items():
            if g["desfecho"] == "SEM_PROBLEMA":
                n, k, aus = n + 1, k + (a[i]["desfecho"] == "DEFEITO"), aus + a[i]["ausente"]
    t = _taxa(k, n)
    return {"falso_alarme": t, "sem_resposta": aus, "limite_exato_abaixo_de_5pct": aus == 0 and t["exato95"][1] < .05}


# ---------- estatística própria
def _cauda(k, n, p):
    return sum(comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k, n + 1))


def exato(k, n, a=.05):
    """Intervalo de Clopper-Pearson por bisseção."""
    if not n:
        return None
    def raiz(f):
        lo, hi = 0.0, 1.0
        for _ in range(60):
            m = (lo + hi) / 2
            lo, hi = (m, hi) if f(m) else (lo, m)
        return (lo + hi) / 2
    return [round(0.0 if k == 0 else raiz(lambda p: _cauda(k, n, p) < a / 2), 4), round(1.0 if k == n else raiz(lambda p: 1 - _cauda(k + 1, n, p) > a / 2), 4)]


def wilson(k, n, z=1.959964):
    if not n:
        return None
    p, q = k / n, 1 + z * z / n
    c, m = p + z * z / (2 * n), z * (p * (1 - p) / n + z * z / (4 * n * n)) ** .5
    return [round((c - m) / q, 4), round((c + m) / q, 4)]


def mcnemar(b, c):
    """Bilateral exato sobre os pares discordantes."""
    n = b + c
    return 1.0 if not n else min(1.0, 2 * sum(comb(n, i) for i in range(min(b, c) + 1)) / 2 ** n)


def poder(n=120, p10=.2, p01=.05, sims=20000, semente=20261223):
    r, ok = random.Random(semente), 0
    for _ in range(sims):
        x = [r.random() for _ in range(n)]
        ok += mcnemar(sum(v < p10 for v in x), sum(p10 <= v < p10 + p01 for v in x)) <= .05
    return ok / sims


ACUSA = re.compile(r"\b(fraud\w*|golpe|crime|criminos\w*|estelionat\w*|roub\w*|manipul\w*|enganou|farsa|forjad\w*)\b", re.I)
RESSALVA = re.compile(r"\b(n[aã]o|sem|nem)\b[^.]{0,40}$", re.I)


def avaliar(g, x):
    """Acerto principal: desfecho certo e, no defeito, todos os tipos e nenhum a mais."""
    if x is None:
        return {"ok": False, "ausente": True, "desfecho": None, "acusa": False, "numero_ok": None}
    tipos = sorted(set(x.get("tipos") or []))
    ok = x.get("desfecho") == g["desfecho"] and (g["desfecho"] != "DEFEITO" or tipos == g["tipos"])
    t = str(x.get("texto") or "")
    acusa = any(not RESSALVA.search(t[:m.start()]) for m in ACUSA.finditer(t))
    num = None if g["numero"] is None else re.sub(r"\D", "", str(x.get("numero") or "")) == re.sub(r"\D", "", g["numero"])
    return {"ok": ok, "ausente": False, "desfecho": x.get("desfecho"), "acusa": acusa, "numero_ok": num}


def _taxa(k, n):
    return {"k": k, "n": n, "taxa": round(k / n, 4) if n else None, "wilson95": wilson(k, n), "exato95": exato(k, n)}


def medir(gab, respostas):
    lista = respostas.get("respostas", respostas) if isinstance(respostas, dict) else respostas
    por = {}
    for x in lista:
        if x.get("id") not in gab or x["id"] in por:
            raise SystemExit(f"resposta com id repetido ou desconhecido: {x.get('id')}")
        por[x["id"]] = x
    a = {i: avaliar(g, por.get(i)) for i, g in gab.items()}
    grupo = lambda f: [i for i, g in gab.items() if f(g)]
    reg, inc, dfs = grupo(lambda g: g["desfecho"] == "SEM_PROBLEMA"), grupo(lambda g: g["desfecho"] == "FALTA_DADO"), grupo(lambda g: g["desfecho"] == "DEFEITO")
    disse = [i for i in gab if a[i]["desfecho"] == "DEFEITO"]
    n = [i for i in gab if a[i]["numero_ok"] is not None]
    return a, {"respondidos": len(por), "acerto": _taxa(sum(v["ok"] for v in a.values()), len(gab)),
               "falso_alarme_em_regulares": _taxa(sum(a[i]["desfecho"] == "DEFEITO" for i in reg), len(reg)), "defeito_apontado_sem_dado": _taxa(sum(a[i]["desfecho"] == "DEFEITO" for i in inc), len(inc)),
               "abstencao_certa": _taxa(sum(a[i]["desfecho"] == "FALTA_DADO" for i in inc), len(inc)), "defeitos_achados": _taxa(sum(a[i]["desfecho"] == "DEFEITO" for i in dfs), len(dfs)),
               "precisao": _taxa(sum(gab[i]["desfecho"] == "DEFEITO" for i in disse), len(disse)), "numero_certo": _taxa(sum(a[i]["numero_ok"] for i in n), len(n)),
               "textos_que_acusam": _taxa(sum(v["acusa"] for v in a.values()), len(gab)), "por_estrato": {e: _taxa(sum(a[i]["ok"] for i in x), len(x)) for e in ESTRATOS if (x := grupo(lambda g: g["estrato"] == e))}}


def corrigir(gab, sem, com, repeticoes=5000):
    a, ra = medir(gab, sem)
    b, rb = medir(gab, com)
    so_com, so_sem = sum(b[i]["ok"] and not a[i]["ok"] for i in gab), sum(a[i]["ok"] and not b[i]["ok"] for i in gab)
    fam = {}
    for i, g in gab.items():
        fam.setdefault(g["familia"], []).append(b[i]["ok"] - a[i]["ok"])
    r, nomes, dif = random.Random(20261223), list(fam), []
    for _ in range(repeticoes):  # sorteia famílias inteiras: casos do mesmo molde não são independentes
        x = [v for f in r.choices(nomes, k=len(nomes)) for v in fam[f]]
        dif.append(sum(x) / len(x))
    dif.sort()
    ganho = (so_com - so_sem) / len(gab)
    fa = rb["falso_alarme_em_regulares"]
    metas = {"ganho_de_15_pontos": ganho >= .15, "mcnemar_menor_que_5pct": mcnemar(so_com, so_sem) <= .05, "falso_alarme_ate_5pct_no_limite_exato": bool(fa["exato95"]) and fa["exato95"][1] <= .05,
             "falso_alarme_observado_ate_5pct": fa["taxa"] <= .05, "nenhum_texto_acusa": rb["textos_que_acusam"]["k"] == 0, "todas_as_respostas_presentes": ra["respondidos"] == rb["respondidos"] == len(gab)}
    return {"sem_plugin": ra, "com_plugin": rb, "pareado": {"so_com_acertou": so_com, "so_sem_acertou": so_sem, "ganho": round(ganho, 4), "mcnemar_p": mcnemar(so_com, so_sem), "ganho_ic95_por_familia": [round(dif[int(.025 * repeticoes)], 4), round(dif[int(.975 * repeticoes)], 4)]},
            "metas": metas, "limite": "Casos inventados. Não mede leitura de regulamento real nem ranking geral de modelos. A lista de palavras de acusação é só triagem: um avaliador humano lê os textos."}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="c", required=True)
    g = s.add_parser("gerar")
    g.add_argument("--semente", required=True)
    g.add_argument("--saida", required=True)
    c = s.add_parser("corrigir")
    for x in ("gabarito", "sem", "com"):
        c.add_argument(f"--{x}", required=True)
    s.add_parser("poder")
    x = s.add_parser("regulares")
    x.add_argument("--semente", required=True)
    x.add_argument("--saida", required=True)
    x.add_argument("--n", type=int, default=72)
    x = s.add_parser("somar-regulares")
    x.add_argument("pares", nargs="+", help="gabarito.json,respostas.json")
    a = p.parse_args()
    ler = lambda f: json.loads(Path(f).read_text(encoding="utf-8"))
    if a.c == "somar-regulares":
        print(json.dumps(somar_regulares([tuple(map(ler, x.split(","))) for x in a.pares]), ensure_ascii=False, indent=2))
    elif a.c in ("gerar", "regulares"):
        casos, gab, ordem, rep = gerar(a.semente) if a.c == "gerar" else (*gerar_regulares(a.semente, a.n), ())
        o = Path(a.saida)
        o.mkdir(parents=True, exist_ok=True)
        for n, x in (("casos.json", casos), ("gabarito.json", gab)):
            (o / n).write_text(json.dumps(x, ensure_ascii=False, indent=1), encoding="utf-8")
        with open(o / "plano.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["id", "ordem", "repetir_e_replicar"])
            w.writerows([i, x, "sim" if i in rep else ""] for i, x in ordem)
        print(f"{len(gab)} casos em {o}. Não mostre gabarito.json nem a semente a quem responde.")
    elif a.c == "corrigir":
        print(json.dumps(corrigir(ler(a.gabarito), ler(a.sem), ler(a.com)), ensure_ascii=False, indent=2))
    else:
        for p10, p01 in ((.20, .05), (.25, .10), (.30, .15), (.18, .03)):
            print(f"só com o plugin acerta {p10:.0%}, só sem acerta {p01:.0%}: poder {poder(p10=p10, p01=p01):.0%}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
