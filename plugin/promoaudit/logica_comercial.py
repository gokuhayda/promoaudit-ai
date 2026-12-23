"""Auditoria da lógica de descontos por simulação local. Este módulo não usa rede, por projeto.

A empresa declara a política; o programa calcula o esperado, procura contraexemplos e gera vetores para
ela rodar no próprio ambiente de testes. Nada aqui se conecta a loja, envia código ou compra.
"""
import random
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal
from itertools import permutations

from . import ofertas
from .ofertas import ErroOferta, centavos, reais
from .tempo import ler_data

CAMPOS = {"cupons", "ordem", "desconto_maximo", "minimo_calculado", "cashback", "arredondamento", "limites_de_uso", "regioes", "pagamento_minimo"}
ORDENS = ("percentual_primeiro", "valor_primeiro")
PROPRIEDADES = {
    "total_minimo": "o pedido nunca custa menos que o pagamento mínimo", "desconto_maximo": "o desconto somado respeita o teto da política",
    "vencido_recusado": "cupom fora da validade é recusado", "regiao": "cupom regional só vale na região", "limite_de_uso": "o limite por cliente é respeitado",
    "mais_itens_nao_barateia": "acrescentar item não deixa o pedido mais barato", "dividir_nao_compensa": "dividir o pedido em dois não sai mais barato",
    "ordem_indiferente": "o total não depende da ordem dos cupons", "cashback": "o cashback não passa do valor pago", "arredondamento": "arredondar por item ou no total dá o mesmo valor"}
AUTORIZACAO = ("Simulação local. Para testar um sistema real, tenha autorização por escrito de quem responde por ele, com escopo, ambiente e datas. "
               "Não use falha encontrada para comprar nem divulgue antes de a empresa corrigir.")


def _pct(base, p):
    return int((Decimal(base) * Decimal(p) / 100).quantize(Decimal(1), ROUND_HALF_UP))


def politica(p):
    if not isinstance(p, dict) or set(p) - CAMPOS or not isinstance(p.get("cupons"), list) or not 1 <= len(p["cupons"]) <= 20:
        raise ErroOferta(f"política deve ter de 1 a 20 cupons e só os campos {sorted(CAMPOS)}")
    cs = {}
    for c in p["cupons"]:
        v = ofertas.validar({"fonte": "https://politica.local/", **c})
        k = v["codigo"].upper()
        if k in cs:
            raise ErroOferta("código repetido na política")
        cs[k] = v
    r = {"cupons": cs, "ordem": p.get("ordem", "percentual_primeiro"), "minimo_calculado": p.get("minimo_calculado", "antes"), "arredondamento": p.get("arredondamento", "total"),
         "pagamento_minimo": centavos(p.get("pagamento_minimo", 0)), "limites": {}, "regioes": {}}
    if r["ordem"] not in ORDENS or r["minimo_calculado"] not in ("antes", "depois") or r["arredondamento"] not in ("total", "item"):
        raise ErroOferta("ordem, minimo_calculado ou arredondamento inválido")
    for k, dest in (("limites_de_uso", "limites"), ("regioes", "regioes")):
        for cod, v in (p.get(k) or {}).items():
            if cod.upper() not in cs or (dest == "limites" and (isinstance(v, bool) or not isinstance(v, int) or v < 1)) or (dest == "regioes" and not isinstance(v, list)):
                raise ErroOferta(f"{k}: valor inválido para {cod}")
            r[dest][cod.upper()] = v
    for k in ("desconto_maximo", "cashback"):
        v = p.get(k)
        try:
            ruim = v is not None and not 0 <= Decimal(str(v)) <= 100
        except ArithmeticError:
            ruim = True
        if ruim:
            raise ErroOferta(f"{k} deve ser um percentual de 0 a 100")
        r[k] = None if v is None else str(v)
    return r


def cenario(c):
    if not isinstance(c, dict) or not c.get("itens") or not c.get("data"):
        raise ErroOferta("cenário precisa de data e itens")
    its = []
    for i in c["itens"]:
        q = i.get("quantidade", 1)
        if isinstance(q, bool) or not isinstance(q, int) or not 1 <= q <= 10000:
            raise ErroOferta("quantidade inválida")
        its.append((centavos(i.get("preco")), q))
    return {"data": ler_data(c["data"]), "itens": its, "frete": centavos(c.get("frete", 0)), "cupons": [str(x).upper() for x in c.get("cupons") or []],
            "regiao": c.get("regiao"), "usos": {k.upper(): v for k, v in (c.get("usos") or {}).items()}}


def _aceitos(p, c, s):
    ok, nao = [], {}
    for cod in c["cupons"]:
        k = p["cupons"].get(cod)
        motivo = None
        if not k:
            motivo = "código não existe na política"
        elif cod in ok:
            motivo = "código repetido"
        elif k["inicio"] and c["data"] < ler_data(k["inicio"]) or k["fim"] and c["data"] > ler_data(k["fim"]):
            motivo = "fora da validade"
        elif cod in p["regioes"] and c["regiao"] not in p["regioes"][cod]:
            motivo = "fora da região"
        elif cod in p["limites"] and c["usos"].get(cod, 0) >= p["limites"][cod]:
            motivo = "limite de uso atingido"
        elif k["minimo"] and s < k["minimo"]:
            motivo = "pedido mínimo não atingido"
        elif ok and not ofertas.combinavel([p["cupons"][x] for x in ok] + [k]):
            motivo = "não acumula"
        if motivo:
            nao[cod] = motivo
        else:
            ok.append(cod)
    return ok, nao


def simular(p, c, ordem=None):
    """Resultado esperado pela política. `ordem` força uma sequência, para testar se ela importa."""
    s = sum(v * q for v, q in c["itens"])
    ok, nao = _aceitos(p, c, s)
    if ordem is None:
        chave = {"percentual": 0, "valor": 1} if p["ordem"] == "percentual_primeiro" else {"percentual": 1, "valor": 0}
        seq = sorted(ok, key=lambda x: (chave.get(p["cupons"][x]["tipo"], 2), x))
    else:
        seq = [x for x in ordem if x in ok]
    parcial, frete, passos = s, c["frete"], []
    for cod in seq:
        k = p["cupons"][cod]
        if p["minimo_calculado"] == "depois" and k["minimo"] and parcial < k["minimo"]:
            nao[cod] = "pedido mínimo não atingido após outros descontos"
            continue
        if k["tipo"] == "frete_gratis":
            d = ofertas.desconto(k, parcial, frete)
            frete -= d
        else:
            if k["tipo"] == "percentual" and p["arredondamento"] == "item" and parcial == s:
                d = sum(_pct(v, k["valor"]) * q for v, q in c["itens"])
                d = min(d, parcial, k["teto"] if k["teto"] is not None else d)
            else:
                d = ofertas.desconto(k, parcial, frete)
            if p["desconto_maximo"] is not None:
                d = min(d, max(0, _pct(s, p["desconto_maximo"]) - (s - parcial)))
            parcial -= d
        passos.append((cod, d))
    total = max(parcial + frete, min(p["pagamento_minimo"], s + c["frete"]))
    return {"subtotal": s, "desconto": s - parcial, "frete": frete, "total": total, "cashback": _pct(max(0, total - frete), p["cashback"]) if p["cashback"] else 0,
            "aplicados": [x for x, _ in passos], "recusados": nao, "passos": passos}


def mostrar(r):
    return {**{k: reais(r[k]) for k in ("subtotal", "desconto", "frete", "total", "cashback")}, "aplicados": r["aplicados"], "recusados": r["recusados"],
            "passos": [{"cupom": c, "desconto": reais(d)} for c, d in r["passos"]]}


# A simulação aplica estas regras por construção. Elas pegam defeito do simulador, ou do sistema da empresa pelos vetores; não são elogio à política.
DO_SIMULADOR = ("vencido_recusado", "regiao", "limite_de_uso", "cashback")


def _regras_de_aceite(p, c, r, quais):
    """Refaz validade, região, limite e cashback direto da política, sem usar a função que aceita os cupons."""
    v = {}
    for cod in r["aplicados"]:
        k = p["cupons"][cod]
        if "vencido_recusado" in quais and ((k["fim"] and str(c["data"]) > str(ler_data(k["fim"]))) or (k["inicio"] and str(c["data"]) < str(ler_data(k["inicio"])))):
            v["vencido_recusado"] = f"{cod} foi aceito em {c['data']}, fora da validade"
        if "regiao" in quais and cod in p["regioes"] and c["regiao"] not in p["regioes"][cod]:
            v["regiao"] = f"{cod} foi aceito em {c['regiao']}"
        if "limite_de_uso" in quais and cod in p["limites"] and r["aplicados"].count(cod) + c["usos"].get(cod, 0) > p["limites"][cod]:
            v["limite_de_uso"] = f"{cod} passou do limite de {p['limites'][cod]}"
    if "cashback" in quais:
        if r["cashback"] > r["total"]:
            v["cashback"] = f"cashback de {reais(r['cashback'])} sobre {reais(r['total'])} pagos"
    return v


def cobertura(p):
    """Propriedade sem dado na política não é propriedade aprovada: fica como não aplicável."""
    datas = any(k["inicio"] or k["fim"] for k in p["cupons"].values())
    return {k: m for k, ok, m in (("vencido_recusado", datas, "nenhum cupom tem validade"), ("regiao", p["regioes"], "a política não tem regiões"),
                                  ("limite_de_uso", p["limites"], "a política não tem limite de uso"), ("cashback", p["cashback"], "a política não tem cashback")) if not ok}


def _violacoes(p, c, quais):
    r, v = simular(p, c), {}
    s = r["subtotal"]
    if not {"vencido_recusado", "regiao", "limite_de_uso", "cashback"}.isdisjoint(quais):
        v |= _regras_de_aceite(p, c, r, quais)
    if "total_minimo" in quais and r["total"] <= 0 and s > 0:
        v["total_minimo"] = "o pedido sai de graça; se não é a intenção, defina pagamento_minimo ou desconto_maximo"
    if "desconto_maximo" in quais and p["desconto_maximo"] is None and r["desconto"] * 2 > s and len(r["aplicados"]) > 1:
        v["desconto_maximo"] = f"cupons somados tiram {r['desconto'] * 100 // s}% e a política não tem teto"
    if "ordem_indiferente" in quais and len(r["aplicados"]) > 1:
        t = {simular(p, c, o)["total"] for o in permutations(r["aplicados"])}
        if len(t) > 1:
            v["ordem_indiferente"] = f"de {reais(min(t))} a {reais(max(t))}"
    if "mais_itens_nao_barateia" in quais:
        for extra in _limites_valor(p, s):
            if extra > 0:
                m = simular(p, {**c, "itens": c["itens"] + [(extra, 1)]})
                if m["total"] < r["total"]:
                    v["mais_itens_nao_barateia"] = f"com mais um item de {reais(extra)}, o total cai de {reais(r['total'])} para {reais(m['total'])}"
                    break
    if "dividir_nao_compensa" in quais and len(c["itens"]) > 1 and r["aplicados"]:
        a, b = ({**c, "itens": c["itens"][:1]}, {**c, "itens": c["itens"][1:]})
        x = simular(p, a)
        usados = {k: c["usos"].get(k, 0) + (k in x["aplicados"]) for k in c["cupons"]}
        t = x["total"] + simular(p, {**b, "usos": usados})["total"]
        if t < r["total"]:
            v["dividir_nao_compensa"] = f"em dois pedidos sai por {reais(t)}; em um, {reais(r['total'])}"
    if "arredondamento" in quais and any(p["cupons"][k]["tipo"] == "percentual" for k in r["aplicados"]):
        o = simular({**p, "arredondamento": "item" if p["arredondamento"] == "total" else "total"}, c)
        if o["total"] != r["total"]:
            v["arredondamento"] = f"{reais(r['total'])} pela política; {reais(o['total'])} pelo outro modo"
    return v


def _limites_valor(p, s):
    alvo = {k["minimo"] for k in p["cupons"].values() if k["minimo"]}
    return sorted({m - s + d for m in alvo for d in (-1, 0, 1)})


def _gerar(p, r):
    """Cenários de fronteira e aleatórios, todos sintéticos."""
    cods = list(p["cupons"])
    datas = [ler_data(k[x]) + timedelta(days=d) for k in p["cupons"].values() for x in ("inicio", "fim") if k[x] for d in (-1, 0, 1)] or [ler_data("2030-01-15")]
    minimos = [k["minimo"] for k in p["cupons"].values() if k["minimo"]] or [5000]
    regs = sorted({x for v in p["regioes"].values() for x in v}) + ["OUTRA"]
    its = [(max(1, r.choice(minimos) + r.choice([-1, 0, 1])), 1)] if r.random() < .5 else [(r.randint(1, 30000), r.randint(1, 5)) for _ in range(r.randint(1, 3))]
    return {"data": r.choice(datas), "itens": its, "frete": r.choice([0, 990, 1500]), "cupons": r.sample(cods, r.randint(1, min(4, len(cods)))), "regiao": r.choice(regs),
            "usos": {k: r.choice([0, n - 1, n]) for k, n in p["limites"].items()}}


def _simplificar(p, c, prop):
    """Reduz o contraexemplo enquanto a falha continuar."""
    mudou = True
    while mudou:
        mudou = False
        tent = [{**c, "cupons": c["cupons"][:i] + c["cupons"][i + 1:]} for i in range(len(c["cupons"]))] + [{**c, "itens": c["itens"][:i] + c["itens"][i + 1:]} for i in range(len(c["itens"])) if len(c["itens"]) > 1]
        tent += [{**c, "frete": 0}] if c["frete"] else []
        tent += [{**c, "itens": [(v2, q2) if j == i else x for j, x in enumerate(c["itens"])]} for i, (v, q) in enumerate(c["itens"]) for v2, q2 in ((v, 1), (v // 100 * 100, q), (v // 1000 * 1000, q)) if v2 > 0 and (v2, q2) != (v, q)]
        for t in tent:
            if prop in _violacoes(p, t, (prop,)):
                c, mudou = t, True
                break
    return c


def legivel(c):
    return {"data": str(c["data"]), "itens": [{"preco": f"{v / 100:.2f}", "quantidade": q} for v, q in c["itens"]], "frete": f"{c['frete'] / 100:.2f}", "cupons": c["cupons"], "regiao": c["regiao"], "usos": c["usos"]}


def investigar(pol, casos=2000, semente=1, propriedades=None):
    p = politica(pol)
    quais = tuple(propriedades or PROPRIEDADES)
    if set(quais) - set(PROPRIEDADES):
        raise ErroOferta(f"propriedade deve ser uma de {list(PROPRIEDADES)}")
    if not 1 <= casos <= 20000:
        raise ErroOferta("use de 1 a 20000 casos")
    fora = {k: m for k, m in cobertura(p).items() if k in quais}
    quais = tuple(k for k in quais if k not in fora)
    r, achados, vezes = random.Random(semente), {}, {}
    for _ in range(casos):
        c = _gerar(p, r)
        for prop in _violacoes(p, c, quais):
            vezes[prop] = vezes.get(prop, 0) + 1
            if prop not in achados:
                m = _simplificar(p, c, prop)
                achados[prop] = {"propriedade": PROPRIEDADES[prop], "o_que_acontece": _violacoes(p, m, (prop,))[prop], "contraexemplo": legivel(m)}
    return {"casos": casos, "semente": semente, "achados": [{"id": k, "vezes": vezes[k], **v} for k, v in achados.items()], "sem_contraexemplo": [k for k in quais if k not in achados and k not in DO_SIMULADOR], "so_conferem_o_simulador": [k for k in quais if k in DO_SIMULADOR and k not in achados], "nao_se_aplica": fora,
            "nota": "Não achar contraexemplo não prova que não existe. Um achado pode ser escolha comercial consciente: pergunte antes de chamar de falha.", "autorizacao": AUTORIZACAO}


def vetores(pol, casos=200, semente=1):
    """Entradas e resultados esperados para a empresa rodar no próprio ambiente de testes."""
    if not 1 <= casos <= 5000:
        raise ErroOferta("use de 1 a 5000 vetores")
    p, r, v = politica(pol), random.Random(semente), []
    for i in range(casos):
        c = _gerar(p, r)
        x = simular(p, c)
        v.append({"id": i + 1, "entrada": legivel(c), "esperado": {"total": f"{x['total'] / 100:.2f}", "aplicados": sorted(x["aplicados"]), "recusados": x["recusados"]}})
    return {"formato": "promoaudit-vetores/1", "semente": semente, "autorizacao": AUTORIZACAO, "vetores": v}


def conferir_vetores(vet, resultados):
    """Compara o que o sistema da empresa devolveu com o esperado."""
    if not isinstance(vet, dict) or vet.get("formato") != "promoaudit-vetores/1" or not isinstance(resultados, list):
        raise ErroOferta("informe os vetores gerados e a lista de resultados {id, total, aplicados}")
    esp, dif, vistos = {v["id"]: v for v in vet["vetores"]}, [], set()
    for x in resultados:
        i = x.get("id") if isinstance(x, dict) else None
        if i not in esp or i in vistos:
            raise ErroOferta("resultado com id desconhecido ou repetido")
        vistos.add(i)
        e = esp[i]["esperado"]
        t = centavos(x.get("total")) - centavos(e["total"])
        ap = "aplicados" in x and sorted(map(str.upper, x["aplicados"])) != e["aplicados"]
        if t or ap:
            tipo = "cupom aceito ou recusado de forma diferente" if ap else "arredondamento" if abs(t) <= 5 else "valor"
            dif.append({"id": i, "tipo": tipo, "diferenca": reais(t), "entrada": esp[i]["entrada"], "esperado": e})
    return {"conferidos": len(vistos), "sem_resultado": len(esp) - len(vistos), "divergentes": len(dif), "divergencias": dif[:100]}


ORIGENS = ("simulacao_local", "ambiente_autorizado", "uso_normal")


def relatar(empresa, descricao, cenario_, impacto, origem, autorizacao=None, liberados=()):
    """Relato privado para a empresa."""
    if origem not in ORIGENS:
        raise ErroOferta(f"origem deve ser uma de {list(ORIGENS)}. Teste em loja real sem autorização não é aceito aqui; pare e descreva só o que viu no uso normal")
    if origem == "ambiente_autorizado" and not str(autorizacao or "").strip():
        raise ErroOferta("informe a referência da autorização por escrito")
    if any(not str(x or "").strip() for x in (empresa, descricao, impacto)):
        raise ErroOferta("informe empresa, descrição e impacto")
    from .linguagem import bloqueios
    b = bloqueios({"empresa": empresa, "descricao": descricao, "cenario": cenario_, "impacto": impacto, "autorizacao": autorizacao}, liberados or ())
    if b:
        return {"pronto": False, "relatorio": None, "bloqueios": b, "enviado": False, "orientacao": "Descreva o comportamento, sem atribuir intenção e sem dado pessoal."}
    como = {"simulacao_local": "simulação local, com a política pública, sem acesso ao seu sistema", "ambiente_autorizado": f"testes no ambiente autorizado ({autorizacao})", "uso_normal": "uso normal da loja, sem testes"}[origem]
    t = (f"Assunto: Possível falha em regra de desconto\n\nOlá, equipe da {empresa},\n\nEncontrei um comportamento nas regras de desconto que pode não ser o que vocês pretendiam. Escrevo em particular para que possam avaliar com calma.\n\n"
         f"O que acontece: {descricao}\n\nComo cheguei a isso: {como}.\n\nPara reproduzir no ambiente de testes de vocês:\n{cenario_ or '[descreva o cenário]'}\n\nImpacto possível: {impacto}\n\n"
         "Não usei isso para comprar e não divulguei. Se for uma escolha comercial, basta me dizer.\n\nPodem confirmar o recebimento e me dizer se preferem outro canal?\n\n[seu nome e contato]\n")
    return {"pronto": True, "relatorio": t, "bloqueios": [], "enviado": False, "como_enviar": ["use o canal de segurança da empresa ou o arquivo security.txt do site; na falta, a ouvidoria", "não publique nem comente em redes", "combine prazo antes de qualquer divulgação; 90 dias é prática comum, não lei"], "aviso": AUTORIZACAO}
