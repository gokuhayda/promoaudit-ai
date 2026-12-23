"""Investigação adaptativa: portões fixos, refutação obrigatória e ordem de busca por utilidade e custo.

Os pesos abaixo são prioridades declaradas, não probabilidades. O programa sugere a próxima ação; quem
busca é a pessoa ou o agente, que registra o que encontrou com a fonte.
"""
import json
import re
import secrets
from datetime import datetime, timezone
from pathlib import Path

HIPOTESES = {
    "H0": "o resultado segue o regulamento", "H1": "aditamento, errata ou mudança de data explica",
    "H2": "elegibilidade, desclassificação ou número não distribuído explica", "H3": "o texto do regulamento é ambíguo ou omisso",
    "H4": "a regra pública e o resultado divulgado não se conciliam", "H5": "faltam dados para concluir",
    "H6": "houve erro de transcrição, de leitura ou de cálculo de quem audita"}
PORTOES = ("regulamento", "extracao", "resultado")
ACOES = {
    # nome: (hipóteses que pode decidir, custo em unidades, peso, o que procurar)
    "regulamento": (("H5",), 2, 10, "regulamento completo e vigente, com hash e data"),
    "extracao": (("H5",), 1, 10, "extração aplicável, na ordem dos prêmios, conferida na CAIXA"),
    "resultado": (("H5",), 1, 10, "número divulgado pela promotora, com captura e data"),
    "selar": ((), 1, 10, "número calculado por você, em nota, antes de olhar o divulgado"),
    "calcular": (("H0",), 1, 10, "número de referência pelo motor, com a regra declarada"),
    "coerencia": ((), 1, 5, "datas, prazos e cláusulas do próprio regulamento, e dele com o anúncio, que se contradigam"),
    "revisar_transcricao": (("H6",), 1, 5, "bilhetes, ordem, zeros e regra, refeitos do zero"),
    "aditamento": (("H1", "H3"), 2, 6, "aditamento, retificação ou nova versão do plano"),
    "errata": (("H1", "H6"), 2, 4, "errata ou correção publicada pela promotora"),
    "elegibilidade": (("H2",), 3, 6, "ata, memória de cálculo ou totais de números distribuídos e desclassificados"),
    "captura_historica": (("H1", "H6"), 3, 3, "versões antigas da página de resultado ou do regulamento"),
    "esclarecimento": (("H1", "H2", "H3"), 8, 4, "resposta formal da promotora ou do órgão")}
REFUTACAO = ("revisar_transcricao", "aditamento", "elegibilidade")
RESULTADOS = ("obtido", "explica", "nao_explica", "indisponivel", "ambiguo", "coincide", "difere", "contradiz", "coerente", "contraditorio")


class ErroInvestigacao(ValueError):
    pass


def iniciar(pergunta, orcamento=20, cego=False):
    if not str(pergunta).strip() or not 1 <= orcamento <= 200:
        raise ErroInvestigacao("informe a pergunta e um orçamento entre 1 e 200")
    return {"handle": "inv_" + secrets.token_hex(8), "pergunta": str(pergunta).strip()[:500], "orcamento": orcamento, "gasto": 0,
            "criado": datetime.now(timezone.utc).isoformat(timespec="seconds"), "registros": [], **({"cego": True} if cego else {})}


def _ultimo(e):
    return {r["acao"]: r["resultado"] for r in e["registros"]}


def candidatas(e):
    u = _ultimo(e)
    for g in PORTOES:
        if g not in u:
            if g == "resultado" and e.get("cego") and "selar" not in u:
                return ["selar"]
            return [g]
        if u[g] == "indisponivel":
            return ["coerencia"] if u.get("regulamento") == "obtido" and "coerencia" not in u else []
    if "calcular" not in u:
        return ["calcular"]
    if "coerencia" not in u:
        return ["coerencia"]  # um defeito não exclui o outro: vale mesmo que o número confira
    if u["calcular"] in ("coincide", "ambiguo") or "explica" in u.values() or "contradiz" in u.values():
        return []
    livres = [a for a in ACOES if a not in u and a not in PORTOES + ("selar", "calcular", "coerencia")]
    pend = [a for a in livres if a in REFUTACAO]
    livres = pend or livres
    return sorted(livres, key=lambda a: (-utilidade(a, u), ACOES[a][1], a))


def utilidade(acao, ja_feitas):
    hip, custo, peso, _ = ACOES[acao]
    cobertas = {h for a in ja_feitas for h in ACOES[a][0]}
    novas = sum(h not in cobertas for h in hip)
    return peso * (1 + novas) / custo


def proxima(e):
    c = [a for a in candidatas(e) if e["gasto"] + ACOES[a][1] <= e["orcamento"]]
    if not c:
        motivo = "orçamento esgotado" if candidatas(e) else "não há ação que mude a conclusão"
        return {"acao": None, "motivo": motivo, "conclusao": concluir(e)}
    a = c[0]
    return {"acao": a, "procurar": ACOES[a][3], "custo": ACOES[a][1], "hipoteses": {h: HIPOTESES[h] for h in ACOES[a][0]},
            "obrigatoria": a in PORTOES + REFUTACAO + ("selar", "calcular", "coerencia"), "alternativas": c[1:3], "saldo": e["orcamento"] - e["gasto"]}


def registrar(e, acao, resultado, fonte="", nota=""):
    if acao not in ACOES or resultado not in RESULTADOS:
        raise ErroInvestigacao(f"ação deve ser uma de {list(ACOES)} e resultado um de {list(RESULTADOS)}")
    if acao not in candidatas(e):
        raise ErroInvestigacao(f"'{acao}' não está disponível agora; veja a próxima ação")
    aceitos = {"selar": ("obtido", "indisponivel"), "calcular": ("coincide", "difere", "ambiguo", "indisponivel"), "coerencia": ("coerente", "contraditorio", "indisponivel")}.get(
        acao, ("obtido", "indisponivel") if acao in PORTOES else ("explica", "nao_explica", "indisponivel", "ambiguo", "contradiz"))
    if resultado not in aceitos:
        raise ErroInvestigacao(f"para '{acao}', use um de {list(aceitos)}")
    if resultado == "contradiz" and acao not in ("elegibilidade", "esclarecimento"):
        raise ErroInvestigacao("'contradiz' exige documento de elegibilidade ou resposta formal")
    if acao == "selar":
        if resultado == "obtido" and not re.search(r"\d", str(nota)):
            raise ErroInvestigacao("para selar, escreva em nota o número que você calculou")
        fonte = "calculado antes de ver o divulgado"
    if resultado not in ("indisponivel", "nao_explica", "coerente") and not str(fonte).strip():
        raise ErroInvestigacao("informe a fonte (endereço, arquivo ou hash) do que foi encontrado")
    if e["gasto"] + ACOES[acao][1] > e["orcamento"]:
        raise ErroInvestigacao("orçamento insuficiente")
    e["gasto"] += ACOES[acao][1]
    e["registros"].append({"acao": acao, "resultado": resultado, "fonte": str(fonte)[:500], "nota": str(nota)[:1000],
                           "quando": datetime.now(timezone.utc).isoformat(timespec="seconds")})
    return e


def concluir(e):
    c = _concluir(e)
    if e.get("cego"):
        r = next((r for r in e["registros"] if r["acao"] == "selar" and r["resultado"] == "obtido"), None)
        c["cega"] = {"selado_antes_do_resultado": r is not None, **({"nota_selada": r["nota"], "quando": r["quando"]} if r else {}), "limite": "o registro mostra a ordem dos passos, não que a pessoa ou a IA desconhecia o resultado"}
    paralelos = [{"acao": "coerencia", "fonte": r["fonte"], "nota": r["nota"]} for r in e["registros"] if r["resultado"] == "contraditorio"]
    if paralelos:
        c["achados_independentes"] = paralelos
        c["atencao"] = "os documentos se contradizem em outro ponto. Isso não depende do número: explicar um não resolve o outro"
    return c


def _concluir(e):
    u = _ultimo(e)
    falta = [g for g in PORTOES if u.get(g) != "obtido"]
    if falta:
        return _c("INSUFFICIENT_DATA", ["H5"], f"faltam: {', '.join(falta)}")
    calc = u.get("calcular")
    if calc in (None, "indisponivel"):
        return _c("INSUFFICIENT_DATA", ["H5"], "o número de referência não foi calculado")
    if calc == "ambiguo" or "ambiguo" in u.values():
        return _c("AMBIGUOUS", ["H3"], "há mais de uma leitura defensável")
    if calc == "coincide":
        return _c("CONSISTENT", ["H0"], "o número divulgado é o de referência")
    if "contradiz" in u.values() and all(a in u for a in ("revisar_transcricao", "aditamento")):
        return _c("INCONSISTENT_RULE", ["H4"], "documento de elegibilidade ou resposta formal contradiz o resultado; exige revisão humana")
    exp = [a for a, r in u.items() if r == "explica"]
    if exp:
        h = ACOES[exp[-1]][0]
        if h == ("H6",):
            return _c("REQUIRES_CLARIFICATION", ["H6"], "havia erro na auditoria; corrija e recomece o cálculo")
        return _c("CONSISTENT", list(h), f"a diferença foi explicada por: {', '.join(exp)}")
    faltam = [a for a in REFUTACAO if a not in u]
    if faltam:
        return _c("INSUFFICIENT_DATA", ["H5"], f"a refutação obrigatória não terminou: {', '.join(faltam)}")
    abertas = ["H4"] + [h for h, a in (("H1", "aditamento"), ("H2", "elegibilidade")) if u[a] == "indisponivel"]
    return _c("REQUIRES_CLARIFICATION", abertas, "a diferença sobreviveu às buscas; só documento da promotora ou do órgão decide")


def _c(classe, hip, motivo):
    return {"classe": classe, "hipoteses_abertas": {h: HIPOTESES[h] for h in hip}, "motivo": motivo,
            "aviso": "Classificação sobre documentos e cálculo. Não é acusação."}


def _arquivo(pasta, handle):
    if not re.fullmatch(r"inv_[0-9a-f]{16}", str(handle)):
        raise ErroInvestigacao("identificador de investigação inválido")
    return Path(pasta) / "investigacoes" / f"{handle}.json"


def salvar(pasta, e):
    a = _arquivo(pasta, e["handle"])
    a.parent.mkdir(parents=True, exist_ok=True)
    t = a.with_suffix(".tmp")
    t.write_text(json.dumps(e, ensure_ascii=False, indent=2), encoding="utf-8")
    t.replace(a)


def abrir(pasta, handle):
    a = _arquivo(pasta, handle)
    if not a.exists():
        raise ErroInvestigacao("investigação não encontrada neste computador")
    return json.loads(a.read_text(encoding="utf-8"))
