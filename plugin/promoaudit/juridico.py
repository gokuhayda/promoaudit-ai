"""Informação jurídica geral, canais, prazos e rascunhos. Nada é enviado; tudo passa por revisão humana."""
import json
import re
from datetime import timedelta
from importlib import resources

from .tempo import ler_data

LIMITES = [re.compile(p, re.I) for p in (
    r"\b(posso|devo|vale a pena)\b.*\b(process|acionar|entrar com)", r"\b(quanto|qual valor)\b.*\b(receb|ganh|indeniza|dano)",
    r"\b(escrev|redij|fa[cç]a|elabor|prepar)\w*\b.*\b(peti[cç][aã]o|inicial|a[cç][aã]o judicial|recurso|contrato)", r"\b(tenho|teria)\b.*\b(direito|chance)s?\b.*\b(indeniza|ganhar|dano moral)",
    r"\bminha causa\b|\bmeu processo\b")]


def dados():
    return json.loads(resources.files("promoaudit").joinpath("dados/juridico.json").read_text(encoding="utf-8"))


def fora_do_limite(pergunta):
    """Pedidos que são próprios de advogado: avaliar o caso, estimar valor, redigir peça."""
    if pergunta and any(r.search(pergunta) for r in LIMITES):
        return {"recusado": True, "motivo": "Isto pede avaliação do seu caso, o que só advogado ou Defensoria pode fazer. Sou um programa.",
                "posso_ajudar_com": ["organizar documentos e datas", "explicar a lei em termos gerais", "indicar canais oficiais"],
                "encaminhar": [dados()["canais"][c] for c in ("defensoria", "juizado")]}
    return None


def normas(tema=None, na_data=None, hoje=None):
    """As que valiam na data do fato; sem data, as que valem hoje. Norma revogada só aparece na data em que valia."""
    d = dados()
    ref = ler_data(na_data or hoje) if na_data or hoje else None
    r = [n for n in d["normas"] if (not tema or tema in n["temas"] or tema.lower() in n["nome"].lower())
         
         and (ler_data(n["vigencia_inicio"]) <= ref <= ler_data(n.get("vigencia_fim") or "9999-12-31") if ref else not n.get("vigencia_fim"))]
    return {"normas": r, "temas": sorted({t for n in d["normas"] for t in n["temas"]}), "aviso": d["aviso"],
            "data_considerada": ref.isoformat() if ref else None,
            "nota": "O filtro usa início e fim de vigência da norma, não de cada artigo. A redação pode ter mudado: confira a da época." if na_data else None}


def canais(achado):
    d = dados()
    e = d["encaminhamento"].get(achado)
    if not e:
        raise ValueError(f"achado deve ser um de {sorted(d['encaminhamento'])}")
    return {"achado": achado, "antes": e["antes"], "canais": [{"id": c, **d["canais"][c]} for c in e["ordem"]],
            "minuta_sugerida": {"denuncia": "falabr"}.get(e["minuta"], e["minuta"]), "aviso": d["aviso"]}


def prazos(canal, inicio):
    c = dados()["canais"].get(canal)
    if not c:
        raise ValueError(f"canal deve ser um de {sorted(dados()['canais'])}")
    if not c["prazo_dias"]:
        return {"canal": c["nome"], "prazo": None, "nota": c["obs"]}
    d, n = ler_data(inicio), c["prazo_dias"]
    extra = 10 if canal == "lai" else 30
    return {"canal": c["nome"], "norma": c["norma"], "inicio": d.isoformat(), "resposta_ate": (d + timedelta(days=n)).isoformat(),
            "com_prorrogacao_ate": (d + timedelta(days=n + extra)).isoformat(),
            "nota": "Estimativa em dias corridos. Vale a data que aparece no seu protocolo."}


CAMPOS = ("promocao", "certificado", "empresa", "fatos", "nome")


def minuta(tipo, liberados=(), **campos):
    """Monta o rascunho. Com bloqueio em qualquer campo, inclusive o nome, não há rascunho."""
    if tipo not in ("esclarecimento", "lai", "denuncia", "procon", "notificacao"):
        raise ValueError("tipo de minuta desconhecido")
    if set(campos) - set(CAMPOS):
        raise ValueError(f"campos não previstos: {sorted(set(campos) - set(CAMPOS))}")
    from . import linguagem
    v = {c: str(campos.get(c) or "").strip() for c in CAMPOS}
    r = {"tipo": tipo, "faltam": [c for c in CAMPOS if not v[c]], "enviado": False}
    b = linguagem.bloqueios({c: x for c, x in v.items() if x}, liberados or ())
    if b:
        return {**r, "pronto": False, "rascunho": None, "bloqueios": b, "orientacao": "Nada foi perdido. Troque acusação por fato (o que viu, onde, quando). CPF, e-mail e telefone vão nos campos próprios do canal, não no texto."}
    t = resources.files("promoaudit").joinpath(f"dados/minutas/{tipo}.md").read_text(encoding="utf-8")
    return {**r, "pronto": True, "rascunho": re.sub(r"\{(\w+)\}", lambda m: v[m[1]] or f"[{m[1]}]", t), "bloqueios": [], "liberados_pela_pessoa": list(liberados or ()),
            "aviso": "Rascunho para você revisar e enviar, se quiser. O programa não envia nada."}
