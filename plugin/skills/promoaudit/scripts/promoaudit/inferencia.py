"""Inferência com hipóteses rivais: qual documento pedir, o que a evidência muda e até onde dá para ir sem o dado que falta.

Tudo aqui devolve número só quando a pessoa declara a suposição que o sustenta. Nada mede intenção.
"""
from itertools import product
from math import inf, log2, prod

from . import regras


class ErroInferencia(ValueError):
    pass


def _dist(v, nome):
    v = {str(k): float(x) for k, x in v.items()}
    if len(v) < 2 or any(not 0 <= x <= 1 for x in v.values()) or abs(sum(v.values()) - 1) > 1e-9:
        raise ErroInferencia(f"{nome}: dê uma chance a cada hipótese, ao menos duas, somando 1")
    return v


def entropia(ps):
    return -sum(p * log2(p) for p in ps if p > 0)


def ganho(prioris, evidencias):
    """Informação esperada (bits) de cada documento, antes de pedi-lo. `evidencias`: {nome: {custo, resultados: {resultado: {hipótese: chance}}}}."""
    pr = _dist(prioris, "prioris")
    h0, r = entropia(pr.values()), []
    for nome, e in evidencias.items():
        res = e.get("resultados") or {}
        if len(res) < 2 or any(set(map(str, v)) != set(pr) for v in res.values()):
            raise ErroInferencia(f"{nome}: dê ao menos dois resultados possíveis, com a chance de cada um em toda hipótese")
        for h in pr:
            if abs(sum(float(v[h]) for v in res.values()) - 1) > 1e-9 or any(not 0 <= float(v[h]) <= 1 for v in res.values()):
                raise ErroInferencia(f"{nome}: sob '{h}', as chances dos resultados devem somar 1")
        espera, det = 0.0, []
        for o, v in res.items():
            po = sum(pr[h] * float(v[h]) for h in pr)
            post = {h: pr[h] * float(v[h]) / po for h in pr} if po else {}
            espera += po * entropia(post.values())
            det.append({"resultado": o, "chance": po, "depois": post})
        custo = float(e.get("custo", 1))
        if custo <= 0:
            raise ErroInferencia(f"{nome}: custo deve ser maior que zero")
        g = max(0.0, h0 - espera)
        r.append({"documento": nome, "ganho_bits": g, "custo": custo, "ganho_por_custo": g / custo, "resultados": det, "nao_ajuda": g < 1e-9})
    r.sort(key=lambda x: (-x["ganho_por_custo"], x["documento"]))
    return {"incerteza_atual_bits": h0, "ordem_de_pedido": r, "sensibilidade": _estavel(pr, evidencias, r), "limite": "As chances são suas, não dados. Se a ordem mudar quando você as muda um pouco, peça os dois documentos."}


def _estavel(pr, evidencias, r):
    """O primeiro da fila continua primeiro com prioris bem diferentes?"""
    if len(r) < 2:
        return {"primeiro_estavel": True}
    trocas, hs = [], list(pr)
    for h in hs:
        q = {k: (.6 if k == h else .4 / (len(hs) - 1)) for k in hs}
        m = min(((-_g(q, e) / float(e.get("custo", 1)), n) for n, e in evidencias.items()))[1]
        if m != r[0]["documento"]:
            trocas.append({"se_favorecer": h, "primeiro": m})
    return {"primeiro_estavel": not trocas, **({"muda_se": trocas} if trocas else {})}


def _g(pr, e):
    s = 0.0
    for v in e["resultados"].values():
        po = sum(pr[h] * float(v[h]) for h in pr)
        s += po * entropia([pr[h] * float(v[h]) / po for h in pr]) if po else 0
    return entropia(pr.values()) - s


def rivais(hipoteses, evidencias, prioris=None):
    """Matriz de hipóteses concorrentes (Heuer) ao lado de Bayes. `evidencias`: {nome: {hipótese: chance de ver isto se ela for verdade}}."""
    hs = [str(h) for h in hipoteses]
    if len(set(hs)) < 2 or len(set(hs)) != len(hs):
        raise ErroInferencia("dê ao menos duas hipóteses diferentes")
    if not evidencias:
        raise ErroInferencia("dê ao menos uma evidência")
    linhas = []
    for n, v in evidencias.items():
        if set(map(str, v)) != set(hs) or any(not 0 <= float(x) <= 1 for x in v.values()) or not any(float(x) for x in v.values()):
            raise ErroInferencia(f"{n}: dê, para cada hipótese, a chance (0 a 1) de ver esta evidência se ela for verdadeira")
        m = max(float(x) for x in v.values())
        linhas.append({"evidencia": n, "compatibilidade": {h: "contradiz" if float(v[h]) == 0 else "inconsistente" if float(v[h]) < .2 * m else "fraca" if float(v[h]) < .5 * m else "consistente" for h in hs},
                       "separa": m / min(float(x) for x in v.values()) if min(float(x) for x in v.values()) else inf, "diagnostica": min(float(x) for x in v.values()) < .5 * m, "chances": {h: float(v[h]) for h in hs}})
    ps = {"iguais": {h: 1 / len(hs) for h in hs}, **({"suas": _dist(prioris, "prioris")} if prioris else {})}
    if prioris and set(ps["suas"]) != set(hs):
        raise ErroInferencia("as prioris devem citar as mesmas hipóteses")
    ps |= {f"favorece {h}": {k: (.7 if k == h else .3 / (len(hs) - 1)) for k in hs} for h in hs}
    post = {n: _post(q, linhas, hs) for n, q in ps.items()}
    inc = {h: sum(l["compatibilidade"][h] in ("inconsistente", "contradiz") for l in linhas) for h in hs}
    primeiros = {max(v, key=v.get) for v in post.values() if v}
    # Tirar uma evidência por vez: se o primeiro lugar muda, a conclusão depende dela e ela precisa ser conferida de novo.
    base = _post(ps["iguais"], linhas, hs)
    chave = [l["evidencia"] for i, l in enumerate(linhas) if base and (q := _post(ps["iguais"], linhas[:i] + linhas[i + 1:], hs)) and max(q, key=q.get) != max(base, key=base.get)]
    if not base:
        leitura = "nenhuma hipótese explica todas as evidências: falta uma, ou alguma evidência está errada"
    elif len(primeiros) == 1:
        leitura = f"'{next(iter(primeiros))}' fica à frente com qualquer das prioris testadas; isso ainda não a prova"
    else:
        leitura = "a ordem depende do que se supõe antes: as evidências não bastam para escolher"
    return {"matriz": linhas, "inconsistencias": inc, "menos_contrariada": sorted(h for h in hs if inc[h] == min(inc.values())), "depois_da_evidencia": post, "robusta": bool(base) and len(primeiros) == 1, "depende_de": chave, "nao_separa_nada": [l["evidencia"] for l in linhas if not l["diagnostica"]],
            "leitura": leitura, "limite": "Contar inconsistências organiza as rivais; quem pesa é a chance. Supõe hipóteses exclusivas, que esgotam o caso, e evidências independentes: cópias da mesma notícia contam uma vez. Nenhuma hipótese aqui é sobre intenção."}


def _post(q, linhas, hs):
    w = {h: q[h] * prod(l["chances"][h] for l in linhas) for h in hs}
    s = sum(w.values())
    return {h: w[h] / s for h in hs} if s else None


def limites_media(observados, faltam, minimo, maximo):
    """Manski: a média (ou a proporção, com 0 e 1) possível quando parte não foi observada, sem supor nada sobre ela."""
    vs = [float(x) for x in observados]
    if faltam < 0 or not minimo <= maximo or any(not minimo <= x <= maximo for x in vs) or not vs and not faltam:
        raise ErroInferencia("confira a quantidade que falta e os valores mínimo e máximo")
    n = len(vs) + faltam
    lo, hi = (sum(vs) + faltam * minimo) / n, (sum(vs) + faltam * maximo) / n
    return {"de": lo, "ate": hi, "largura": hi - lo, "observada": sum(vs) / len(vs) if vs else None, "leitura": "um valor só não é conclusão: qualquer um neste intervalo é compatível com o que foi visto", "suposicao": f"o que falta está entre {minimo} e {maximo}; nada mais"}


def limites_da_chance(universo, meus, distribuidos_min, distribuidos_max, sentido="superior", circular=True):
    """Menor e maior chance de um conjunto de números ganhar, sem saber quais outros foram distribuídos."""
    u, ms = int(universo), sorted({int(m) for m in meus})
    k, a, b = len(ms), int(distribuidos_min), int(distribuidos_max)
    if not ms or not 0 <= ms[0] <= ms[-1] < u or not k <= a <= b <= u:
        raise ErroInferencia("confira o universo, os seus números e a quantidade distribuída (que inclui os seus)")
    if sentido not in ("superior", "inferior") or not circular:
        raise ErroInferencia("o limite exato só está pronto para busca num sentido, com volta")
    # Pior caso: cada vazio antes de um número meu está ocupado, a começar pelo vizinho. Melhor: os outros ocupam só um bloco e o vazio é meu.
    vaos = [(ms[i] - ms[i - 1] - 1) % u if k > 1 else u - 1 for i in range(k)]
    # Mínimo: outro número colado antes de cada meu zera o vão. Com menos outros do que vãos, zera os maiores.
    outros_max, outros_min = b - k, a - k
    vs = sorted((v for v in vaos if v), reverse=True)
    pior = k + sum(vs[outros_max:]) if outros_max < len(vs) else k
    # Máximo: os outros ficam colados logo depois dos meus (longe de quem vem à frente): cada um tira só a própria posição.
    melhor = u - outros_min
    r = {"universo": u, "seus_numeros": k, "minima": pior / u, "maxima": melhor / u, "se_todos_iguais": [k / b, k / a], "minima_exata": [pior, u], "maxima_exata": [melhor, u]}
    return {**r, "leitura": "sem a lista de distribuídos, a sua chance está neste intervalo; o valor 'seus números sobre distribuídos' só vale se a distribuição for equilibrada", "o_que_fecha_o_intervalo": "quantidade distribuída e se a distribuição foi em sequência ou aleatória"}


def regra_provavel(regra, casos, limite=50):
    """Procura, entre leituras próximas da regra declarada, as que reproduzem todos os resultados. Casos: [{bilhetes, publicado}]."""
    regras.validar_regra(regra)
    cs = [(c["bilhetes"], regras.ler_numero(regra, c["publicado"])) for c in casos or ()]
    if not cs:
        raise ErroInferencia("dê ao menos um caso: {bilhetes, publicado}")
    np = min(len(b) for b, _ in cs)
    tam = min(len(x) for b, _ in cs for x in b)
    r, testadas, por_acaso = [], 0, 1.0
    for i, c in enumerate(regra["componentes"]):
        k = len(c["digitos"])
        achou, distintas = [], 0
        for ds in _leituras_de_digitos(c, np, tam, k):
            distintas += 1
            for aj in regras.AJUSTES:
                testadas += 1
                if all(_valor({**c, "digitos": ds, "ajuste": aj}, b) == v[c["nome"]] for b, v in cs):
                    achou.append((ds, aj))
        espaco = c["faixa"][1] - c["faixa"][0] + 1
        por_acaso *= min(1.0, distintas * espaco ** -len(cs))
        r.append((c, achou))
    if any(not a for _, a in r):
        return {"testadas": testadas, "compativeis": [], "sem_leitura": [c["nome"] for c, a in r if not a], "leitura": "nenhuma leitura desta família reproduz todos os resultados: há busca por elegível, desclassificação, outra extração ou outra regra"}
    desc = lambda c, ds, aj: {"componente": c["nome"], "digitos": [f"{d['premio']}º prêmio, {d['posicao']}º algarismo a partir da direita" for d in ds], "ajuste": aj, "e_a_declarada": ds == c["digitos"] and aj == c.get("ajuste", "nenhum")}
    # Ajustes que dão sempre o mesmo valor nos casos não são leituras diferentes.
    unicas = [{tuple((d["premio"], d["posicao"]) for d in ds) for ds, _ in a} for _, a in r]
    q = prod(len(u) for u in unicas)
    return {"testadas": testadas, "quantas_compativeis": q, "compativeis": [[desc(c, ds, aj) for ds, aj in a[:limite]] for c, a in r], "a_declarada_reproduz": all(any(x["e_a_declarada"] for x in (desc(c, ds, aj) for ds, aj in a)) for c, a in r), "coincidencias_esperadas_por_acaso": por_acaso,
            "leitura": ("várias leituras dão o mesmo resultado: um caso só não identifica a regra. " if q > 1 else "uma só leitura desta família reproduz tudo. ") + ("Use três ou mais extrações para confiar." if len(cs) < 3 else "Confirme no texto do regulamento."),
            "limite": "Achar uma regra que combina não prova que foi a usada. Vale o que está no plano aprovado."}


def _leituras_de_digitos(c, np, tam, k):
    """Leituras humanas: a declarada; mesma posição em prêmios seguidos, na ordem ou ao contrário; algarismos seguidos de um só prêmio, nos dois sentidos."""
    vistos = set()

    def novo(ds):
        x = tuple(ds)
        if x not in vistos:
            vistos.add(x)
            return [{"premio": a, "posicao": b} for a, b in ds]
    cand = [[(d["premio"], d["posicao"]) for d in c["digitos"]]]
    for q in range(1, tam + 1):
        for i in range(1, np + 1):
            s = [((i - 1 + j) % np + 1, q) for j in range(k)] if k <= np else None
            if s:
                cand += [s, s[::-1]]
    for i in range(1, np + 1):
        for q in range(1, tam - k + 2):
            s = [(i, q + j) for j in range(k)]
            cand += [s[::-1], s]
    if k <= 3:  # poucos algarismos: dá para testar todas as combinações
        cand += [list(x) for x in product([(a, b) for a in range(1, np + 1) for b in range(1, tam + 1)], repeat=k)]
    for s in cand:
        x = novo(s)
        if x:
            yield x


def _valor(c, bilhetes):
    v = int("".join(bilhetes[d["premio"] - 1][-d["posicao"]] for d in c["digitos"]))
    lo, hi = c["faixa"]
    n, aj = hi - lo + 1, c["ajuste"]
    if aj != "nenhum" and v > hi:
        v -= -(-(v - hi) // n) * n
    elif aj == "somar_ou_subtrair_ate_caber" and v < lo:
        v -= ((v - lo) // n) * n
    return v if lo <= v <= hi else None

