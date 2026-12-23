"""Cupons, descontos e preços: contas exatas em centavos e regras declaradas com fonte.

Não acessa lojas, não testa códigos, não compra. A busca de cupons é feita pela pessoa ou pelo agente
em páginas públicas; aqui ficam o registro, a conferência e o cálculo.
"""
import json
import re
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from itertools import combinations, permutations
from statistics import median

from .radar import chave_texto
from .tempo import ler_data

TIPOS = ("percentual", "valor", "frete_gratis")
CAMPOS = {"codigo", "empresa", "tipo", "valor", "teto", "minimo", "acumula_com", "inicio", "fim", "fonte", "conferido_em", "condicoes", "publico", "categoria"}
MAX_CUPONS = 6
LIMITES = ("Não testa códigos na loja, não tenta adivinhar códigos, não contorna restrições e não compra. "
           "Falha técnica de site vai para o canal da empresa, em particular.")


class ErroOferta(ValueError):
    pass


def centavos(v):
    if isinstance(v, bool) or v is None:
        raise ErroOferta("valor em reais inválido")
    t = str(v).strip().replace("R$", "").strip()
    if "," in t:
        t = t.replace(".", "").replace(",", ".")
    elif isinstance(v, str) and re.fullmatch(r"[1-9]\d{0,2}(\.\d{3})+", t):
        t = t.replace(".", "")  # 1.000 é mil reais
    try:
        d = Decimal(t)
    except InvalidOperation as e:
        raise ErroOferta(f"valor em reais inválido: {v!r}") from e
    if not d.is_finite() or not 0 <= d <= 10 ** 9 or d != d.quantize(Decimal("0.01")):
        raise ErroOferta(f"valor em reais inválido: {v!r}")
    return int(d * 100)


def reais(c):
    s = f"{abs(c) // 100:,}".replace(",", ".")
    return f"{'-' if c < 0 else ''}R$ {s},{abs(c) % 100:02d}"


def validar(o):
    """Normaliza um cupom declarado. Condição desconhecida fica como desconhecida; não vira permissão."""
    if not isinstance(o, dict) or set(o) - CAMPOS:
        raise ErroOferta(f"cupom com campos não previstos; use {sorted(CAMPOS)}")
    if not str(o.get("codigo") or "").strip() or not str(o.get("empresa") or "").strip():
        raise ErroOferta("informe código (ou 'automático') e empresa")
    if o.get("tipo") not in TIPOS:
        raise ErroOferta(f"tipo deve ser um de {list(TIPOS)}")
    if not str(o.get("fonte") or "").startswith("https://"):
        raise ErroOferta("informe a página pública (https) onde o cupom foi divulgado")
    if o.get("publico") is False:
        raise ErroOferta("código pessoal ou restrito não é registrado aqui")
    r = {"codigo": str(o["codigo"]).strip()[:40], "empresa": str(o["empresa"]).strip()[:120], "tipo": o["tipo"], "fonte": o["fonte"],
         "condicoes": str(o.get("condicoes") or "")[:1000], "categoria": o.get("categoria")}
    if o["tipo"] == "percentual":
        try:
            p = Decimal(str(o.get("valor")).replace(",", ".").rstrip("% "))
        except InvalidOperation as e:
            raise ErroOferta("percentual inválido") from e
        if not p.is_finite() or not 0 < p <= 100:
            raise ErroOferta("percentual deve estar entre 0 e 100")
        r["valor"] = str(p)
    elif o["tipo"] == "valor":
        r["valor"] = centavos(o.get("valor"))
    r["teto"] = centavos(o["teto"]) if o.get("teto") is not None else None
    r["minimo"] = centavos(o["minimo"]) if o.get("minimo") is not None else None
    a = o.get("acumula_com")
    if a is not None and a != "nenhum" and a != "todos" and not (isinstance(a, list) and all(isinstance(x, str) for x in a)):
        raise ErroOferta("acumula_com deve ser 'nenhum', 'todos', uma lista de códigos ou ficar vazio se não souber")
    r["acumula_com"] = a
    for k in ("inicio", "fim", "conferido_em"):
        r[k] = ler_data(o[k]).isoformat() if o.get(k) else None
    return r


def problemas(c, carrinho=None, hoje=None):
    """Motivos para não valer e pontos que só a loja confirma."""
    nao, conferir = [], []
    if hoje:
        if c["inicio"] and ler_data(c["inicio"]) > hoje:
            nao.append(f"começa em {c['inicio']}")
        if c["fim"] and ler_data(c["fim"]) < hoje:
            nao.append(f"venceu em {c['fim']}")
        if not c["fim"]:
            conferir.append("validade não informada")
        if not c["conferido_em"] or (hoje - ler_data(c["conferido_em"])).days > 7:
            conferir.append("fonte não conferida nos últimos 7 dias")
    if carrinho is not None and c["minimo"] and carrinho < c["minimo"]:
        nao.append(f"pedido mínimo de {reais(c['minimo'])}")
    if c["acumula_com"] is None:
        conferir.append("não se sabe se acumula com outros")
    if c["condicoes"]:
        conferir.append(f"condições: {c['condicoes']}")
    return nao, conferir


def desconto(c, subtotal, frete):
    if c["tipo"] == "frete_gratis":
        d = frete
    elif c["tipo"] == "percentual":
        d = int((Decimal(subtotal) * Decimal(c["valor"]) / 100).quantize(Decimal(1), ROUND_HALF_UP))
        d = min(d, subtotal)
    else:
        d = min(c["valor"], subtotal)
    return min(d, c["teto"]) if c["teto"] is not None else d


def _aceita(a, b):
    v = a["acumula_com"]
    return None if v is None else v == "todos" or (isinstance(v, list) and b["codigo"].upper() in [x.upper() for x in v])


def combinavel(cs):
    """True, False ou None (não dá para saber). Exige que os dois lados permitam."""
    r = [_aceita(a, b) for a in cs for b in cs if a is not b]
    return False if False in r else None if None in r else True


def aplicar(cs, subtotal, frete):
    s, f, passos = subtotal, frete, []
    for c in cs:
        d = desconto(c, s, f)
        if c["tipo"] == "frete_gratis":
            f -= d
        else:
            s -= d
        passos.append({"cupom": c["codigo"], "desconto": reais(d), "parcial": reais(s + f)})
    return s + f, passos


def _minimos_resistem(cs, subtotal, frete):
    s = subtotal
    for c in cs:
        if c["minimo"] and s < c["minimo"]:
            return False
        if c["tipo"] != "frete_gratis":
            s -= desconto(c, s, frete)
    return True


def otimizar(cupons, subtotal, frete=0, hoje=None):
    if len(cupons) > MAX_CUPONS:
        raise ErroOferta(f"informe até {MAX_CUPONS} cupons públicos por vez")
    cs = [validar(c) for c in cupons]
    if len({c["codigo"].upper() for c in cs}) != len(cs):
        raise ErroOferta("há código repetido")
    if len({chave_texto(c["empresa"]) for c in cs}) > 1:
        raise ErroOferta("os cupons são de empresas diferentes")
    s, f = centavos(subtotal), centavos(frete)
    fora = {c["codigo"]: n for c in cs if (n := problemas(c, s, hoje)[0])}
    bons = [c for c in cs if c["codigo"] not in fora]
    ops, duvida = [], []
    for k in range(1, len(bons) + 1):
        for grupo in combinations(bons, k):
            pode = True if k == 1 else combinavel(grupo)
            if pode is False:
                continue
            totais = [(aplicar(o, s, f), o) for o in permutations(grupo)]
            (melhor, passos), _ = min(totais, key=lambda x: x[0][0])
            pior = max(t[0][0] for t in totais)
            if k > 1 and not all(_minimos_resistem(o, s, f) for _, o in totais):
                pode = None  # numa das ordens, o pedido cai abaixo do mínimo de um cupom
            item = {"cupons": [c["codigo"] for c in grupo], "total": reais(melhor), "economia": reais(s + f - melhor), "passos": passos, "_t": pior}
            if pior != melhor:
                item["depende_da_ordem"] = f"de {reais(melhor)} a {reais(pior)}, conforme a ordem que a loja aplica"
            if any(c["minimo"] for c in grupo) and k > 1:
                item["conferir_minimo"] = "veja se o pedido mínimo vale antes ou depois dos outros descontos"
            (ops if pode else duvida).append(item)
    ops.sort(key=lambda x: (x["_t"], len(x["cupons"])))
    duvida.sort(key=lambda x: x["_t"])
    piso = ops[0]["_t"] if ops else s + f
    duvida = [x for x in duvida if x["_t"] < piso]
    for x in ops + duvida:
        x.pop("_t")
    return {"sem_cupom": reais(s + f), "melhor": ops[0] if ops else None, "outras": ops[1:4], "perguntar_a_loja": duvida[:3], "nao_valem": fora,
            "conferir": {c["codigo"]: p for c in bons if (p := problemas(c, s, hoje)[1])}, "limites": LIMITES,
            "criterio": "Escolhe o menor total garantido, contando a pior ordem de aplicação. Combinação sem permissão declarada fica só como pergunta."}


def auditar_preco(historico, preco_atual, preco_anterior, inicio, janela=90):
    """Compara o preço 'de' anunciado com o que foi praticado antes da oferta."""
    if not 14 <= janela <= 365:
        raise ErroOferta("use janela de 14 a 365 dias")
    ini, atual, de = ler_data(inicio), centavos(preco_atual), centavos(preco_anterior)
    if de == 0 or atual > de:
        raise ErroOferta("o preço anterior deve ser maior que zero e não menor que o atual")
    pts = []
    for h in historico:
        if not isinstance(h, dict) or not h.get("fonte"):
            raise ErroOferta("cada preço do histórico precisa de data, preco e fonte")
        d = ler_data(h.get("data"))
        if ini - timedelta(days=janela) <= d < ini:
            pts.append((d, centavos(h.get("preco"))))
    pts.sort()
    dias = {d for d, _ in pts}
    r = {"desconto_anunciado": f"{(de - atual) * 100 / de:.1f}%", "observacoes": len(pts), "dias_observados": len(dias), "janela_dias": janela,
         "aviso": "Preço muda por região, vendedor, estoque e meio de pagamento. Compare o mesmo produto, na mesma loja e condição."}
    if len(dias) < 5 or (max(dias) - min(dias)).days < 14:
        return {**r, "conclusao": "dados_insuficientes", "motivo": "são precisos ao menos 5 dias de preço, espalhados por 14 dias, antes da oferta"}
    vs = [v for _, v in pts]
    med, menor = int(median(vs)), min(vs)
    perto = [v for d, v in pts if d >= ini - timedelta(days=14)]
    longe = [v for d, v in pts if d < ini - timedelta(days=14)]
    subiu = bool(perto and longe and median(perto) > median(longe) * 1.05)
    praticado = sum(v >= de * .98 for v in vs) / len(vs)
    r |= {"preco_mediano_antes": reais(med), "menor_preco_antes": reais(menor), "desconto_sobre_a_mediana": f"{(med - atual) * 100 / med:.1f}%" if med else None,
          "vezes_no_preco_anterior": f"{praticado:.0%}", "subiu_antes_da_oferta": subiu}
    if atual >= med:
        c, m = "sem_vantagem_observada", "o preço da oferta não é menor que o mediano dos dias anteriores"
    elif praticado < .1:
        c, m = "preco_anterior_nao_observado", "o preço 'de' quase não aparece no histórico coletado"
    elif subiu:
        c, m = "alta_antes_da_oferta", "o preço subiu nas duas semanas anteriores; ainda assim há desconto sobre a mediana"
    elif (de - atual) / de - (med - atual) / med > .1:
        c, m = "desconto_menor_que_o_anunciado", "sobre o preço mediano, o desconto é bem menor que o anunciado"
    else:
        c, m = "desconto_compativel", "o histórico coletado sustenta o desconto"
    return {**r, "conclusao": c, "motivo": m, "criterios": "mediana da janela; preço 'de' visto em menos de 10% das observações; alta de mais de 5% nos 14 dias anteriores; desconto real mais de 10 pontos abaixo do anunciado",
            "nao_significa": "Não demonstra intenção nem infração. Guarde as capturas e pergunte à loja como o preço 'de' foi calculado."}


def auditar_checkout(anunciado, itens, total, frete=0, taxas=None, cupons=(), informados=(), hoje=None):
    """Refaz o carrinho e aponta o que não fecha."""
    if not isinstance(itens, list) or not itens:
        raise ErroOferta("informe os itens: nome, preco e quantidade")
    s = 0
    for i in itens:
        q = i.get("quantidade", 1) if isinstance(i, dict) else 0
        if isinstance(q, bool) or not isinstance(q, int) or not 1 <= q <= 10000:
            raise ErroOferta("quantidade inválida")
        s += centavos(i.get("preco")) * q
    f, tx = centavos(frete), {str(k): centavos(v) for k, v in (taxas or {}).items()}
    cs = [validar(c) for c in cupons]
    possiveis = sorted({aplicar(o, s, f)[0] + sum(tx.values()) for o in permutations(cs)}) if len(cs) <= MAX_CUPONS else []
    if not possiveis:
        raise ErroOferta(f"informe até {MAX_CUPONS} cupons")
    t, a = centavos(total), centavos(anunciado)
    confere = t in possiveis
    dif = 0 if confere else min((t - p for p in possiveis), key=abs)
    irregulares = [f"{c['codigo']}: {x}" for c in cs for x in problemas(c, s, hoje)[0]]
    if len(cs) > 1 and combinavel(cs) is False:
        irregulares.append("as regras não permitem usar esses cupons juntos")
    ocultas = [k for k in tx if chave_texto(k) not in {chave_texto(x) for x in informados}]
    r = {"calculado": [reais(p) for p in possiveis], "cobrado": reais(t), "confere": confere and not irregulares, "conta_fecha": confere, "cupons_que_nao_deveriam_valer": irregulares, "diferenca": reais(dif), "acima_do_anunciado": reais(t - a),
         "composicao": {"itens": reais(s), "frete": reais(f), "taxas": {k: reais(v) for k, v in tx.items()}}, "taxas_nao_informadas_no_anuncio": ocultas}
    if hoje is None and any(c["inicio"] or c["fim"] for c in cs):
        r["conferir"] = "informe a data da compra para conferir a validade dos cupons"
    r["explicacoes_a_testar"] = [] if confere and not irregulares else ["arredondamento por item", "preço por forma de pagamento", "cupom com teto ou mínimo não registrado", "item, tamanho ou endereço diferente do anúncio"]
    r["aviso"] = "Guarde a tela do anúncio e a do carrinho, com data. Diferença pode ter explicação nas condições da oferta."
    return r


def falhas(cupons, subtotal=None):
    """Incoerências lógicas nas regras declaradas. Serve para avisar a loja, não para explorar."""
    cs, r = [validar(c) for c in cupons], []
    if len(cs) > 50:
        raise ErroOferta("informe até 50 ofertas")
    for c in cs:
        if c["inicio"] and c["fim"] and c["inicio"] > c["fim"]:
            r.append({"cupons": [c["codigo"]], "achado": "termina antes de começar"})
        if c["tipo"] == "valor" and not c["minimo"]:
            r.append({"cupons": [c["codigo"]], "achado": "desconto fixo sem pedido mínimo declarado"})
        if c["tipo"] == "valor" and c["minimo"] and c["valor"] >= c["minimo"]:
            r.append({"cupons": [c["codigo"]], "achado": "o desconto cobre todo o pedido mínimo"})
        if c["tipo"] == "percentual" and c["teto"] == 0:
            r.append({"cupons": [c["codigo"]], "achado": "o teto é zero: o cupom não desconta nada"})
        elif c["tipo"] == "percentual" and c["teto"] and c["minimo"] and Decimal(c["minimo"]) * Decimal(c["valor"]) / 100 > c["teto"]:
            r.append({"cupons": [c["codigo"]], "achado": "o percentual anunciado nunca é alcançado: o teto limita já no pedido mínimo"})
    for a, b in combinations(cs, 2):
        x, y = _aceita(a, b), _aceita(b, a)
        par = [a["codigo"], b["codigo"]]
        if a["codigo"].upper() == b["codigo"].upper():
            r.append({"cupons": par, "achado": "mesmo código com regras diferentes" if a != b else "código repetido"})
        elif None not in (x, y) and x != y:
            r.append({"cupons": par, "achado": "um diz que acumula, o outro diz que não"})
        elif x and y and subtotal is not None:
            t = {aplicar(o, centavos(subtotal), 0)[0] for o in permutations((a, b))}
            if len(t) > 1:
                r.append({"cupons": par, "achado": f"o total muda com a ordem: {' ou '.join(map(reais, sorted(t)))}"})
    return {"achados": r, "examinados": len(cs), "limites": LIMITES, "encaminhar": "Avise a empresa em particular. Se já causou prejuízo a consumidores, veja 'canais-oficiais'."}


def deduzir_regra(observacoes):
    """Procura, numa família pequena e declarada, regras que expliquem pares (original, final)."""
    ps = [(centavos(o.get("original")), centavos(o.get("final"))) for o in observacoes if isinstance(o, dict)]
    ps = sorted(set(ps))
    if len(ps) < 3 or any(f > o or o == 0 for o, f in ps):
        return {"candidatas": [], "motivo": "são precisas ao menos 3 observações diferentes, com preço final não maior que o original"}
    cand, testadas = [], 0
    ds = [o - f for o, f in ps]
    if len(set(ds)) == 1:
        cand.append(f"valor fixo de {reais(ds[0])}")
    testadas += 1
    pct = lambda o, p: int((Decimal(o) * p / 100).quantize(Decimal(1), ROUND_HALF_UP))
    teto = max(ds)
    for i in range(1, 201):
        p = Decimal(i) / 2
        testadas += 2
        n = f"{p.normalize():f}%".replace(".", ",")
        if all(pct(o, p) == d for (o, _), d in zip(ps, ds)):
            cand.append(n)
        elif ds.count(teto) >= 2 and any(d < teto for d in ds) and all(min(pct(o, p), teto) == d for (o, _), d in zip(ps, ds)):
            cand.append(f"{n} com teto de {reais(teto)}")
    return {"candidatas": cand, "regras_testadas": testadas, "observacoes": len(ps), "aviso": "Ajustar-se aos exemplos não prova que é a regra da loja. Confira com uma observação que não entrou no ajuste."}


def comparar(ofertas):
    if not isinstance(ofertas, list) or not 2 <= len(ofertas) <= 50:
        raise ErroOferta("informe de 2 a 50 ofertas")
    r = []
    for o in ofertas:
        if not isinstance(o, dict) or not o.get("nome") or not o.get("fonte"):
            raise ErroOferta("cada oferta precisa de nome, preco e fonte")
        t = centavos(o.get("preco")) + centavos(o.get("frete", 0)) + centavos(o.get("taxas", 0))
        try:
            q = Decimal(str(o.get("quantidade", 1)))
        except InvalidOperation as e:
            raise ErroOferta("quantidade inválida") from e
        if not q.is_finite() or q <= 0:
            raise ErroOferta("quantidade inválida")
        r.append((Decimal(t) / q, {"nome": o["nome"], "total": reais(t), "quantidade": str(q), "por_unidade": reais(int((Decimal(t) / q).quantize(Decimal(1), ROUND_HALF_UP))), "unidade": o.get("unidade", "un"),
                                   "condicoes": o.get("condicoes") or "não informadas", "fonte": o["fonte"]}))
    if len({x["unidade"] for _, x in r}) > 1:
        raise ErroOferta("as ofertas usam unidades diferentes; converta antes de comparar")
    r.sort(key=lambda x: x[0])
    return {"ordem": [x for _, x in r], "criterio": "total com frete e taxas, por unidade", "aviso": "Só compara o que foi informado. Marca, tamanho, garantia e prazo podem não ser equivalentes."}


ESQUEMA = """
    create table if not exists cupom(empresa text, codigo text, dados text, registrado text, primary key(empresa, codigo));
    create table if not exists preco(produto text, data text, preco integer, fonte text, vendedor text, regiao text, pagamento text, frete integer,
        primary key(produto, data, fonte, vendedor, regiao, pagamento));"""


def registrar_cupom(con, c, hoje=None):
    v = validar(c)
    with con:
        con.execute("insert or replace into cupom values(?,?,?,?)", (chave_texto(v["empresa"]), v["codigo"].upper(), json.dumps(c, ensure_ascii=False), str(hoje or date.today())))
    return v


def procurar_cupons(con, empresa, hoje):
    k, ativos, fora = chave_texto(empresa), [], []
    if not k:
        raise ErroOferta("informe a empresa")
    padrao = "%" + re.sub(r"([!%_])", r"!\1", k) + "%"
    for (d,) in con.execute("select dados from cupom where empresa like ? escape '!' order by codigo", (padrao,)):
        c = validar(json.loads(d))
        nao, conf = problemas(c, None, hoje)
        (fora if nao else ativos).append({"codigo": c["codigo"], "empresa": c["empresa"], "desconto": descricao(c), "fonte": c["fonte"], "conferido_em": c["conferido_em"], "nao_vale": nao, "conferir": conf})
    return ativos, fora


def descricao(c):
    t = {"percentual": f"{c.get('valor')}%", "frete_gratis": "frete grátis"}.get(c["tipo"]) or reais(c["valor"])
    return t + (f", até {reais(c['teto'])}" if c["teto"] is not None else "") + (f", em pedidos a partir de {reais(c['minimo'])}" if c["minimo"] else "")


def registrar_preco(con, produto, preco, data, fonte, vendedor=None, regiao=None, pagamento=None, frete=None):
    if not str(fonte or "").strip() or not chave_texto(produto):
        raise ErroOferta("informe produto e fonte do preço")
    with con:
        con.execute("insert or replace into preco values(?,?,?,?,?,?,?,?)", (
            chave_texto(produto), ler_data(data).isoformat(), centavos(preco), str(fonte)[:500], *(str(x or "").strip()[:120] for x in (vendedor, regiao, pagamento)), centavos(frete or 0)))


def precos(con, produto):
    return [{"data": d, "preco": f"{p / 100:.2f}", "fonte": f, **{k: v for k, v in (("vendedor", a), ("regiao", b), ("pagamento", c)) if v}, **({"frete": f"{e / 100:.2f}"} if e else {})}
            for d, p, f, a, b, c, e in con.execute("select data, preco, fonte, vendedor, regiao, pagamento, frete from preco where produto=? order by data", (chave_texto(produto),))]
