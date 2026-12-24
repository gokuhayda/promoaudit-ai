"""Loteria Federal: quantos bilhetes a extração tem e o que isso faz com a regra da promoção.

Os números de 5 algarismos não são todos possíveis: a extração vai de 00001 até a quantidade emitida, e a emissão muda conforme o
dia. Uma regra que supõe 00000 a 99999 pode criar números que nunca saem e outros que saem mais. Aqui a conta é exata, sem simulação.

OVO-02: numa quarta-feira com 92.000 bilhetes, quantos números de cinco algarismos nunca saem? promoaudit quest OVO-02 RESPOSTA
"""
import json
from collections import Counter
from importlib import resources
from math import gcd, prod

from . import regras
from .tempo import ler_data

DIAS = ("segunda", "terca", "quarta", "quinta", "sexta", "sabado", "domingo")
MAX_COMBINACOES, MAX_ESPACO = 4_000_000, 10_000_000


class ErroFederal(ValueError):
    pass


def dados():
    return json.loads(resources.files("promoaudit").joinpath("dados/federal.json").read_text(encoding="utf-8"))


def _vale(x, d):
    return (not x.get("de") or ler_data(x["de"]) <= d) and (not x.get("ate") or d <= ler_data(x["ate"]))


def dia(data):
    """O que se espera daquela data. Data fora do dia de costume é pergunta, não erro: a CAIXA antecipa e transfere."""
    d, D = ler_data(data), dados()
    ex = next((x for x in D["excecoes"] if x["data"] == d.isoformat()), None)
    cal = next((c for c in D["calendario"] if _vale(c, d)), None)
    sem = DIAS[d.weekday()]
    normal = bool(cal and sem in cal["dias"])
    tipo = ex.get("tipo") if ex else None
    tipo = tipo or ("quarta" if sem == "quarta" else "fim_de_semana" if sem in ("sabado", "domingo") else None)
    em = [e for e in D["emissoes"] if e["tipo"] == tipo and _vale(e, d)]
    pode = {"natal"} if d.month == 12 else set()
    pode |= {"enricou"} if tipo == "fim_de_semana" else set()
    return {"data": d.isoformat(), "dia_da_semana": sem, "dia_de_costume": normal, "dias_de_costume": cal["dias"] if cal else None, **({"excecao_conhecida": ex} if ex else {}),
            "emissao_provavel": em[0] if em else None, "tambem_pode_ser": [e for e in D["emissoes"] if e["tipo"] in pode - {tipo} and _vale(e, d)],
            "o_que_fazer": (None if normal or ex else "não é dia de extração regular: confira a data no resultado oficial e se o regulamento diz o que vale quando não há extração, ou se houve aditamento"),
            "aviso": D["aviso"]}


def _tuplas(posicoes, n):
    """Quantos bilhetes de 1 a n mostram cada combinação de algarismos nas posições pedidas (1 = último)."""
    c = Counter()
    for i in range(1, n + 1):
        c[tuple(i // 10 ** (p - 1) % 10 for p in posicoes)] += 1
    return c


def _atomos(comp):
    """Componente que só cola algarismos, sem ajuste nem faixa cortada, se parte em algarismos: a conta fica curta e continua exata."""
    r = []
    for c in comp:
        if c["faixa"] == [0, 10 ** len(c["digitos"]) - 1]:
            r += [{"nome": c["nome"], "ordem": i, "digitos": [d], "faixa": [0, 9]} for i, d in enumerate(c["digitos"])]
        else:
            r.append(c)
    return r


def distribuicao(regra, emissoes):
    """Peso inteiro exato de cada número de referência. `emissoes`: bilhetes emitidos, um valor só ou um por prêmio."""
    regras.validar_regra(regra)
    comp = regra["componentes"]
    usados = {}
    for c in comp:
        for d in c["digitos"]:
            usados.setdefault(d["premio"], set()).add(d["posicao"])
    if max(p for s in usados.values() for p in s) > 5:
        raise ErroFederal("a regra usa mais de cinco algarismos do bilhete")
    if isinstance(emissoes, bool) or not isinstance(emissoes, (int, dict)):
        raise ErroFederal("informe quantos bilhetes a extração tinha")
    ns = {p: (emissoes if isinstance(emissoes, int) else emissoes.get(p) or emissoes.get(str(p))) for p in usados}
    if any(not isinstance(n, int) or not 1 <= n <= 100000 for n in ns.values()):
        raise ErroFederal("a emissão deve ser de 1 a 100.000 bilhetes")
    if regras.tamanho_universo(regra) > MAX_ESPACO:
        raise ErroFederal("universo grande demais para a conta exata; analise a regra por partes")
    pos = {p: sorted(s) for p, s in usados.items()}
    cont = {p: _tuplas(pos[p], ns[p]) for p in pos}
    # Prêmios que não dividem componente são independentes: resolve por grupo, senão a conta explode sem necessidade.
    grupos = []
    for c in _atomos(comp):
        ps, junto = {d["premio"] for d in c["digitos"]}, [c]
        for g in [g for g in grupos if g[0] & ps]:
            grupos.remove(g)
            ps, junto = ps | g[0], g[1] + junto
        grupos.append((ps, junto))
    partes = []
    for ps, cs in grupos:
        ps = sorted(ps)
        if prod(len(cont[p]) for p in ps) > MAX_COMBINACOES:
            raise ErroFederal("combinações demais para a conta exata; analise a regra por partes")
        ac, estados = Counter(), [({}, 1)]
        for p in ps:
            estados = [({**e, p: dict(zip(pos[p], t))}, w * k) for e, w in estados for t, k in cont[p].items()]
        fora = 0
        for e, w in estados:
            v = _valores(cs, e)
            if v is None:
                fora += w
            else:
                ac[v] += w
        partes.append((cs, ac, fora, prod(ns[p] for p in ps)))
    return partes


def _valores(cs, e):
    r = []
    for c in cs:
        v = 0
        for d in c["digitos"]:
            v = v * 10 + e[d["premio"]][d["posicao"]]
        lo, hi = c["faixa"]
        n, aj = hi - lo + 1, c.get("ajuste", "nenhum")
        if aj != "nenhum" and v > hi:
            v -= -(-(v - hi) // n) * n
        elif aj == "somar_ou_subtrair_ate_caber" and v < lo:
            v -= ((v - lo) // n) * n
        if not lo <= v <= hi:
            return None
        r.append(v)
    return tuple(r)


def _resumo(partes, u):
    """Junta os grupos sem enumerar o universo: basta quantos números têm cada peso."""
    pesos, tot, dentro = {1: 1}, 1, 1
    for cs, ac, fora, t in partes:
        espaco = prod(c["faixa"][1] - c["faixa"][0] + 1 for c in cs)
        h = Counter(ac.values())
        h[0] += espaco - len(ac)
        novo = Counter()
        for a, x in pesos.items():
            for b, y in h.items():
                novo[a * b] += x * y
        pesos, tot, dentro = novo, tot * t, dentro * (t - fora)
    pesos = {k: v for k, v in pesos.items() if v}
    pos = [k for k in pesos if k]
    if not pos:
        raise ErroFederal("nenhum bilhete desta emissão dá número dentro da faixa: confira a faixa, as posições e o ajuste")
    mn, mx = min(pos), max(pos)
    g = gcd(mn, mx)
    tvd = sum(v * abs(k * u - dentro) for k, v in pesos.items()) / (2 * u * dentro)
    return {"universo": u, "nunca_saem": pesos.get(0, 0), "parte_que_nunca_sai": pesos.get(0, 0) / u, "maior_sobre_menor": mx / mn, "maior_sobre_menor_exato": f"{mx // g}/{mn // g}", "distancia_da_uniforme": tvd,
            "chance_maior": mx / tot, "chance_menor": mn / tot, "chance_se_uniforme": 1 / u, "extracoes_sem_resultado": 1 - dentro / tot, "faixas_de_chance": [{"chance": k / tot, "numeros": v} for k, v in sorted(pesos.items(), reverse=True)[:12]]}


def _exemplos(regra, partes, k=3):
    """Alguns números que nunca saem, quando há."""
    r = []
    for cs, ac, _, _ in partes:
        faixas = [range(c["faixa"][0], c["faixa"][1] + 1) for c in cs]
        from itertools import islice, product
        for v in islice(product(*faixas), 200_000):
            if v not in ac:
                ds = {}
                for c, x in zip(cs, v):
                    if "ordem" in c:
                        n = next(len(z["digitos"]) for z in regra["componentes"] if z["nome"] == c["nome"])
                        ds.setdefault(c["nome"], ["?"] * n)[c["ordem"]] = str(x)
                    else:
                        ds[c["nome"]] = [f"{x:0{regras._largura(c)}d}"]
                r.append(", ".join(f"{n} {''.join(x)}" for n, x in ds.items()))
                if len(r) >= k:
                    return r
    return r


def emissao(regra, bilhetes):
    """Compara a regra com a emissão real e com a suposição comum de 100 mil bilhetes."""
    u = regras.tamanho_universo(regra)
    p = distribuicao(regra, bilhetes)
    r, base = _resumo(p, u), _resumo(distribuicao(regra, 100000), u)
    dif = r["nunca_saem"] != base["nunca_saem"] or abs(r["distancia_da_uniforme"] - base["distancia_da_uniforme"]) > 1e-12
    return {"bilhetes_emitidos": bilhetes, "com_a_emissao": {**r, "exemplos_que_nunca_saem": _exemplos(regra, p) if r["nunca_saem"] else []}, "se_fossem_100_mil": base, "a_emissao_muda_a_conta": dif,
            "limite": "Vale para o número de referência, antes da busca por elegível: quem tem o número mais perto de um que nunca sai pode ganhar mais chance, não menos. Supõe todos os bilhetes emitidos com a mesma chance, como diz a regra da CAIXA. Desequilíbrio da regra não prova intenção nem irregularidade.",
            "o_que_perguntar": ["quantos bilhetes tinha a extração usada", "se o plano aprovado já previa esta forma de obter o número"]}


def chance(regra, bilhetes, valores):
    """Chance exata de um número ser a referência, como fração (peso, total)."""
    w, t, n = 1, 1, {c["nome"]: len(c["digitos"]) for c in regra["componentes"]}
    de = lambda c: valores[c["nome"]] // 10 ** (n[c["nome"]] - 1 - c["ordem"]) % 10 if "ordem" in c else valores[c["nome"]]
    for cs, ac, _, tot in distribuicao(regra, bilhetes):
        w, t = w * ac.get(tuple(de(c) for c in cs), 0), t * tot
    return w, t
