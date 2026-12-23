"""Desafios independentes, com pontuação igual para todo tipo de desfecho."""
import html
import json
from importlib import resources

from . import metodo, quest
from .divulgacao import RODAPE_PT

CONCLUSOES = ["regular", "divergente", "ambiguo", "sem_dados"]
PONTOS = 100
SELOS = {"regular": "Confirmou o que estava certo", "divergente": "Demonstrou uma divergência", "ambiguo": "Reconheceu a ambiguidade", "sem_dados": "Soube se abster"}


def carregar():
    return json.loads(resources.files("promoaudit").joinpath("dados/desafios.json").read_text(encoding="utf-8"))


def _arq(pasta):
    return pasta / "progresso.json"


def progresso(pasta):
    a = _arq(pasta)
    feitos = json.loads(a.read_text(encoding="utf-8")) if a.exists() else {}
    total = len(carregar()["desafios"])
    return {"resolvidos": len(feitos), "total": total, "pontos": PONTOS * len(feitos), "selos": sorted({SELOS[c] for c in feitos.values()}),
            "desafios": sorted(feitos), "descobertas": reconhecimentos(pasta), "nota": "Guardado só neste computador. Todo desfecho vale o mesmo."}


def _registro(pasta):
    a = pasta / "descobertas.json"
    return json.loads(a.read_text(encoding="utf-8")) if a.exists() else []


def reconhecimentos(pasta):
    """Conta por tipo de contribuição. Não há ponto por suspeita, e confirmar regularidade conta igual."""
    c = {}
    for x in _registro(pasta):
        if x["reconhecimento"]:
            c[x["reconhecimento"]] = c.get(x["reconhecimento"], 0) + 1
    return c


def descoberta(pasta, achado, conhecidos=(), registrar=False):
    """Compara com o registro local e com uma lista recebida (a da comunidade, por exemplo)."""
    ls = _registro(pasta)
    r = metodo.novidade(achado, [x["achado"] for x in ls] + list(conhecidos or []))
    if registrar and r["tipo"] and r["tipo"] != "repetido":
        ls.append({"achado": achado, "tipo": r["tipo"], "reconhecimento": r["reconhecimento"]})
        (pasta / "descobertas.json").write_text(json.dumps(ls, ensure_ascii=False, indent=1), encoding="utf-8")
        r["registrado"] = "só neste computador"
    return r


def jogar(pasta, numero=None, conclusao=None, resposta=None):
    ds = {d["id"]: d for d in carregar()["desafios"]}
    if numero is None:
        return {"desafios": {i: d["titulo"] for i, d in ds.items()}, "como": "veja um desafio pelo número; responda com conclusão e, se houver, o número calculado"}
    d = ds.get(str(numero).zfill(2))
    if not d:
        raise ValueError("desafio inexistente")
    if conclusao is None:
        return {k: d[k] for k in ("id", "titulo", "texto", "pede_numero")} | {"conclusoes": CONCLUSOES}
    if conclusao not in CONCLUSOES:
        raise ValueError(f"conclusão deve ser uma de {CONCLUSOES}")
    if d["pede_numero"] and not resposta:
        raise ValueError("este desafio pede também o número calculado")
    t = quest.abrir(d["bloco"], conclusao + (resposta or "" if d["pede_numero"] else ""))
    if t is None:
        return {"certo": False, "dica": "Releia o regulamento e tente derrubar a sua conclusão."}
    feitos = json.loads(_arq(pasta).read_text(encoding="utf-8")) if _arq(pasta).exists() else {}
    feitos[d["id"]] = conclusao
    _arq(pasta).write_text(json.dumps(feitos), encoding="utf-8")
    return {"certo": True, "selo": SELOS[conclusao], "pontos": PONTOS, "explicacao": t, "progresso": progresso(pasta)}


def cartao(p, participante):
    """Cartão sem resposta e sem nome de empresa."""
    from .linguagem import exigir
    exigir({"participante": participante})
    n = html.escape(participante[:40])
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 630" role="img" aria-labelledby="t d"><title id="t">Cartão PromoAudit Quest</title><desc id="d">{n} resolveu {p["resolvidos"]} de {p["total"]} desafios.</desc><rect width="1200" height="630" fill="#102238"/><g fill="none" stroke-linecap="round" stroke-linejoin="round"><circle cx="160" cy="170" r="60" stroke="#38bdf8" stroke-width="16"/><path d="M204 214l56 56" stroke="#38bdf8" stroke-width="20"/><path d="M128 170l22 22 44-50" stroke="#4ade80" stroke-width="14"/></g><g fill="#fff" font-family="system-ui,sans-serif"><text x="310" y="190" font-size="54" font-weight="700">{n}</text><text x="100" y="390" font-size="92" font-weight="700">{p["resolvidos"]} de {p["total"]}</text><text x="100" y="450" font-size="36" fill="#bfd3e6">desafios resolvidos no PromoAudit Quest</text><text x="100" y="560" font-size="28" fill="#bfd3e6">Reconhece participação em desafios inventados. Não prova nada sobre promoção real.</text><text x="100" y="600" font-size="22" fill="#bfd3e6">{RODAPE_PT}</text></g></svg>\n'''
