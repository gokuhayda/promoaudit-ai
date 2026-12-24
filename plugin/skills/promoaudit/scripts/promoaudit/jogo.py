"""PromoAudit Quest: pontos, níveis, medalhas, figurinhas, troféus, ovos e academia, num só percurso guardado aqui.

Ganha quem confere, refuta, se abstém ou acha o próprio erro. Suspeita, denúncia e quantidade de envio não valem ponto. O arquivo tem
selo: mudança à mão aparece. O selo não impede quem controla o computador; por isso nada aqui é certificação de terceiro.
"""
import hashlib
import hmac
import json
from importlib import resources
from pathlib import Path

from . import quest
from .correspondencia import _chave

XP = {"desafio": 100, "trilha": 50, "academia": 100, "ovo": 50, "descoberta": 0}  # descoberta é declarada pela pessoa, sem conferência: rende selo, não ponto


class ErroJogo(ValueError):
    pass


def dados():
    return json.loads(resources.files("promoaudit").joinpath("dados/quest.json").read_text(encoding="utf-8"))


def _arq(pasta):
    return Path(pasta) / "quest.json"


def _selo(k, e):
    return hmac.new(k, json.dumps(e, sort_keys=True, ensure_ascii=False).encode(), hashlib.sha256).hexdigest()


def carregar(pasta):
    """Eventos {tipo, id, ...}. Arquivo mexido fora do programa não conta: volta vazio, com aviso, e o original fica guardado."""
    a = _arq(pasta)
    if not a.is_file():
        return [], None
    try:
        d = json.loads(a.read_text(encoding="utf-8"))
        ev, k = d["eventos"], _chave(pasta)
        if k and hmac.compare_digest(str(d.get("selo")), _selo(k, ev)):
            return ev, None
    except (ValueError, KeyError, TypeError):
        pass
    return [], "o arquivo do percurso mudou fora do programa, ou a chave deste computador é outra; ele não conta. Refaça as etapas ou importe uma cópia exportada"


def salvar(pasta, ev):
    a = _arq(pasta)
    if a.is_file() and carregar(pasta)[1]:
        a.replace(a.with_suffix(".rejeitado.json"))
    k = _chave(pasta, True)
    t = a.with_suffix(".tmp")
    t.write_text(json.dumps({"versao": 1, "eventos": ev, "selo": _selo(k, ev)}, ensure_ascii=False, indent=1), encoding="utf-8")
    t.replace(a)


def marcar(pasta, tipo, id_, hoje=None, **extra):
    """Registra uma vez só. Devolve o que acabou de ser conquistado."""
    ev, _ = carregar(pasta)
    antes = resumo(ev)
    if any(e["tipo"] == tipo and e["id"] == id_ for e in ev):
        return {"novo": False, "ganhou": []}
    ev.append({"tipo": tipo, "id": id_, **({"em": str(hoje)} if hoje else {}), **extra})
    salvar(pasta, ev)
    d = resumo(ev)
    g = [{"tipo": c, **x} for c in ("medalhas", "figurinhas", "trofeus", "ocultas") for x in d[c] if x["id"] not in {y["id"] for y in antes[c]}]
    if d["nivel"]["numero"] > antes["nivel"]["numero"]:
        g.append({"tipo": "nivel", **d["nivel"]})
    return {"novo": True, "pontos": XP.get(tipo, 0), "ganhou": g}


def errou(pasta, id_):
    """Lembra que houve um erro honesto: corrigir-se depois vale uma conquista."""
    ev, _ = carregar(pasta)
    if not any(e["tipo"] == "erro" and e["id"] == id_ for e in ev):
        ev.append({"tipo": "erro", "id": id_})
        salvar(pasta, ev)


def _cumpre(c, ev):
    """Critério {tipo, ids|minimo, conclusao}; lista = todos."""
    if isinstance(c, list):
        return all(_cumpre(x, ev) for x in c)
    if c["tipo"] == "corrigiu":
        er = {e["id"] for e in ev if e["tipo"] == "erro"}
        return any(e["tipo"] == "desafio" and e["id"] in er for e in ev)
    s = {e["id"] for e in ev if e["tipo"] == c["tipo"] and ("conclusao" not in c or e.get("conclusao") in c["conclusao"])}
    return set(c["ids"]) <= s if "ids" in c else len(s) >= c["minimo"]


def resumo(ev):
    d = dados()
    pts = sum(XP.get(e["tipo"], 0) for e in ev)
    niv = [n for n in d["niveis"] if pts >= n["de"]][-1]
    prox = next((n for n in d["niveis"] if n["de"] > pts), None)
    tem = lambda c: [{"id": x["id"], "nome": x["nome"], "en": x["en"]} for x in d[c] if _cumpre(x["criterio"], ev)]
    q = lambda t: sum(e["tipo"] == t for e in ev)
    return {"pontos": pts, "nivel": {"numero": niv["numero"], "titulo": niv["titulo"], "en": niv["en"]}, "faltam_para_o_proximo": prox["de"] - pts if prox else 0, "medalhas": tem("medalhas"), "figurinhas": tem("figurinhas"), "trofeus": tem("trofeus"), "ocultas": tem("ocultas"),
            "feitos": {t: sorted(e["id"] for e in ev if e["tipo"] == t) for t in XP}, "contagem": {t: q(t) for t in XP}}


def painel(pasta):
    d, (ev, aviso) = dados(), carregar(pasta)
    r = resumo(ev)
    return {**r, "de_quantos": {c: len(d[c]) for c in ("medalhas", "figurinhas", "trofeus", "ocultas", "ovos")}, **({"atencao": aviso} if aviso else {}), "ovos_achados": r["contagem"]["ovo"],
            "nota": "Guardado só neste computador. Todo desfecho certo vale o mesmo: confirmar que está regular rende tanto quanto achar diferença. Suspeita não vale ponto."}


def ovo(pasta, id_, resposta, hoje=None):
    d = next((o for o in dados()["ovos"] if o["id"] == str(id_).upper()), None)
    if not d:
        raise ErroJogo("ovo inexistente: são OVO-01 a OVO-12")
    t = quest.abrir(d["bloco"], resposta)
    if t is None:
        return {"certo": False, "dica": f"peça uma dica: quest dica {d['id']} 1"}
    return {"certo": True, "ovo": d["id"], "texto": t, **marcar(pasta, "ovo", d["id"], hoje)}


def dica(id_, n=1):
    d = next((o for o in dados()["ovos"] if o["id"] == str(id_).upper()), None)
    if not d or not 1 <= int(n) <= 3:
        raise ErroJogo("use OVO-01 a OVO-12 e dica 1, 2 ou 3")
    return {"ovo": d["id"], "superficie": d["superficie"], "dica": d["dicas"][int(n) - 1], "nota": "A terceira dica diz o caminho inteiro, sem precisar de imagem, som ou Git."}


def aula(pasta, nivel=None, resposta=None, hoje=None):
    d = dados()["academia"]
    if nivel is None:
        ev, _ = carregar(pasta)
        f = {e["id"] for e in ev if e["tipo"] == "academia"}
        return {"academia": [{"nivel": x["nivel"], "titulo": x["titulo"], "objetivo": x["objetivo"], "feito": x["nivel"] in f} for x in d], "como": "promoaudit aprender 1; depois, promoaudit aprender 1 SUA_RESPOSTA"}
    a = next((x for x in d if x["nivel"] == str(nivel)), None)
    if not a:
        raise ErroJogo("níveis de 1 a 5")
    if resposta is None:
        return {k: a[k] for k in ("nivel", "titulo", "objetivo", "conceitos", "comandos", "exercicio", "reflita", "guia")}
    t = quest.abrir(a["bloco"], resposta)
    if t is None:
        return {"certo": False, "dica": a["dica"]}
    return {"certo": True, "explicacao": t, **marcar(pasta, "academia", a["nivel"], hoje)}


def exportar(pasta):
    from . import certificado as C
    ev, av = carregar(pasta)
    if av:
        raise ErroJogo(av)
    k = C.chave(pasta)
    d = {"formato": "promoaudit-quest-1", "eventos": ev, "chave": C._did(C.publica(k))}
    return {**d, "assinatura": C._b58(C.assinar(k, C.jcs(d).encode()))}


def importar(pasta, d):
    """Junta com o que já existe. A assinatura mostra que a cópia não mudou no caminho, não que o percurso é verdadeiro."""
    from . import certificado as C
    try:
        s = C._de58(d["assinatura"])
        corpo = {x: d[x] for x in ("formato", "eventos", "chave")}
        pub = C._de58(d["chave"][9:])[2:]
        ok = d["formato"] == "promoaudit-quest-1" and C.assinatura_vale(pub, C.jcs(corpo).encode(), s)
    except (KeyError, TypeError, ValueError):
        ok = False
    if not ok:
        raise ErroJogo("a cópia mudou depois de exportada, ou não é do PromoAudit")
    from . import desafios
    q, ds = dados(), [x["id"] for x in desafios.carregar()["desafios"]]
    validos = {("ovo", o["id"]) for o in q["ovos"]} | {("academia", a["nivel"]) for a in q["academia"]} | {("trilha", e["id"]) for e in quest.carregar()["etapas"]} | {(t, i) for t in ("desafio", "erro") for i in ds}
    ev, _ = carregar(pasta)
    tem, n = {(e["tipo"], e["id"]) for e in ev}, 0
    for e in corpo["eventos"] if isinstance(corpo["eventos"], list) else ():
        x = (str(e.get("tipo")), str(e.get("id"))) if isinstance(e, dict) else None
        if x and x not in tem and (x in validos or x[0] == "descoberta" and len(x[1]) <= 1000):
            ev.append({**{k: str(v)[:100] for k, v in e.items() if k in ("em", "conclusao")}, "tipo": x[0], "id": x[1]})
            tem.add(x)
            n += 1
    salvar(pasta, ev)
    return {"importados": n, "total": len(ev)}


def hall(pasta, apelido, conta=None):
    """Arquivo para a pessoa mandar, se quiser, por pedido de mudança. Só apelido e contagem; nada é enviado."""
    from .linguagem import exigir
    from . import certificado as C
    p = painel(pasta)
    if p.get("atencao"):
        raise ErroJogo(p["atencao"])
    r = {"apelido": " ".join(str(apelido).split())[:40], "nivel": p["nivel"]["numero"], "pontos": p["pontos"], "medalhas": [m["id"] for m in p["medalhas"]], **({"github": str(conta).lstrip("@")[:39]} if conta else {})}
    if not r["apelido"]:
        raise ErroJogo("escolha um apelido")
    exigir(r)
    k = C.chave(pasta)
    r["chave"] = C._did(C.publica(k))
    return {"arquivo": r["apelido"].lower().replace(" ", "-") + ".json", "conteudo": {**r, "assinatura": C._b58(C.assinar(k, C.jcs(r).encode()))}, "como": "se quiser aparecer no mural, ponha este arquivo em submissions/hall/ e abra um pedido de mudança. É voluntário, e dá para sair quando quiser", "enviado": False}
