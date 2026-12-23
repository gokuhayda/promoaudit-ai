"""Divulgação responsável: classificação do achado, checagem de evidências, contraditório e rascunho para compartilhar.

O programa prepara e confere. Quem decide divulgar é a pessoa que investigou. Nada é publicado daqui.
"""
import hashlib
import json
import os
import re
import unicodedata
from pathlib import Path
from urllib.parse import urlsplit

from . import linguagem
from .tempo import ler_data

RODAPE_PT = "O PromoAudit AI pode cometer erros. Verifique os resultados em fontes oficiais."
RODAPE_EN = "PromoAudit AI can make mistakes. Check the results against official sources."

AVISO_PT = [
    "Esta ferramenta dá apoio à investigação e ao cálculo.",
    "Seus resultados não são decisão judicial nem declaração oficial de fraude.",
    "Divulgar um achado é decisão e responsabilidade de quem divulga, sem afastar as responsabilidades legais que caibam aos mantenedores.",
    "Possível irregularidade deve ser levada às autoridades competentes.",
    "Nenhuma denúncia ou acusação é publicada automaticamente."]
AVISO_EN = [
    "This tool supports investigation and calculation.",
    "Its results are not court decisions or official findings of fraud.",
    "Publishing a finding is the decision and responsibility of whoever publishes it, without removing any legal duties the maintainers may have.",
    "Possible irregularities should be taken to the competent authorities.",
    "No complaint or accusation is ever published automatically."]

NIVEIS = {
    "sem_inconsistencia": (0, "Nenhuma inconsistência identificada no escopo analisado", "No inconsistency found within the scope examined"),
    "evidencias_insuficientes": (1, "Evidências insuficientes", "Insufficient evidence"),
    "lacuna_documental": (2, "Lacuna documental", "Gap in the documents"),
    "divergencia_reproduzivel": (3, "Divergência matemática reproduzível", "Reproducible mathematical discrepancy"),
    "erro_comprovado": (4, "Erro comprovado documentalmente", "Error shown by documents"),
    "indicios": (5, "Indícios de possível irregularidade", "Signs of a possible irregularity"),
    "nao_conformidade": (6, "Não conformidade regulamentar demonstrada", "Demonstrated breach of the rules"),
    "fraude_reconhecida": (7, "Fraude reconhecida por autoridade competente", "Fraud recognised by a competent authority")}
TIPOS = ("regulamento", "aditamento", "extracao", "resultado", "ata", "lista_elegiveis", "resposta_formal", "errata", "decisao_autoridade", "calculo", "outro")
OFICIAIS = (".gov.br", ".jus.br", ".mp.br", ".leg.br", ".def.br")
NINGUEM = {"", "nenhum", "nenhuma", "ninguem", "nao", "n/a", "na", "x", "-", "eu", "ia", "claude", "chatgpt", "gemini", "promoaudit", "desconhecido"}


class ErroDivulgacao(ValueError):
    pass


def sem_acento(t):
    t = unicodedata.normalize("NFKD", str(t))
    return "".join(c for c in t if not unicodedata.combining(c) and unicodedata.category(c) != "Cf").lower()


def _oficial(url):
    u = urlsplit(str(url or ""))
    h = (u.hostname or "").lower()
    return u.scheme == "https" and any(h.endswith(s) for s in OFICIAIS)


def citacoes_nao_conferidas(texto):
    """Compara normas e julgados citados com o registro do projeto. O que não está nele precisa ser aberto na fonte."""
    from . import juridico
    d = juridico.dados()
    conhecidas = {re.sub(r"\D", "", n) for x in d["normas"] for n in re.findall(r"\d[\d.]*(?=/)", x["nome"])}
    conhecidas |= {re.sub(r"\D", "", n) for x in d["jurisprudencia"] for n in re.findall(r"\d[\d.]*\d", x["processo"])}
    achadas = re.finditer(r"\b(lei|decreto|portaria|resolu[cç][aã]o|medida provis[oó]ria|instru[cç][aã]o normativa|resp|recurso especial|ac[oó]rd[aã]o|ap(?:ela[cç][aã]o)?|agrg|aresp|adi|s[uú]mula)\b[^\d\n]{0,25}(\d[\d.]*\d|\d)", texto, re.I)
    return sorted({m[0].strip() for m in achadas if re.sub(r"\D", "", m[2]) not in conhecidas})


def _sim(v, nome):
    if v is None:
        return False
    if not isinstance(v, bool):
        raise ErroDivulgacao(f"{nome} deve ser true ou false, sem aspas")
    return v


def _pessoa(v, autor=None):
    n = sem_acento(v or "").strip()
    return len(n) >= 3 and n not in NINGUEM and n != sem_acento(autor or "").strip()


def validar_evidencias(evidencias, abrir=None):
    """`abrir` recebe um nome de arquivo e devolve o caminho; com ele, o hash é recalculado."""
    if not isinstance(evidencias, list):
        raise ErroDivulgacao("evidencias deve ser uma lista")
    itens = []
    for i, e in enumerate(evidencias, 1):
        p = []
        if not isinstance(e, dict):
            raise ErroDivulgacao(f"evidência {i} deve ser um objeto")
        tipo, fonte = e.get("tipo"), str(e.get("fonte") or "").strip()
        if "certificad" in sem_acento(f"{tipo} {fonte}") and "autoriza" not in sem_acento(fonte):
            p.append("certificado do PromoAudit reconhece participação; não prova fato nenhum")
        if tipo not in TIPOS:
            p.append(f"tipo deve ser um de {list(TIPOS)}")
        if not fonte:
            p.append("sem fonte")
        elif fonte.startswith("http://"):
            p.append("endereço sem https")
        if tipo not in ("calculo", None) and not re.fullmatch(r"[0-9a-f]{64}", str(e.get("sha256") or "")):
            p.append("sem hash SHA-256 do documento")
        elif len(set(str(e.get("sha256") or "ab"))) < 2:
            p.append("hash inventado")
        conferida = False
        if e.get("arquivo"):
            if abrir is None:
                p.append("arquivo não conferido")
            else:
                try:
                    conferida = hashlib.sha256(Path(abrir(e["arquivo"])).read_bytes()).hexdigest() == e.get("sha256")
                    if not conferida:
                        p.append("o hash não é o do arquivo indicado")
                except (OSError, ValueError) as x:
                    p.append(f"arquivo não aberto: {x}")
        if not e.get("data"):
            p.append("sem data")
        if tipo == "decisao_autoridade" and not (_oficial(fonte) and len(urlsplit(fonte).path) > 3 and len(str(e.get("orgao") or "")) >= 3 and re.search(r"\d.*\d.*\d", str(e.get("numero") or "")) and conferida):
            p.append("decisão de autoridade exige órgão, número, endereço oficial da própria decisão e o arquivo dela na pasta de trabalho")
        itens.append({"n": i, "tipo": tipo, "fonte": fonte, "problemas": p, "valida": not p, "arquivo_conferido": conferida})
    principais = [e for e in evidencias if e.get("tipo") in ("regulamento", "extracao", "resultado", "ata", "lista_elegiveis") and e.get("sha256")]
    for x, e in zip(itens, evidencias):
        if e in principais and any(o is not e and o["tipo"] != e["tipo"] and o["sha256"] == e["sha256"] for o in principais):
            x["problemas"].append("o mesmo arquivo aparece como documentos diferentes")
            x["valida"] = False
    return {"itens": itens, "validas": sum(x["valida"] for x in itens), "todas_validas": bool(itens) and all(x["valida"] for x in itens),
            "nota": "Confere forma, origem declarada e, se houver arquivo, o hash. Não lê o conteúdo nem garante que o documento é autêntico."}


def classificar(classe, evidencias=(), reproducoes=0, refutacao_concluida=False, revisor=None, contraditorio=False, pretendido=None, abrir=None):
    """Maior nível que as evidências sustentam. O nível pedido pelo usuário nunca eleva o resultado."""
    from .avaliacao import CLASSES
    if classe not in CLASSES + ("REQUIRES_CLARIFICATION",):
        raise ErroDivulgacao("classe desconhecida; use a que veio de 'calcular' ou 'investigar'")
    refutacao_concluida, contraditorio = _sim(refutacao_concluida, "refutacao_concluida"), _sim(contraditorio, "contraditorio")
    if isinstance(reproducoes, bool) or not isinstance(reproducoes, int):
        raise ErroDivulgacao("reproducoes deve ser um número")
    v = validar_evidencias(list(evidencias), abrir)
    abertas = {x["tipo"] for x in v["itens"] if x["valida"] and x["arquivo_conferido"]}
    tem = {x["tipo"] for x in v["itens"] if x["valida"]}
    faltas = []
    if "decisao_autoridade" in tem:
        nivel = "fraude_reconhecida"
        faltas.append("abra a decisão e confirme que ela reconhece fraude, contra quem e se ainda cabe recurso; o programa não leu o documento")
        if pretendido != nivel:
            nivel = "nao_conformidade"
            faltas = ["há decisão de autoridade: descreva só o que ela diz"]
    elif classe == "CONSISTENT":
        nivel = "sem_inconsistencia"
    elif classe == "INSUFFICIENT_DATA":
        nivel = "evidencias_insuficientes"
    elif classe == "AMBIGUOUS":
        nivel = "lacuna_documental"
    else:
        base = {"regulamento", "extracao", "resultado"} <= tem
        nivel = "evidencias_insuficientes"
        if not base:
            faltas.append("faltam regulamento, extração e resultado com fonte, data e hash")
        else:
            nivel = "lacuna_documental"
            if reproducoes < 2:
                faltas.append("o cálculo precisa ser refeito por alguém independente")
            else:
                nivel = "divergencia_reproduzivel"
                if abertas & {"errata", "resposta_formal"}:
                    nivel = "erro_comprovado"
                if classe == "INCONSISTENT_RULE" and abertas & {"ata", "lista_elegiveis"}:
                    if not refutacao_concluida:
                        faltas.append("a refutação obrigatória não terminou")
                    else:
                        nivel = "indicios"
                        if _pessoa(revisor) and contraditorio and {"ata", "regulamento"} <= abertas:
                            nivel = "nao_conformidade"
                        else:
                            faltas.append("para afirmar não conformidade: ata e regulamento em arquivo, com hash conferido, revisor humano identificado e contraditório")
                else:
                    faltas.append("sem ata ou lista de elegíveis em arquivo conferido, a diferença não distingue aproximação regular de erro")
    r = {"nivel": nivel, "ordem": NIVEIS[nivel][0], "nome": NIVEIS[nivel][1], "name": NIVEIS[nivel][2], "faltas": faltas, "evidencias": v, "aviso": AVISO_PT, "notice": AVISO_EN}
    if pretendido:
        if pretendido not in NIVEIS:
            raise ErroDivulgacao(f"nível deve ser um de {list(NIVEIS)}")
        if NIVEIS[pretendido][0] > NIVEIS[nivel][0]:
            r["recusado"] = f"'{NIVEIS[pretendido][1]}' não é sustentado pelas evidências; o máximo é '{NIVEIS[nivel][1]}'"
    r["encaminhar"] = ["falabr", "promotora"] if NIVEIS[nivel][0] >= 5 else ["promotora", "lai"] if NIVEIS[nivel][0] >= 2 else []
    return r


def embargado(texto, caminho=None):
    """Confere termos embargados de um arquivo privado, um por linha. Sem arquivo, avisa que não conferiu."""
    caminho = caminho or os.environ.get("PROMOAUDIT_EMBARGO")
    if not caminho:
        return None
    alvo = re.sub(r"[^a-z0-9]", "", sem_acento(texto))
    termos = [re.sub(r"[^a-z0-9]", "", sem_acento(l.split("#")[0])) for l in Path(caminho).read_text(encoding="utf-8").splitlines()]
    termos = [t for t in termos if t]
    if not termos:
        raise ErroDivulgacao("lista de embargo vazia")
    return any(t in alvo for t in termos)


MARCA_PREVIA = "[PRÉVIA NÃO REVISADA. Não divulgue antes de a pessoa responsável ler e confirmar. / UNREVIEWED PREVIEW.]\n\n"


def compartilhar(d, revisado=False, codigo=None, abrir=None):
    """Confere e monta o rascunho bilíngue. A versão final só sai com o código da prévia que a pessoa leu."""
    if not isinstance(d, dict):
        raise ErroDivulgacao("informe os dados da descoberta")
    faltam = [k for k in ("titulo", "resumo", "autor", "classe") if not str(d.get(k) or "").strip()]
    if faltam:
        raise ErroDivulgacao(f"faltam: {', '.join(faltam)}")
    for k in ("evidencias", "contraevidencias", "lacunas"):
        if not isinstance(d.get(k) or [], list):
            raise ErroDivulgacao(f"{k} deve ser uma lista")
    revisado, ouvida = _sim(revisado, "revisado"), d.get("contraditorio")
    if ouvida is not None:
        if not isinstance(ouvida, dict) or not ouvida.get("pedido_em") or not str(ouvida.get("resposta") or "").strip():
            raise ErroDivulgacao("contraditorio deve ter 'pedido_em' (data em que a empresa foi procurada) e 'resposta' (o que ela disse, ou 'sem resposta')")
        ouvida = {"pedido_em": ler_data(ouvida["pedido_em"]).isoformat(), "resposta": str(ouvida["resposta"]).strip()}
    revisor = d.get("revisor") if _pessoa(d.get("revisor"), d["autor"]) else None
    c = classificar(d["classe"], d.get("evidencias") or [], d.get("reproducoes") or 0, d.get("refutacao_concluida"), revisor, bool(ouvida), d.get("nivel"), abrir)
    b = [c["recusado"]] if c.get("recusado") else []
    conteudo = {k: v for k, v in d.items() if k not in ("classe", "nivel")}
    achados = linguagem.bloqueios(conteudo)
    if c["nivel"] == "fraude_reconhecida":
        orgao = next(str(e["orgao"]) for e in d["evidencias"] if e.get("tipo") == "decisao_autoridade")
        limpo = re.sub(r"\bfraud\w*", " ", linguagem.plano(f"{d['resumo']}\n{d['titulo']}"))
        outros = "\n".join(linguagem.textos({k: v for k, v in conteudo.items() if k not in ("titulo", "resumo", "evidencias")}))
        if not linguagem.acusacao(limpo + "\n" + outros):
            achados = [x for x in achados if not x.startswith("o texto acusa")]
        achados += ([] if sem_acento(orgao) in sem_acento(d["resumo"]) else ["diga no resumo qual autoridade reconheceu a fraude"])
    b += achados
    texto = "\n".join(linguagem.textos(conteudo))
    cit = citacoes_nao_conferidas(texto)
    if cit:
        b.append(f"citações fora do registro conferido: {', '.join(cit)}; abra na fonte oficial ou retire")
    ordem = c["ordem"]
    if not d.get("contraevidencias"):
        b.append("liste as contraevidências; se procurou e não achou, diga o que procurou")
    if ordem and not d.get("lacunas"):
        b.append("diga o que falta saber")
    if d.get("empresa") and ordem >= 1 and not ouvida:
        b.append("para citar a empresa num achado desfavorável, registre antes o pedido de esclarecimento e a resposta, ou a falta dela")
    if ordem and c["evidencias"]["itens"] and not c["evidencias"]["todas_validas"]:
        b.append("há evidência com problema; veja 'classificacao.evidencias'")
    emb = embargado(json.dumps(d, ensure_ascii=False))
    if emb:
        b.append("o conteúdo trata de caso sob embargo")
    r = {"classificacao": c, "embargo_conferido": emb is not None, "publicado": False, "bloqueios": b, "liberados_pela_pessoa": d.get("liberados") or [], "filtro": "Os filtros pegam padrões conhecidos. Não garantem que o texto é justo: leia."}
    if b:
        return {**r, "pronto": False, "orientacao": "Nada foi perdido: ajuste os pontos e tente de novo. Achado sério vai primeiro para o canal oficial ('canais-oficiais')."}
    final = _texto({**d, "contraditorio": ouvida}, c)
    cod = hashlib.sha256(final.encode()).hexdigest()[:12]
    if not revisado or codigo != cod:
        return {**r, "pronto": False, "orientacao": "Mostre a prévia inteira à pessoa. Só ela pode dizer que leu e concorda. Mudou o texto, muda o código.", "previa": MARCA_PREVIA + final, "codigo_da_previa": cod}
    return {**r, "pronto": True, "rascunho": final, "orientacao": "Rascunho seu, para você publicar se quiser. O programa não publica."}


def _texto(d, c):
    linhas = [f"# {d['titulo']}", f"Investigação individual de {d['autor']}. Não é posição do PromoAudit AI.", f"*Individual investigation by {d['autor']}. Not a position of PromoAudit AI.*",
              f"**Classificação / Classification:** {c['nome']} / {c['name']}", d["resumo"]]
    if d.get("empresa"):
        o = d["contraditorio"]
        linhas.append(f"**Empresa:** {d['empresa']}." + (f" **Procurada em** {o['pedido_em']}. **Resposta:** {o['resposta']}" if o else ""))
    for t, k in (("Evidências contrárias / Counter-evidence", "contraevidencias"), ("O que falta saber / Unknowns", "lacunas")):
        if d.get(k):
            linhas += [f"## {t}", "\n".join(f"- {x}" for x in d[k])]
    ev = c["evidencias"]["itens"]
    if ev:
        linhas += ["## Fontes / Sources", "\n".join(f"- {x['tipo']}: {x['fonte']}" for x in ev)]
    return "\n\n".join(linhas + ["## Avisos / Notices", "\n".join(f"- {a}" for a in AVISO_PT), "\n".join(f"- {a}" for a in AVISO_EN), f"{RODAPE_PT}\n\n*{RODAPE_EN}*"]) + "\n"


def contraditorio(promocao, fatos, empresa=None, liberados=()):
    from . import juridico
    m = juridico.minuta("esclarecimento", liberados, promocao=promocao, fatos=fatos, empresa=empresa)
    return {"pronto": m["pronto"], "mensagem": m["rascunho"], "bloqueios": m["bloqueios"], "enviado": False,
            "como": ["envie você, pelo canal indicado no regulamento", "guarde data, protocolo e resposta na íntegra", "dê prazo razoável; o projeto recomenda 10 dias úteis (prática do projeto, não prazo legal)",
                     "refaça a análise com o que a empresa explicar", "publique a resposta com o mesmo destaque, ou diga que não houve"]}
