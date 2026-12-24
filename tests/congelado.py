"""Resultados guardados de entradas de fronteira. Não provam que a conta está certa (isso é dos oráculos): avisam quando ela muda.

  python -m tests.congelado          refaz tests/dados/congelado.json, depois de uma mudança intencional e conferida
"""
import json
import random
import sys
from datetime import date, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "plugin/skills/promoaudit/scripts"))
from promoaudit import estatistica as E, inferencia as I, jogo as J, laboratorio as B, logica_comercial as L, mecanismo as M, metodo as T, ofertas as O, padroes as PA, precos as P  # noqa: E402

ARQ = Path(__file__).parent / "dados/congelado.json"
D = lambda *x: [{"premio": a, "posicao": b} for a, b in x]
BS = ["042046", "006564", "053708", "018061", "000530"]


def regra(s=30, n=5, sentido="superior", unidade="numero", aj="subtrair_ate_caber", lo=0, **k):
    return {"componentes": [{"nome": "serie", "digitos": D((1, 2), (2, 2)), "faixa": [lo, lo + s - 1], "ajuste": aj}, {"nome": "cupom", "digitos": D(*[(i, 1) for i in range(1, n + 1)]), "faixa": [0, 10 ** n - 1]}], **({"busca": {"unidade": unidade, "sentido": sentido, **k}} if sentido else {})}


def um(hi, ds, aj="nenhum", lo=0, **b):
    return {"componentes": [{"nome": "cupom", "digitos": D(*ds), "faixa": [lo, hi], "ajuste": aj}], **({"busca": {"unidade": "numero", **b}} if b else {})}


def tenta(f, *a, **k):
    try:
        return f(*a, **k)
    except ValueError as e:
        return f"{type(e).__name__}: {e}"


def dias(base, vs, passo=3, **k):
    return [{"data": (base + timedelta(days=i * passo)).isoformat(), "preco": f"{v:.2f}", "fonte": "https://a.invalid", **k} for i, v in enumerate(vs)]


def mecanismo():
    g = random.Random(8)
    for s, c, p in (("superior", 1, None), ("inferior", 0, None), ("superior", 0, None), ("alternado", 1, "superior"), ("alternado", 0, "inferior"), ("superior_depois_inferior", 0, None), ("inferior_depois_superior", 0, None)):
        b = {"sentido": s, "circular": bool(c), **({"primeiro": p} if p else {})}
        yield f"equidade {s} {c}", tenta(M.equidade, um(999, [(1, 1), (2, 1), (3, 1)], **b), {"intervalos": [[10, 40], [100, 100], [102, 250], [900, 931]]}, None, 400, 3)
        yield f"equidade por parte {s} {c}", tenta(M.equidade, regra(4, 2, s, "cupom", circular=bool(c), **({"primeiro": p} if p else {})), {"numeros": [3, 5, 6, 99, 120, 121, 180, 399]}, None, 300, 5)
        xs = sorted(g.sample(range(5000), 260))
        r = tenta(M.equidade, um(9999, [(i, 1) for i in range(1, 5)], **b), {"numeros": xs}, topo=3)
        yield f"equidade espalhada {s} {c}", {k: v for k, v in r.items() if k not in ("significado", "hipoteses")}
        yield f"cenarios {s} {c}", tenta(M.cenarios, regra(30, 5, s, "numero", circular=bool(c), **({"primeiro": p} if p else {})), BS, "16.64902")
        yield f"evidencia {s} {c}", tenta(T.evidencia_minima, regra(30, 5, s, "numero", circular=bool(c), **({"primeiro": p} if p else {})), BS, "16.64790")
    yield "sensibilidade", M.sensibilidade(um(999, [(1, 1), (2, 1), (3, 1)], sentido="superior", circular=True))
    yield "sensibilidade pequena", M.sensibilidade(um(9, [(1, 1)], sentido="inferior"))
    yield "sensibilidade quantidades", M.sensibilidade(um(99, [(1, 1), (2, 1)], sentido="alternado", primeiro="inferior"), None, [1, 7, 100])
    for q in ([], [1] * 51, [0], [101]):
        yield f"sensibilidade recusa {len(q)} {q[:1]}", tenta(M.sensibilidade, um(99, [(1, 1), (2, 1)], sentido="alternado", primeiro="inferior"), None, q)
    for n in (99, 100, 200001):
        yield f"simulacoes {n}", str(tenta(M.equidade, um(99, [(1, 1), (2, 1)], sentido="superior"), {"sequencial": 3}, None, n))[-160:]
    for nome, r in (("resto", um(29, [(1, 2), (1, 1)], "subtrair_ate_caber")), ("repete", um(999, [(1, 1), (1, 1), (2, 1)])), ("comeca em um", um(30, [(1, 2), (1, 1)], "somar_ou_subtrair_ate_caber", 1)), ("fora", um(49, [(1, 2), (1, 1)])), ("subtrai de um", um(30, [(1, 2), (1, 1)], "subtrair_ate_caber", 1)),
                    ("cinco", um(99999, [(i, 1) for i in range(1, 6)])), ("seis", {"componentes": [{"nome": "cupom", "digitos": D(*[(i, 1) for i in range(1, 6)], (1, 2)), "faixa": [0, 999999]}]}), ("dois", regra(25, 3, None)), ("divide algarismo", {"componentes": [{"nome": "a", "digitos": D((1, 1)), "faixa": [0, 9]}, {"nome": "b", "digitos": D((1, 1), (2, 1)), "faixa": [0, 99]}]})):
        yield f"formacao {nome}", M.formacao(r)
    dois = {"primeira": BS, "segunda": ["000001", "000012", "000023", "000034", "000045"]}
    yield "cenarios duas extrações", M.cenarios(regra(30, 5, "superior", "numero", circular=True), dois, "16.64902")
    yield "cenarios sem busca", M.cenarios(regra(30, 5, None), BS, "16.64700")
    yield "cenarios referencia", M.cenarios(regra(30, 5, "superior", "cupom"), BS, "16.64810")
    yield "cenarios por parte, um só", M.cenarios(um(99999, [(i, 1) for i in range(1, 6)], sentido="alternado", primeiro="superior"), BS, "64811")
    r = regra(30, 5, "superior", "cupom")
    r["busca_desclassificado"] = {"unidade": "cupom", "sentido": "inferior"}
    yield "cenarios desclassificado", M.cenarios(r, BS, "16.64700")
    yield "evidencia desclassificado", T.evidencia_minima(r, BS, "16.64700")
    yield "evidencia duas extrações", T.evidencia_minima(regra(30, 5, "inferior", "numero"), dois, "16.64700")
    yield "defesa", T.defesa(regra(30, 5, "superior", "numero", circular=True), BS, "16.64811")
    yield "defesa engano", T.defesa(regra(30, 5, "superior", "numero", circular=True), BS, "16.64819", {"maior": "16.64819"})
    for i, s in enumerate(({"maior": "16.64902"}, {"maior": "17.00000"}, {"menor": "16.64902"}, {"total": 1}, {"total": 5, "menor": "00.00010"}, {"contagens": [{"de": "16.64810", "ate": "16.64901", "quantidade": 0}]}, {"contagens": [{"de": "16.64810", "ate": "16.64901", "quantidade": 1}]},
                           {"contagens": [{"de": "16.64000", "ate": "16.65000", "quantidade": 1}]}, {"contagens": [{"de": "16.64000", "ate": "16.65000", "quantidade": 1001}]}, {"contagens": [{"de": "16.64000", "ate": "16.65000", "quantidade": 1000}], "total": 1000}, {"maior": "16.64901"}, {"total": 0}, {"total": 3000001}, {"contagens": [{"de": "16.64903", "ate": "16.64902", "quantidade": 0}]}, {"x": 1})):
        yield f"evidencia sabido {i}", tenta(T.evidencia_minima, regra(30, 5, "superior", "numero", circular=True), BS, "16.64902", s)
        yield f"evidencia inferior sabido {i}", tenta(T.evidencia_minima, regra(30, 5, "inferior", "cupom"), BS, "16.64790", s)
    yield "evidencia primeira parte", tenta(T.evidencia_minima, regra(30, 2, "superior", "serie"), BS, "19.64")
    yield "evidencia primeira parte espalhada", tenta(T.evidencia_minima, regra(100, 2, "inferior", "serie", circular=True), BS, "47.64")
    yield "leituras", T.leituras({"a": regra(30, 5), "b": regra(25, 5), "c": regra(30, 5, "inferior")}, BS, "16.64902", 300, 4)
    yield "leituras iguais", T.leituras({"a": um(99, [(1, 2), (1, 1)]), "b": um(99, [(1, 2), (1, 1)], "subtrair_ate_caber")}, BS, "46", 200, 4)
    yield "leituras sem resultado", T.leituras({"a": um(49, [(1, 2), (1, 1)]), "b": um(49, [(1, 2), (1, 1)], "subtrair_ate_caber")}, None, None, 200, 4)


def fontes():
    a = "a loja entregou quinhentos cupons no sabado segundo a nota lida na porta da filial do centro"
    fs = [{"nome": "A", "url": "https://www.x.com.br/1", "texto": a, "data": "2030-01-02", "valor": 500}, {"nome": "B", "url": "https://blog.x.com.br/2", "texto": "outra coisa sem relacao nenhuma com a primeira nota aqui", "valor": 500, "data": "2030-01-01"},
          {"nome": "C", "url": "https://y.com/1", "texto": a + " e mais um pedaco novo de texto que ninguem tinha", "valor": 480}, {"nome": "D", "valor": 480, "cita": ["O"]}, {"nome": "E", "valor": 500, "cita": ["O"], "oficial": True}, {"nome": "F", "texto": "curto demais", "valor": 500, "cita": ["A"]}, {"nome": "G", "valor": 500}, {"nome": "H", "url": "https://z.gov.br/a"}, {"nome": "I", "url": "https://w.gov.br/a", "valor": " "}]
    for k in range(2, len(fs) + 1):
        yield f"independencia {k}", T.independencia(fs[:k])
    p = a.split()
    for k in range(0, len(p), 2):
        yield f"copia {k}", [len(T.independencia([{"nome": "A", "texto": a}, {"nome": "B", "texto": " ".join(p[:k] + [w[::-1] + "x" for w in p[k:]])}], x)["ligacoes"]) for x in (.1, .3, .5)]
    it = [{"promocao": f"P{i}", "data": f"2030-0{9 - i}-01", "achados": ["x"] * (i % 2) + ["y"] * (i > 3), **({"regra": regra(30 if i < 3 else 20, 5, "superior" if i < 4 else "inferior")} if i != 2 else {})} for i in range(1, 7)]
    for s in ("todas", "suspeita"):
        yield f"longitudinal {s}", T.longitudinal(it, s)
    for o in range(1, 9):
        yield f"calibrar {o}", [(x["termo"], x["tipo"]) for x in T.calibrar("Isto prova o erro. O resultado está errado; a loja errou. Sempre é assim. A empresa violou a regra. É impossível. Pode provar que sim. A chance é de 3%. Se foram mil, a chance é de 3%.", o)["frases_fortes_demais"]]


def comercio():
    base = date(2030, 1, 5)
    for a in (90, 99, 100, 101, 110, 120, 200):
        yield f"desconto real {a}", [P.desconto_real("100", a, x, "0", f) for x in ("80", "100", "105") for f in ("0", "5")]
    for alta in (100, 104.9, 105, 105.1, 130):
        for oferta in (60, 89.9, 90, 98.9, 99, 100):
            h = dias(base, [100] * 30) + dias(base + timedelta(days=95), [alta] * 9) + dias(base + timedelta(days=130), [oferta] * 3)
            yield f"evento {alta} {oferta}", {k: v for k, v in tenta(P.evento, h, "2030-05-14", oferta, 140, None, 0).items() if k in ("conclusao", "achados", "alta_no_mes_anterior", "desconto_real", "desconto_anunciado", "preco_depois", "observacoes", "ic95_habitual", "desconto_sobre_o_mes_anterior")}
    for n, passo, prep, de in ((4, 5, 3, 140), (5, 3, 3, 140), (5, 4, 3, 140), (5, 4, 2, 140), (6, 3, 3, None), (9, 5, 3, 100), (9, 5, 3, 101), (9, 5, 3, 103)):
        h = dias(base, [100] * n, passo) + dias(base + timedelta(days=100), [100] * prep)
        yield f"evento poucos {n} {passo} {prep} {de}", tenta(P.evento, h, "2030-05-14", 88, de)
    for d in (149, 150, 151, 31, 30, 29, 1, 0, -1, -30, -31):
        h = [{"data": (date(2030, 6, 1) - timedelta(days=d)).isoformat(), "preco": "77", "fonte": "x"}]
        yield f"evento fronteira {d}", P.evento(h, "2030-06-01", 50)["observacoes"]
    g = random.Random(2)
    niv = [100 + g.randint(-3, 3) for _ in range(20)] + [130 + g.randint(-3, 3) for _ in range(20)] + [500]
    for nome, vs in (("degrau", niv), ("igual", [50] * 12), ("nove", list(range(100, 109))), ("dez", list(range(100, 110))), ("dois", [100] * 6 + [90] * 6), ("cedo", [90] * 4 + [100] * 9), ("tarde", [100] * 9 + [90] * 4), ("cedo demais", [90] * 3 + [100] * 9)):
        yield f"analisar {nome}", P.analisar(dias(base, vs))
    for k in (6, 7, 8, 36, 37, 3660, 3661):
        yield f"analisar dias {k}", {a: b for a, b in tenta(P.analisar, dias(base, niv), k).items() if a in ("observacoes", "menor", "maior", "maior_intervalo_sem_dados")} if 7 <= k <= 3660 else tenta(P.analisar, dias(base, niv), k)
    for n in range(1, 16):
        yield f"ic mediana {n}", P.ic_mediana(list(range(n)))

    def ano(meses, anos=2, n=3, f=lambda m, a: 100 - 20 * (m == 3) - 2.9 * (m == 5) - 30 * (m == 7 and a == 0)):
        return [{"data": f"{2028 + a}-{m:02d}-{5 + 7 * i:02d}", "preco": f"{f(m, a) + i:.2f}", "fonte": "x"} for a in range(anos) for m in meses for i in range(n)]
    for nome, x in (("seis meses", ano(range(1, 7))), ("cinco", ano(range(1, 6))), ("dois precos", ano(range(1, 8), n=2)), ("um ano", ano(range(1, 9), 1)), ("doze", ano(range(1, 13))), ("tres anos", ano(range(1, 13), 3, 4)), ("tudo igual", ano(range(1, 9), f=lambda m, a: 100)), ("zero", ano(range(1, 9), f=lambda m, a: 0 if a else 50))):
        yield f"melhor momento {nome}", P.melhor_momento(x)
    t = lambda q, f: {"quando": q, "termina_em": f, "fonte": "x"}
    for nome, o in (("dois", [t("2030-01-01T10:00", "2030-01-01T12:00")] * 2), ("estavel", [t(f"2030-01-01T{h}:00", "2030-01-01T23:00") for h in (10, 11, 12)]), ("acompanha", [t(f"2030-01-0{d}T10:00", f"2030-01-0{d}T12:0{d % 2}") for d in (1, 2, 3)]), ("acompanha quase", [t(f"2030-01-0{d}T10:00", f"2030-01-0{d}T12:0{2 * (d % 2)}") for d in (1, 2, 3)]),
                    ("renovado", [t("2030-01-01T10:00", "2030-01-01T12:00"), t("2030-01-02T10:00", "2030-01-02T18:00"), t("2030-01-04T10:00", "2030-01-05T12:00")]), ("prorrogado", [t("2030-01-01T10:00", "2030-01-01T12:00"), t("2030-01-01T11:00", "2030-01-01T18:00"), t("2030-01-01T11:30", "2030-01-01T18:00")]), ("cinco minutos", [t("2030-01-01T10:00", "2030-01-01T12:00"), t("2030-01-01T11:00", "2030-01-01T12:05"), t("2030-01-01T11:30", "2030-01-01T12:05")]),
                    ("seis minutos", [t("2030-01-01T10:00", "2030-01-01T12:00"), t("2030-01-01T11:00", "2030-01-01T12:06"), t("2030-01-01T11:30", "2030-01-01T12:06")]), ("no fim", [t("2030-01-01T10:00-03:00", "2030-01-01T15:00Z"), t("2030-01-01T15:00Z", "2030-01-01T20:00Z"), t("2030-01-01T20:00Z", "2030-01-02T20:00Z")])):
        yield f"urgencia {nome}", P.urgencia(o)
    e = lambda xs, passo=4: [{"quando": (base + timedelta(days=i * passo)).isoformat(), "alegado": x, "fonte": "x"} for i, x in enumerate(xs)]
    for nome, o in (("igual", e(["restam 3"] * 5)), ("quatro dias", e(["restam 3"] * 4, 7)), ("treze", e([3] * 5, 3) + [{"quando": "2030-01-18", "alegado": 3, "fonte": "x"}]), ("quatorze", e([3] * 5, 3) + [{"quando": "2030-01-19", "alegado": 3, "fonte": "x"}]), ("sobe", e(["restam 9", "8", "só 7", "restam 8", "2"])), ("desce", e([9, 8, 7, 7, 1])), ("vendidos", e(["37 vendidos", "38 vendidos", "39", "40", "41"])), ("por cento", e(["10%", "20%", "3", "4", "5"])), ("logico", e([True, False, True, 1, 2]))):
        yield f"estoque {nome}", P.estoque(o)
    a = lambda n, d: [{"quando": f"2030-01-{1 + i:02d}T10:{m:02d}", "acesso": x, "preco": 100 + (i < d) * (x == "app"), "fonte": "x"} for i in range(n) for m, x in ((5, "app"), (50, "site"))]
    for n, d in ((4, 0), (5, 0), (5, 1), (8, 8)):
        yield f"personalizado {n} {d}", P.alegacao("preco_personalizado", a(n, d))
    i = lambda h: [{"quando": f"2030-01-0{1 + k // 24}T{k % 24:02d}:00", "disponivel": v, "fonte": "x"} for k, v in h]
    for nome, o in (("nunca", i([(0, False), (6, False), (12, False), (18, False), (24, False)])), ("curto", i([(0, False), (6, False), (12, False), (18, False), (23, False)])), ("quatro", i([(0, False), (6, False), (12, False), (30, False)])), ("parte", i([(0, False), (6, True), (12, False), (18, False), (30, False)])), ("ruim", [{"quando": "2030-01-01T00:00", "disponivel": 1, "fonte": "x"}])):
        yield f"isca {nome}", tenta(P.alegacao, "oferta_isca", o)
    c = lambda n, k, s="aleatoria": [{"data": "2030-01-01", "fonte": "x", "resultado": "a_esclarecer" if j < k else "regular", "selecao": s} for j in range(n)]
    for n, k in ((19, 1), (20, 1), (21, 0)):
        yield f"loja {n}", P.loja(c(n, k) + c(3, 2, "suspeita") + [{"data": "2030-01-01", "fonte": "x", "resultado": "sem_dados", "selecao": "aleatoria"}])


def cupons():
    c = lambda cod, tipo, valor=None, **k: {"codigo": cod, "empresa": "Loja", "tipo": tipo, "fonte": "https://a.invalid/", **({"valor": valor} if valor is not None else {}), "acumula_com": "todos", **k}
    cs = [c("DEZ", "percentual", "10", minimo="100"), c("TETO", "percentual", "30", teto="25"), c("VINTE", "valor", "20", minimo="60", inicio="2030-01-10", fim="2030-01-20"), c("FRETE", "frete_gratis", teto="12"), c("SO", "valor", "33.33", acumula_com="nenhum"), c("QUEM", "percentual", "12.5", acumula_com=None, condicoes="só no aplicativo")]
    for hoje in (None, date(2030, 1, 9), date(2030, 1, 10), date(2030, 1, 20), date(2030, 1, 21)):
        for s, f in (("59.99", "0"), ("60", "15"), ("100", "9.90"), ("333.33", "15")):
            r = O.otimizar(cs[:5] if s != "100" else cs, s, f, hoje)
            yield f"otimizar {hoje} {s}", {k: v for k, v in r.items() if k not in ("limites", "criterio")}
    for a, b, i, t in ((100, 110, 2, 100), (90, 110, 2, 100), (90, 110, 3, 130), (80, 100, 3, 100), (80, 100, 3, 106), (80, 100, 3, 105), (95, 130, 3, 118), (89, 100, 3, 100)):
        h = dias(date(2030, 1, 1), [100] * 10, i) + dias(date(2030, 2, 1), [t] * 3, 2) + dias(date(2030, 2, 10), [b])
        yield f"auditar preco {a} {b} {i} {t}", {k: v for k, v in O.auditar_preco(h, a, b, "2030-02-12").items() if k not in ("aviso", "criterios", "nao_significa")}
    for j in (13, 14, 365, 366):
        yield f"janela {j}", tenta(O.auditar_preco, dias(date(2030, 1, 1), [100] * 30, 1), 80, 100, "2030-01-31", j)
    for n, p in ((4, 5), (5, 3), (5, 4)):
        yield f"auditar preco poucos {n} {p}", O.auditar_preco(dias(date(2030, 1, 1), [100] * n, p), 80, 100, "2030-02-12")["conclusao"]
    for tot in ("100", "99.99", "110", "112.50", "0"):
        yield f"checkout {tot}", {k: v for k, v in O.auditar_checkout("90", [{"nome": "x", "preco": "50", "quantidade": 2}], tot, "15", {"Serviço": "5", "embalagem": 0}, [cs[0], cs[1]], ["servico"], date(2030, 1, 1)).items() if k != "aviso"}
    yield "falhas", O.falhas([*cs, c("CEDO", "percentual", 5, inicio="2030-02-01", fim="2030-01-01"), c("TUDO", "valor", "60", minimo="60"), c("ZERO", "percentual", 5, teto=0), c("NUNCA", "percentual", 50, teto="10", minimo="20.02"), c("CHEGA", "percentual", 50, teto="10", minimo="20"), c("dez", "percentual", "10", minimo="100")], "150")
    for nome, ps in (("dez por cento", [(100, 90), (50, 45), (33.35, 30.01)]), ("fixo", [(100, 90), (50, 40), (30, 20)]), ("teto", [(100, 90), (200, 180), (300, 280), (400, 380)]), ("cem por cento", [(1, 0), (2, 0), (3, 0)]), ("poucos", [(1, 0), (2, 0)]), ("meio", [(1000, 995), (2000, 1990), (10, 9.95)]), ("sobe", [(10, 11), (20, 11), (30, 11)])):
        yield f"deduzir {nome}", O.deduzir_regra([{"original": a, "final": b} for a, b in ps])
    pol = {"cupons": [cs[0], cs[2], c("MEIO", "percentual", 50, teto="80"), c("FIXO", "valor", "45"), cs[3]], "ordem": "valor_primeiro", "limites_de_uso": {"FIXO": 1}, "regioes": {"MEIO": ["SP", "RJ"]}, "cashback": 10}
    for nome, x in (("cheia", pol), ("depois", {**pol, "minimo_calculado": "depois", "arredondamento": "item", "ordem": "percentual_primeiro"}), ("com teto", {**pol, "desconto_maximo": 40, "pagamento_minimo": "5"}), ("simples", {"cupons": [cs[0]]})):
        yield f"investigar {nome}", {k: v for k, v in L.investigar(x, 250, 7).items() if k in ("achados", "sem_contraexemplo", "so_conferem_o_simulador", "nao_se_aplica")}
        v = L.vetores(x, 60, 9)
        yield f"vetores {nome}", [[y["entrada"]["data"], y["entrada"]["frete"], len(y["entrada"]["itens"]), y["esperado"]["total"], y["esperado"]["aplicados"], y["esperado"]["recusados"]] for y in v["vetores"]]
        rs = [{"id": y["id"], "total": f"{float(y['esperado']['total']) + d:.2f}", "aplicados": a if a is not None else y["esperado"]["aplicados"]} for y, d, a in zip(v["vetores"], (0, .05, .06, 1, 0), (None, None, None, None, ["NADA"]))]
        yield f"conferir vetores {nome}", {k: ([(z["id"], z["tipo"], z["diferenca"]) for z in w] if k == "divergencias" else w) for k, w in L.conferir_vetores(v, rs).items()}
    for n in (0, 1, 20000, 20001):
        yield f"casos {n}", str(tenta(L.investigar, {"cupons": [cs[0]]}, n, 1, ["regiao"]))[:60]


def estatistica():
    for k, n in ((0, 1), (1, 1), (0, 10), (3, 10), (10, 10), (7, 2000), (90, 5000)):
        yield f"clopper {k} {n}", [E.clopper_pearson(k, n), E.clopper_pearson(k, n, .9), E.wilson(k, n)]
    for x in ((-1, 5), (6, 5), (0, 0), (0, 100001)):
        yield f"clopper recusa {x}", tenta(E.clopper_pearson, *x)
    for u, d in ((1000, 10), (1000, 0), (1000, 1000), (100, 5), (3000000, 92)):
        yield f"sensibilidade {u} {d}", [E.sensibilidade_quantidade(u, d), E.sensibilidade_quantidade(u, d, .5)]
    for v, s in ((100, 30), (100, 25), (100, 100), (1000, 70), (7, 1)):
        yield f"vies {v} {s}", E.vies_modulo(v, s)
    for x in ((100, 0), (10, 11)):
        yield f"vies recusa {x}", tenta(E.vies_modulo, *x)
    for e in (1, 9, 10, 11, 84000, 100000, 95):
        yield f"digito {e}", [E.digito_por_emissao(e, p) for p in (1, 2, 5)]
    for t, m, s, k in ((50, 5, 10, 0), (50, 5, 10, 1), (50, 5, 10, 5), (50, 5, 10, 6), (50, 45, 10, 5), (50, 45, 10, 6), (10, 0, 5, 1), (10, 10, 10, 10)):
        yield f"hiper {t} {m} {s} {k}", E.hipergeometrica_cauda(t, m, s, k)
    for t, s, v in ((1000, 10, 2), (1000, 10, 1), (100, 50, 5), (100, 5, 5)):
        yield f"concentracao {t} {s} {v}", [E.concentracao_minima(t, s, v), E.concentracao_minima(t, s, v, .2)]
    for ps in ([.01, .02, .03, .04, .05], [.001, .5, .04, .012, .02], [.05], [.06, .05], [0, 1], [.025, .05], [.0125, .0167, .025, .05]):
        yield f"multiplos {ps}", [E.bonferroni(ps), E.holm(ps), E.fdr(ps), E.fdr(ps, dependencia=True)]
    for c in ([10, 10, 10], [3, 0, 9, 4], [1, 1], [0, 7]):
        yield f"uniformidade {c}", E.uniformidade(c, 400, 5)
    for c in ([5], [0, 0], [-1, 3]):
        yield f"uniformidade recusa {c}", tenta(E.uniformidade, c, 400)
    yield "uniformidade grande", tenta(E.uniformidade, [500000, 500000], 51)
    for x in ((20, .5, .8), (20, .5, .2), (100, .1, .2), (5, .5, .9)):
        yield f"poder {x}", tenta(E.poder_binomial, *x)
    for v in (list(range(7)), list(range(8)), list(range(9, 0, -1)), [1] * 8, [3, 1, 4, 1, 5, 9, 2, 6], [2, 2, 1, 3, 3, 4, 2, 2, 5], [1, 2] * 4):
        yield f"tendencia {v}", tenta(E.tendencia, v)
    yield "bayes", tenta(E.bayes_sensibilidade, {"a": .9, "b": .1, "c": 0}, {"igual": {"a": 1 / 3, "b": 1 / 3, "c": 1 / 3}, "cetica": {"a": .01, "b": .98, "c": .01}})


def inferencia():
    ev = {"ata": {"custo": 2, "resultados": {"s": {"a": .9, "b": .2, "c": .5}, "n": {"a": .1, "b": .8, "c": .5}}}, "total": {"resultados": {"s": {"a": .3, "b": .3, "c": .9}, "n": {"a": .7, "b": .7, "c": .1}}}, "nada": {"custo": .5, "resultados": {"s": {"a": .4, "b": .4, "c": .4}, "n": {"a": .6, "b": .6, "c": .6}}}, "certeza": {"custo": 9, "resultados": {"x": {"a": 1, "b": 0, "c": 0}, "y": {"a": 0, "b": 1, "c": 0}, "z": {"a": 0, "b": 0, "c": 1}, "nunca": {"a": 0, "b": 0, "c": 0}}}}
    for pr in ({"a": .5, "b": .3, "c": .2}, {"a": 1 / 3, "b": 1 / 3, "c": 1 / 3}, {"a": 0, "b": .5, "c": .5}):
        yield f"ganho {list(pr.values())}", I.ganho(pr, ev)
    yield "ganho um só", I.ganho({"a": .5, "b": .3, "c": .2}, {"ata": ev["ata"]})
    yield "ganho dois", I.ganho({"a": .9, "b": .1}, {n: {"custo": k, "resultados": {"s": {"a": x, "b": y}, "n": {"a": 1 - x, "b": 1 - y}}} for n, k, x, y in (("p", 1, .9, .2), ("q", 1.5, .99, .5))})
    for pr in ({"a": 1}, {"a": .6, "b": .5}, {"a": 1.2, "b": -.2}, {"a": .5, "b": .4999}, {}):
        yield f"prioris {pr}", tenta(I.ganho, pr, {})
    for nome, e in (("custo zero", {"custo": 0, "resultados": {"s": {"a": 1, "b": 1}, "n": {"a": 0, "b": 0}}}), ("um resultado", {"resultados": {"s": {"a": 1, "b": 1}}}), ("fora de zero a um", {"resultados": {"s": {"a": 1.5, "b": 1}, "n": {"a": -.5, "b": 0}}}), ("hipótese a mais", {"resultados": {"s": {"a": 1, "b": 1, "c": 1}, "n": {"a": 0, "b": 0, "c": 0}}})):
        yield f"evidência {nome}", tenta(I.ganho, {"a": .5, "b": .5}, {"x": e})
    e2 = {"um": {"a": 1, "b": .5, "c": .2}, "dois": {"a": .1, "b": .049, "c": .02}, "três": {"a": .3, "b": .3, "c": .3}, "quatro": {"a": .4, "b": .9, "c": .08}}
    for nome, h, x, pr in (("três", "abc", e2, None), ("com prioris", "abc", e2, {"a": .1, "b": .2, "c": .7}), ("zero", "abc", {**e2, "cinco": {"a": 0, "b": .5, "c": 1}}, None), ("todas caem", "ab", {"p": {"a": 0, "b": 1}, "q": {"a": 1, "b": 0}}, None), ("forte", "ab", {"p": {"a": .9, "b": .01}}, None), ("duas fortes", "ab", {"p": {"a": .9, "b": .3}, "q": {"a": .1, "b": .4}}, None),
                           ("priori de outra", "ab", {"p": {"a": .9, "b": .3}}, {"a": .5, "x": .5}), ("falta hipótese", "abc", {"p": {"a": .9, "b": .3}}, None), ("fora", "ab", {"p": {"a": 1.1, "b": .3}}, None)):
        yield f"rivais {nome}", tenta(I.rivais, list(h), x, pr)
    for a in (([], 3, 0, 1), ([1, 2, 3], 0, 1, 3), ([2], 5, 2, 9), ([.5], 1, .5, .5), ([], 0, 0, 1), ([1], -1, 0, 1), ([1], 1, 2, 1), ([5], 1, 0, 4), ([0, 4], 2, 0, 4)):
        yield f"media {a}", tenta(I.limites_media, *a)
    for a in ((10, [3], 1, 1), (10, [3], 1, 10), (10, [3, 4], 2, 4), (10, [0, 9], 3, 5), (10, [2, 5, 7], 4, 6), (10, [2, 5, 7], 3, 5), (10, list(range(10)), 10, 10), (10, [3], 2, 3, "alternado"), (10, [3], 2, 3, "superior", False)):
        yield f"chance {a}", tenta(I.limites_da_chance, *a)
    g = random.Random(4)
    for nome, r in (("resto", um(29, [(1, 2), (2, 2)], "subtrair_ate_caber")), ("a partir de um", um(30, [(1, 1), (2, 1)], "somar_ou_subtrair_ate_caber", 1)), ("cinco finais", um(99999, [(i, 1) for i in range(1, 6)])), ("ao contrário", um(999, [(3, 2), (2, 2), (1, 2)])), ("mesmo bilhete", um(9999, [(2, p) for p in (4, 3, 2, 1)])), ("duas partes", regra(25, 3, None))):
        for k in (1, 2, 3):
            cs = []
            for _ in range(k):
                bs = [f"{g.randrange(90000):05d}" for _ in range(5)]
                cs.append({"bilhetes": bs, "publicado": I.regras.apurar(r, bs)["numero"]})
            x = tenta(I.regra_provavel, r, cs, 3)
            yield f"regra provável {nome} {k}", x
            perto = {"componentes": [{**c, "digitos": c["digitos"][::-1]} for c in r["componentes"]]}
            yield f"regra provável invertida {nome} {k}", tenta(I.regra_provavel, perto, cs, 2)
    yield "regra provável sem caso", tenta(I.regra_provavel, um(9, [(1, 1)]), [])
    yield "regra provável impossível", I.regra_provavel(um(9, [(1, 1)]), [{"bilhetes": ["11111"] * 5, "publicado": "2"}])


def laboratorio():
    r = lambda nome, **k: (f"{nome} {json.dumps(k, ensure_ascii=False)}", tenta(B.rodar, nome, k))
    for k, n, p in ((0, 1, .5), (1, 1, .5), (8, 10, .5), (2, 10, .5), (5, 10, .5), (3, 40, .02), (0, 40, .02), (40, 40, .98), (3, 3, 1), (0, 3, 0), (2, 3, 1), (700, 2000, .33)):
        for lado in ("dois", "maior", "menor"):
            yield r("binomial", sucessos=k, n=n, p0=p, lado=lado)
    for x in ({"sucessos": 0, "n": 0, "p0": .5}, {"sucessos": 1, "n": 200001, "p0": .5}, {"sucessos": -1, "n": 3, "p0": .5}, {"sucessos": 1, "n": 3, "p0": 1.01}, {"sucessos": 1, "n": 3, "p0": -.01}):
        yield r("binomial", **x)
    for a, b, c, d in ((8, 2, 1, 5), (0, 5, 5, 0), (3, 3, 3, 3), (1, 9, 11, 3), (0, 3, 0, 4), (2, 0, 3, 0), (0, 0, 1, 2), (1, 2, 0, 0), (2500, 0, 2499, 1), (2500, 1, 2500, 0)):
        yield r("fisher", a=a, b=b, c=c, d=d)
    for a, b in ((0, 0), (0, 5), (5, 0), (0, 6), (3, 9), (10, 10), (2400, 2600), (2500, 2501)):
        yield r("mcnemar", so_a=a, so_b=b)
    um_a_nove, g = [1, 2, 3, 4], random.Random(6)
    for a, b, k in ((um_a_nove, [5, 6, 7, 8], {}), ([1, 1, 2], [1, 2, 2], {}), ([.1, .2, .3], [.1, .2, .30000001], {}), (list(range(12)), [x + 3 for x in range(12)], {"sorteios": 500}), (list(range(12)), [x + 3 for x in range(12)], {"sorteios": 500, "semente": 2}), ([0] * 30 + [1], [0] * 30, {"sorteios": 100}), ([0] * 59 + [1], [0, 1], {"sorteios": 100}), ([1e6, 2e6], [1e6, 3e6], {}),
                    ([1], [1, 2], {}), ([1, 2], [1], {}), (um_a_nove, um_a_nove, {"sorteios": 99}), (um_a_nove, um_a_nove, {"sorteios": 200001})):
        yield r("permutacao", a=a, b=b, **k)
    v = [g.randint(1, 50) for _ in range(11)]
    for k in ({}, {"estatistica": "mediana"}, {"confianca": .5}, {"confianca": .9, "sorteios": 200}, {"semente": 2, "sorteios": 200}, {"confianca": .999, "sorteios": 200}, {"confianca": 1}, {"confianca": .49}, {"sorteios": 199}, {"estatistica": "moda"}):
        yield r("bootstrap", valores=v, **k)
    yield r("bootstrap", valores=v + [100], estatistica="mediana", sorteios=300)
    yield r("bootstrap", valores=[1, 2, 3, 4])
    for n, p, k in ((1, .5, {}), (4, .5, {}), (5, .5, {}), (50, .1, {}), (50, .1, {"alfa": .01}), (50, .1, {"poder": .95}), (300, .02, {}), (20, 0, {}), (20, 1, {}), (0, .5, {}), (20001, .5, {})):
        yield r("efeito_minimo", n=n, p0=p, **k)
    for a, b, k in ((.2, .05, {}), (.05, .2, {}), (.2, .1, {"alfa": .0125}), (.4, .1, {"poder": .9}), (.9, .05, {}), (.5, 0, {}), (.6, .5, {}), (.1, .1, {}), (.06, .05, {"limite": 200}), (1, 0, {}), (.55, .45, {"limite": 1000}), (.3, .1, {"limite": 64}), (.3, .1, {"limite": 63})):
        yield f"tamanho {a} {b} {k}", tenta(B.tamanho_pareado, a, b, **k)
    pv = [[round(g.random(), 2), g.randrange(2)] for _ in range(37)] + [[0, 0], [1, 1], [.1, 1]]
    for x, k in ((pv, {}), (pv, {"faixas": 5}), (pv[:10], {}), (pv[:9], {}), ([[.5, 1]] * 10, {}), ([[.3, 0]] * 12, {}), ([[2, 0]] * 12, {})):
        yield f"calibracao {len(x)} {x[0]} {k}", tenta(B.calibracao, x, **k)
    for c, k in (([10, 10, 10], {}), ([12, 7, 11, 10], {"simulacoes": 700}), ([12, 7, 11, 10], {"simulacoes": 700, "semente": 2}), ([30, 0, 0, 1], {"simulacoes": 500}), ([1, 0, 0], {"simulacoes": 300}), ([1, 2], {}), ([0, 0, 0], {}), ([10 ** 7 + 1, 0, 0], {}), ([100, 100, 100], {"simulacoes": 100001}), ([-1, 2, 3], {})):
        yield r("dispersao", contagens=c, **k)
    yield "teste desconhecido", tenta(B.rodar, "x", {})
    yield "dados que não são objeto", tenta(B.rodar, "fisher", [1])


def telas():
    pg = lambda tipo, h, **k: {"tipo": tipo, "html": h, **k}
    ex = lambda *ps: tenta(PA.examinar, list(ps))
    for nome, h in (("rótulo em volta", "<label><input type=checkbox checked> Seguro R$ 9,90</label>"), ("rótulo por id", "<label for=a>Garantia</label><p>x</p><p>y</p><p>z</p><p>w</p><input type=checkbox id=a checked>"), ("texto ao lado", "<input type=checkbox checked><span>Doação de R$ 1,00</span>"), ("opção única", "<label><input type=radio checked> Seguro R$ 9,90</label>"), ("texto comum", "<input type=text checked><label>Seguro</label>"),
                    ("sem marca", "<label><input type=checkbox> Seguro R$ 9,90</label>"), ("custo zero", "<label><input type=checkbox checked> Embalagem R$ 0,00</label>"), ("longo", f"<label><input type=checkbox checked> Seguro {'x' * 300} R$ 9,90</label>"), ("script", "<script>var a='Seguro';</script><style>.a{}</style><p>oi</p><noscript>37 pessoas vendo</noscript><p>12 clientes compraram</p>"), ("marca longe", "<p>a</p><input type=checkbox checked><p>b</p><p>c</p><p>d</p><label>Seguro</label>"), ("marca perto", "<input type=checkbox checked>x<b>y</b><label>Seguro</label>"), ("rótulo de outro", "<label for=b>Seguro</label><p>x</p><p>y</p><p>z</p><p>w</p><p>k</p><input type=checkbox id=a checked>texto"), ("acentos", "<p>37 pessoas est&atilde;o vendo</p>"), ("script dentro", "<template><script>x</script>37 pessoas vendo</template><p>fim</p>"), ("fim solto", "</script></button></label><p>37 pessoas vendo</p>"), ("botões", "<button>Não quero economizar</button><a href=x>Prefiro perder a oferta</a><button>Não, obrigado</button><button>Não preciso de desconto</button><button>Comprar</button>"),
                    ("renovação curta", "<p>Renovação automática</p>"), ("renovação 200", "<p>" + "a" * 179 + " renovação automática</p>"), ("renovação 201", "<p>" + "a" * 180 + " renovação automática</p>")):
        yield f"tela {nome}", ex(pg("carrinho", h))
    dia = lambda d, h: pg("produto", h, visto_em=d, nome=f"visita {d}")
    for nome, a, b in (("igual", "<p>Restam 3 unidades</p>", "<p>Restam 3 unidades</p>"), ("muda", "<p>Restam 3 unidades</p>", "<p>Restam 2 unidades</p>"), ("relógio", "<p>Termina em 01:22:33</p>", "<p>Termina em 05:00:09</p>"), ("horas", "<p>Acaba em 5 horas</p>", "<p>Acaba em 3 horas</p>")):
        yield f"visitas {nome}", ex(dia("2030-01-01T10:00", a), dia("2030-01-02T09:00", b))
        yield f"mesmo dia {nome}", ex(dia("2030-01-01T10:00", a), dia("2030-01-01T19:00", b))
    an = "<p>Tênis</p><p>De R$ 1.200 por R$ 999,90</p>"
    for nome, h in (("taxa", "<p>Taxa de serviço: R$ 10,00</p><p>Total: R$ 1.009,90</p>"), ("valor na linha de baixo", "<p>Entrega</p><p>R$ 30,00</p><p>Subtotal</p><p>R$ 999,90</p><p>Total</p><p>R$ 1.029,90</p>"), ("entrega sem valor", "<p>Entrega</p><p>em 3 dias</p>"), ("taxa zero", "<p>Taxa R$ 0,00</p><p>Total de itens: 3</p>"), ("entrega no fim", "<p>Entrega</p>"), ("total sem valor perto", "<p>Total</p><p>a combinar</p><p>R$ 5,00</p>"), ("total e dois valores", "<p>Total</p><p>R$ 30,00 ou R$ 28,00</p>"), ("dois totais", "<p>Total R$ 1.000,00</p><p>Total com desconto R$ 950,00</p>")):
        yield f"fim {nome}", ex(pg("anuncio", an), pg("checkout", h))
        yield f"fim avisado {nome}", ex(pg("anuncio", an + "<p>Mais entrega e taxa</p>"), pg("checkout", h))
    yield "vinte páginas", len(ex(*[pg("anuncio", "<p>a</p>")] * 20)["nao_apareceu"])
    for n, ps in (("vinte e uma", [pg("anuncio", "a")] * 21), ("nenhuma", []), ("tipo", [pg("x", "a")]), ("sem html", [{"tipo": "anuncio"}])):
        yield f"recusa {n}", ex(*ps)


def percurso():
    ds = [("regular", 4), ("ambiguo", 3), ("sem_dados", 2), ("divergente", 5)]
    ev, k = [], 0
    for c, n in ds:
        for _ in range(n):
            k += 1
            ev.append({"tipo": "desafio", "id": f"{k:02d}", "conclusao": c})
            r = J.resumo(ev)
            yield f"depois de {k} desafios", [r["pontos"], r["nivel"]["numero"], r["faltam_para_o_proximo"], [[x["id"] for x in r[y]] for y in ("medalhas", "figurinhas", "trofeus", "ocultas")]]
    for i in range(1, 13):
        ev.append({"tipo": "ovo", "id": f"OVO-{i:02d}"})
        r = J.resumo(ev)
        yield f"depois do ovo {i}", [r["pontos"], r["nivel"]["numero"], r["faltam_para_o_proximo"], [[x["id"] for x in r[y]] for y in ("medalhas", "figurinhas", "ocultas")]]
    yield "contagem", [r["contagem"], r["feitos"]]


FIXOS = {"significado", "limite", "como_ler", "nota", "nao_significa", "explicacoes_a_testar", "criterios", "como_usar"}  # texto que não muda com a entrada


def _arruma(o):
    if isinstance(o, float):
        return float(f"{o:.9g}")
    if isinstance(o, dict):
        return {str(k): _arruma(v) for k, v in o.items() if k not in FIXOS}
    return [_arruma(x) for x in o] if isinstance(o, (list, tuple)) else o


GRUPOS = {"mecanismo": mecanismo, "fontes": fontes, "comercio": comercio, "cupons": cupons, "estatistica": estatistica, "inferencia": inferencia, "laboratorio": laboratorio, "telas": telas, "percurso": percurso}


def medir(grupo):
    r = {}
    for k, v in GRUPOS[grupo]():
        assert k not in r, k
        r[k] = json.loads(json.dumps(_arruma(v), ensure_ascii=False, allow_nan=False))  # Infinity e NaN quebram quem lê JSON
    return r


if __name__ == "__main__":
    t = {g: medir(g) for g in GRUPOS}
    ARQ.write_text("{\n" + ",\n".join(json.dumps(g) + ": {\n" + ",\n".join(f"{json.dumps(k, ensure_ascii=False)}: {json.dumps(v, ensure_ascii=False, separators=(',', ':'))}" for k, v in d.items()) + "}" for g, d in t.items()) + "}\n", encoding="utf-8")
    print({g: len(d) for g, d in t.items()}, ARQ.stat().st_size)
