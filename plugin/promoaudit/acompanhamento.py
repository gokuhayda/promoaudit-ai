"""Acompanha uma manifestação a órgão público ou empresa: protocolo, prazos, exigências, comprovantes e complemento.

O arquivo do caso fica só no computador da pessoa. Nada é consultado nem enviado: quem abre o portal e protocola é ela.
"""
import json
import re
import secrets
from datetime import date, timedelta
from pathlib import Path

from . import linguagem, metodo
from .juridico import dados as juridico, prazos
from .tempo import ler_data

EVENTOS = {"mensagem": "mensagem enviada", "protocolo": "manifestação registrada", "prorrogacao": "o órgão prorrogou o prazo", "exigencia": "o órgão pediu complemento ou documento", "cumprimento": "a pessoa atendeu a uma exigência",
           "encaminhamento": "foi mandada a outro órgão", "resposta": "chegou resposta", "complemento": "a pessoa acrescentou fatos ou documentos", "recurso": "a pessoa recorreu", "encerramento": "o órgão encerrou ou arquivou"}
# (dias, de onde vem). Só o que foi conferido; o prazo escrito na notificação vale mais.
EXIGENCIA = {"falabr": (20, "Decreto 9.492/2018, art. 18, § 2º, na redação do Decreto 10.228/2020. Sem resposta, a manifestação é arquivada (§ 5º)")}
RECURSO = {"lai": (10, "Lei 12.527/2011, art. 15, contados da ciência da decisão")}
ESTADOS = ("respondido", "parcial", "negado", "sem_resposta", "outro_assunto")


class ErroCaso(ValueError):
    pass


def _arq(pasta, id_):
    if not re.fullmatch(r"adm_[0-9a-f]{12}", str(id_)):
        raise ErroCaso("identificador de caso inválido")
    return Path(pasta) / "manifestacoes" / f"{id_}.json"


def carregar(pasta, id_):
    a = _arq(pasta, id_)
    if not a.is_file():
        raise ErroCaso("caso não encontrado neste computador")
    return json.loads(a.read_text(encoding="utf-8"))


def _salvar(pasta, c):
    a = _arq(pasta, c["id"])
    a.parent.mkdir(parents=True, exist_ok=True)
    t = a.with_suffix(".tmp")
    t.write_text(json.dumps(c, ensure_ascii=False, indent=1), encoding="utf-8")
    t.replace(a)


def listar(pasta, hoje):
    d = Path(pasta) / "manifestacoes"
    cs = [json.loads(a.read_text(encoding="utf-8")) for a in sorted(d.glob("adm_*.json"))] if d.is_dir() else []
    return {"casos": [{"id": c["id"], "assunto": c["assunto"], "canal": c["canal"], "protocolo": c.get("protocolo"), "situacao": s["situacao"], "proximo_prazo": (s["prazos"] or [None])[0]} for c in cs for s in [situacao(c, hoje)]]}


def abrir(pasta, assunto, canal, pedidos, promocao=None):
    if canal not in juridico()["canais"]:
        raise ErroCaso(f"canal deve ser um de {sorted(juridico()['canais'])}")
    if not str(assunto or "").strip():
        raise ErroCaso("informe o assunto")
    metodo.acompanhar(pedidos, [])  # confere ids e textos
    c = {"id": "adm_" + secrets.token_hex(6), "assunto": str(assunto).strip()[:200], "canal": canal, "promocao": promocao, "pedidos": pedidos, "eventos": [], "respostas": {}}
    _salvar(pasta, c)
    return c


def registrar(pasta, id_, evento, arquivo=None):
    """`arquivo`: caminho do comprovante. Guarda nome e hash, não o arquivo."""
    from .casos import sha256_arquivo
    c = carregar(pasta, id_)
    if not isinstance(evento, dict) or evento.get("tipo") not in EVENTOS or not evento.get("data"):
        raise ErroCaso(f"evento precisa de data e tipo: {list(EVENTOS)}")
    if set(evento) - {"tipo", "data", "protocolo", "texto", "prazo_dias", "prazo_ate", "exigencia", "respondido", "orgao", "ciencia"}:
        raise ErroCaso("evento aceita: tipo, data, protocolo, texto, prazo_dias, prazo_ate, exigencia, respondido, orgao, ciencia")
    e = {**evento, "data": ler_data(evento["data"]).isoformat(), "n": len(c["eventos"]) + 1}
    t = e["tipo"]
    if t == "mensagem":
        raise ErroCaso("mensagem entra pelo registro de envio da correspondência")
    ini = next((x["data"] for x in c["eventos"] if x["tipo"] in ("protocolo", "mensagem")), None)
    if t != "protocolo" and ini is None:
        raise ErroCaso("registre primeiro o protocolo ou o envio")
    if t == "protocolo":
        if not str(e.get("protocolo") or "").strip():
            raise ErroCaso("informe o número do protocolo")
        if any(x["tipo"] == "protocolo" for x in c["eventos"]):
            raise ErroCaso("este caso já tem protocolo; outra manifestação é outro caso")
        c["protocolo"] = str(e["protocolo"]).strip()
    elif e["data"] < ini:
        raise ErroCaso("a data é anterior ao protocolo ou ao envio; confira")
    if e.get("prazo_ate"):
        e["prazo_ate"] = ler_data(e["prazo_ate"]).isoformat()
    elif t == "exigencia":
        n, base = (int(e["prazo_dias"]), "prazo escrito na notificação") if e.get("prazo_dias") else EXIGENCIA.get(c["canal"], (None, None))
        if n:
            e["prazo_ate"], e["base_do_prazo"] = (date.fromisoformat(e["data"]) + timedelta(days=n)).isoformat(), base
    if t == "exigencia" and not str(e.get("texto") or "").strip():
        raise ErroCaso("copie em texto o que foi pedido")
    if t == "cumprimento" and not any(x["n"] == e.get("exigencia") and x["tipo"] == "exigencia" for x in c["eventos"]):
        raise ErroCaso("em exigencia, informe o número do evento que foi atendido")
    if t == "resposta":
        r = e.get("respondido") or []
        metodo.acompanhar(c["pedidos"], r)  # exige pedido existente, situação válida e trecho
        for x in r:
            c["respostas"][str(x["id"])] = {**x, "evento": e["n"]}
    if arquivo:
        e["comprovante"] = {"arquivo": Path(arquivo).name, "sha256": sha256_arquivo(arquivo)}
    c["eventos"].append(e)
    c["eventos"].sort(key=lambda x: (x["data"], x["n"]))
    _salvar(pasta, c)
    return c


def situacao(c, hoje):
    hoje, ev = ler_data(hoje), c["eventos"]
    tipos = [x["tipo"] for x in ev]
    p = next((x for x in ev if x["tipo"] == "protocolo"), None) or next((x for x in ev if x["tipo"] == "mensagem"), None)
    base = {"id": c["id"], "assunto": c["assunto"], "canal": c["canal"], "protocolo": c.get("protocolo")}
    if not p:
        return {**base, "situacao": "preparando", "prazos": [], "exigencias_abertas": [], "comprovantes_que_faltam": [], "proximo_passo": ["empresa: 'correspondencia' confere o endereço, redige e registra o envio que você aprovar", "órgão: confira o texto com 'prontidao-protocolo', protocole você mesmo e registre o número e o comprovante"]}
    feitas = {x["exigencia"]: x["data"] for x in ev if x["tipo"] == "cumprimento"}
    abertas = [{"evento": x["n"], "pedido": x["texto"], "recebida_em": x["data"], "ate": x.get("prazo_ate"), "base": x.get("base_do_prazo", "data informada" if x.get("prazo_ate") else "o prazo está na notificação")} for x in ev if x["tipo"] == "exigencia" and x["n"] not in feitas]
    acomp = metodo.acompanhar(c["pedidos"], [{k: v for k, v in r.items() if k != "evento"} for r in c["respostas"].values()])
    pz = [{"o_que": f"atender à exigência do evento {x['evento']}", "de_quem": "seu", "ate": x["ate"], "base": x["base"]} for x in abertas if x["ate"]]
    resp = [x for x in ev if x["tipo"] == "resposta"]
    fim = "encerramento" in tipos
    pendentes = [x for x in acomp["itens"] if x["situacao"] not in ("respondido", "negado")]
    if (not resp or pendentes) and not fim and not abertas:
        # o pedido de complemento suspende a contagem, que é retomada quando a pessoa atende
        pausa, ate = 0, None  # exigências ao mesmo tempo suspendem uma vez só: soma a união dos períodos
        for a, z in sorted((date.fromisoformat(x["data"]), date.fromisoformat(feitas[x["n"]])) for x in ev if x["tipo"] == "exigencia"):
            a = max(a, ate) if ate else a
            if z > a:
                pausa += (z - a).days
            ate = max(z, ate) if ate else z
        z = prazos(c["canal"], (date.fromisoformat(p["data"]) + timedelta(days=max(0, pausa))).isoformat())
        if z.get("resposta_ate"):
            pr = [x for x in ev if x["tipo"] == "prorrogacao"]
            pz.append({"o_que": "resposta do órgão" if not resp else f"resposta do órgão ao que falta ({', '.join(str(x['id']) for x in pendentes)})", "de_quem": "do órgão", "ate": (pr[-1].get("prazo_ate") if pr else None) or (z["com_prorrogacao_ate"] if pr else z["resposta_ate"]), "base": f"estimativa a partir do protocolo ({z['norma']})" + (f", com {pausa} dia(s) de suspensão" if pausa > 0 else ""), **({} if pr else {"se_prorrogar": z["com_prorrogacao_ate"]})})
        msg = [x for x in ev if x["tipo"] == "mensagem" and x.get("prazo_ate")]
        if msg:
            pz.append({"o_que": "resposta ao e-mail", "de_quem": "da empresa ou do órgão", "ate": msg[-1]["prazo_ate"], "base": "prazo que você pediu; não é prazo legal"})
    if resp and c["canal"] in RECURSO and any(x["situacao"] in ("negado", "parcial", "outro_assunto") for x in acomp["itens"]) and "recurso" not in tipos:
        n, b = RECURSO[c["canal"]]
        pz.append({"o_que": "recorrer, se quiser", "de_quem": "seu", "ate": (ler_data(resp[-1].get("ciencia") or resp[-1]["data"]) + timedelta(days=n)).isoformat(), "base": b})
    for x in pz:
        x["dias"] = (date.fromisoformat(x["ate"]) - hoje).days
        x["vencido"] = x["dias"] < 0
    pz.sort(key=lambda x: (x["ate"], x["de_quem"]))
    falta = [f"evento {x['n']} ({EVENTOS[x['tipo']]})" for x in ev if x["tipo"] in ("protocolo", "exigencia", "cumprimento", "resposta", "recurso", "encerramento") and "comprovante" not in x]
    ab = acomp["em_aberto"]
    s = "encerrado" if fim else "aguardando você" if abertas else "respondido" if resp and not ab else "respondido em parte" if resp else "aguardando o órgão" if c.get("protocolo") else "aguardando resposta"
    passo = []
    if abertas:
        passo.append("atenda à exigência no próprio portal, só com o que foi pedido, e registre o cumprimento")
    if any(x["vencido"] and x["de_quem"] == "do órgão" for x in pz):
        passo.append("o prazo estimado do órgão passou: confira no portal se houve prorrogação antes de reclamar da demora")
    if any(x["vencido"] and x["o_que"] == "resposta ao e-mail" for x in pz):
        passo.append("o prazo que você pediu passou: 'correspondencia reiterar' repete só o que ficou em aberto; se persistir, o canal oficial, com o registro de contato anexado")
    if resp or fim:
        passo += acomp["proximo_passo"]
    if fim and ab:
        passo.append("encerrada com pedidos em aberto: leia o motivo; fato ou documento novo pode justificar outra manifestação que cite este protocolo")
    if (fim or any(x["situacao"] == "negado" for x in acomp["itens"])) and c["canal"] == "falabr":
        passo.append("se houve decisão em processo administrativo federal e você é parte ou é afetado por ela, cabe recurso em 10 dias da ciência (Lei 9.784/1999, arts. 58 e 59), salvo prazo próprio na notificação; na dúvida, pergunte à Defensoria")
    if "encaminhamento" in tipos:
        passo.append("pergunte o número do processo no órgão de destino")
    return {**base, "situacao": s, "prazos": pz, "exigencias_abertas": abertas, "pedidos": acomp["itens"], "comprovantes_que_faltam": falta, "proximo_passo": passo or ["aguarde; registre qualquer aviso com a data e o comprovante"],
            "linha_do_tempo": [{"n": x["n"], "data": x["data"], "evento": EVENTOS[x["tipo"]], **({"texto": x["texto"]} if x.get("texto") else {}), **({"comprovante": x["comprovante"]} if "comprovante" in x else {})} for x in ev],
            "nota": "Prazos em dias corridos, estimados. Vale a data que aparece no portal. " + acomp["leitura"]}


PISTAS = (("exigencia", r"complement(ar|acao)|solicita(mos|-se)|apresent(e|ar) (os|as|o|a|documentos)|e necessario que|favor (enviar|informar|anexar)|sob pena de"), ("prazo", r"\b\d{1,3} (\(\w+\) )?dias\b|\bate (o dia )?\d{1,2}/\d{1,2}|prorrog"),
          ("encaminhamento", r"encaminh|remetid|competencia de|orgao competente"), ("negativa", r"indefer|nao (e|sera) possivel|sigilo|negad|restri(to|cao)|classificad"), ("encerramento", r"arquiv|encerrad|concluid"),
          ("ato_administrativo", r"homologad|prestacao de contas|aprovad|regular(idade)?\b|nada consta|nao (foram|foi) (encontrad|constatad|identificad)"), ("recurso", r"recurso|recorrer|reconsidera"))
_VAZIAS = set("para como quais qual pela pelo sobre entre cada esse essa este esta isso numero numeros informe informar copia pedido solicito dados sem com por que dos das nos nas uma foram foi ser seu sua".split())


def pistas(texto, pedidos):
    """Marca trechos da resposta para leitura. Não decide se o pedido foi atendido."""
    fr = [f.strip() for f in re.split(r"(?<=[.;!?])\s+|\n+", texto) if len(f.strip()) > 8]
    r = {}
    for i, f in enumerate(fr):
        p = linguagem.plano(f)
        for t, reg in PISTAS:
            if re.search(reg, p):
                r.setdefault(t, []).append({"frase": i + 1, "trecho": f[:300]})
    raiz = lambda t: {w[:6] for w in re.findall(r"[a-z]{4,}", linguagem.plano(t)) if w not in _VAZIAS}
    por = {}
    for x in pedidos:
        k = raiz(x["texto"])
        n = sorted(((len(k & raiz(f)), -i) for i, f in enumerate(fr)), reverse=True)[:3]
        por[str(x["id"])] = [{"frase": 1 - i, "trecho": fr[-i][:300]} for q, i in n if q and q >= min(2, len(k))]
    return {"pistas": {k: v[:8] for k, v in r.items()}, "onde_ler_cada_pedido": por, "sem_trecho_parecido": [k for k, v in por.items() if not v],
            "como_usar": "São pontos de leitura, por palavra. Leia a resposta inteira, diga a situação de cada pedido e copie o trecho. 'Homologado' ou 'nada consta' fala do ato, não responde à conta."}


def complementar(c, fatos, documentos=(), liberados=(), hoje=None):
    """Minuta que cita o protocolo e repete só o que ficou em aberto. Não envia."""
    if not c.get("protocolo"):
        raise ErroCaso("sem protocolo não há o que complementar")
    s = situacao(c, hoje or date.today())
    ab = [x for x in s["pedidos"] if x["situacao"] != "respondido"]
    ex = s["exigencias_abertas"]
    L = [f"Complemento à manifestação de protocolo {c['protocolo']}.", "", f"Assunto: {c['assunto']}." + (f" Promoção: {c['promocao']}." if c.get("promocao") else "")]
    if ex:
        L += ["", "Em atenção ao que foi solicitado:", *(f"- {x['pedido']}" for x in ex)]
    L += ["", "Informo:", str(fatos or "").strip() or "[o que há de novo, com data e fonte]"]
    if documentos:
        L += ["", "Documentos juntados:", *(f"- {d}" for d in documentos)]
    if ab and c["respostas"]:
        L += ["", "Permanecem sem resposta os pedidos abaixo, na numeração original:", *(f"{x['id']}. {x['pedido']}" + {"parcial": " (respondido em parte)", "negado": " (negado; peço o fundamento)", "outro_assunto": " (a resposta tratou de outro ponto)"}.get(x["situacao"], "") for x in ab)]
    L += ["", "Pode haver explicação que eu desconheça. Peço apenas o esclarecimento, sem dados pessoais de participantes."]
    t = "\n".join(L)
    b = linguagem.bloqueios({"complemento": t}, liberados or ())
    if b:
        return {"pronto": False, "rascunho": None, "bloqueios": b, "enviado": False}
    return {"pronto": bool(str(fatos or "").strip()), "rascunho": t, "caracteres": len(t), "bloqueios": [], "enviado": False, "antes_de_enviar": ["use a opção de complementar do próprio protocolo, se o portal oferecer; abrir outra manifestação igual costuma ser tratado como duplicada", "leia tudo e confira o que é apresentado como fato"]}
