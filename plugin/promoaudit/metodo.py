"""Método de auditor: pedir o mínimo que decide, inferir com dado incompleto, conferir se fontes são mesmo independentes,
comparar promoções sem escolher só as estranhas, medir a força da frase e reconhecer o que é novo, repetido ou refutado.

O agente lê e pesquisa. Aqui ficam as contas e as regras que não podem variar.
"""
import hashlib
import json
import re
import unicodedata
from datetime import date
from itertools import combinations
from urllib.parse import urlsplit

from . import linguagem, mecanismo as mec, regras
from .estatistica import clopper_pearson
from .tempo import ler_data


class ErroMetodo(ValueError):
    pass


# ---------- evidência mínima e inferência com dado incompleto
def _corta(ivs, lo, hi):
    return [(max(a, lo), min(b, hi)) for a, b in ivs if max(a, lo) <= min(b, hi)]


def _quantos(ivs):
    return sum(b - a + 1 for a, b in ivs)


def _comum(x, y):
    return mec._normal([z for a, b in x for z in _corta(y, a, b)])


def limites(n, alvo, faixa, s):
    """Mínimo e máximo de elegíveis que podem estar em `faixa`, dado o que se sabe. None se os dados se contradizem.

    `s`: maior, menor, total (de elegíveis) e contagens [(a, b, quantidade)], em posição. O alvo é elegível.
    """
    lo, hi = s.get("menor", 0), s.get("maior", n - 1)
    if lo > alvo or hi < alvo or lo < 0 or hi >= n:
        return None
    certos = {alvo} | ({s["menor"]} if "menor" in s else set()) | ({s["maior"]} if "maior" in s else set())
    cont = s.get("contagens", [])
    cortes = sorted({lo, hi + 1} | {x for a, b, _ in cont for x in (a, b + 1)} | {x for a, b in faixa for x in (a, b + 1)})
    cel = [(a, b - 1) for a, b in zip(cortes, cortes[1:]) if a >= lo and b - 1 <= hi]
    # cada célula: capacidade, mínimo pelos números certos, dentro da faixa?
    cap = [b - a + 1 for a, b in cel]
    mi = [sum(a <= c <= b for c in certos) for a, b in cel]
    den = [any(x <= a and b <= y for x, y in faixa) for a, b in cel]
    dono = [[i for i, (a, b) in enumerate(cel) if x <= a and b <= y] for x, y, _ in cont]
    qs = [q for _, _, q in cont]
    for i, d in enumerate(dono):
        if not sum(mi[c] for c in d) <= qs[i] <= sum(cap[c] for c in d):
            return None
    for a, b in combinations(range(len(dono)), 2):
        if set(dono[a]) & set(dono[b]):
            raise ErroMetodo("as faixas contadas não podem se sobrepor")
    livres = set(range(len(cel))) - {c for d in dono for c in d}
    tot = s.get("total")
    soma = sum(qs)
    mini, maxi = 0, 0
    folga_min = sum(mi[c] for c in livres)
    folga_max = sum(cap[c] for c in livres)
    if tot is not None and not soma + folga_min <= tot <= soma + folga_max:
        return None
    for d, q in zip(dono, qs):  # numa faixa contada, o que não cabe fora tem de estar dentro
        maxi += min(sum(cap[c] for c in d if den[c]), q - sum(mi[c] for c in d if not den[c]))
        mini += max(sum(mi[c] for c in d if den[c]), q - sum(cap[c] for c in d if not den[c]))
    d_in, d_out = [c for c in livres if den[c]], [c for c in livres if not den[c]]
    a, b = sum(mi[c] for c in d_in), sum(cap[c] for c in d_in)
    if tot is not None:
        r = tot - soma
        a, b = max(a, r - sum(cap[c] for c in d_out)), min(b, r - sum(mi[c] for c in d_out))
    return mini + a, maxi + b


PERGUNTAS = {"contagem": ("quantidade de números elegíveis de {de} a {ate}", 1), "maior": ("maior número elegível", 1), "menor": ("menor número elegível", 1), "total": ("quantidade total de elegíveis", 1), "extracao": ("extração usada na apuração", 1), "ata": ("ata com a referência e a busca feita, sem dados pessoais", 2)}


def evidencia_minima(regra, bilhetes, publicado, sabido=None):
    """O pedido mais barato que decide cada hipótese de busca, e o que já dá para concluir com o que se sabe."""
    regras.validar_regra(regra)
    ext = bilhetes if isinstance(bilhetes, dict) else {"extração informada": bilhetes}
    alvo = regras.ler_numero(regra, publicado)
    u = regras.tamanho_universo(regra)
    A, volta = regras.indice(regra, alvo), mec._espaco(regra, {}, "numero")[2]
    s, sab = {}, sabido or {}
    if not isinstance(sab, dict) or set(sab) - {"maior", "menor", "total", "contagens", "extracao"}:
        raise ErroMetodo("sabido aceita: maior, menor, total, contagens [{de, ate, quantidade}] e extracao")
    pos = lambda t: regras.indice(regra, regras.ler_numero(regra, t))
    try:
        s = {k: pos(sab[k]) for k in ("maior", "menor") if sab.get(k) is not None}
        if sab.get("total") is not None:
            s["total"] = int(sab["total"])
        s["contagens"] = [(pos(c["de"]), pos(c["ate"]), int(c["quantidade"])) for c in sab.get("contagens") or []]
    except (KeyError, TypeError) as e:
        raise ErroMetodo("contagens precisa de de, ate e quantidade") from e
    if s.get("total", 1) < 1 or any(q < 0 or a > b for a, b, q in s["contagens"]):
        raise ErroMetodo("total mínimo é 1; contagem não pode ser negativa nem ter faixa invertida")
    if sab.get("extracao") and sab["extracao"] not in ext:
        raise ErroMetodo(f"extracao deve ser uma das informadas: {list(ext)}")
    if limites(u, A, [(0, u - 1)], s) is None:
        return {"coerente": False, "porque": "os dados informados não podem ser verdade ao mesmo tempo, com o divulgado elegível. Confira a transcrição; se estiver certa, isso já é uma pergunta à promotora"}
    hs, fora = [], []
    for nome, bs in ext.items():
        base = regras.apurar(regra, bs)["valores"]
        if base == alvo:
            hs.append({"hipotese": f"o divulgado é a referência ({nome})", "extracao": nome, "faixa": []})
            continue
        for rot, origem, b in mec._hipoteses_de_busca(regra):
            c = mec.condicoes(regra, base, alvo, b)
            if c["alcanca"]:
                fx = c["_ivs"]
                if b["unidade"] != "numero":  # busca numa parte só: leva a faixa para a posição no número inteiro
                    cs = regra["componentes"]
                    k = next(i for i, x in enumerate(cs) if x["nome"] == b["unidade"])
                    passo = 1
                    for x in cs[k + 1:]:
                        passo *= x["faixa"][1] - x["faixa"][0] + 1
                    zero = regras.indice(regra, {**base, b["unidade"]: cs[k]["faixa"][0]})
                    if passo > 1 and _quantos(fx) > 2000:
                        fora.append(f"{rot} ({nome})")
                        continue
                    fx = mec._normal([(zero + i * passo,) * 2 for a, z in fx for i in range(a, z + 1)] if passo > 1 else [(zero + a, zero + z) for a, z in fx])
                hs.append({"hipotese": f"{rot} ({nome})", "extracao": nome, "faixa": fx, "declarada": origem.startswith("declarada")})
    for h in hs:
        if sab.get("extracao") and h["extracao"] != sab["extracao"]:
            h["estado"] = "refutada"
            h["porque"] = "a extração usada foi outra"
            continue
        a, b = limites(u, A, h["faixa"], s)
        h["estado"] = "refutada" if a > 0 else "condição satisfeita" if b == 0 else "em aberto"
        h["elegiveis_na_faixa"] = {"minimo": a, "maximo": b}
    abertas = [h for h in hs if h["estado"] == "em aberto"]
    # pedidos: cada um decide uma hipótese se a resposta sempre a leva a 'refutada' ou 'satisfeita'
    ped = {}
    if abertas:
        for h in abertas:
            fx = h["faixa"]
            for a, b in fx if len(fx) == 1 else []:
                k = "maior" if a <= A + 1 and b == u - 1 and A < a else "menor" if a == 0 and b >= A - 1 and b < A else None
                if k:
                    ped.setdefault((k, None), set()).add(h["hipotese"])
            for a, b in [(fx[0][0], fx[0][1])] if len(fx) == 1 else []:
                ped.setdefault(("contagem", (a, b)), set()).add(h["hipotese"])
            if len(fx) > 1:
                ped.setdefault(("contagem", tuple(fx)), set()).add(h["hipotese"])
        for (k, z), quem in list(ped.items()):  # uma contagem zero numa faixa maior resolve as menores; não o contrário
            if k == "contagem":
                f = list(z) if isinstance(z[0], tuple) else [z]
                for h in abertas:
                    if h["hipotese"] not in quem and h["faixa"] == f:
                        quem.add(h["hipotese"])
        ped[("ata", None)] = {h["hipotese"] for h in abertas}
        if len(ext) > 1 and not sab.get("extracao"):
            ped[("extracao", None)] = set()
    tem_declarada = any(h.get("declarada", True) for h in hs)  # a própria referência também conta
    alvo_h = {h["hipotese"] for h in abertas if h.get("declarada") or not tem_declarada}
    ops = sorted(ped.items(), key=lambda kv: (PERGUNTAS[kv[0][0]][1], kv[0][0] == "contagem", str(kv[0])))
    minimo = None
    for r in (1, 2, 3):
        c = [(sum(PERGUNTAS[o[0][0]][1] for o in g), i, g) for i, g in enumerate(combinations(ops[:40], r)) if alvo_h <= set().union(*(o[1] for o in g))]
        if alvo_h and c:
            minimo = min(c, key=lambda x: x[:2])[2]
            break

    def texto(o):
        (k, z), quem = o
        t, custo = PERGUNTAS[k]
        fs = [] if z is None else list(z) if isinstance(z[0], tuple) else [z]
        t = t.format(de=volta(fs[0][0]), ate=volta(fs[0][1])) if k == "contagem" and len(fs) == 1 else "quantidade de números elegíveis na soma das faixas " + "; ".join(f"{volta(a)} a {volta(b)}" for a, b in fs) if k == "contagem" else t
        como = {"maior": f"se for {volta(A)}, a condição está satisfeita; se for maior, a hipótese cai", "menor": f"se for {volta(A)}, a condição está satisfeita; se for menor, a hipótese cai", "contagem": "zero satisfaz a condição; qualquer outro valor derruba", "ata": "mostra a busca que foi feita"}.get(k, "define qual referência vale")
        return {"pedir": t, "custo": custo, "como_ler": como, "decide": sorted(quem)}
    return {"coerente": True, "divulgado": regras.formatar(regra, alvo), "hipoteses": [{k: v for k, v in h.items() if k not in ("faixa", "extracao")} for h in hs], "minimo_decisivo": [texto(o) for o in minimo] if minimo else [],
            "outros_pedidos": [texto(o) for o in ops if not minimo or o not in minimo][:6], **({"nao_avaliadas": fora, "por_que": "faixa espalhada demais; veja em 'cenarios'"} if fora else {}), "ja_decidido": not alvo_h,
            "leitura": "Condição satisfeita quer dizer que a busca, aplicada, pararia no divulgado. Não diz que foi ela a aplicada, nem por que a faixa estava vazia. Hipótese refutada vale enquanto o dado informado valer.", "limite": mec.LIMITE}


# ---------- leituras de uma regra ambígua
def leituras(alternativas, bilhetes=None, publicado=None, amostra=2000, semente=1):
    """Compara interpretações do mesmo regulamento. Diz se a diferença entre elas muda o resultado, e com que frequência."""
    import random
    if not isinstance(alternativas, dict) or not 2 <= len(alternativas) <= 8:
        raise ErroMetodo("informe de 2 a 8 leituras: {nome: regra}")
    for x in alternativas.values():
        regras.validar_regra(x)

    def ref(g, bs):
        try:
            return regras.apurar(g, bs)["numero"]
        except regras.ErroRegra:
            return "sem resultado"
    r, dif, sem = random.Random(semente), 0, 0
    premios = max(d["premio"] for g in alternativas.values() for c in g["componentes"] for d in c["digitos"])
    for _ in range(amostra):
        bs = [f"{r.randrange(10 ** 5):06d}" for _ in range(premios)]
        v = [ref(g, bs) for g in alternativas.values()]
        dif += len(set(v)) > 1
        sem += "sem resultado" in v
    bus = {json.dumps(g.get("busca"), sort_keys=True) for g in alternativas.values()}
    s = {"divergem_em_bilhetes_sorteados": {"vezes": dif, "de": amostra, "ic95_exato": [round(x, 4) for x in clopper_pearson(dif, amostra)]}, "alguma_leitura_fica_sem_resultado": sem / amostra, "busca_diferente": len(bus) > 1}
    if bilhetes:
        v = {n: ref(g, bilhetes) for n, g in alternativas.items()}
        s["nesta_extracao"] = {"referencias": v, "a_ambiguidade_importa": len(set(v.values())) > 1 or len(bus) > 1}
        if publicado:
            alcanca = {}
            for n, g in alternativas.items():
                try:
                    b, a = regras.apurar(g, bilhetes)["valores"], regras.ler_numero(g, publicado)
                except regras.ErroRegra as e:
                    alcanca[n] = f"não se aplica: {e}"
                    continue
                c = {"examinados_antes": 0} if a == b else mec.condicoes(g, b, a, g["busca"]) if g.get("busca") else None
                alcanca[n] = "é a própria referência" if a == b else "a leitura não prevê busca" if c is None else f"exige {c['examinados_antes']} números sem elegível" if c["alcanca"] else "não chega ao divulgado"
            s["para_chegar_ao_divulgado"] = alcanca
    return {**s, "como_usar": "Mostre todas as leituras defensáveis. Se elas dão o mesmo resultado, a ambiguidade é de redação e não muda este sorteio. Se dão resultados diferentes, pergunte qual foi aplicada; não escolha a que favorece a sua hipótese."}


# ---------- fontes independentes
def _palavras(t):
    return re.findall(r"\w+", linguagem.plano(str(t)))


def _trechos(t, k=5):
    p = _palavras(t)
    return {hashlib.sha1(" ".join(p[i:i + k]).encode()).digest()[:8] for i in range(max(0, len(p) - k + 1))}


def _dominio(u):
    h = (urlsplit(u).hostname or "").lower().removeprefix("www.")
    p = h.split(".")
    n = 3 if len(p) > 2 and p[-2] in ("com", "gov", "org", "jus", "net", "edu", "leg", "mp") and len(p[-1]) == 2 else 2
    return ".".join(p[-n:])


def independencia(fontes, limiar=.3):
    """Agrupa fontes que parecem ter a mesma origem. O número de grupos é um teto, não a contagem de confirmações."""
    if not isinstance(fontes, list) or not 2 <= len(fontes) <= 60:
        raise ErroMetodo("informe de 2 a 60 fontes")
    fs = []
    for i, f in enumerate(fontes):
        if not isinstance(f, dict) or not f.get("nome") or set(f) - {"nome", "url", "texto", "data", "valor", "cita", "oficial"}:
            raise ErroMetodo("cada fonte tem nome e, se houver, url, texto, data, valor, cita [nomes] e oficial")
        fs.append({**f, "_t": _trechos(f.get("texto") or ""), "_d": _dominio(f["url"]) if f.get("url") else None, "_dt": ler_data(f["data"]) if f.get("data") else None})
    nomes = [f["nome"] for f in fs]
    if len(set(nomes)) != len(nomes):
        raise ErroMetodo("há fonte com nome repetido")
    pai = list(range(len(fs)))

    def raiz(i):
        while pai[i] != i:
            i = pai[i]
        return i
    ligs = []

    def liga(i, j, porque):
        ligs.append({"fontes": [nomes[i], nomes[j]], "porque": porque})
        pai[raiz(i)] = raiz(j)
    vals = [str(f["valor"]).strip() if f.get("valor") is not None else None for f in fs]
    conta = {v: vals.count(v) for v in vals if v}
    maioria = max(conta, key=conta.get) if conta else None
    for i, j in combinations(range(len(fs)), 2):
        a, b = fs[i], fs[j]
        if a["_d"] and a["_d"] == b["_d"]:
            liga(i, j, "mesmo site")
        if a["_t"] and b["_t"]:
            c = len(a["_t"] & b["_t"]) / min(len(a["_t"]), len(b["_t"]))
            if c >= limiar:
                liga(i, j, f"{c:.0%} do texto menor aparece no outro")
        if b["nome"] in (a.get("cita") or []) or a["nome"] in (b.get("cita") or []):
            liga(i, j, "uma cita a outra")
        elif set(a.get("cita") or []) & set(b.get("cita") or []):
            liga(i, j, "as duas citam a mesma origem")
        if not (a.get("oficial") or b.get("oficial")) and vals[i] and vals[i] == vals[j] and vals[i] != maioria and conta[vals[i]] < conta[maioria]:
            liga(i, j, "repetem o mesmo valor que difere das demais: erro copiado é sinal de origem comum")
    gs = {}
    for i in range(len(fs)):
        gs.setdefault(raiz(i), []).append(i)
    grupos = []
    for g in gs.values():
        d = [i for i in g if fs[i]["_dt"]]
        of = [i for i in g if fs[i].get("oficial") is True]
        grupos.append({"fontes": [nomes[i] for i in g], "origem_provavel": nomes[of[0]] if of else nomes[min(d, key=lambda i: fs[i]["_dt"])] if d and len(g) > 1 else None, "valores": sorted({vals[i] for i in g if vals[i]})})
    por = {v: sum(v in g["valores"] for g in grupos) for v in conta}
    return {"fontes": len(fs), "grupos": len(grupos), "detalhe": sorted(grupos, key=lambda g: -len(g["fontes"])), "ligacoes": ligs[:60], "apoio_por_valor": {v: {"fontes": conta[v], "grupos": por[v]} for v in conta},
            "tem_oficial": any(f.get("oficial") is True for f in fs), "leitura": "Conte grupos, não páginas. Grupos separados ainda podem ter origem comum que não aparece aqui: agência de notícias, assessoria, o próprio site oficial. Uma fonte primária vale mais que muitas cópias."}


# ---------- várias promoções ao longo do tempo
SELECAO = ("todas", "sorteadas", "suspeita")


def longitudinal(itens, selecao):
    """Compara promoções já examinadas: o que mudou no mecanismo e o que se repete, com as regulares na conta."""
    if selecao not in SELECAO:
        raise ErroMetodo(f"selecao deve ser uma de {SELECAO}: diga como as promoções foram escolhidas")
    if not isinstance(itens, list) or not 2 <= len(itens) <= 500:
        raise ErroMetodo("informe de 2 a 500 promoções")
    xs = []
    for x in itens:
        if not isinstance(x, dict) or not x.get("promocao") or not x.get("data") or not isinstance(x.get("achados"), list) or set(x) - {"promocao", "data", "regra", "achados", "fonte", "promotora"}:
            raise ErroMetodo("cada promoção tem promocao, data, achados (lista de tipos; vazia se nada foi achado) e, se houver, regra, fonte e promotora")
        xs.append({**x, "_d": ler_data(x["data"]), "achados": sorted(set(map(str, x["achados"])))})
    xs.sort(key=lambda x: x["_d"])

    def forma(g):
        cs = [f"{len(c['digitos'])} algarismo(s), faixa {c['faixa'][0]} a {c['faixa'][1]}, ajuste {c.get('ajuste', 'nenhum')}" for c in g["componentes"]]
        fonte = [[(d["premio"], d["posicao"]) for d in c["digitos"]] for c in g["componentes"]]
        b = g.get("busca")
        return {"partes": cs, "algarismos": fonte, "busca": {k: b[k] for k in sorted(b) if k in ("sentido", "primeiro", "circular")} if b else None, "desclassificado": bool(g.get("busca_desclassificado"))}
    com = [x for x in xs if x.get("regra")]
    for x in com:
        regras.validar_regra(x["regra"])
    mud = []
    for a, b in zip(com, com[1:]):
        p, q = forma(a["regra"]), forma(b["regra"])
        d = [k for k in p if p[k] != q[k]]
        mud.append({"de": a["promocao"], "para": b["promocao"], "mudou": {k: [p[k], q[k]] for k in d}} if d else {"de": a["promocao"], "para": b["promocao"], "mudou": None})
    n, tipos = len(xs), {}
    for x in xs:
        for t in x["achados"]:
            tipos.setdefault(t, []).append(x["promocao"])
    rec = {t: {"promocoes": v, "vezes": len(v), "de": n, **({"ic95_exato": [round(z, 3) for z in clopper_pearson(len(v), n)]} if selecao != "suspeita" else {})} for t, v in sorted(tipos.items(), key=lambda kv: -len(kv[1]))}
    return {"promocoes": n, "sem_achado": sum(not x["achados"] for x in xs), "selecao": selecao, "mudancas_de_mecanismo": mud, "recorrencia": rec,
            **({"taxa": None, "por_que_sem_taxa": "as promoções foram escolhidas por suspeita: a proporção mede a escolha, não a empresa"} if selecao == "suspeita" else {}),
            "leitura": "Repetição não mostra causa nem intenção: o mesmo fornecedor de sistema, o mesmo modelo de regulamento ou o mesmo auditor produzem achados iguais. Para comparar empresas, use o mesmo período, a mesma modalidade e o mesmo cuidado de exame.",
            "antes_de_concluir": ["examine também promoções que parecem regulares", "peça a outra pessoa que classifique sem saber a empresa", "veja se o regulamento copiado explica a repetição"]}


# ---------- força da frase
FORCA = (("certeza", 4, r"\b((?<!\ba )(?<!\buma )(?<!\bde )(?<!\bda )(?<!\bcomo )(?<!\bpor )prova|prova(m|do|mos)|comprov\w+|demonstr\w+|com certeza|certamente|sem duvida|inequivoc\w+|incontest\w+|obviamente|claramente|definitiv\w+|proves?|proven|undoubtedly|certainly|clearly)\b"),
         ("impossibilidade", 4, r"\b(impossivel|jamais|nunca poderia|nao ha como|de jeito nenhum|impossible)\b"), ("violação", 6, r"\b(violou|descumpriu|infringiu|desrespeitou|irregular(es|mente)?|em desacordo com|violated|breached)\b"),
         ("erro atribuído", 4, r"\b(errou|erraram|o erro d[ao]|falha d[ao] (empresa|promotora|loja)|resultado errado|numero errado|wrong (number|result))\b"), ("generalização", 8, r"\b(sempre|todas as (promocoes|empresas)|nunca|padrao de conduta|de proposito|sistematic\w+|always|every promotion)\b"))
_SUAVE = re.compile(r"\b(se|caso|supondo|sob a hipotese|hipotese|pode|podem|poderia|parece|sugere|indicio|talvez|possivel|a esclarecer|nao|nem|sem|if|may|might|could|would|not)\b")
TROCAS = {"certeza": "“o cálculo mostra que…”, com a conta ao lado", "impossibilidade": "“só seria possível se…”, com a condição", "violação": "“difere do item X”, e peça a verificação", "erro atribuído": "“o número difere do calculado”", "generalização": "diga quantas foram examinadas e como foram escolhidas"}


def calibrar(texto, ordem):
    """Frases mais fortes do que o nível das evidências sustenta, e chance dita sem hipótese."""
    fora = []
    for f in re.split(r"(?<=[.!?;])\s+|\n+", str(texto)):
        p = linguagem.plano(f)
        for tipo, minimo, reg in FORCA:
            m = re.search(reg, p)
            if m and ordem < minimo and not _SUAVE.search(p[:m.start()]):
                fora.append({"frase": f.strip()[:240], "termo": m[0], "tipo": tipo, "troque_por": TROCAS[tipo]})
                break
        if re.search(r"\d\s?%|\b(probabilidade|chance|odds|probability)\b", p) and re.search(r"\b(chance|probabilidade|odds|probability)\b", p) and not re.search(r"\b(se|caso|supondo|hipotese|assumindo|dado que|sob|if|assuming|given|nao e|not)\b", p):
            fora.append({"frase": f.strip()[:240], "termo": "chance sem hipótese", "tipo": "probabilidade", "troque_por": "diga a hipótese junto do número: “se os números foram entregues em sequência, …”"})
    return {"frases_fortes_demais": fora, "nota": "Procura palavras conhecidas. O contrário também existe: resultado bem documentado merece frase direta."}


# ---------- resposta de autoridade ou da empresa
SITUACAO = ("respondido", "parcial", "negado", "sem_resposta", "outro_assunto")


def acompanhar(pedidos, resposta, canal=None, protocolado_em=None, hoje=None):
    """Põe cada pedido ao lado do que foi respondido e diz o próximo passo. A leitura da resposta é da pessoa ou do agente."""
    if not isinstance(pedidos, list) or not pedidos or not isinstance(resposta, list):
        raise ErroMetodo("pedidos: [{id, texto, decide}]; resposta: [{id, situacao, trecho}]")
    ids = [str(p.get("id")) for p in pedidos if isinstance(p, dict) and p.get("id") and p.get("texto")]
    if len(ids) != len(pedidos) or len(set(ids)) != len(ids):
        raise ErroMetodo("cada pedido precisa de id próprio e texto")
    r = {}
    for x in resposta:
        if not isinstance(x, dict) or str(x.get("id")) not in ids or x.get("situacao") not in SITUACAO or str(x["id"]) in r:
            raise ErroMetodo(f"cada resposta precisa do id de um pedido, uma vez só, e situacao: {SITUACAO}")
        if x["situacao"] in ("respondido", "parcial", "negado") and not str(x.get("trecho") or "").strip():
            raise ErroMetodo("copie o trecho da resposta que sustenta a situação")
        r[str(x["id"])] = x
    linhas = [{"id": str(p["id"]), "pedido": p["texto"], "situacao": r.get(str(p["id"]), {}).get("situacao", "sem_resposta"), "trecho": r.get(str(p["id"]), {}).get("trecho"), **({"decide": p["decide"]} if p.get("decide") else {})} for p in pedidos]
    ab = [x for x in linhas if x["situacao"] != "respondido"]
    passo = []
    if any(x["situacao"] == "respondido" and x.get("decide") for x in linhas):
        passo.append("atualize o cálculo com o que foi respondido ('evidencia-minima' com 'sabido'); pode bastar")
    if any(x["situacao"] in ("parcial", "outro_assunto", "sem_resposta") for x in linhas):
        passo.append("repita só os pedidos em aberto, na mesma ordem e com o mesmo número de protocolo")
    if any(x["situacao"] == "negado" for x in linhas):
        passo.append("na negativa, peça o fundamento e se cabe recurso; confira o prazo na própria resposta")
    s = {"itens": linhas, "respondidos": len(linhas) - len(ab), "em_aberto": [x["id"] for x in ab], "proximo_passo": passo or ["nada em aberto: reveja a conclusão à luz da resposta, inclusive se ela contraria a sua hipótese"],
         "leitura": "“Processo homologado” ou “nada consta” responde sobre o ato administrativo, não sobre a conta. Resposta que explica a diferença encerra o caso; registre-a com o mesmo destaque da dúvida."}
    if canal and protocolado_em:
        from .juridico import prazos
        z = prazos(canal, protocolado_em)
        s["prazo"] = z
        if z.get("resposta_ate") and hoje:
            s["prazo_vencido"] = str(hoje) > z["resposta_ate"]
    return s


# ---------- novidade
CONCLUSOES = ("regular", "divergente", "ambiguo", "sem_dados", "refutado")
RECONHECE = {"inedito": "Descoberta inédita neste registro", "reproducao_independente": "Reprodução independente", "refutacao_fundamentada": "Refutação fundamentada", "refinamento": "Novo aspecto de algo conhecido"}


def _chave(x):
    return re.sub(r"\W+", "", unicodedata.normalize("NFKD", str(x)).lower())


def novidade(achado, conhecidos):
    """Compara um achado com um registro. Vale o mesmo achar regularidade, divergência ou refutação; suspeita sem conta não vale nada."""
    campos = {"promocao", "ponto", "conclusao", "autor", "metodo", "viu_conclusoes_anteriores", "evidencia", "data"}

    def ver(a):
        if not isinstance(a, dict) or set(a) - campos or any(not a.get(k) for k in ("promocao", "ponto", "conclusao", "autor", "evidencia")) or not isinstance(a.get("viu_conclusoes_anteriores"), bool):
            raise ErroMetodo(f"achado tem promocao, ponto (o que foi examinado), conclusao, autor, evidencia, viu_conclusoes_anteriores (true ou false) e, se houver, metodo e data")
        if a["conclusao"] not in CONCLUSOES:
            raise ErroMetodo(f"conclusao deve ser uma de {CONCLUSOES}")
        return a
    a, cs = ver(achado), [ver(c) for c in conhecidos or []]
    b = linguagem.bloqueios({k: v for k, v in a.items() if k not in ("viu_conclusoes_anteriores", "autor")})
    if b:
        return {"tipo": None, "reconhecimento": None, "bloqueios": b, "porque": "achado que acusa ou expõe alguém não é registrado"}
    mesma = [c for c in cs if _chave(c["promocao"]) == _chave(a["promocao"])]
    ponto = [c for c in mesma if _chave(c["ponto"]) == _chave(a["ponto"])]
    iguais = [c for c in ponto if c["conclusao"] == a["conclusao"]]
    if any(_chave(c["autor"]) == _chave(a["autor"]) for c in iguais):
        t, p = "repetido", "a mesma pessoa já registrou esta conclusão"
    elif iguais and a["viu_conclusoes_anteriores"]:
        t, p = "confirmacao_nao_cega", "chegou ao mesmo resultado, mas já o conhecia; ajuda, sem contar como independente"
    elif iguais:
        t, p = "reproducao_independente", "chegou ao mesmo resultado sem conhecê-lo"
    elif ponto and all(_chave(c["autor"]) == _chave(a["autor"]) for c in ponto):
        t, p = "revisao_propria", "a mesma pessoa mudou de conclusão; guarde as duas, com o motivo"
    elif ponto:
        t, p = "refutacao_fundamentada", "chegou a outro resultado sobre o mesmo ponto, com evidência; as duas conclusões ficam em aberto até alguém conferir"
    elif mesma:
        t, p = "refinamento", "a promoção é conhecida; o ponto examinado, não"
    else:
        t, p = "inedito", "nada igual neste registro"
    return {"tipo": t, "reconhecimento": RECONHECE.get(t), "porque": p, "comparado_com": len(cs), "relacionados": [{k: c[k] for k in ("ponto", "conclusao", "autor")} for c in (ponto or mesma)[:10]],
            "nota": "Inédito quer dizer: não está neste registro. Pode existir em outro lugar. O reconhecimento não diz que o achado está certo."}


# ---------- pacote cego
def vazamentos(textos_por_nome, proibidos):
    """Onde aparece algo que quem investiga às cegas não pode ver. Compara sem acento, espaço ou pontuação."""
    alvo = [(i, k) for i, k in enumerate((_chave(p) for p in proibidos), 1) if len(k) >= 3]
    if not alvo:
        raise ErroMetodo("informe os termos que não podem aparecer, com 3 caracteres ou mais")
    r = []
    for n, t in textos_por_nome.items():
        for v in linguagem.abrir(t):
            c = _chave(v)
            r += [{"arquivo": n, "termo_da_lista": i} for i, k in alvo if k in c]
    return [dict(x) for x in sorted({tuple(d.items()) for d in r})]


# ---------- versões arquivadas
def capturas(corpo):
    """Lê o índice do Internet Archive (formato CDX em JSON) e separa as versões pelo conteúdo."""
    try:
        d = json.loads(corpo)
        cab, linhas = d[0], d[1:]
        ls = [dict(zip(cab, x)) for x in linhas]
        ok = sorted((x["timestamp"], x["original"], x["digest"]) for x in ls if str(x.get("statuscode", "200")) in ("200", "-"))
    except (ValueError, IndexError, KeyError, TypeError) as e:
        raise ErroMetodo("não reconheci o índice; esperado: lista JSON com timestamp, original, statuscode e digest") from e
    vs, ant = [], None
    f = lambda t: f"{t[:4]}-{t[4:6]}-{t[6:8]}"
    for t, o, g in ok:
        if not re.fullmatch(r"\d{14}", t):
            raise ErroMetodo("data de captura em formato inesperado")
        if g != ant:
            vs.append({"desde": f(t), "ate": f(t), "digest": g, "ver": f"https://web.archive.org/web/{t}id_/{o}", "capturas": 0})
        vs[-1]["ate"], vs[-1]["capturas"], ant = f(t), vs[-1]["capturas"] + 1, g
    return {"versoes": vs[:200], "total_de_capturas": len(ok), "leitura": "Mudou o conteúdo entre 'ate' de uma versão e 'desde' da seguinte. Mudança pode ser só de layout: baixe as duas e use 'comparar-regulamentos'. Não haver captura não quer dizer que a página não existia."}


# ---------- melhor defesa da regularidade
def _enganos(regra, bs):
    """Deslizes comuns de quem transcreve: um algarismo, dois prêmios trocados, zeros à esquerda perdidos, posição contada do outro lado."""
    for i, b in enumerate(bs):
        for j in range(len(b)):
            for d in "0123456789":
                if d != b[j]:
                    yield f"{i + 1}º prêmio: {b} seria {b[:j] + d + b[j + 1:]}", regra, bs[:i] + [b[:j] + d + b[j + 1:]] + bs[i + 1:]
    for i, j in combinations(range(len(bs)), 2):
        t = list(bs)
        t[i], t[j] = t[j], t[i]
        yield f"{i + 1}º e {j + 1}º prêmios em ordem trocada", regra, t
    yield "prêmios lidos na ordem inversa", regra, bs[::-1]
    for k in (1, -1):
        cs = [{**c, "digitos": [{**d, "posicao": d["posicao"] + k} for d in c["digitos"]]} for c in regra["componentes"]]
        if all(1 <= d["posicao"] <= min(map(len, bs)) for c in cs for d in c["digitos"]):
            yield f"algarismos lidos uma posição {'antes' if k > 0 else 'depois'}", {**regra, "componentes": cs}, bs


def defesa(regra, bilhetes, publicado, sabido=None):
    """A melhor explicação regular ainda de pé, o que a sustentaria e o que a derrubaria. Inclui erro de quem audita."""
    m = evidencia_minima(regra, bilhetes, publicado, sabido)
    if not m["coerente"]:
        return m
    ext = bilhetes if isinstance(bilhetes, dict) else {"extração informada": bilhetes}
    alvo, pub = regras.ler_numero(regra, publicado), m["divulgado"]
    achou, alcance = [], set()
    for nome, bs in ext.items():
        bs = [str(b) for b in bs]
        for rot, g, t in _enganos(regra, bs):
            try:
                v = regras.apurar(g, t)["valores"]
            except regras.ErroRegra:
                continue
            alcance.add(regras.indice(regra, v))
            if v == alvo:
                achou.append(f"{rot} ({nome})")
    acaso = len(alcance) / regras.tamanho_universo(regra)
    achou = achou[:20]
    ok = [h for h in m["hipoteses"] if h.get("declarada", True) and h["estado"] != "refutada"]
    ok.sort(key=lambda h: h["estado"] != "condição satisfeita")
    igual = [h for h in ok if h["hipotese"].startswith("o divulgado é a referência")]
    melhor = (igual or ok or [None])[0]
    s = {"divulgado": pub, "melhor_explicacao_regular": melhor and melhor["hipotese"], "estado": melhor and melhor["estado"],
         "engano_de_transcricao_que_explicaria": achou, "chance_de_um_engano_servir_por_acaso": acaso,
         "derrubariam": m["minimo_decisivo"], "tambem_procure": ["aditamento ou errata que mude data, série ou regra", "ata com desclassificação ou número não distribuído", "outra promoção da mesma empresa com número parecido, confundida na divulgação"],
         "hipoteses_regulares_que_ja_cairam": [h["hipotese"] for h in m["hipoteses"] if h.get("declarada", True) and h["estado"] == "refutada"]}
    s["leitura"] = ("Existe explicação regular compatível com o que se sabe. Apresente-a junto com a dúvida." if melhor else "Nenhuma explicação regular prevista na regra declarada sobrevive aos dados informados. Antes de afirmar divergência, confira a transcrição, a regra e o aditamento.") + (" Um engano de transcrição também explicaria: refaça a leitura dos bilhetes na fonte oficial." if achou else "")
    return s
