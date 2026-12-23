"""Relatório reproduzível em Markdown, HTML ou JSON, separando fato, cálculo, hipótese e lacuna."""
import html
import json
import re

from . import __version__, linguagem
from .avaliacao import CLASSES
from .divulgacao import RODAPE_EN, RODAPE_PT

NAO_SIGNIFICA = ["Não é acusação nem prova de fraude.", "Não diz o que alguém quis fazer.", "Não é decisão judicial nem posição oficial.",
                 "Não substitui a ata, a prestação de contas nem a decisão do órgão público."]
SECOES = (("fatos", "Fatos documentados"), ("calculo", "Cálculo"), ("hipoteses", "Hipóteses"), ("contraevidencias", "Evidências contrárias"), ("lacunas", "O que falta saber"))


def validar(r):
    erros = [f"falta {k}" for k in ("titulo", "classe", "fatos", "lacunas") if not r.get(k)]
    erros += [f"{k} deve ser uma lista" for k, _ in SECOES if not isinstance(r.get(k, []), list)]
    for i, f in enumerate(r.get("fatos") or []):
        if not isinstance(f, dict) or not f.get("texto") or not f.get("fonte"):
            erros.append(f"fato {i + 1} sem texto ou sem fonte")
    if r.get("classe") not in (None, "CONSISTENT") and not r.get("contraevidencias"):
        erros.append("liste as contraevidências, ou diga o que procurou e não achou")
    if r.get("classe") and r["classe"] not in CLASSES + ("REQUIRES_CLARIFICATION",):
        erros.append(f"classe deve ser uma de {[*CLASSES, 'REQUIRES_CLARIFICATION']}")
    estranhos = sorted(set(map(str, r)) - {"titulo", "classe", "resposta_da_promotora", "liberados", *(k for k, _ in SECOES)})
    if estranhos:
        erros.append(f"campos não previstos: {estranhos}")
    return erros + linguagem.bloqueios(r)


def gerar(r, formato="md"):
    erros = validar(r)
    if erros:
        raise ValueError("; ".join(erros))
    r = {**{k: v for k, v in r.items() if k != "liberados"}, "versao_motor": __version__, "nao_significa": NAO_SIGNIFICA, "rodape": RODAPE_PT, "footer": RODAPE_EN,
         "resposta_da_promotora": r.get("resposta_da_promotora") or "ainda não solicitada ou não recebida"}
    if formato == "json":
        return json.dumps(r, ensure_ascii=False, indent=2)
    linhas = [f"# {r['titulo']}", f"**Classificação:** {r['classe']}", f"**Resposta da promotora:** {r['resposta_da_promotora']}"]
    for k, t in SECOES:
        linhas.append(f"## {t}")
        for x in r.get(k) or ["Nada registrado."]:
            linhas.append(f"- {x['texto']} (fonte: {x['fonte']})" if isinstance(x, dict) else f"- {x}")
    linhas += ["## O que isto não significa"] + [f"- {x}" for x in NAO_SIGNIFICA] + [f"Gerado por PromoAudit AI {__version__}.", RODAPE_PT, RODAPE_EN]
    if formato == "md":
        saida = []
        for i, l in enumerate(linhas):
            if i and not (l.startswith("- ") and linhas[i - 1].startswith("- ")):
                saida.append("")
            saida.append(re.sub(r"[\r\n]+", " ", l))
        return "\n".join(saida) + "\n"
    if formato != "html":
        raise ValueError("formato deve ser md, html ou json")
    corpo, lista = [], False
    for l in linhas:
        if lista and not l.startswith("- "):
            corpo.append("</ul>")
            lista = False
        if l.startswith("- "):
            if not lista:
                corpo.append("<ul>")
                lista = True
            corpo.append(f"<li>{html.escape(l[2:])}</li>")
        elif l.startswith("#"):
            n = 1 if l.startswith("# ") else 2
            corpo.append(f"<h{n}>{html.escape(l.lstrip('# '))}</h{n}>")
        else:
            m = re.match(r"\*\*(.+?)\*\* (.*)", l, re.S)
            corpo.append(f"<p><strong>{html.escape(m[1])}</strong> {html.escape(m[2])}</p>" if m else f"<p>{html.escape(l)}</p>")
    return ('<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
            f"<title>{html.escape(r['titulo'])}</title><style>body{{font:16px/1.6 system-ui,sans-serif;max-width:46rem;margin:2rem auto;"
            "padding:0 1rem;color:#102238}h1{font-size:1.6rem}h2{font-size:1.15rem;margin-top:1.8rem}</style></head><body>"
            + "".join(corpo) + "</body></html>\n")
