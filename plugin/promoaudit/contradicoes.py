"""Compara o que cada fonte afirma sobre o mesmo ponto: vídeo, anúncio, regulamento, carrinho.

Quem assiste, transcreve e anota é a pessoa ou o agente. Aqui só se confronta o que foi anotado.
"""
import re
import unicodedata
from decimal import Decimal

from .ofertas import ErroOferta, centavos
from .tempo import ler_data

TIPOS = ("data", "dinheiro", "percentual", "numero", "texto")


def _texto(v):
    t = unicodedata.normalize("NFKD", str(v)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def valor(tipo, v):
    try:
        if tipo == "data":
            return ler_data(v).isoformat()
        if tipo == "dinheiro":
            return centavos(v)
        if tipo in ("percentual", "numero"):
            t = str(v).replace("%", "").strip()
            if tipo == "numero" and re.fullmatch(r"\d{1,3}(\.\d{3})+", t):
                t = t.replace(".", "")
            d = Decimal(t.replace(",", "."))
            if not d.is_finite():
                raise ValueError
            return d
        return _texto(v)
    except (ValueError, ArithmeticError) as e:
        raise ErroOferta(f"valor '{v}' não serve para o tipo {tipo}") from e


def confrontar(alegacoes):
    if not isinstance(alegacoes, list) or not 2 <= len(alegacoes) <= 500:
        raise ErroOferta("informe de 2 a 500 alegações")
    campos = {}
    for i, a in enumerate(alegacoes, 1):
        if not isinstance(a, dict) or any(not str(a.get(k) or "").strip() for k in ("campo", "valor", "fonte", "onde")):
            raise ErroOferta(f"alegação {i}: informe campo, valor, fonte e onde (minuto do vídeo, item ou página)")
        t = a.get("tipo", "texto")
        if t not in TIPOS:
            raise ErroOferta(f"tipo deve ser um de {list(TIPOS)}")
        c = campos.setdefault(_texto(a["campo"]), {"tipo": t, "nome": a["campo"], "valores": {}, "fontes": set()})
        if c["tipo"] != t:
            raise ErroOferta(f"o campo '{a['campo']}' aparece com tipos diferentes")
        c["fontes"].add(str(a["fonte"]))
        c["valores"].setdefault(valor(t, a["valor"]), []).append({k: str(a[k]) for k in ("valor", "fonte", "onde")} | ({"trecho": str(a["trecho"])[:300]} if a.get("trecho") else {}) | ({"incerto": True} if a.get("incerto") else {}))
    dif, igual, so = [], [], []
    for c in campos.values():
        if len(c["valores"]) > 1:
            itens = [x for v in c["valores"].values() for x in v]
            firmes = {k for k, v in c["valores"].items() if any(not x.get("incerto") for x in v)}
            dif.append({"campo": c["nome"], "versoes": itens, "situacao": "divergencia" if len(firmes) > 1 else "conferir_transcricao", "comparacao": "textual: leia, pode ser só outra forma de dizer" if c["tipo"] == "texto" else "exata"})
        elif len(c["fontes"]) > 1:
            igual.append(c["nome"])
        else:
            so.append(c["nome"])
    return {"divergencias": dif, "coincidem": igual, "em_uma_fonte_so": so, "explicacoes_a_testar": ["aditamento entre uma peça e outra", "promoções ou versões diferentes", "erro de transcrição ou de leitura de tela", "corte ou edição do vídeo"] if dif else [],
            "nao_significa": "Divergência entre peças não demonstra intenção de enganar. Guarde o original, com endereço, data e hash."}
