"""Inteligência de preços: desconto real, histórico, mudanças de nível e alegações de urgência e estoque.

Só trabalha com observações registradas, com data e fonte. Compara condições iguais (loja, região,
pagamento) e se abstém quando faltam dados. Não consulta lojas e não conclui sobre intenção.
"""
import random
import re
from datetime import datetime, timedelta
from fractions import Fraction
from math import comb
from statistics import median

from .estatistica import wilson
from .ofertas import ErroOferta, centavos, reais
from .tempo import ler_data

CONTEXTO = ("vendedor", "regiao", "pagamento")
NAO_SIGNIFICA = "Não demonstra intenção nem infração. Guarde capturas com data, pergunte à loja e, se preciso, procure o Procon."
EXPLICACOES = ["outro vendedor, região ou forma de pagamento", "produto ou versão diferente", "custo, câmbio ou fim de estoque", "falha na coleta"]


def _pct(a, b):
    """Variação percentual exata, com uma casa. Sem base, não há percentual."""
    return float(round(Fraction(a - b) * 100 / Fraction(b), 1)) if b else None


def desconto_real(habitual, anunciado, promocional, frete_antes=0, frete_agora=0):
    h, a, p, f0, f1 = (centavos(x) for x in (habitual, anunciado, promocional, frete_antes, frete_agora))
    if not h or not a:
        raise ErroOferta("preço habitual e preço original anunciado devem ser maiores que zero")
    d = -_pct(p + f1, h + f0) or 0.0
    return {"desconto_anunciado": -_pct(p, a) or 0.0, "desconto_real": -_pct(p, h) or 0.0, "desconto_real_com_frete": d, "economia": reais(h + f0 - p - f1),
            "leitura": f"Você paga {abs(d):.1f}% {'a menos' if d > 0 else 'a mais'} que o habitual.".replace(".", ",", 1) if d else "Você paga o mesmo que o habitual.",
            "nota": "Vale o preço habitual que você informou. Use a mediana de observações, não a lembrança."}


def ler(historico):
    """Agrupa por condição comparável e guarda um valor por dia (o menor)."""
    g, sem = {}, 0
    for h in historico or []:
        if not isinstance(h, dict) or not h.get("fonte") or not h.get("data"):
            raise ErroOferta("cada observação precisa de data, preco e fonte")
        c = tuple(str(h.get(k) or "").strip().lower() for k in CONTEXTO)
        sem += not any(c)
        v = centavos(h.get("preco")) + centavos(h.get("frete") or 0)
        d = ler_data(h["data"])
        dia = g.setdefault(c, {})
        dia[d] = min(v, dia.get(d, v))
    return {c: sorted(d.items()) for c, d in g.items()}, sem


def escolher(historico, contexto=None):
    """Uma única condição por análise. Misturar lojas ou regiões fabrica descontos que não existem."""
    g, sem = ler(historico)
    if not g:
        raise ErroOferta("não há observações")
    if contexto:
        alvo = tuple(str(contexto.get(k) or "").strip().lower() for k in CONTEXTO)
        if alvo not in g:
            raise ErroOferta("não há observações nessa condição")
        return g[alvo], dict(zip(CONTEXTO, alvo)), len(g) - 1
    if len(g) > 1:
        raise ErroOferta("há observações de condições diferentes (vendedor, região ou pagamento); informe qual usar em 'contexto'")
    (c, s), = g.items()
    return s, dict(zip(CONTEXTO, c)), 0


def ic_mediana(vs, conf=.95):
    """Intervalo exato por estatísticas de ordem. Supõe observações independentes, o que preço diário não é."""
    n, vs = len(vs), sorted(vs)
    k = 0
    while k < n // 2 and 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n <= 1 - conf:
        k += 1
    return (vs[k - 1], vs[n - k]) if k else None


def media_movel(serie, dias=30):
    return [(d, int(median([v for e, v in serie if d - timedelta(days=dias) < e <= d]))) for d, _ in serie]


def mudanca(serie, semente=1, rodadas=999, minimo=4):
    """Ponto de maior mudança de nível (estatística de Pettitt, por postos), com teste de permutação sobre o máximo."""
    vs = [v for _, v in serie]
    n = len(vs)
    if n < 2 * minimo + 2:
        return None
    o = sorted(vs)
    posto = {v: 2 * o.index(v) + o.count(v) - n for v in set(vs)}  # 2·(posto médio) − (n + 1): soma zero

    def melhor(x):
        soma, m = 0, (0, 0)
        for i, y in enumerate(x[:n - minimo], 1):
            soma += y
            if i >= minimo:
                m = max(m, (abs(soma), i))
        return m
    y = [posto[v] for v in vs]
    s, i = melhor(y)
    if not s:
        return None
    r, m = random.Random(semente), 0
    for _ in range(rodadas):
        r.shuffle(y)
        m += melhor(y)[0] >= s
    a, b = median(vs[:i]), median(vs[i:])
    return {"data": serie[i][0].isoformat(), "antes": reais(int(a)), "depois": reais(int(b)), "variacao": _pct(b, a), "p": (m + 1) / (rodadas + 1), "_i": i,
            "nota": "A permutação ignora a dependência entre dias seguidos, então o p sai otimista. Use como aviso."}


def _suficiente(s, n=5, espalhados=14):
    return len(s) >= n and (s[-1][0] - s[0][0]).days >= espalhados


def evento(historico, data_evento, preco_oferta, preco_anterior=None, contexto=None, frete_oferta=0):
    """Black Friday e datas parecidas: compara a oferta com o nível de antes da preparação do evento."""
    s, ctx, outros = escolher(historico, contexto)
    ev, so_preco = ler_data(data_evento), centavos(preco_oferta)
    p = so_preco + centavos(frete_oferta)  # o histórico guarda preço com frete; o anúncio, não
    de = centavos(preco_anterior) if preco_anterior is not None else None
    if de is not None and (not de or de < so_preco):
        raise ErroOferta("o preço 'de' anunciado deve ser maior que zero e não pode ser menor que o da oferta; confira se os valores estão trocados")
    base = [(d, v) for d, v in s if ev - timedelta(days=150) <= d < ev - timedelta(days=30)]
    prep = [(d, v) for d, v in s if ev - timedelta(days=30) <= d < ev]
    pos = [(d, v) for d, v in s if ev < d <= ev + timedelta(days=30)]
    r = {"condicao": ctx, "outras_condicoes_ignoradas": outros, "observacoes": {"base": len(base), "30_dias_antes": len(prep), "30_dias_depois": len(pos)}, "nao_significa": NAO_SIGNIFICA}
    if not _suficiente(base) or len(prep) < 3:
        return {**r, "conclusao": "dados_insuficientes", "motivo": "são precisos 5 dias de preço espalhados entre 150 e 30 dias antes, e 3 dias no mês anterior"}
    h, q = int(median(v for _, v in base)), int(median(v for _, v in prep))
    if not h:
        return {**r, "conclusao": "dados_insuficientes", "motivo": "o preço habitual registrado é zero; confira as observações"}
    ic = ic_mediana([v for _, v in base])
    r |= {"preco_habitual": reais(h), "ic95_habitual": [reais(x) for x in ic] if ic else None, "preco_no_mes_anterior": reais(q), "alta_no_mes_anterior": _pct(q, h), "desconto_real": -_pct(p, h) or 0.0,
          "desconto_sobre_o_mes_anterior": (-_pct(p, q) or 0.0) if q else None, "desconto_anunciado": (-_pct(so_preco, de) or 0.0) if de else None, "preco_depois": reais(int(median(v for _, v in pos))) if len(pos) >= 3 else None}
    visto = sum(v >= de * .98 for _, v in base + prep) / len(base + prep) if de else None
    achados = []
    if q > h * 1.05:
        achados.append(f"o preço subiu {r['alta_no_mes_anterior']}% no mês anterior")
    if visto is not None and visto < .1:
        achados.append("o preço 'de' quase não aparece no histórico")
    if len(pos) >= 3 and median(v for _, v in pos) <= p:
        achados.append("depois do evento o preço ficou igual ou menor")
    if p >= h * .99:
        c = "sem_economia_real"
    elif achados and de and r["desconto_anunciado"] - r["desconto_real"] > 10:
        c = "desconto_menor_que_o_anunciado"
    else:
        c = "economia_real"
    return {**r, "conclusao": c, "achados": achados, "explicacoes_a_testar": EXPLICACOES if c != "economia_real" else [],
            "criterios": "base: 150 a 30 dias antes; alta acima de 5%; preço 'de' visto em menos de 10%; diferença acima de 10 pontos entre anunciado e real"}


def analisar(historico, dias=365, hoje=None, contexto=None):
    s, ctx, outros = escolher(historico, contexto)
    if not 7 <= dias <= 3660:
        raise ErroOferta("use de 7 a 3660 dias")
    fim = hoje or s[-1][0]
    s = [(d, v) for d, v in s if fim - timedelta(days=dias) < d <= fim]
    if not s:
        return {"observacoes": 0, "condicao": ctx, "nota": "nenhuma observação no período"}
    vs = [v for _, v in s]
    m = mudanca(s)
    if m:
        m.pop("_i")
    desvios = [abs(v - median(vs)) for v in vs]
    mad = median(desvios)
    fora = [{"data": d.isoformat(), "preco": reais(v)} for d, v in s if len(vs) >= 10 and mad and abs(v - median(vs)) > 5 * mad]
    ic = ic_mediana(vs)
    return {"observacoes": len(s), "condicao": ctx, "outras_condicoes_ignoradas": outros, "menor": reais(min(vs)), "mediana": reais(int(median(vs))), "ic95_mediana": [reais(x) for x in ic] if ic else None, "maior": reais(max(vs)),
            "ultimo": reais(vs[-1]), "mediana_movel_30d": [{"data": d.isoformat(), "preco": reais(v)} for d, v in media_movel(s)][-12:], "mudanca_de_nivel": m, "valores_atipicos": fora[:20],
            "maior_intervalo_sem_dados": max(((b[0] - a[0]).days for a, b in zip(s, s[1:])), default=0)}


def melhor_momento(historico, contexto=None):
    s, ctx, _ = escolher(historico, contexto)
    por = {}
    for d, v in s:
        por.setdefault(d.month, {}).setdefault(d.year, []).append(v)
    bons = {m: a for m, a in por.items() if sum(len(v) >= 3 for v in a.values()) >= 2}
    if len(bons) < 6:
        return {"conclusao": "dados_insuficientes", "motivo": "são precisos ao menos 6 meses do ano observados em 2 anos ou mais, com 3 preços em cada", "meses_prontos": sorted(bons)}
    anos = {a: median(v for m in por for v in por[m].get(a, [])) for a in {a for m in por.values() for a in m}}
    if not all(anos.values()):
        return {"conclusao": "dados_insuficientes", "motivo": "há ano com preço mediano zero; confira as observações"}
    ind = {m: median(median(v) / anos[a] for a, v in x.items() if len(v) >= 3) for m, x in bons.items()}
    ordem = sorted(ind, key=ind.get)
    # um mês só é indicado se ficou abaixo da mediana em todos os anos vistos
    firmes = [m for m in ordem if ind[m] < .97 and all(median(v) < anos[a] for a, v in bons[m].items() if len(v) >= 3)]
    return {"condicao": ctx, "indice_por_mes": {m: round(ind[m] * 100, 1) for m in sorted(ind)}, "meses_mais_baratos": firmes[:3], "conclusao": "ha_padrao_repetido" if firmes else "sem_padrao_claro",
            "nota": "Índice 100 é a mediana do ano. Passado não garante o próximo ano, e poucos anos dão pouca certeza."}


def _instante(t):
    d = datetime.fromisoformat(str(t).replace("Z", "+00:00"))
    return d.replace(tzinfo=None) if d.tzinfo is None else (d - d.utcoffset()).replace(tzinfo=None)


def _obs(lista, campos):
    r = []
    for o in lista or []:
        if not isinstance(o, dict) or not o.get("fonte") or any(o.get(c) in (None, "") for c in campos):
            raise ErroOferta(f"cada observação precisa de {', '.join(campos)} e fonte")
        r.append(o)
    return r


def urgencia(observacoes):
    """Contador que recomeça: o prazo passa e a mesma oferta continua com prazo novo."""
    try:
        o = sorted((_instante(x["quando"]), _instante(x["termina_em"])) for x in _obs(observacoes, ("quando", "termina_em")))
    except ValueError as e:
        raise ErroOferta(f"use data e hora no formato AAAA-MM-DDTHH:MM ({e})") from e
    if len(o) < 3:
        return {"conclusao": "dados_insuficientes", "motivo": "registre o contador ao menos 3 vezes, em momentos diferentes"}
    reinicios = [{"prazo_anterior": a[1].isoformat(), "novo_prazo": b[1].isoformat()} for a, b in zip(o, o[1:]) if b[1] > a[1] + timedelta(minutes=5)]
    depois = sum(b[0] >= a[1] for a, b in zip(o, o[1:]) if b[1] > a[1] + timedelta(minutes=5))
    faltas = [(t - q).total_seconds() for q, t in o]
    movel = len(reinicios) == len(o) - 1 and max(faltas) - min(faltas) < 120
    c = "prazo_acompanha_o_visitante" if movel else "prazo_renovado_depois_de_vencer" if depois >= 2 else "prazo_prorrogado" if reinicios else "prazo_estavel"
    return {"conclusao": c, "observacoes": len(o), "reinicios": reinicios[:20], "explicacoes_a_testar": ["prorrogação anunciada", "oferta diária que recomeça de propósito", "contador por sessão explicado na página"] if reinicios else [], "nao_significa": NAO_SIGNIFICA}


RESTAM = re.compile(r"(?:(?:restam?|faltam|sobraram|apenas|só|somente|as|os|últim[oa]s|ultim[oa]s)\s+)*(\d+)(?!\s*%)(?!.*vendid)(?:\s|$)")


def estoque(observacoes):
    """Alegação de escassez que não muda, ou sobe sem aviso."""
    o = sorted(((ler_data(x["quando"]), x["alegado"]) for x in _obs(observacoes, ("quando", "alegado"))), key=lambda x: x[0])
    dias = {d for d, _ in o}
    if len(dias) < 5 or (max(dias) - min(dias)).days < 14:
        return {"conclusao": "dados_insuficientes", "motivo": "registre a alegação em ao menos 5 dias, ao longo de 14 dias"}
    ns = [int(m[1]) for _, a in o if not isinstance(a, bool) and (m := RESTAM.match(str(a).strip().lower()))]
    if len({str(a).lower() for _, a in o}) == 1:
        c = "alegacao_nao_muda"
    elif len(ns) == len(o) and any(b > a for a, b in zip(ns, ns[1:])):
        c = "quantidade_voltou_a_subir"
    else:
        c = "compativel_com_vendas"
    return {"conclusao": c, "observacoes": len(o), "explicacoes_a_testar": ["reposição de estoque", "estoque por região ou vendedor", "produto que quase não vende"] if c != "compativel_com_vendas" else [], "nao_significa": NAO_SIGNIFICA}


def personalizado(observacoes):
    """Compara preços vistos no mesmo momento em condições de acesso diferentes."""
    g = {}
    for x in _obs(observacoes, ("quando", "acesso", "preco")):
        g.setdefault(_instante(x["quando"]).replace(minute=0, second=0), {}).setdefault(str(x["acesso"]), []).append(centavos(x["preco"]))
    pares = [m for m in g.values() if len(m) >= 2]
    if len(pares) < 5:
        return {"conclusao": "dados_insuficientes", "motivo": "são precisas 5 comparações feitas na mesma hora, com acessos diferentes"}
    dif = sum(len({min(v) for v in m.values()}) > 1 for m in pares)
    return {"conclusao": "precos_diferentes_entre_acessos" if dif else "precos_iguais", "comparacoes": len(pares), "com_diferenca": dif, "ic95": [round(x, 3) for x in wilson(dif, len(pares))],
            "explicacoes_a_testar": ["teste de preço aleatório", "região ou frete detectado", "cupom aplicado na conta", "preço mudou entre as consultas"] if dif else [], "nao_significa": NAO_SIGNIFICA}


ALEGACOES = {
    "black_friday": ("histórico de 150 dias e preço no evento", "blackfriday"), "metade_do_dobro": ("histórico e preço 'de'", "fake-preco"), "desconto_ficticio": ("preço 'de', preço final e percentual anunciado", "desconto-real"),
    "preco_original_falso": ("histórico anterior à oferta", "fake-preco"), "urgencia": ("3 registros do contador", "fake-urgencia"), "escassez": ("5 registros da alegação em 14 dias", "fake-estoque"),
    "frete_compensatorio": ("frete antes e agora", "desconto-real"), "cashback": ("regulamento do cashback e valor creditado", "validar-desconto"), "cupom_ficticio": ("cupom com fonte, condições e tela da recusa", "testar-cupom"),
    "oferta_isca": ("anúncio e tentativas de compra, com data, hora e tela", None), "preco_personalizado": ("5 comparações na mesma hora", "fake-promocao"), "publicidade_contraditoria": ("anúncio, regulamento e carrinho", "auditar-checkout")}


def alegacao(tipo, observacoes=None):
    if tipo not in ALEGACOES:
        raise ErroOferta(f"tipo deve ser um de {list(ALEGACOES)}")
    precisa, cmd = ALEGACOES[tipo]
    r = {"tipo": tipo, "o_que_reunir": precisa, "comando": cmd, "nao_significa": NAO_SIGNIFICA}
    if tipo == "preco_personalizado" and observacoes:
        return {**r, **personalizado(observacoes)}
    if tipo == "oferta_isca" and observacoes:
        o = _obs(observacoes, ("quando", "disponivel"))
        if any(not isinstance(x["disponivel"], bool) for x in o):
            raise ErroOferta("disponivel deve ser true ou false")
        t = [_instante(x["quando"]) for x in o]
        if len(o) < 5 or max(t) - min(t) < timedelta(days=1):
            return {**r, "conclusao": "dados_insuficientes", "motivo": "registre 5 tentativas ao longo de mais de um dia"}
        n = sum(x["disponivel"] for x in o)
        return {**r, "conclusao": "nunca_disponivel_nas_tentativas" if not n else "disponivel_em_parte", "tentativas": len(o), "disponiveis": n, "explicacoes_a_testar": ["esgotou logo no início", "indisponível só na sua região", "falha do site"]}
    return r


def loja(achados):
    """Junta conferências já feitas numa loja, com o que foi regular também."""
    o = []
    for x in achados or []:
        if not isinstance(x, dict) or not x.get("fonte") or not x.get("data") or x.get("resultado") not in ("regular", "a_esclarecer", "sem_dados") or x.get("selecao") not in ("aleatoria", "suspeita"):
            raise ErroOferta("cada conferência precisa de data, fonte, resultado (regular, a_esclarecer, sem_dados) e selecao (aleatoria, suspeita)")
        o.append(x)
    al = [x for x in o if x["selecao"] == "aleatoria" and x["resultado"] != "sem_dados"]
    k = sum(x["resultado"] == "a_esclarecer" for x in al)
    r = {"conferencias": len(o), "por_resultado": {t: sum(x["resultado"] == t for x in o) for t in ("regular", "a_esclarecer", "sem_dados")}, "escolhidas_por_suspeita": sum(x["selecao"] == "suspeita" for x in o), "nao_significa": NAO_SIGNIFICA}
    if len(al) < 20:
        return {**r, "taxa": None, "motivo": "para estimar taxa são precisas 20 ofertas sorteadas; as escolhidas por suspeita não entram, porque inflariam o resultado"}
    return {**r, "taxa": {"a_esclarecer": k, "de": len(al), "ic95": [round(x, 3) for x in wilson(k, len(al))]}, "antes_de_divulgar": "ouça a loja e use 'compartilhar-descoberta'"}
