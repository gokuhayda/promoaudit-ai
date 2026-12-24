"""Registro único de comandos. A linha de comando e o servidor MCP são gerados daqui: um esquema, uma função."""
import csv
import io
import json
import os
import re
import secrets
from dataclasses import dataclass, field
from datetime import datetime
from importlib import resources
from pathlib import Path
from urllib.parse import urlsplit

from . import certificado
from .anexos import conferir as conferir_anexos, guardar as guardar_originais, recusas
from . import (__version__, acompanhamento, busca, casos, contradicoes, correspondencia, desafios, divulgacao, documentos, dossie as dossies, estatistica, evidencias, federal, inferencia, investigar, jogo, juridico, laboratorio, linguagem, logica_comercial, mecanismo, metadados, metodo, midia, ofertas, padroes, pessoal, precos, quest as trilha, radar,
               rede, regras, relatorio, tempo)

AVISO = "Classificação sobre documentos e cálculo. Não é acusação nem prova de fraude."


class ErroUso(ValueError):
    pass


@dataclass
class Contexto:
    """`restrito` limita arquivos à pasta de trabalho; é assim que o servidor MCP roda."""
    pasta: Path = field(default_factory=lambda: Path(os.environ.get("PROMOAUDIT_PASTA") or Path.home() / ".promoaudit"))
    restrito: bool = False
    baixador: object = None
    hoje: object = None
    confirmar: object = None  # (prévia, código) -> como a pessoa confirmou, ou None

    def __post_init__(self):
        self.pasta = Path(self.pasta).expanduser()
        self.pasta.mkdir(parents=True, exist_ok=True)
        self.baixador = self.baixador or radar.baixar
        self.hoje = self.hoje or datetime.now(tempo.BRASILIA).date()

    def arquivo(self, nome, existe=True):
        p = Path(nome).expanduser()
        if self.restrito:
            base = (self.pasta / "trabalho").resolve()
            base.mkdir(exist_ok=True)
            p = (base / p).resolve()
            if not p.is_relative_to(base):
                raise ErroUso("arquivo fora da pasta de trabalho autorizada")
        if existe and not p.is_file():
            raise ErroUso(f"arquivo não encontrado: {p.name}" + (f" (coloque-o em {self.pasta / 'trabalho'})" if self.restrito else ""))
        return p

    def base(self):
        return radar.Base(self.pasta / "radar.sqlite")

    def gravar(self, nome, conteudo):
        p = self.arquivo(nome, existe=False)
        if p.exists():
            raise ErroUso(f"{p.name} já existe; escolha outro nome")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(conteudo, encoding="utf-8")
        return str(p)


@dataclass
class Comando:
    nome: str
    ingles: str
    ajuda: str
    grupo: str
    func: object
    params: dict


# Comandos que produzem texto para outra pessoa ler. Tudo o que a pessoa ou a IA informar a eles passa por
# linguagem.bloqueios antes da função e dentro dela. "pessoal": só dado pessoal é conferido aqui, porque a
# função aceita palavra acusatória num único caso, o de decisão de autoridade.
SAIDAS = {**dict.fromkeys(("falabr", "lai", "procon", "notificacao", "esclarecimento", "contraditorio", "reportar-vulnerabilidade", "conquistas", "relatorio", "dossie", "correspondencia", "caso-administrativo", "quest"), "completa"), "compartilhar-descoberta": "pessoal"}
NAO_SAI = {"arquivo", "dados", "conteudo", "anexos", "pasta", "saida", "portal", "formato", "origem", "codigo_da_previa", "liberados",
           # endereço, prova e registro: não são texto que sai; a mensagem inteira é conferida de novo ao ser montada
           "caso", "para", "cc", "site", "fonte", "texto_da_fonte", "canal_conferido", "codigo", "servico", "id_mensagem", "lido", "evento", "motivo"}


def barreira(nome, valores):
    """Segunda conferência, comum a CLI, MCP e skills, no único ponto por onde todo comando passa."""
    modo = SAIDAS.get(nome)
    if not modo:
        return []
    v = {k: x for k, x in valores.items() if k not in NAO_SAI}
    b = linguagem.bloqueios(v, valores.get("liberados") or ())
    return b if modo == "completa" else [x for x in b if "dado pessoal" in x]


COMANDOS = {}


def P(tipo="texto", ajuda="", obrigatorio=False, padrao=None, opcoes=None, posicional=False):
    return {"tipo": tipo, "ajuda": ajuda, "obrigatorio": obrigatorio, "padrao": padrao, "opcoes": opcoes, "posicional": posicional}


def comando(nome, ingles, grupo, ajuda, /, **params):
    def d(f):
        COMANDOS[nome] = Comando(nome, ingles, ajuda, grupo, f, params)
        return f
    return d


# Outros nomes para a mesma coisa. Quem lembra do nome antigo ou do sinônimo não precisa de um comando a mais.
APELIDOS = {"administrative-case-tracking": "caso-administrativo", "official-correspondence": "correspondencia", "adversarial-defense": "defesa", "probabilistic-fairness": "equidade", "inverse-audit": "condicoes-necessarias", "claim-calibration": "calibrar", "discovery-novelty": "descoberta", "evidence-recovery": "versoes-arquivadas", "contrafactual": "cenarios", "counterfactual": "cenarios", "engenharia-reversa": "equidade", "reverse-engineering": "equidade", "concentracao": "equidade", "concentration": "equidade"}

# Atalhos: um nome que já escolhe a ação de um comando maior.
_COR, _ADM = "correspondencia", "caso-administrativo"
ATALHOS = {k: v for pt, en, v in (("contatar-empresa", "contact-company", (_COR, "conferir-canal")), ("redigir-email", "draft-email", (_COR, "redigir")), ("enviar-email", "send-email", (_COR, "aprovar")), ("reiterar-solicitacao", "follow-up-request", (_COR, "reiterar")),
                                  ("comprovante-contato", "contact-proof", (_COR, "comprovante")), ("acompanhar-resposta", "track-reply", (_ADM, "ver")), ("complementar-denuncia", "supplement-complaint", (_ADM, "complementar"))) for k in (pt, en)}


def resolver(nome):
    n = nome.strip().lstrip("/").lower()
    n = ATALHOS.get(n, (n,))[0]
    n = APELIDOS.get(n, n)
    if n in COMANDOS:
        return n
    for c in COMANDOS.values():
        if n == c.ingles:
            return c.nome
    raise ErroUso(f"comando desconhecido: {nome}")


def _converter(nome, v, s):
    t = s["tipo"]
    try:
        if t == "inteiro":
            if isinstance(v, bool) or (isinstance(v, float) and v != int(v)):
                raise ValueError
            v = int(v)
        elif t == "numero":
            v = float(v)
            if v != v or v in (float("inf"), float("-inf")):
                raise ValueError
        elif t == "sim_nao":
            if not isinstance(v, bool):
                raise ValueError
        elif t == "data":
            v = tempo.ler_data(v).isoformat()
        elif t == "lista":
            v = [str(x) for x in (v if isinstance(v, (list, tuple)) else [v])]
        elif t == "objeto":
            v = json.loads(v) if isinstance(v, str) else v
            if not isinstance(v, (dict, list)):
                raise ValueError
        else:
            v = str(v)
            if len(v) > 20000:
                raise ValueError
    except (ValueError, TypeError) as e:
        raise ErroUso(f"valor inválido para '{nome}' (esperado: {t})") from e
    if s["opcoes"] and v not in s["opcoes"]:
        raise ErroUso(f"'{nome}' deve ser um de {list(s['opcoes'])}")
    return v


# Nomes em inglês das opções. Os valores (como 'sorteio' ou 'percentual') seguem os da fonte e da lei brasileira.
PARAMS_EN = dict(x.split("=") for x in (
    "acao=action achado=finding achados=findings alegacoes=claims alvo=target anexos=attachments ano=year anos=years antes=before anunciado=advertised arquivo=file arquivos=files ate=until atualizar=upgrade autorizacao=authorization "
    "bilhetes=tickets calendario=calendar canal=channel casos=cases cenario=scenario certificado=certificate classe=classification cobrado=charged codigo_da_previa=preview_code conclusao=conclusion conferir=check conteudo=content contexto=context "
    "contraditorio=reply_heard cupom=coupon cupons=coupons dados=data_file data=date data_compra=purchase_date data_tipo=date_type de=since depois=after descricao=description dias=days elegiveis=eligible empresa=company evento=event eventos=events "
    "evidencias=evidence extracao=draw fatos=facts fonte=source fonte_bilhetes=tickets_source formato=format frete=shipping frete_agora=shipping_now frete_antes=shipping_before frete_oferta=offer_shipping habitual=usual historico=history impacto=impact "
    "informados=disclosed inicio=start itens=items janela=window liberados=allowed limite=limit modalidade=type na_data=on_date nome=name nota=note novas_aplicacoes=new_only numero=number numeros=numbers originais=originals observacoes=observations ofertas_json=offers "
    "orcamento=budget origem=origin pagamento=payment pagina=page participante=participant pasta=folder pergunta=question politica=policy preco=price preco_anterior=was_price preco_atual=current_price preco_oferta=offer_price premio_minimo=min_prize premio_maximo=max_prize premio=prize bilhetes_emitidos=tickets_issued distribuidos=handed_out promocoes=promotions valor=value conta=account paginas=pages modelo=model cada=every mostrar=show confirmar_tudo=confirm_all paginas_salvas=saved_pages "
    "pretendido=intended produto=product profundo=deep promocao=promotion promocional=promo_price promotora=promoter promotoras=promoters propriedade=property prova=proof publicado=published refutacao_concluida=refutation_done regiao=region "
    "registrar=record regra=rule reproducoes=reproductions resposta=answer respostas=answers resultado=result resultados=results revisado=reviewed revisor=reviewer saida=output semente=seed situacao=status taxas=fees tema=topic teste=test texto=text "
    "tipo=kind uf=state ultimos=last vendedor=seller vetores=vectors procedencia=provenance indisponiveis=unavailable busca_alternativa=search distribuicao=distribution simulacoes=simulations quantidades=quantities sabido=known alternativas=readings fontes=sources selecao=selection nivel=level pedidos=requests respondido=replies juntados=enclosed caso=case para=to corpo=body servico=service lido=read_back codigo=code motivo=reason enviado_em=sent_on id_mensagem=message_id assunto=subject conhecidos=known_findings cego=blind").split())


def executar(nome, valores=None, ctx=None):
    c = COMANDOS[resolver(nome)]
    a = ATALHOS.get(nome.strip().lstrip("/").lower())
    if a:
        valores = {"acao": a[1], **(valores or {})}
    valores = {k: v for k, v in (valores or {}).items() if v is not None}
    for pt, en in PARAMS_EN.items():
        if en in valores and en not in c.params and pt in c.params and pt not in valores:
            valores[pt] = valores.pop(en)
    extras = set(valores) - set(c.params)
    if extras:
        raise ErroUso(f"parâmetros não previstos: {sorted(extras)}")
    args = {}
    for k, s in c.params.items():
        if k in valores:
            args[k] = _converter(k, valores[k], s)
        elif s["obrigatorio"]:
            raise ErroUso(f"falta '{k}': {s['ajuda']}")
        else:
            args[k] = s["padrao"]
    b = barreira(c.nome, valores)
    if b:
        return {"pronto": False, "bloqueios": b, "rascunho": None, "enviado": False, "orientacao": "Nada foi perdido. Troque acusação por fato (o que viu, onde, quando) e retire dado pessoal."}
    return c.func(ctx or Contexto(), **args)


# ---------- radar e tempo
FILTROS = dict(
    uf=P(ajuda="sigla do estado", opcoes=radar.UFS), modalidade=P(ajuda="modalidade da promoção", opcoes=radar.MODALIDADES),
    promotora=P(ajuda="parte do nome da promotora"), cnpj=P(ajuda="CNPJ da promotora"), certificado=P(ajuda="certificado de autorização"),
    situacao=P(ajuda="situação no SCPC"), premio_minimo=P("numero", "valor total mínimo em reais"), premio_maximo=P("numero", "valor total máximo em reais"), premio=P(ajuda="palavra na descrição do prêmio, como carro"),
    data_tipo=P(ajuda="qual data filtrar", opcoes=list(tempo.TIPOS), padrao="vigencia"), de=P("data", "data inicial, inclusive"),
    ate=P("data", "data final, inclusive"), ultimos=P(ajuda="período até hoje: 30d, 6m ou 2a"))
PAGINA = dict(limite=P("inteiro", "itens por página, até 200", padrao=20), pagina=P("inteiro", "página", padrao=1))


def _paginar(itens, limite, pagina):
    if not 1 <= limite <= 200 or pagina < 1:
        raise ErroUso("use limite de 1 a 200 e página a partir de 1")
    return {"total": len(itens), "pagina": pagina, "paginas": -(-len(itens) // limite), "itens": itens[(pagina - 1) * limite:pagina * limite]}


def _ficha(p):
    nivel, porque = radar.auditabilidade(p)
    return {k: p[k] for k in ("numero", "nome", "modalidade", "certificado", "situacao", "valor_total", "series", "ufs")} | {
        "promotora": p["promotora"]["nome"], "inicio": str(tempo.dia_brasilia(p["inicio"]) or ""), "fim": str(tempo.dia_brasilia(p["fim"]) or ""),
        "auditabilidade": nivel, "porque": porque}


def _local(ctx, exigir=True, texto=None, **f):
    b = ctx.base()
    try:
        proms, col = b.todas(), b.ultima_coleta()
    finally:
        b.fechar()
    if not proms and exigir:
        raise ErroUso("a base local está vazia; rode 'descobrir' primeiro ou importe um arquivo do SCPC")
    de, ate = tempo.intervalo(f.pop("de", None), f.pop("ate", None), f.pop("ultimos", None), ctx.hoje)
    tipo, sem = f.pop("data_tipo", None) or "vigencia", []
    proms = radar.filtrar(proms, texto=texto, **f)
    if de or ate:
        proms, sem = tempo.filtrar(proms, tipo, de, ate)
    return proms, {"ultima_coleta": col["quando"] if col else None, "sem_a_data_pedida": len(sem),
                   "periodo": [str(de) if de else None, str(ate) if ate else None], "data_tipo": tipo}


def _associadas(ctx, f, limite=20):
    """A fonte acha promoções pelo nome de aderentes, mas devolve só a mandatária. Sem isto, elas sumiriam em silêncio."""
    if not f.get("promotora"):
        return {}
    b = ctx.base()
    try:
        nums = b.associadas(f["promotora"])
    finally:
        b.fechar()
    if not nums:
        return {}
    proms, _ = _local(ctx, exigir=False, **{**f, "promotora": None})
    fs = [_ficha(p) for p in proms if p["numero"] in nums]
    return {"tambem_ligadas_ao_nome": {"total": len(fs), "itens": fs[:limite], "nota": "A fonte oficial devolveu estas promoções na busca pelo nome, mas outra empresa é a mandatária. A pesquisada pode ser aderente; o arquivo da fonte não diz o papel dela. Confira no regulamento."}} if fs else {}


@comando("descobrir", "discover", "radar", "Busca promoções na fonte oficial (SCPC) e guarda na base local",
         **FILTROS, **PAGINA, arquivo=P("arquivo", "importa JSON ou CSV baixado do SCPC, sem usar a rede"))
def descobrir(ctx, limite, pagina, arquivo, **f):
    if arquivo:
        bruto = ctx.arquivo(arquivo).read_text(encoding="utf-8-sig")
        proms = [radar.normalizar_json(x) for x in json.loads(bruto)] if bruto.lstrip().startswith("[") else radar.ler_csv(bruto)
        proms, rep = radar.deduplicar(proms)
        r = {"promocoes": proms, "cobertura": [{"arquivo": Path(arquivo).name, "estado": "possivelmente cortado" if any(p.get("possivel_corte") for p in proms) else "ok", "registros": len(proms)}], "certificados_repetidos": rep}
    else:
        de, ate = tempo.intervalo(f["de"], f["ate"], f["ultimos"], ctx.hoje)
        ate = ate or ctx.hoje
        de = de or ate.replace(month=1, day=1)
        if ate.year - de.year > 24:
            raise ErroUso("período longo demais; use até 25 anos")
        if ate.year - de.year > 2 and not any(f[k] for k in ("promotora", "cnpj", "certificado")):
            raise ErroUso("para mais de três anos, informe promotora, CNPJ ou autorização: o PromoAudit não copia o cadastro inteiro")
        r = radar.buscar_scpc(range(de.year, ate.year + 1), baixador=ctx.baixador, uf=f["uf"],  cnpj=f["cnpj"], modalidade=f["modalidade"],
                              promotora=f["promotora"], certificado=f["certificado"])
    b = ctx.base()
    try:
        mud = b.gravar(r["promocoes"], r["cobertura"])
        if f.get("promotora") and not arquivo:
            b.associar(f["promotora"], [p for p in r["promocoes"] if radar.chave_texto(f["promotora"]) not in radar.chave_texto(p["promotora"]["nome"])])
    finally:
        b.fechar()
    falhas = [c for c in r["cobertura"] if c["estado"] != "ok"]
    nums = {p["numero"] for p in r["promocoes"]}
    proms, meta = _local(ctx, exigir=False, **f)
    return {**_paginar([_ficha(p) for p in proms if p["numero"] in nums], limite, pagina), **_associadas(ctx, f, limite), **meta, "novas": len(mud["novas"]), "alteradas": mud["alteradas"][:50],
            "cobertura": r["cobertura"], "certificados_repetidos": r["certificados_repetidos"],
            "completo": not falhas, "aviso": "A fonte falhou em parte do período: o resultado está incompleto." if falhas else
            "Cobertura do SCPC para o período e filtros pedidos. Promoção sem autorização não aparece aqui."}


@comando("buscar", "search", "radar", "Procura na base local, sem usar a rede", texto=P(ajuda="palavras do nome ou da promotora", posicional=True), **FILTROS, **PAGINA)
def buscar(ctx, texto, limite, pagina, **f):
    proms, meta = _local(ctx, texto=texto, **f)
    return {**_paginar([_ficha(p) for p in proms], limite, pagina), **_associadas(ctx, f, limite), **meta}


@comando("historico", "history", "radar", "Promoções de uma promotora ao longo do tempo", promotora=P(ajuda="nome da promotora", obrigatorio=True, posicional=True),
         anos=P("inteiro", "quantos anos, contando o atual", padrao=5), **PAGINA)
def historico(ctx, promotora, anos, limite, pagina):
    if not 1 <= anos <= 25:
        raise ErroUso("use de 1 a 25 anos")
    proms, meta = _local(ctx, promotora=promotora, de=f"{ctx.hoje.year - anos + 1}-01-01", ate=f"{ctx.hoje.year}-12-31")
    proms.sort(key=lambda p: str(p["inicio"]))
    return {**_paginar([_ficha(p) for p in proms], limite, pagina), "resumo": radar.resumo(proms), **_associadas(ctx, {"promotora": promotora, "de": f"{ctx.hoje.year - anos + 1}-01-01", "ate": f"{ctx.hoje.year}-12-31"}, limite), **meta,
            "nota": "Só entra o que já foi coletado. Rode 'descobrir' para os anos que faltam."}


@comando("comparar", "compare", "radar", "Compara promotoras pelos dados do SCPC", promotoras=P("lista", "duas ou mais promotoras", obrigatorio=True, posicional=True),
         de=P("data", "data inicial"), ate=P("data", "data final"))
def comparar(ctx, promotoras, de, ate):
    if not 2 <= len(promotoras) <= 10:
        raise ErroUso("informe de 2 a 10 promotoras")
    r = {}
    for n in promotoras:
        proms, meta = _local(ctx, promotora=n, de=de, ate=ate)
        s = radar.resumo(proms)
        r[n] = {k: s[k] for k in ("promocoes", "valor_planejado", "por_modalidade", "por_situacao")}
    return {"comparacao": r, **meta, "aviso": "Mais promoções ou mais pendências não medem conduta: porte e modalidade mudam os números."}


@comando("monitorar", "monitor", "radar", "Consulta de novo a fonte e mostra só o que mudou. Roda quando você pede", uf=FILTROS["uf"], modalidade=FILTROS["modalidade"],
         promotora=FILTROS["promotora"], cnpj=FILTROS["cnpj"], ano=P("inteiro", "ano da consulta"))
def monitorar(ctx, ano, **f):
    r = radar.buscar_scpc([ano or ctx.hoje.year], baixador=ctx.baixador, **f)
    b = ctx.base()
    try:
        m = b.gravar(r["promocoes"], r["cobertura"])
        mud = {n: b.versoes(n)[-1]["mudancas"] for n in m["alteradas"][:100]}
    finally:
        b.fechar()
    return {"novas": m["novas"], "alteradas": mud, "cobertura": r["cobertura"], "completo": all(c["estado"] == "ok" for c in r["cobertura"])}


@comando("aditamentos", "amendments", "radar", "Mudanças observadas no cadastro de uma promoção", numero=P(ajuda="número da promoção, como 2026/00000", obrigatorio=True, posicional=True))
def aditamentos(ctx, numero):
    b = ctx.base()
    try:
        v = b.versoes(numero)
    finally:
        b.fechar()
    if not v:
        raise ErroUso("promoção não encontrada na base local")
    return {"numero": numero, "versoes": v, "nota": "Mostra o que mudou entre coletas. Mudança anterior à primeira coleta não aparece, e nem toda mudança é aditamento formal."}


@comando("tendencias", "trends", "radar", "Evolução por ano, com teste de tendência quando há períodos suficientes", **FILTROS)
def tendencias(ctx, **f):
    proms, meta = _local(ctx, **f)
    anos = {}
    for p in proms:
        d = tempo.dia_brasilia(p["inicio"])
        if d:
            anos.setdefault(d.year, []).append(p)
    serie = {a: {"promocoes": len(ps), "valor_planejado": radar.resumo(ps)["valor_planejado"]} for a, ps in sorted(anos.items())}
    return {"serie": serie, "teste": estatistica.tendencia([v["promocoes"] for v in serie.values()]), **meta,
            "aviso": "O ano corrente é parcial. Ano sem coleta não é ano sem promoção."}


@comando("carteira", "watchlist", "radar", "Promoções que você acompanha: datas próximas, mudança no cadastro e dia sem extração regular", acao=P(ajuda="o que fazer", opcoes=["alertas", "adicionar", "remover"], padrao="alertas", posicional=True), numero=P(ajuda="número da promoção, como 2026/00000", posicional=True), dias=P("inteiro", "quantos dias à frente", padrao=7))
def carteira(ctx, acao, numero, dias):
    b = ctx.base()
    try:
        if acao == "alertas":
            if not 0 <= dias <= 366:
                raise ErroUso("use de 0 a 366 dias")
            return pessoal.alertas(ctx.pasta, b, ctx.hoje.isoformat(), dias)
        if not numero:
            raise ErroUso("informe o número da promoção")
        if acao == "remover":
            return pessoal.deixar(ctx.pasta, numero)
        p = next((x for x in b.todas() if x["numero"] == numero), None)
        if not p:
            raise ErroUso("promoção não encontrada na base local; rode 'descobrir' primeiro")
        return pessoal.acompanhar(ctx.pasta, p, ctx.hoje.isoformat())
    finally:
        b.fechar()


@comando("proximos-sorteios", "upcoming-draws", "radar", "Apurações que ainda vão acontecer, da mais próxima para a mais distante", **FILTROS, **PAGINA, dias=P("inteiro", "quantos dias à frente", padrao=30))
def proximos_sorteios(ctx, limite, pagina, dias, **f):
    from datetime import timedelta
    f = {**f, "data_tipo": "apuracao", "de": f["de"] or ctx.hoje.isoformat(), "ate": f["ate"] or (ctx.hoje + timedelta(days=dias)).isoformat(), "ultimos": None}
    a, z = tempo.ler_data(f["de"]), tempo.ler_data(f["ate"])
    proms, meta = _local(ctx, **f)
    ls = []
    for p in proms:
        for x in p["apuracoes"]:
            d = tempo.dia_brasilia(x.get("data"))
            if d and a <= d <= z:
                e = federal.dia(d.isoformat())
                ls.append({"apuracao": d.isoformat(), "dia": e["dia_da_semana"], **({} if e["dia_de_costume"] or "Sorteio" not in (p["modalidade"] or "") else {"atencao": "não é dia de costume da Loteria Federal: veja no regulamento qual extração vale"}), "participar_ate": str(tempo.dia_brasilia(x.get("participacao_fim")) or ""), "numero": p["numero"], "nome": p["nome"], "promotora": p["promotora"]["nome"], "ufs": p["ufs"]})
    ls.sort(key=lambda x: (x["apuracao"], x["numero"]))
    return {**_paginar(ls, limite, pagina), **meta, "aviso": "Usa a base local. Data de apuração pode mudar por aditamento: confira antes."}


@comando("anomalias", "anomalies", "radar", "Incoerências exatas no próprio cadastro, como soma e data", **FILTROS, **PAGINA)
def anomalias(ctx, limite, pagina, **f):
    proms, meta = _local(ctx, **f)
    r = [{"numero": p["numero"], "nome": p["nome"], "achados": a} for p in proms if (a := radar.inconsistencias(p))]
    return {**_paginar(r, limite, pagina), "examinadas": len(proms), **meta, "aviso": "São perguntas sobre o dado. Arredondamento, erro de digitação ou particularidade do plano explicam boa parte."}


def _celula(v):
    """Neutraliza fórmula em planilha, inclusive depois de espaço, tabulação, retorno ou aspas."""
    if not isinstance(v, str):
        return v
    v = re.sub(r"[\r\n\t\0]+", " ", v)
    v = re.sub(r"([;,|])(\s*)(?=[=+@＝＋＠]|-[A-Za-z(])", r"\1\2'", v)  # separador de outra planilha abriria uma célula nova
    return "'" + v if re.match(r"[\s\"']*[=+\-@＝＋－＠|%]", v) else v


@comando("dataset", "export-data", "radar", "Exporta a base local filtrada", formato=P(ajuda="formato", opcoes=["csv", "json"], padrao="csv"), saida=P("arquivo", "arquivo a criar", obrigatorio=True), **FILTROS)
def dataset(ctx, formato, saida, **f):
    proms, meta = _local(ctx, **f)
    fichas = [_ficha(p) for p in proms]
    if formato == "json":
        t = json.dumps({"fonte": "SCPC (SPA/MF)", **meta, "promocoes": fichas}, ensure_ascii=False, indent=1)
    else:
        s = io.StringIO()
        campos = ["numero", "nome", "modalidade", "certificado", "situacao", "valor_total", "series", "ufs", "promotora", "inicio", "fim", "auditabilidade", "porque"]
        w = csv.DictWriter(s, campos, lineterminator="\n", quoting=csv.QUOTE_ALL)
        w.writeheader()
        for x in fichas:
            x = {**x, "ufs": " ".join(x["ufs"])}
            w.writerow({k: _celula(v) for k, v in x.items()})
        t = s.getvalue()
    return {"arquivo": ctx.gravar(saida, t), "registros": len(fichas), **meta}


@comando("mapa", "map", "radar", "Quantas promoções alcançam cada estado", **FILTROS)
def mapa(ctx, **f):
    proms, meta = _local(ctx, **f)
    r = radar.resumo(proms)
    return {"por_uf": r["por_uf"], "nacionais": sum(len(p["ufs"]) == 27 for p in proms), "aviso": r["aviso"], **meta}


@comando("mercado", "market", "radar", "Resumo por modalidade, situação, valor e promotora", **FILTROS)
def mercado(ctx, **f):
    proms, meta = _local(ctx, **f)
    return {**radar.resumo(proms), **meta}


# ---------- cálculo e verificação
def _ler_json(ctx, nome):
    try:
        return json.loads(ctx.arquivo(nome).read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise ErroUso(f"{Path(nome).name} não é um JSON válido") from e


@comando("regulamento", "rules", "auditoria", "Lê regulamento em PDF, HTML ou texto, ou transcrição em SRT ou VTT, e aponta onde cada tema aparece", arquivo=P("arquivo", "regulamento", posicional=True),
         url=P(ajuda="endereço https do regulamento; baixa para a pasta de trabalho"), pagina=P("inteiro", "mostra o texto de uma página"))
def regulamento(ctx, arquivo, url, pagina):
    if bool(arquivo) == bool(url):
        raise ErroUso("informe um arquivo ou uma url")
    origem = arquivo
    if url:
        extras = tuple(d for d in os.environ.get("PROMOAUDIT_DOMINIOS", "").split(",") if d)
        r = ctx.baixador(url, dominios=rede.OFICIAIS + extras if ctx.restrito else None)
        nome = re.sub(r"[^\w.-]+", "_", url.split("?")[0].rstrip("/").split("/")[-1])[-60:] or "regulamento"
        destino = ctx.pasta / "trabalho" / f"{secrets.token_hex(4)}_{nome}"
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(r["corpo"])
        d, origem = documentos.ler(destino), r["url"]
        arquivo = str(destino)
    else:
        d = documentos.ler(ctx.arquivo(arquivo))
    if documentos.eh_transcricao(arquivo, d["paginas"]):
        return {"arquivo": arquivo, "origem": origem, "sha256": d["sha256"], "avisos": d["avisos"], "instrucoes_suspeitas": d["instrucoes_suspeitas"], **documentos.transcricao(d["paginas"][0], pagina or 1)}
    base = {"arquivo": arquivo, "origem": origem, "sha256": d["sha256"], "paginas": len(d["paginas"]), "avisos": d["avisos"], "instrucoes_suspeitas": d["instrucoes_suspeitas"]}
    if pagina:
        if not 1 <= pagina <= len(d["paginas"]):
            raise ErroUso("página inexistente")
        return {**base, "conteudo_nao_confiavel": d["paginas"][pagina - 1]}
    return {**base, **documentos.mapear(d["paginas"]), "nota": "É um índice para leitura, não uma interpretação. Leia o documento inteiro antes de declarar a regra."}


@comando("metadados", "metadata", "auditoria", "Datas, programa e revisões gravados em PDF, foto ou vídeo. Só indício: metadado se perde e se altera", arquivo=P("arquivo", "PDF, JPEG, PNG, MP4 ou MOV", obrigatorio=True, posicional=True))
def metadados_cmd(ctx, arquivo):
    return metadados.ler(ctx.arquivo(arquivo))


@comando("comparar-regulamentos", "compare-rules", "auditoria", "Mostra o que mudou entre duas versões de um regulamento, item a item", antes=P("arquivo", "versão anterior", obrigatorio=True, posicional=True), depois=P("arquivo", "versão posterior", obrigatorio=True, posicional=True))
def comparar_regulamentos(ctx, antes, depois):
    a, b = documentos.ler(ctx.arquivo(antes)), documentos.ler(ctx.arquivo(depois))
    return {"antes": a["sha256"], "depois": b["sha256"], **documentos.comparar(a["paginas"], b["paginas"]), "avisos": a["avisos"] + b["avisos"], "instrucoes_suspeitas": a["instrucoes_suspeitas"] + b["instrucoes_suspeitas"]}


@comando("cronologia", "timeline", "auditoria", "Ordena as datas da promoção e aponta sequência que não fecha", eventos=P("objeto", "lista em JSON: {evento, data, fonte}. evento: autorizacao, inicio_participacao, fim_participacao, envio_lista, extracao, apuracao, publicacao, entrega", obrigatorio=True))
def cronologia(ctx, eventos):
    if not isinstance(eventos, list) or not all(isinstance(e, dict) for e in eventos):
        raise ErroUso("eventos deve ser uma lista de {evento, data, fonte}")
    return {**tempo.linha_do_tempo(eventos), "nota": "Ordem estranha pode ser erro de digitação, prorrogação ou aditamento. Procure o documento que explica antes de concluir."}


def _procedencia(url):
    if not url:
        return "FONTE_NAO_INFORMADA: diga de onde vieram os bilhetes e confira na CAIXA"
    u = urlsplit(url)
    h = (u.hostname or "").lower()
    if u.scheme == "https" and (h == "caixa.gov.br" or h.endswith(".caixa.gov.br")):
        return f"FONTE_OFICIAL: {url}"
    return f"FONTE_SECUNDARIA_NAO_OFICIAL: {url}. Portais erram algarismos: confira na CAIXA ou em outra fonte independente"


@comando("calcular", "calculate", "auditoria", "Calcula o número de referência com a regra declarada", regra=P("objeto", "regra em JSON"), resposta=P("arquivo", "arquivo com a regra", posicional=True),
         bilhetes=P("lista", "cinco bilhetes, do 1º ao 5º prêmio; ? no algarismo ilegível"), extracao=P("inteiro", "busca a extração na CAIXA"), publicado=P(ajuda="número divulgado, para comparar"),
         elegiveis=P("arquivo", "um número por linha, com ';estado' opcional e sem dados pessoais"), fonte_bilhetes=P(ajuda="endereço de onde você tirou os bilhetes"))
def calcular(ctx, regra, resposta, bilhetes, extracao, publicado, elegiveis, fonte_bilhetes):
    if resposta:
        regra = regra or _ler_json(ctx, resposta).get("regra")
    if not isinstance(regra, dict):
        raise ErroUso("informe a regra ou um arquivo que a contenha")
    origem = _procedencia(fonte_bilhetes)
    if extracao and not bilhetes:
        e = radar.buscar_extracao(extracao, ctx.baixador)
        bilhetes, origem = e["bilhetes"], f"FONTE_OFICIAL: CAIXA, extração {extracao}, {e['data']}. {e['aviso']}"
    if not bilhetes:
        raise ErroUso("informe os bilhetes ou o número da extração")
    nota = None
    if any("?" in str(b) for b in bilhetes):
        ps, fora = regras.ilegiveis(regra, bilhetes)
        lista = _ler_elegiveis(ctx, regra, elegiveis) if elegiveis else None
        if lista and len(ps) > 1 and not fora:  # várias referências podem levar ao mesmo contemplado: com a lista dá para saber
            ds = {n: busca.determinar(regra, regras.ler_numero(regra, n), lista) for n in sorted(ps)}
            fim = {d["contemplado"] for d in ds.values()}
            cl = {classificar(regra, regras.ler_numero(regra, n), publicado, lista)[0] for n in ds}
            if len(fim) == 1 and None not in fim and len(cl) == 1:
                c1, m1 = classificar(regra, regras.ler_numero(regra, next(iter(ds))), publicado, lista)
                return {"referencia": None, "referencias_possiveis": sorted(ps)[:20], "quantas_possiveis": len(ps), "contemplado_em_todas": fim.pop(), "ilegivel": "o algarismo ilegível muda a referência, mas não o contemplado: todas as leituras possíveis levam ao mesmo número da lista",
                        "por_referencia": [{"referencia": n, "situacao": d["situacao_referencia"], "descartados_antes": [x for x in d["percurso"] if x["estado"] != "elegivel"][:10]} for n, d in list(ds.items())[:20]],
                        "extracao": origem, "publicado": publicado, "classe": c1, "motivo": m1, "aviso": AVISO}
        if len(ps) != 1 or fora:
            cls = {classificar(regra, regras.ler_numero(regra, n), publicado, lista) for n in ps}
            um = cls.pop() if len(cls) == 1 and not fora and publicado else ("INSUFFICIENT_DATA", "o algarismo ilegível muda o resultado: leia o bilhete em outra cópia ou na CAIXA")
            return {"referencia": None, "referencias_possiveis": sorted(ps)[:20], "quantas_possiveis": len(ps), "leituras_fora_da_faixa": fora, "extracao": origem, "classe": um[0], "motivo": um[1],
                    **({"publicado": publicado, "alguma_leitura_da_o_divulgado": any(re.sub(r"\D", "", n) == re.sub(r"\D", "", str(publicado)) for n in ps)} if publicado else {}), "aviso": AVISO}
        bilhetes = next(iter(ps.values()))
        nota = "o algarismo ilegível não muda o número de referência: todos os valores possíveis dão o mesmo resultado"
    r = regras.apurar(regra, bilhetes)
    s = {"referencia": r["numero"], **({"ilegivel": nota} if nota else {}), "passos": r["passos"], "extracao": origem, "lacunas": regra.get("lacunas", []), "conflitos": regra.get("conflitos", [])}
    estados = None
    if elegiveis:
        estados = _ler_elegiveis(ctx, regra, elegiveis)
        s["determinacao"] = busca.determinar(regra, r["valores"], estados)
    s["classe"], s["motivo"] = classificar(regra, r["valores"], publicado, estados)
    if publicado:
        s["publicado"] = publicado
        try:
            alvo = regras.ler_numero(regra, publicado)
            s["por_parte"] = [{"parte": c["nome"], "referencia": r["valores"][c["nome"]], "divulgado": alvo[c["nome"]], "igual": r["valores"][c["nome"]] == alvo[c["nome"]]} for c in regra["componentes"]]
            if len({x["igual"] for x in s["por_parte"]}) == 2:
                s["observacao"] = f"parte do número coincide ({', '.join(x['parte'] for x in s['por_parte'] if x['igual'])}) e parte não ({', '.join(x['parte'] for x in s['por_parte'] if not x['igual'])}). Releia o ajuste e a faixa da parte que difere e pergunte à promotora como ela foi obtida"
            s["cenarios"] = cenarios(regra, r["valores"], alvo)
        except regras.ErroRegra:
            pass
    return {**s, "aviso": AVISO}


def _ler_elegiveis(ctx, regra, arquivo):
    estados = {}
    for i, l in enumerate(ctx.arquivo(arquivo).read_text(encoding="utf-8").splitlines(), 1):
        if l.strip():
            n, _, e = l.strip().partition(";")
            n = regras.formatar(regra, regras.ler_numero(regra, n))
            if n in estados:
                raise ErroUso(f"linha {i}: número repetido na lista")
            estados[n] = e.strip() or "elegivel"
    return estados


def classificar(regra, base, publicado, estados=None):
    """Classe e motivo. Só há INCONSISTENT_RULE com lista de números e regra aplicável à situação."""
    if not publicado:
        return "INSUFFICIENT_DATA", "não há número divulgado para comparar"
    try:
        alvo = regras.formatar(regra, regras.ler_numero(regra, publicado))
    except regras.ErroRegra as e:
        return "REQUIRES_CLARIFICATION", f"o número divulgado não cabe na regra declarada: {e}"
    if estados and alvo not in estados:
        return "INCONSISTENT_RULE", "o número divulgado não consta da lista fornecida"
    if estados and estados[alvo] != "elegivel":
        return "INCONSISTENT_RULE", f"o número divulgado consta como {estados[alvo]} na lista fornecida; confira se a lista é a da data de corte"
    if regra.get("conflitos"):
        return "AMBIGUOUS", "a regra declarada registra cláusulas em conflito"
    if estados is None:
        if alvo == regras.formatar(regra, base):
            return "CONSISTENT", "o número divulgado é igual ao de referência; a elegibilidade não foi verificada"
        return "REQUIRES_CLARIFICATION", "os números diferem; só a lista de elegíveis e a ata mostram se a aproximação explica"
    if not estados:
        return "INSUFFICIENT_DATA", "a lista de números fornecida está vazia"
    d = busca.determinar(regra, base, estados)
    if d["contemplado"] is None:
        return "AMBIGUOUS", d["lacuna"]
    if d["contemplado"] == alvo:
        return "CONSISTENT", "a regra declarada, aplicada à lista fornecida, leva ao número divulgado"
    return "INCONSISTENT_RULE", f"a regra declarada, aplicada à lista fornecida, leva a {d['contemplado']}"


def cenarios(regra, base, alvo, quantidades=(1000, 10000, 100000, 1000000)):
    total, linhas, b = regras.tamanho_universo(regra), [], regra.get("busca") or {}
    volta, primeiro = b.get("circular") is True, b.get("primeiro", "inferior")
    for u in ["numero"] + [c["nome"] for c in regra["componentes"]]:
        for s in regras.SENTIDOS:
            if volta and "_depois_" in s:
                continue
            p = busca.posicoes_antes(regra, base, alvo, {"unidade": u, "sentido": s, "primeiro": primeiro, "circular": volta})
            if p is not None:
                linhas.append({"unidade": u, "sentido": s, "posicoes_antes": p, **({"da_a_volta": True} if volta else {}), **({"primeiro": primeiro} if s == "alternado" else {}), **({"declarada": True} if (u, s) == (b.get("unidade"), b.get("sentido")) else {}),
                               "probabilidade": {str(n): busca.prob_nenhum_antes(total, p, n) for n in quantidades if n <= total}})
    return {"linhas": linhas, "leitura": "Chance de nenhuma posição anterior ter sido distribuída, dado que o divulgado foi. Supõe números distintos e uniformes. Não é chance de fraude."}


@comando("conferir-numeros", "check-my-numbers", "auditoria", "Confere os seus números da sorte. Não guarda nada", regra=P("objeto", "regra em JSON", obrigatorio=True), numeros=P("lista", "seus números", obrigatorio=True), bilhetes=P("lista", "cinco bilhetes, do 1º ao 5º prêmio"),
         extracao=P("inteiro", "busca a extração na CAIXA"), publicado=P(ajuda="número divulgado"))
def conferir_numeros(ctx, regra, numeros, bilhetes, extracao, publicado):
    if not 1 <= len(numeros) <= 5000:
        raise ErroUso("informe de 1 a 5000 números")
    origem = "informada por você"
    if extracao and not bilhetes:
        e = radar.buscar_extracao(extracao, ctx.baixador)
        bilhetes, origem = e["bilhetes"], f"CAIXA, extração {extracao}. {e['aviso']}"
    if not bilhetes:
        raise ErroUso("informe os bilhetes ou a extração")
    r = regras.apurar(regra, bilhetes)
    meus = {regras.formatar(regra, v): v for v in (regras.ler_numero(regra, n) for n in numeros)}
    pub = regras.formatar(regra, regras.ler_numero(regra, publicado)) if publicado else None
    b, fila = regra.get("busca"), []
    if b:
        fila = sorted((p, n) for n, v in meus.items() if (p := busca.posicoes_antes(regra, r["valores"], v)) is not None)
    s = {"referencia": r["numero"], "extracao": origem, "conferidos": len(meus), "tem_a_referencia": r["numero"] in meus, "tem_o_divulgado": pub in meus if pub else None,
         "mais_perto_na_busca": {"numero": fila[0][1], "posicoes_antes": fila[0][0]} if fila else None}
    if pub and fila:
        pp = busca.posicoes_antes(regra, r["valores"], regras.ler_numero(regra, publicado))
        if pp is not None and fila[0][0] < pp:
            s["atencao"] = f"seu número {fila[0][1]} vem antes do divulgado nesta busca. Pode haver desclassificação ou regra que você não viu: confira a leitura e pergunte à promotora"
    return {**s, "nota": "Ter o número certo não garante o prêmio: valem os requisitos do regulamento. Seus números não foram guardados.", "aviso": AVISO}


@comando("meus-numeros", "my-numbers", "auditoria", "Cofre local: guarda seus números e notas, confere e calcula a sua chance. Nada sai deste computador",
         acao=P(ajuda="o que fazer", opcoes=["ver", "guardar", "guardar-nota", "conferir", "chance", "apagar"], padrao="ver", posicional=True), promocao=P(ajuda="nome que você dá à promoção"), texto=P(ajuda="números colados, com faixas como 00120-00145; ou a chave ou o endereço da nota"), arquivo=P("arquivo", "arquivo .txt ou .csv com os números"),
         origem=P(ajuda="de onde vieram, como 'cupom de 12/03'"), regra=P("objeto", "regra em JSON"), bilhetes=P("lista", "cinco bilhetes, do 1º ao 5º prêmio"), publicado=P(ajuda="número divulgado"), bilhetes_emitidos=P("inteiro", "bilhetes da extração"), distribuidos=P("lista", "quantos números foram entregues, ou o menor e o maior valor possível"),
         mostrar=P("sim_nao", "mostrar os números na resposta; com um agente, eles vão para o provedor dele", padrao=False), confirmar_tudo=P("sim_nao", "apagar tudo", padrao=False))
def meus_numeros(ctx, acao, promocao, texto, arquivo, origem, regra, bilhetes, publicado, bilhetes_emitidos, distribuidos, mostrar, confirmar_tudo):
    hoje = ctx.hoje.isoformat()
    if acao == "guardar":
        return pessoal.guardar(ctx.pasta, promocao, ctx.arquivo(arquivo).read_text(encoding="utf-8-sig") if arquivo else texto or "", origem, hoje)
    if acao == "guardar-nota":
        return pessoal.guardar_nota(ctx.pasta, promocao, texto or "", hoje)
    if acao == "apagar":
        if not promocao and not confirmar_tudo:
            raise ErroUso("diga a promoção, ou use confirmar_tudo para apagar o cofre inteiro")
        return pessoal.apagar(ctx.pasta, promocao)
    with pessoal.Cofre(ctx.pasta) as k:
        if acao == "ver":
            return {"promocoes": k.promocoes(), **({"numeros": k.numeros(promocao)[:200]} if promocao and mostrar else {}), "nota": "Os números só aparecem com 'mostrar'. Ficam em " + str(k.arq.parent)}
        ns = k.numeros(promocao or "")
    if not ns:
        raise ErroUso("não há números guardados com esse nome de promoção")
    if not regra:
        raise ErroUso("informe a regra")
    if acao == "conferir":
        if not bilhetes:
            raise ErroUso("informe os bilhetes")
        return {**pessoal.conferir(regra, bilhetes, ns, publicado, mostrar), "aviso": AVISO}
    return pessoal.chances(regra, ns, bilhetes_emitidos, [int(x) for x in distribuidos] if distribuidos and len(distribuidos) == 2 else int(distribuidos[0]) if distribuidos else None)


@comando("midia", "media", "auditoria", "Lê foto, PDF escaneado, áudio e vídeo com programas do seu computador; nada é enviado", acao=P(ajuda="o que fazer", opcoes=["recursos", "texto", "fala", "quadros", "parecidas", "busca-reversa", "credenciais"], padrao="recursos", posicional=True), arquivo=P("arquivo", "foto, PDF, áudio ou vídeo"), arquivos=P("lista", "fotos a comparar"),
         url=P(ajuda="endereço público da imagem, para a busca reversa que você mesmo abre"), saida=P("arquivo", "pasta dos quadros, ou arquivo .srt da fala"), cada=P("inteiro", "segundos entre quadros", padrao=5), paginas=P("inteiro", "páginas do PDF escaneado", padrao=10), modelo=P(ajuda="modelo de fala", padrao="small"))
def midia_cmd(ctx, acao, arquivo, arquivos, url, saida, cada, paginas, modelo):
    if acao == "recursos":
        return midia.recursos()
    if acao == "busca-reversa":
        return midia.busca_reversa(url)
    if acao == "parecidas":
        return midia.parecidas([ctx.arquivo(a) for a in arquivos or ()])
    if not arquivo:
        raise ErroUso("informe o arquivo")
    a = ctx.arquivo(arquivo)
    if acao == "texto":
        return midia.ocr_pdf(a, paginas) if a.suffix.lower() == ".pdf" else midia.ocr(a)
    if acao == "credenciais":
        return midia.credenciais(a)
    if acao == "fala":
        r = midia.transcrever(a, modelo)
        return {**{k: v for k, v in r.items() if k != "srt"}, "arquivo_criado": ctx.gravar(saida, r["srt"])} if saida else r
    if not saida:
        raise ErroUso("informe em saida a pasta que vai receber os quadros")
    return midia.quadros(a, ctx.arquivo(saida, existe=False), cada)


@comando("contradicoes", "contradictions", "auditoria", "Confronta o que vídeo, anúncio, regulamento e carrinho dizem sobre o mesmo ponto", alegacoes=P("objeto", "lista em JSON: {campo, tipo, valor, fonte, onde, trecho, incerto}"), arquivo=P("arquivo", "regulamento a conferir por dentro: datas, buscas, remissões, endereços e prazos que se contradizem", posicional=True))
def contradicoes_cmd(ctx, alegacoes, arquivo):
    if bool(alegacoes) == bool(arquivo):
        raise ErroUso("informe as alegações ou um regulamento")
    if arquivo:
        d = documentos.ler(ctx.arquivo(arquivo))
        return {"sha256": d["sha256"], **documentos.contradicoes(d["paginas"]), "avisos": d["avisos"], "instrucoes_suspeitas": d["instrucoes_suspeitas"]}
    return contradicoes.confrontar(alegacoes)


# ---------- raciocínio inverso sobre a regra
REGRA = P("objeto", "regra em JSON", obrigatorio=True)
BILS = P("objeto", "bilhetes: lista em JSON, ou {extração: lista} se o regulamento cita mais de uma", obrigatorio=True)
PUB = P(ajuda="número divulgado", obrigatorio=True)
BUSCA = P("objeto", "busca em JSON, para estudar uma hipótese diferente da declarada: {unidade, sentido, primeiro, circular}")
DIST = P("objeto", "números distribuídos, em posição de 0 ao fim: {sequencial: n, inicio: i}, {intervalos: [[a, b]]} ou {numeros: [...]}")


def _extracoes(b):
    return b if isinstance(b, dict) else {"extração informada": b}


@comando("condicoes-necessarias", "necessary-conditions", "auditoria", "O que teria de ser verdade para a regra levar ao número divulgado, e quais documentos mostram isso", regra=REGRA, bilhetes=BILS, publicado=PUB, busca_alternativa=BUSCA, distribuicao=DIST)
def condicoes_necessarias(ctx, regra, bilhetes, publicado, busca_alternativa, distribuicao):
    regras.validar_regra(regra)
    alvo, r = regras.ler_numero(regra, publicado), {}
    for nome, bs in _extracoes(bilhetes).items():
        base = regras.apurar(regra, bs)["valores"]
        x = r[nome] = {"referencia": regras.formatar(regra, base)}
        if base == alvo:
            x["resultado"] = "o divulgado é a própria referência; só é preciso que ele fosse elegível"
            continue
        bus = {"busca": busca_alternativa} if busca_alternativa else {k: regra[k] for k in ("busca", "busca_desclassificado") if regra.get(k)}
        if not bus:
            x["resultado"] = "a regra não declara busca: não há condição única. Use 'cenarios' para ver as hipóteses"
        for k, b in bus.items():
            c = mecanismo.condicoes(regra, base, alvo, b)
            x["se_a_referencia_nao_foi_distribuida" if k == "busca" and not busca_alternativa else "se_a_referencia_foi_desclassificada" if k == "busca_desclassificado" else "na_busca_informada"] = {**mecanismo._limpo(c), "documentos": mecanismo.documentos(c)} if c["alcanca"] else c
            if distribuicao and c["alcanca"]:
                x["distribuicao_informada"] = mecanismo.compativel(regra, base, alvo, b, distribuicao)
    return {"divulgado": regras.formatar(regra, alvo), "por_extracao": r, "limite": mecanismo.LIMITE}


@comando("cenarios", "scenarios", "auditoria", "Matriz de hipóteses que coexistem, com condição, contraevidência e documento que decide", regra=REGRA, bilhetes=BILS, publicado=PUB)
def cenarios_cmd(ctx, regra, bilhetes, publicado):
    return mecanismo.cenarios(regra, bilhetes, publicado)


@comando("documentos-necessarios", "needed-documents", "auditoria", "O que pedir, do mais barato ao mais caro, e o que cada documento decide", regra=REGRA, bilhetes=BILS, publicado=PUB)
def documentos_necessarios(ctx, regra, bilhetes, publicado):
    c = mecanismo.cenarios(regra, bilhetes, publicado)
    return {"pedidos": list(c["documentos_por_custo"].values()), "vale_para_toda_extracao_informada": c["vale_para_toda_extracao_informada"], "nota": "Peça dados agregados ou anonimizados. Pare quando um deles decidir.", "limite": c["limite"]}


@comando("equidade", "fairness", "auditoria", "Chance de cada número numa distribuição informada: regiões de atração, concentração, Gini, entropia", regra=REGRA, distribuicao=DIST, busca_alternativa=BUSCA, simulacoes=P("inteiro", "confere por sorteio simulado, de 100 a 200000", padrao=0), semente=P("inteiro", "semente da simulação", padrao=1))
def equidade_cmd(ctx, regra, distribuicao, busca_alternativa, simulacoes, semente):
    f = mecanismo.formacao(regra)
    if not distribuicao:
        return {"formacao": f, "falta": "informe a distribuição para medir a chance de cada número"}
    return {**mecanismo.equidade(regra, distribuicao, busca_alternativa, simulacoes, semente), "formacao": f}


@comando("emissao", "ticket-count", "auditoria", "O que a quantidade de bilhetes da extração faz com a regra: números que nunca saem e chances desiguais, em conta exata", regra=P("objeto", "regra em JSON"), bilhetes_emitidos=P("inteiro", "bilhetes da extração, por série"), data=P("data", "data da extração: diz o dia de costume e a emissão provável"))
def emissao_cmd(ctx, regra, bilhetes_emitidos, data):
    r = {"data": federal.dia(data)} if data else {}
    n = bilhetes_emitidos or ((r["data"]["emissao_provavel"] or {}).get("bilhetes") if data else None)
    if not regra:
        return {**r, "regra_do_sorteio": federal.dados()["regra_do_sorteio"], "emissoes": federal.dados()["emissoes"], "aviso": federal.dados()["aviso"]}
    if not n:
        raise ErroUso("informe bilhetes_emitidos, ou a data de uma extração regular")
    return {**r, **federal.emissao(regra, n), **({} if bilhetes_emitidos else {"atencao": "usei a emissão de costume deste dia, vista em fonte secundária: confira no plano da extração"}), "aviso": AVISO}


@comando("hipoteses-rivais", "rival-hypotheses", "auditoria", "Põe hipóteses lado a lado: o que cada evidência separa, quanto a conclusão muda com o que se supõe e de qual evidência ela depende", dados=P("objeto", "{hipoteses: [...], evidencias: {nome: {hipotese: chance de ver isto se ela for verdade}}, prioris}", obrigatorio=True))
def hipoteses_rivais(ctx, dados):
    if not isinstance(dados, dict) or set(dados) - {"hipoteses", "evidencias", "prioris"} or not {"hipoteses", "evidencias"} <= set(dados):
        raise ErroUso("dados: {hipoteses: [...], evidencias: {nome: {hipotese: chance}}, prioris?: {hipotese: chance}}")
    return {**inferencia.rivais(**dados), "aviso": AVISO}


@comando("proximo-documento", "next-document", "auditoria", "Qual documento pedir primeiro: informação esperada, em bits, por custo", dados=P("objeto", "{prioris: {hipotese: chance}, evidencias: {documento: {custo, resultados: {resultado: {hipotese: chance}}}}}", obrigatorio=True))
def proximo_documento(ctx, dados):
    if not isinstance(dados, dict) or set(dados) != {"prioris", "evidencias"}:
        raise ErroUso("dados: {prioris: {hipotese: chance}, evidencias: {documento: {custo, resultados: {resultado: {hipotese: chance}}}}}")
    return inferencia.ganho(**dados)


@comando("regra-provavel", "infer-rule", "auditoria", "Procura, entre leituras vizinhas da regra, as que reproduzem os resultados de várias extrações", regra=REGRA, casos=P("objeto", "lista em JSON: {bilhetes: [...], publicado}", obrigatorio=True))
def regra_provavel_cmd(ctx, regra, casos):
    return {**inferencia.regra_provavel(regra, casos), "aviso": AVISO}


@comando("laboratorio", "lab", "auditoria", "Testes, intervalos, simulação, poder e limites sem o dado que falta: " + ", ".join([*laboratorio.TESTES, "limites_media", "limites_da_chance"]), teste=P(ajuda="qual conta", opcoes=[*laboratorio.TESTES, "limites_media", "limites_da_chance"], posicional=True), dados=P("objeto", "parâmetros em JSON"))
def laboratorio_cmd(ctx, teste, dados):
    if not teste:
        return {"testes": {k: {"para": x, "dados": ps} for k, (_, ps, x) in laboratorio.TESTES.items()} | {"limites_media": {"para": "média possível quando falta parte dos dados", "dados": "observados, faltam, minimo, maximo"}, "limites_da_chance": {"para": "sua chance sem a lista de distribuídos", "dados": "universo, meus, distribuidos_min, distribuidos_max, sentido, circular"}}}
    if teste.startswith("limites_"):
        try:
            return getattr(inferencia, teste)(**(dados or {}))
        except TypeError as e:
            raise ErroUso(f"parâmetros incompletos: {e}") from e
    return {**laboratorio.rodar(teste, dados or {}), "aviso": "Resultado estatístico depende da hipótese declarada e não mostra intenção."}


@comando("sensibilidade", "sensitivity", "auditoria", "Como a concentração muda com a quantidade distribuída em sequência", regra=REGRA, busca_alternativa=BUSCA, quantidades=P("lista", "quantidades a comparar"))
def sensibilidade_cmd(ctx, regra, busca_alternativa, quantidades):
    return mecanismo.sensibilidade(regra, busca_alternativa, [int(x) for x in quantidades] if quantidades else None)


SITUACOES = {"HOMOLOGADA": "a prestação de contas foi aceita pelo órgão. Pesa a favor da regularidade: ele pode ter visto documentos que não são públicos", "AUTORIZADA": "o plano foi aprovado antes de a promoção acontecer. Não fala do resultado",
             "ADITADA": "houve mudança aprovada no plano. Procure a versão que valia na data da apuração", "NAO_HOMOLOGADA": "a prestação de contas não foi aceita, por motivo que o cadastro não informa. Pode ser só documental"}


@comando("contraevidencias", "counter-evidence", "auditoria", "O que o cadastro oficial guardado mostra em sentido contrário a uma suspeita", numero=P(ajuda="número da promoção, como 2026/00000", obrigatorio=True, posicional=True))
def contraevidencias(ctx, numero):
    b = ctx.base()
    try:
        p, v = next((x for x in b.todas() if x["numero"] == numero), None), b.versoes(numero)
    finally:
        b.fechar()
    if not p:
        raise ErroUso("promoção não encontrada na base local; rode 'descobrir' primeiro")
    s = re.sub(r"[^A-Z]+", "_", tempo_sem_acento(p["situacao"] or "").upper()).strip("_")
    mud = [m for x in v for m in x["mudancas"]]
    a = [f"tem certificado de autorização: {p['certificado']}"] if p["certificado"] else []
    if s in SITUACOES:
        a.append(f"situação {p['situacao']}: {SITUACOES[s]}")
    if mud:
        a.append(f"{len(mud)} mudança(s) observada(s) no cadastro entre coletas; uma delas pode ser o aditamento que explica a diferença")
    return {"numero": numero, "situacao": p["situacao"], "a_favor_da_regularidade": a, "incoerencias_do_cadastro": radar.inconsistencias(p), "mudancas": mud[:20], "o_cadastro_nao_mostra": ["ata", "lista de participantes", "data da homologação", "quem conferiu a conta"],
            "como_usar": "Homologação é ato administrativo; o cálculo é uma conferência independente. Um não prova nem anula o outro. Cite a situação sempre que relatar uma diferença.", "ultima_coleta": v[-1]["capturado"] if v else None}


def tempo_sem_acento(t):
    return divulgacao.sem_acento(t)


TESTES = ["espacamento", "vies_modulo", "digito", "contemplado", "concentracao", "multiplos", "uniformidade", "wilson", "poder", "bayes"]


@comando("estatistica", "stats", "auditoria", "Testes com hipóteses explícitas", teste=P(ajuda="qual teste", opcoes=TESTES, obrigatorio=True, posicional=True),
         dados=P("objeto", "parâmetros do teste em JSON", obrigatorio=True))
def estatistica_cmd(ctx, teste, dados):
    e = estatistica
    try:
        if teste == "espacamento":
            u, n, d = (int(dados[k]) for k in ("universo", "distribuidos", "distancia"))
            r = {"probabilidade": e.espacamento(u, n, d), "maior_quantidade_compativel_5pct": e.sensibilidade_quantidade(u, d),
                 "hipotese": "números distintos distribuídos uniformemente"}
        elif teste == "vies_modulo":
            r = {**e.vies_modulo(int(dados["valores"]), int(dados["series"])), "hipotese": "todos os valores brutos têm a mesma chance"}
        elif teste == "digito":
            r = {"chance_por_algarismo": e.digito_por_emissao(int(dados["emissao"]), int(dados["posicao"])), "hipotese": "bilhetes numerados de 0 em diante, sem falhas; confira a emissão da extração na CAIXA"}
        elif teste == "contemplado":
            u = int(dados["universo"])
            ns = range(int(dados["sequencial"])) if "sequencial" in dados else [int(x) for x in dados["numeros"]]
            if u > 10 ** 12 or len(ns) > 10 ** 6:
                raise ErroUso("universo ou lista grande demais")
            r = {k: v for k, v in e.chance_do_contemplado(u, ns, dados.get("sentido", "alternado"), dados.get("primeiro", "inferior"), dados.get("circular") is True).items() if k != "_peso"}
            r["hipotese"] = "referência uniforme em todo o universo; vale para a distribuição informada, que só a promotora conhece"
        elif teste == "concentracao":
            t, s, v = (int(dados[k]) for k in ("numeros", "premios", "vitorias"))
            if "da_pessoa" not in dados:
                r = {"probabilidade": None, "nota": "sem saber quantos números a pessoa tinha, a raridade não pode ser calculada",
                     "minimo_para_1pct": e.concentracao_minima(t, s, v)}
            else:
                r = {"probabilidade": e.hipergeometrica_cauda(t, int(dados["da_pessoa"]), s, v), "hipotese": "sorteio sem reposição entre os números"}
        elif teste == "multiplos":
            ps, a = dados["p"], float(dados.get("alfa", 0.05))
            r = {"testes": len(ps), "sem_correcao": sum(p <= a for p in ps), "esperados_por_acaso": a * len(ps), "bonferroni": e.bonferroni(ps, a),
                 "holm": e.holm(ps, a), "fdr_bh": e.fdr(ps, a), "fdr_by": e.fdr(ps, a, True)}
        elif teste == "uniformidade":
            r = e.uniformidade([int(x) for x in dados["contagens"]], semente=int(dados.get("semente", 1)))
        elif teste == "wilson":
            r = {"intervalo_95": e.wilson(int(dados["sucessos"]), int(dados["n"]))}
        elif teste == "poder":
            r = e.poder_binomial(int(dados["n"]), float(dados["p0"]), float(dados["p1"]))
        else:
            r = {"resultados": e.bayes_sensibilidade(dados["verossimilhancas"], dados["prioris"]), "hipotese": "hipóteses exclusivas e exaustivas; se não forem, não use"}
    except (KeyError, TypeError) as x:
        raise ErroUso(f"parâmetros incompletos ou inválidos para '{teste}': {x}") from x
    return {"teste": teste, **r, "aviso": e.AVISO}


@comando("investigar", "investigate", "auditoria", "Conduz a investigação: diz a próxima busca e registra o que foi achado", pergunta=P(ajuda="o que você quer saber; abre uma investigação", posicional=True),
         handle=P(ajuda="identificador de investigação já aberta"), acao=P(ajuda="ação concluída", opcoes=list(investigar.ACOES)), resultado=P(ajuda="o que a ação mostrou", opcoes=list(investigar.RESULTADOS)),
         fonte=P(ajuda="endereço, arquivo ou hash"), nota=P(ajuda="observação curta"), orcamento=P("inteiro", "esforço máximo, de 1 a 200", padrao=20),
         cego=P("sim_nao", "calcular e selar o seu número antes de olhar o divulgado", padrao=False))
def investigar_cmd(ctx, pergunta, handle, acao, resultado, fonte, nota, orcamento, cego):
    if handle:
        e = investigar.abrir(ctx.pasta, handle)
        if acao:
            if not resultado:
                raise ErroUso("informe o resultado da ação")
            investigar.registrar(e, acao, resultado, fonte or "", nota or "")
            investigar.salvar(ctx.pasta, e)
    else:
        if not pergunta:
            raise ErroUso("informe a pergunta ou o handle")
        e = investigar.iniciar(pergunta, orcamento, cego)
        investigar.salvar(ctx.pasta, e)
    return {"handle": e["handle"], "pergunta": e["pergunta"], "gasto": e["gasto"], "registros": e["registros"], "proxima": investigar.proxima(e)}


H = P(ajuda="identificador da investigação", obrigatorio=True, posicional=True)


@comando("hipoteses", "hypotheses", "auditoria", "Mostra as hipóteses e o que decide cada uma", handle=P(ajuda="identificador da investigação", posicional=True))
def hipoteses(ctx, handle):
    r = {h: {"descricao": d, "decidem": [a for a, x in investigar.ACOES.items() if h in x[0]]} for h, d in investigar.HIPOTESES.items()}
    return {"hipoteses": r, "conclusao_atual": investigar.concluir(investigar.abrir(ctx.pasta, handle)) if handle else None,
            "nota": "Podem coexistir. Não têm probabilidade atribuída porque não há base para calibrá-la."}


@comando("refutar", "refute", "auditoria", "Lista o que ainda precisa ser tentado para derrubar a conclusão", handle=H)
def refutar(ctx, handle):
    e = investigar.abrir(ctx.pasta, handle)
    feitas = {x["acao"] for x in e["registros"]}
    return {"pendentes": {a: investigar.ACOES[a][3] for a in investigar.REFUTACAO if a not in feitas}, "feitas": sorted(feitas), "conclusao_atual": investigar.concluir(e)}


@comando("verificar", "verify", "auditoria", "Confere uma resposta: forma, coerência e cálculo refeito", resposta=P("arquivo", "resposta em JSON", obrigatorio=True, posicional=True), bilhetes=P("lista", "bilhetes usados"))
def verificar(ctx, resposta, bilhetes):
    r = _ler_json(ctx, resposta)
    ext = {str(r.get("extracao")): {"bilhetes": bilhetes}} if bilhetes else casos.extracoes_embutidas()
    erros = casos.validar_resposta(r, ext)
    return {"coerente": not erros, "erros": erros, "nota": "Coerente quer dizer que o número sai da regra declarada. Não diz que a leitura do regulamento está certa."}


@comando("relatorio", "report", "auditoria", "Gera relatório com fatos, cálculo, hipóteses e lacunas", dados=P("arquivo", "conteúdo em JSON", obrigatorio=True, posicional=True),
         formato=P(ajuda="formato", opcoes=["md", "html", "json"], padrao="md"), saida=P("arquivo", "arquivo a criar"))
def relatorio_cmd(ctx, dados, formato, saida):
    t = relatorio.gerar(_ler_json(ctx, dados), formato)
    return {"arquivo": ctx.gravar(saida, t)} if saida else {"conteudo": t}


# ---------- evidência
@comando("evidencias", "evidence", "evidencia", "Cria ou confere um manifesto SHA-256", arquivos=P("lista", "arquivos", posicional=True), saida=P("arquivo", "manifesto a criar"), conferir=P("arquivo", "manifesto a conferir"),
         procedencia=P("objeto", "em JSON: {arquivo: {fonte, obtido_em, papel (original, copia, derivado, anotado), derivado_de, ferramenta}}"), indisponiveis=P("objeto", "fontes que não abriram, em JSON: lista de {fonte, quando, motivo}"))
def evidencias_cmd(ctx, arquivos, saida, conferir, procedencia, indisponiveis):
    if conferir:
        m = ctx.arquivo(conferir)
        return evidencias.verificar_manifesto(evidencias.ler_manifesto(m), m.parent)
    man = evidencias.criar_manifesto([ctx.arquivo(a) for a in arquivos or []], procedencia, indisponiveis)
    return {"manifesto": man, **({"arquivo": ctx.gravar(saida, json.dumps(man, ensure_ascii=False, indent=2))} if saida else {})}


@comando("certificar", "stamp", "evidencia", "Carimba o hash no OpenTimestamps ou atualiza uma prova (opcional; usa a rede)", arquivo=P("arquivo", "arquivo a carimbar", obrigatorio=True, posicional=True),
         atualizar=P("sim_nao", "atualiza a prova que já existe", padrao=False), calendario=P("lista", "endereço de calendário próprio"))
def certificar(ctx, arquivo, atualizar, calendario):
    a = ctx.arquivo(arquivo)
    if atualizar:
        return evidencias.atualizar(ctx.arquivo(str(arquivo) + ".ots"))
    if calendario and ctx.restrito:
        raise ErroUso("calendário próprio só pela linha de comando")
    return evidencias.carimbar(a, calendario or ())


@comando("validar-prova", "verify-proof", "evidencia", "Confere uma prova .ots", arquivo=P("arquivo", "arquivo original", obrigatorio=True, posicional=True), prova=P("arquivo", "prova .ots"))
def validar_prova(ctx, arquivo, prova):
    r = evidencias.verificar_prova(ctx.arquivo(arquivo), ctx.arquivo(prova or str(arquivo) + ".ots"))
    return {**r, "aviso": "Carimbo de tempo mostra que o arquivo existia. Não prova autoria nem verdade."}


def _dossie_simples(r, lista, destino, originais=()):
    import shutil
    vistos, _ = conferir_anexos(lista, originais)
    if recusas(vistos):
        raise ErroUso("; ".join(recusas(vistos)))
    texto, h = relatorio.gerar(r), relatorio.gerar(r, "html")
    if destino.exists():
        raise ErroUso("a pasta já existe; escolha outro nome")
    destino.mkdir(parents=True)
    (destino / "relatorio.md").write_text(texto, encoding="utf-8")
    (destino / "relatorio.html").write_text(h, encoding="utf-8")
    for a in lista:
        shutil.copyfile(a, destino / a.name)
    man = evidencias.criar_manifesto([p for p in destino.iterdir()])
    (destino / "manifesto.json").write_text(json.dumps(man, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"pasta": str(destino), "arquivos": [i["arquivo"] for i in man["itens"]], "avisos": [f"{x['arquivo']}: {'; '.join(x['conferir'])}" for x in vistos if x.get("conferir")], "enviado": False, "para_o_dossie_completo": "acrescente promocao, pedidos e, se houver, calculo", "aviso": divulgacao.AVISO_PT}


@comando("dossie", "dossier", "evidencia", "Monta relatório, memória, cenários, matriz, gráficos, textos, programa que refaz a conta e manifesto. Não envia", dados=P("arquivo", "conteúdo em JSON", posicional=True), conteudo=P("objeto", "conteúdo em JSON, direto"),
         anexos=P("lista", "regulamento e provas originais a copiar"), pasta=P(ajuda="nome da pasta a criar", obrigatorio=True), portal=P(ajuda="portal de destino", opcoes=list(dossies.PORTAIS), padrao="falabr"),
         caso=P(ajuda="caso administrativo cujos contatos e respostas entram no dossiê"), originais=P("lista", "anexos que são documento de terceiro, não texto seu"))
def dossie(ctx, dados, conteudo, anexos, pasta, portal, caso, originais):
    if bool(dados) == bool(conteudo):
        raise ErroUso("informe o arquivo ou o conteúdo")
    destino = ctx.arquivo(pasta, existe=False)
    d, lista = conteudo or _ler_json(ctx, dados), [ctx.arquivo(a) for a in anexos or []]
    if isinstance(d, dict) and "promocao" not in d:  # forma curta: só relatório, anexos e manifesto
        return _dossie_simples(d, lista, destino, originais or ())
    if caso:
        d = {**d, **{k: v for k, v in correspondencia.para_dossie(acompanhamento.carregar(ctx.pasta, caso), ctx.hoje.isoformat()).items() if v and k not in d}}
    man, avisos = dossies.gravar(d, destino, lista, portal, originais or ())
    return {"pasta": str(destino), "arquivos": [i["arquivo"] for i in man["itens"]] + ["manifesto.json", "SHA256SUMS.txt"], "avisos": avisos, "enviado": False,
            "agora": ["leia tudo: vai sair em seu nome", "imprima 03_RELATORIO.html em PDF, ou peça ao seu agente que converta", "siga ORDEM_DE_ENVIO.md", "rode 'prontidao-protocolo' com o texto e os anexos escolhidos"], "aviso": divulgacao.AVISO_PT}


@comando("prontidao-protocolo", "filing-readiness", "evidencia", "Confere texto e anexos antes de você protocolar: limites do portal, menções sem anexo, repetidos, lacunas", texto=P("arquivo", "arquivo com o texto do campo", obrigatorio=True, posicional=True), anexos=P("lista", "arquivos que você vai anexar", obrigatorio=True),
         portal=P(ajuda="portal de destino", opcoes=list(dossies.PORTAIS), padrao="falabr"), liberados=P("lista", "trechos que a pessoa confirmou não serem de um particular"), originais=P("lista", "anexos que são documento de terceiro, não texto seu"))
def prontidao_protocolo(ctx, texto, anexos, portal, liberados, originais):
    return dossies.prontidao(ctx.arquivo(texto).read_text(encoding="utf-8-sig"), [ctx.arquivo(a) for a in anexos], portal, liberados or (), originais or ())


# ---------- jurídico
@comando("juridico", "legal", "juridico", "Informação legal geral sobre um tema", tema=P(ajuda="tema ou pergunta", posicional=True))
def juridico_cmd(ctx, tema):
    r = juridico.fora_do_limite(tema)
    if r:
        return r
    n = juridico.normas(tema, hoje=ctx.hoje)
    return n if n["normas"] else {**juridico.normas(hoje=ctx.hoje), "nota": "Não achei esse tema; estes são os disponíveis."}


@comando("legislacao", "law", "juridico", "Normas do registro, com filtro por data", tema=P(ajuda="tema", posicional=True), na_data=P("data", "data do fato"))
def legislacao(ctx, tema, na_data):
    return juridico.normas(tema, na_data, ctx.hoje)


@comando("direitos", "rights", "juridico", "Direitos de quem participa, com a norma")
def direitos(ctx):
    d = juridico.dados()
    return {"direitos": [{"direito": v[1], "norma": v[0]} for v in d["direitos"].values()], "aviso": d["aviso"]}


@comando("jurisprudencia", "caselaw", "juridico", "Decisões conferidas em fonte oficial. Fora desta lista, o programa não cita")
def jurisprudencia(ctx):
    d = juridico.dados()
    return {"decisoes": d["jurisprudencia"], "aviso": d["aviso"]}


ACHADOS = sorted(juridico.dados()["encaminhamento"])
LIB = P("lista", "trechos que a pessoa confirmou não serem de um particular, como o SAC da empresa")
MINUTA = dict(promocao=P(ajuda="nome da promoção"), certificado=P(ajuda="autorização"), empresa=P(ajuda="promotora"), fatos=P(ajuda="o que você viu, com datas e fontes"), nome=P(ajuda="seu nome"), liberados=LIB)


@comando("denuncia", "report-channel", "juridico", "Indica o canal certo para cada tipo de achado; nem todo achado é denúncia", achado=P(ajuda="tipo de achado", opcoes=ACHADOS, obrigatorio=True, posicional=True))
def denuncia(ctx, achado):
    return juridico.canais(achado)


@comando("canais-oficiais", "official-channels", "juridico", "Todos os canais oficiais, com competência e endereço")
def canais_oficiais(ctx):
    d = juridico.dados()
    return {"canais": d["canais"], "conferido_em": d["conferido_em"], "aviso": d["aviso"], "nota": "Endereços e competências mudam: confira no site do órgão. Uma manifestação por fato, no canal certo."}


def _minuta(nome, ingles, tipo, ajuda):
    @comando(nome, ingles, "juridico", ajuda, **MINUTA)
    def f(ctx, **c):
        return juridico.minuta(tipo, c.pop("liberados") or (), **c)
    return f


_minuta("falabr", "ombudsman", "denuncia", "Rascunho de manifestação para o Fala.BR. Não envia")
_minuta("lai", "foia", "lai", "Rascunho de pedido de acesso à informação. Não envia")
_minuta("procon", "consumer", "procon", "Rascunho de reclamação ao Procon. Não envia")
_minuta("notificacao", "notice", "notificacao", "Rascunho de pedido de providência à empresa. Não envia")
_minuta("esclarecimento", "clarification", "esclarecimento", "Rascunho de pedido de esclarecimento à promotora. Não envia")


@comando("prazos", "deadlines", "juridico", "Estima prazos de resposta", canal=P(ajuda="canal", opcoes=sorted(juridico.dados()["canais"]), obrigatorio=True, posicional=True), inicio=P("data", "data do protocolo", obrigatorio=True))
def prazos(ctx, canal, inicio):
    return juridico.prazos(canal, inicio)


@comando("assistencia", "legal-aid", "juridico", "Onde buscar ajuda jurídica de verdade")
def assistencia(ctx):
    c = juridico.dados()["canais"]
    return {"opcoes": [c["defensoria"], c["juizado"], {"nome": "Advogado ou advogada com inscrição na OAB", "quando": "avaliação do seu caso, prazos ou processo"}], "aviso": juridico.dados()["aviso"]}


# ---------- ofertas, cupons e preços
JCUPONS = P("objeto", "cupons em JSON: codigo, empresa, tipo (percentual, valor, frete_gratis), valor, teto, minimo, acumula_com, inicio, fim, fonte", obrigatorio=True)


def _com_ofertas(ctx, f):
    b = ctx.base()
    try:
        b.c.executescript(ofertas.ESQUEMA)
        return f(b.c)
    finally:
        b.fechar()


def _cupons(ctx, empresa, registrar):
    if registrar:
        c = _com_ofertas(ctx, lambda con: ofertas.registrar_cupom(con, registrar, ctx.hoje))
        return {"registrado": c["codigo"], "empresa": c["empresa"], "desconto": ofertas.descricao(c)}
    if not empresa:
        raise ErroUso("informe a empresa")
    a, f = _com_ofertas(ctx, lambda con: ofertas.procurar_cupons(con, empresa, ctx.hoje))
    return {"empresa": empresa, "ativos": a, "fora_da_validade": f, "como_achar_mais": ["site e aplicativo oficiais da empresa", "perfis oficiais e e-mail promocional que você recebe", "registre cada um com a página pública de origem"],
            "nota": "Mostra o que já foi registrado neste computador. Não há base nacional de cupons, e nada aqui garante que a loja ainda aceite o código.", "limites": ofertas.LIMITES}


@comando("cupom", "coupon", "ofertas", "Cupons públicos registrados de uma empresa", empresa=P(ajuda="nome da empresa", posicional=True), registrar=P("objeto", "guarda um cupom público, com fonte"))
def cupom(ctx, empresa, registrar):
    return _cupons(ctx, empresa, registrar)


@comando("descontos", "discounts", "ofertas", "Cupons registrados e promoções com prêmio da empresa", empresa=P(ajuda="nome da empresa", obrigatorio=True, posicional=True))
def descontos(ctx, empresa):
    r = _cupons(ctx, empresa, None)
    proms, meta = _local(ctx, exigir=False, promotora=empresa, de=str(ctx.hoje), ate=str(ctx.hoje))
    return {**r, "promocoes_com_premio_vigentes": [_ficha(p) for p in proms[:20]], "ultima_coleta_scpc": meta["ultima_coleta"]}


@comando("testar-cupom", "check-coupon", "ofertas", "Confere um cupom conhecido contra as regras declaradas. Não testa na loja", cupom=P("objeto", "um cupom em JSON", obrigatorio=True), subtotal=P(ajuda="valor dos itens em reais", obrigatorio=True), frete=P(ajuda="frete em reais", padrao="0"))
def testar_cupom(ctx, cupom, subtotal, frete):
    if not isinstance(cupom, dict):
        raise ErroUso("um cupom por vez, com a fonte pública. Listas de códigos para tentativa não são aceitas")
    c, s, f = ofertas.validar(cupom), ofertas.centavos(subtotal), ofertas.centavos(frete)
    nao, conf = ofertas.problemas(c, s, ctx.hoje)
    t, passos = ofertas.aplicar([c], s, f)
    return {"cupom": c["codigo"], "regra": ofertas.descricao(c), "deve_valer": not nao, "por_que_nao": nao, "conferir": conf, "total_sem": ofertas.reais(s + f), "total_com": ofertas.reais(t) if not nao else None, "passos": passos if not nao else [],
            "nota": "É a conta pelas regras que você informou. Só a loja confirma.", "limites": ofertas.LIMITES}


@comando("economizar", "save", "ofertas", "Acha a combinação permitida mais barata", cupons=JCUPONS, subtotal=P(ajuda="valor dos itens em reais", obrigatorio=True), frete=P(ajuda="frete em reais", padrao="0"))
def economizar(ctx, cupons, subtotal, frete):
    return ofertas.otimizar(cupons if isinstance(cupons, list) else [cupons], subtotal, frete, ctx.hoje)


@comando("combinar-cupons", "stack-coupons", "ofertas", "Diz quais cupons podem ser usados juntos", cupons=JCUPONS)
def combinar_cupons(ctx, cupons):
    from itertools import combinations
    cs = [ofertas.validar(c) for c in cupons] if isinstance(cupons, list) else []
    if not 2 <= len(cs) <= 20:
        raise ErroUso("informe de 2 a 20 cupons")
    r = {True: "permitida", False: "não permitida", None: "não informado: pergunte à loja"}
    return {"pares": [{"cupons": [a["codigo"], b["codigo"]], "combinacao": r[ofertas.combinavel((a, b))]} for a, b in combinations(cs, 2)], "nota": "Só é permitida quando as regras dos dois lados dizem que é."}


CTX = P("objeto", "condição comparável em JSON: vendedor, regiao, pagamento")
HIST = P("objeto", "lista em JSON: {data, preco, fonte, vendedor, regiao, pagamento, frete}")
PROD = P(ajuda="produto guardado com 'historico-precos'", posicional=True)


def _historico(ctx, produto, historico):
    if bool(produto) == bool(historico):
        raise ErroUso("informe o produto guardado ou o histórico")
    h = historico or _com_ofertas(ctx, lambda con: ofertas.precos(con, produto))
    if not h:
        raise ErroUso("não há preços guardados para esse produto; registre com 'historico-precos'")
    return h


@comando("historico-precos", "price-history", "precos", "Guarda preços observados e analisa a evolução", produto=P(ajuda="produto, sempre com o mesmo nome", obrigatorio=True, posicional=True), registrar=P(ajuda="preço observado, em reais"), data=P("data", "dia da observação"),
         fonte=P(ajuda="página ou captura"), vendedor=P(ajuda="loja ou vendedor"), regiao=P(ajuda="região de entrega"), pagamento=P(ajuda="forma de pagamento"), frete=P(ajuda="frete em reais"), dias=P("inteiro", "período analisado", padrao=365))
def historico_precos(ctx, produto, registrar, data, fonte, vendedor, regiao, pagamento, frete, dias):
    def f(con):
        if registrar is not None:
            ofertas.registrar_preco(con, produto, registrar, data or str(ctx.hoje), fonte, vendedor, regiao, pagamento, frete)
        return ofertas.precos(con, produto)
    ps = _com_ofertas(ctx, f)
    grupos = {tuple(p.get(k, "") for k in precos.CONTEXTO) for p in ps}
    an = [precos.analisar(ps, dias, ctx.hoje, dict(zip(precos.CONTEXTO, g))) for g in sorted(grupos)[:20]]
    return {"produto": produto, "observacoes": ps[-200:], "analise_por_condicao": an, "nota": "Só há o que você registrou. Cada loja, região e forma de pagamento é analisada em separado."}


@comando("desconto-real", "real-discount", "precos", "Compara o desconto anunciado com a economia de verdade", habitual=P(ajuda="preço habitual", obrigatorio=True), anunciado=P(ajuda="preço original anunciado", obrigatorio=True), promocional=P(ajuda="preço na oferta", obrigatorio=True),
         frete_antes=P(ajuda="frete habitual", padrao="0"), frete_agora=P(ajuda="frete na oferta", padrao="0"))
def desconto_real(ctx, **a):
    return precos.desconto_real(**a)


@comando("blackfriday", "black-friday", "precos", "Compara a oferta do evento com o preço de antes dele", produto=PROD, historico=HIST, evento=P("data", "dia do evento", obrigatorio=True), preco_oferta=P(ajuda="preço no evento", obrigatorio=True), preco_anterior=P(ajuda="preço 'de' anunciado"),
         frete_oferta=P(ajuda="frete no evento", padrao="0"), contexto=CTX)
def blackfriday(ctx, produto, historico, evento, preco_oferta, preco_anterior, frete_oferta, contexto):
    return precos.evento(_historico(ctx, produto, historico), evento, preco_oferta, preco_anterior, contexto, frete_oferta)


@comando("fake-promocao", "check-ad-claim", "precos", "Diz o que reunir e como conferir cada tipo de alegação de anúncio", tipo=P(ajuda="tipo de alegação", obrigatorio=True, posicional=True, opcoes=list(precos.ALEGACOES)), observacoes=P("objeto", "registros em JSON, com fonte"))
def fake_promocao(ctx, tipo, observacoes):
    return precos.alegacao(tipo, observacoes)


@comando("padroes-comerciais", "dark-patterns", "precos", "Lê páginas que você salvou e aponta opção já marcada, custo que só surge no fim, urgência e escassez repetidas", paginas_salvas=P("lista", "arquivos .html na ordem em que você viu, como tipo=data=arquivo; tipo: anuncio, produto, carrinho ou checkout", obrigatorio=True, posicional=True))
def padroes_comerciais(ctx, paginas_salvas):
    ps = []
    for x in paginas_salvas:
        m = re.fullmatch(r"(anuncio|produto|carrinho|checkout)=(\d{4}-\d\d-\d\d)?=?(.+)", x)
        if not m:
            raise ErroUso("use tipo=data=arquivo, como anuncio=2030-01-31=pagina.html")
        a = ctx.arquivo(m[3])
        if a.stat().st_size > 5 << 20:
            raise ErroUso(f"{a.name} tem mais de 5 MB")
        ps.append({"nome": a.name, "tipo": m[1], "visto_em": m[2], "html": a.read_text(encoding="utf-8", errors="replace")})
    return {**padroes.examinar(ps), "aviso": AVISO}


@comando("fake-urgencia", "check-urgency", "precos", "Vê se o contador da oferta recomeça", observacoes=P("objeto", "lista em JSON: {quando, termina_em, fonte}", obrigatorio=True))
def fake_urgencia(ctx, observacoes):
    return precos.urgencia(observacoes)


@comando("fake-estoque", "check-stock-claim", "precos", "Vê se a alegação de últimas unidades muda com o tempo", observacoes=P("objeto", "lista em JSON: {quando, alegado, fonte}", obrigatorio=True))
def fake_estoque(ctx, observacoes):
    return precos.estoque(observacoes)


@comando("monitorar-preco", "watch-price", "precos", "Registra o preço de hoje e compara com o anterior e com o seu alvo. Roda quando você pede", produto=P(ajuda="produto", obrigatorio=True, posicional=True), preco=P(ajuda="preço de hoje", obrigatorio=True), fonte=P(ajuda="página ou captura", obrigatorio=True),
         alvo=P(ajuda="preço que você espera"), vendedor=P(ajuda="loja ou vendedor"), regiao=P(ajuda="região"), pagamento=P(ajuda="forma de pagamento"))
def monitorar_preco(ctx, produto, preco, fonte, alvo, vendedor, regiao, pagamento):
    def f(con):
        cond = tuple(str(x or "").strip() for x in (vendedor, regiao, pagamento))
        antes = [p for p in ofertas.precos(con, produto) if tuple(p.get(k, "") for k in precos.CONTEXTO) == cond and p["data"] < str(ctx.hoje)]
        ofertas.registrar_preco(con, produto, preco, str(ctx.hoje), fonte, vendedor, regiao, pagamento)
        return antes
    antes, v = _com_ofertas(ctx, f), ofertas.centavos(preco)
    u = ofertas.centavos(antes[-1]["preco"]) if antes else None
    return {"produto": produto, "hoje": ofertas.reais(v), "anterior": {"preco": ofertas.reais(u), "data": antes[-1]["data"]} if antes else None, "mudou": ofertas.reais(v - u) if antes else None,
            "menor_ja_visto": ofertas.reais(min([v] + [ofertas.centavos(p["preco"]) for p in antes])), "atingiu_o_alvo": v <= ofertas.centavos(alvo) if alvo else None, "nota": "O programa não consulta a loja sozinho. Informe o preço que você viu."}


@comando("melhor-momento", "best-time", "precos", "Meses que se repetiram mais baratos, se houver histórico para isso", produto=PROD, historico=HIST, contexto=CTX)
def melhor_momento(ctx, produto, historico, contexto):
    return precos.melhor_momento(_historico(ctx, produto, historico), contexto)


@comando("auditar-loja", "audit-store", "precos", "Junta conferências já feitas numa loja, regulares inclusive", achados=P("objeto", "lista em JSON: {data, fonte, resultado, selecao}", obrigatorio=True))
def auditar_loja(ctx, achados):
    return precos.loja(achados)


@comando("auditar-preco", "audit-price", "ofertas", "Compara o preço 'de' anunciado com o praticado antes da oferta", produto=P(ajuda="usa o histórico guardado", posicional=True), historico=P("objeto", "lista em JSON: {data, preco, fonte}"), preco_atual=P(ajuda="preço na oferta", obrigatorio=True),
         preco_anterior=P(ajuda="preço 'de' anunciado", obrigatorio=True), inicio=P("data", "primeiro dia da oferta", obrigatorio=True), janela=P("inteiro", "dias examinados antes da oferta", padrao=90))
def auditar_preco(ctx, produto, historico, preco_atual, preco_anterior, inicio, janela, contexto=None):
    h = _historico(ctx, produto, historico)
    s, cond, outros = precos.escolher(h, contexto)
    r = ofertas.auditar_preco([{"data": str(d), "preco": f"{v / 100:.2f}", "fonte": "histórico"} for d, v in s], preco_atual, preco_anterior, inicio, janela)
    return {**r, "condicao": cond, "outras_condicoes_ignoradas": outros}


COMANDOS["auditar-preco"].params["contexto"] = CTX
comando("fake-preco", "check-price-claim", "precos", "Vê se o preço 'de' já foi praticado (mesma conta de auditar-preco)", **COMANDOS["auditar-preco"].params)(auditar_preco)


@comando("auditar-checkout", "audit-checkout", "ofertas", "Refaz a conta do carrinho e aponta o que não fecha", anunciado=P(ajuda="preço anunciado, em reais", obrigatorio=True), itens=P("objeto", "lista em JSON: {nome, preco, quantidade}", obrigatorio=True), total=P(ajuda="total cobrado", obrigatorio=True),
         frete=P(ajuda="frete em reais", padrao="0"), taxas=P("objeto", "taxas em JSON: {nome: valor}"), cupons=P("objeto", "cupons aplicados, em JSON", padrao=()), informados=P("lista", "taxas que o anúncio já informava", padrao=()), data_compra=P(ajuda="data da compra, AAAA-MM-DD"))
def auditar_checkout(ctx, data_compra, **a):
    return ofertas.auditar_checkout(**a, hoje=tempo.ler_data(data_compra) if data_compra else None)


@comando("falhas-promocionais", "offer-flaws", "ofertas", "Incoerências nas regras da oferta, ou a regra que explica descontos observados", cupons=P("objeto", "ofertas em JSON"), subtotal=P(ajuda="valor para testar a ordem dos descontos"), observacoes=P("objeto", "pares em JSON: {original, final}"))
def falhas_promocionais(ctx, cupons, subtotal, observacoes):
    if not cupons and not observacoes:
        raise ErroUso("informe cupons ou observacoes")
    r = ofertas.falhas(cupons if isinstance(cupons, list) else [cupons], subtotal) if cupons else {"limites": ofertas.LIMITES}
    return {**r, **({"regra_deduzida": ofertas.deduzir_regra(observacoes)} if observacoes else {})}


@comando("comparar-ofertas", "compare-offers", "ofertas", "Ordena ofertas pelo custo efetivo por unidade", ofertas_json=P("objeto", "lista em JSON: {nome, preco, frete, taxas, quantidade, unidade, condicoes, fonte}", obrigatorio=True))
def comparar_ofertas(ctx, ofertas_json):
    return ofertas.comparar(ofertas_json)


# ---------- lógica comercial (simulação local, sem rede)
POL = P("objeto", "política em JSON: cupons, ordem, desconto_maximo, minimo_calculado, arredondamento, limites_de_uso, regioes, cashback, pagamento_minimo", obrigatorio=True)
CEN = P("objeto", "cenário em JSON: data, itens, frete, cupons, regiao, usos", obrigatorio=True)
CASOS = dict(casos=P("inteiro", "quantos cenários sintéticos", padrao=2000), semente=P("inteiro", "semente, para repetir o teste", padrao=1))


@comando("simular-checkout", "simulate-checkout", "logica", "Calcula o carrinho esperado por uma política, em simulação local", politica=POL, cenario=CEN)
def simular_checkout(ctx, politica, cenario):
    lc = logica_comercial
    return {**lc.mostrar(lc.simular(lc.politica(politica), lc.cenario(cenario))), "nota": "Simulação pela política declarada. Não consulta loja."}


@comando("validar-desconto", "validate-discount", "logica", "Compara o total cobrado com o esperado pela política", politica=POL, cenario=CEN, cobrado=P(ajuda="total cobrado, em reais", obrigatorio=True))
def validar_desconto(ctx, politica, cenario, cobrado):
    lc = logica_comercial
    r = lc.simular(lc.politica(politica), lc.cenario(cenario))
    d = ofertas.centavos(cobrado) - r["total"]
    return {"confere": d == 0, "diferenca": ofertas.reais(d), "esperado": lc.mostrar(r), "nota": "Diferença pode vir de regra que a política declarada não traz."}


@comando("vulnerabilidades-cupons", "coupon-flaws", "logica", "Procura falhas na lógica de descontos, em simulação local", politica=POL, **CASOS)
def vulnerabilidades_cupons(ctx, politica, casos, semente):
    return logica_comercial.investigar(politica, casos, semente)


@comando("contraexemplo-cupom", "coupon-counterexample", "logica", "Menor contraexemplo para uma propriedade", politica=POL, propriedade=P(ajuda="propriedade a testar", obrigatorio=True, opcoes=list(logica_comercial.PROPRIEDADES)), **CASOS)
def contraexemplo_cupom(ctx, politica, propriedade, casos, semente):
    return logica_comercial.investigar(politica, casos, semente, [propriedade])


@comando("auditar-cupom", "audit-coupon", "logica", "Junta incoerências das regras e contraexemplos da simulação", politica=POL, **CASOS)
def auditar_cupom(ctx, politica, casos, semente):
    s = logica_comercial.investigar(politica, casos, semente)
    return {"regras": ofertas.falhas([{"fonte": "https://politica.local/", **c} for c in politica["cupons"]])["achados"], "simulacao": s}


@comando("fuzz-cupons", "fuzz-coupons", "logica", "Gera vetores de teste para a empresa rodar no ambiente dela, ou confere os resultados. Não se conecta a sistema nenhum", politica=P("objeto", "política em JSON"), casos=P("inteiro", "quantos vetores", padrao=200),
         semente=P("inteiro", "semente", padrao=1), saida=P("arquivo", "arquivo de vetores a criar"), vetores=P("arquivo", "vetores já gerados"), resultados=P("arquivo", "resultados do sistema testado"))
def fuzz_cupons(ctx, politica, casos, semente, saida, vetores, resultados):
    if bool(vetores) != bool(resultados) or bool(politica) == bool(vetores):
        raise ErroUso("informe a política para gerar, ou vetores e resultados para conferir")
    if vetores:
        return logica_comercial.conferir_vetores(_ler_json(ctx, vetores), _ler_json(ctx, resultados))
    v = logica_comercial.vetores(politica, casos, semente)
    return {"arquivo": ctx.gravar(saida, json.dumps(v, ensure_ascii=False, indent=1)), "vetores": casos, "autorizacao": v["autorizacao"]} if saida else v


@comando("reportar-vulnerabilidade", "report-flaw", "logica", "Relato privado para a empresa. Não envia", empresa=P(ajuda="empresa", obrigatorio=True), descricao=P(ajuda="o que acontece", obrigatorio=True), impacto=P(ajuda="efeito possível", obrigatorio=True),
         origem=P(ajuda="como você chegou a isso", obrigatorio=True), cenario=P(ajuda="cenário para reproduzir"), autorizacao=P(ajuda="referência da autorização por escrito"), liberados=LIB)
def reportar_vulnerabilidade(ctx, empresa, descricao, impacto, origem, cenario, autorizacao, liberados):
    return logica_comercial.relatar(empresa, descricao, cenario, impacto, origem, autorizacao, liberados)


# ---------- divulgação responsável
NIVEIS = list(divulgacao.NIVEIS)


@comando("divulgacao-responsavel", "responsible-disclosure", "divulgacao", "Política e passos antes de divulgar")
def divulgacao_responsavel(ctx):
    return {"passos": ["confira as evidências ('validar-evidencias')", "tente derrubar a conclusão ('refutar')", "classifique o achado ('classificar-achado')", "ouça a empresa ('contraditorio')",
                       "leve possível irregularidade ao órgão competente ('canais-oficiais')", "se decidir divulgar, monte e revise o texto ('compartilhar-descoberta')"],
            "niveis": {k: v[1] for k, v in divulgacao.NIVEIS.items()}, "aviso": divulgacao.AVISO_PT, "notice": divulgacao.AVISO_EN, "rodape": divulgacao.RODAPE_PT}


@comando("validar-evidencias", "validate-evidence", "divulgacao", "Confere tipo, fonte, data e hash de cada evidência e as citações legais", evidencias=P("objeto", "lista em JSON: {tipo, fonte, data, sha256}", obrigatorio=True), texto=P(ajuda="texto cujas citações legais devem ser conferidas"))
def validar_evidencias(ctx, evidencias, texto):
    r = divulgacao.validar_evidencias(evidencias, ctx.arquivo)
    if texto:
        r["citacoes_nao_conferidas"] = divulgacao.citacoes_nao_conferidas(texto)
        r["frases_fortes_demais"] = metodo.calibrar(texto, 3)["frases_fortes_demais"]
    return r


@comando("classificar-achado", "classify-finding", "divulgacao", "Diz o nível máximo que as evidências sustentam", classe=P(ajuda="classe vinda do cálculo ou da investigação", obrigatorio=True, posicional=True, opcoes=["CONSISTENT", "INCONSISTENT_RULE", "AMBIGUOUS", "INSUFFICIENT_DATA", "REQUIRES_CLARIFICATION"]),
         evidencias=P("objeto", "lista em JSON", padrao=()), reproducoes=P("inteiro", "quantas pessoas refizeram o cálculo de forma independente", padrao=0), refutacao_concluida=P("sim_nao", "a refutação obrigatória terminou", padrao=False),
         revisor=P(ajuda="nome do revisor humano"), contraditorio=P("sim_nao", "a empresa foi ouvida ou teve prazo", padrao=False), pretendido=P(ajuda="nível que você quer afirmar", opcoes=NIVEIS))
def classificar_achado(ctx, **a):
    return divulgacao.classificar(**a, abrir=ctx.arquivo)


@comando("contraditorio", "right-of-reply", "divulgacao", "Prepara o pedido de esclarecimento à empresa. Não envia", promocao=P(ajuda="nome da promoção", obrigatorio=True), fatos=P(ajuda="o que foi verificado", obrigatorio=True), empresa=P(ajuda="promotora"), liberados=LIB)
def contraditorio_cmd(ctx, promocao, fatos, empresa, liberados):
    return divulgacao.contraditorio(promocao, fatos, empresa, liberados)


@comando("compartilhar-descoberta", "share-discovery", "divulgacao", "Confere e monta um rascunho bilíngue. Não publica", dados=P("arquivo", "descoberta em JSON", posicional=True), conteudo=P("objeto", "descoberta em JSON, direto"),
         revisado=P("sim_nao", "confirmo que li a prévia inteira", padrao=False), codigo_da_previa=P(ajuda="código que veio com a prévia"), saida=P("arquivo", "arquivo a criar"))
def compartilhar_descoberta(ctx, dados, conteudo, revisado, codigo_da_previa, saida):
    if bool(dados) == bool(conteudo):
        raise ErroUso("informe o arquivo ou o conteúdo")
    d = _ler_json(ctx, dados) if dados else conteudo
    r = divulgacao.compartilhar(d, False, None, ctx.arquivo)
    if revisado and r.get("previa"):
        if codigo_da_previa != r["codigo_da_previa"]:
            return r
        quem = ctx.confirmar(r["previa"], codigo_da_previa) if ctx.confirmar else None
        if not quem:
            return {**r, "confirmacao": "ausente", "orientacao": "A versão final depende de a própria pessoa confirmar, num terminal ou numa janela do aplicativo. Aqui não há esse meio, ou ela não confirmou. Entregue a prévia como prévia; quem pede a versão final não pode ser a IA."}
        r = {**divulgacao.compartilhar(d, True, codigo_da_previa, ctx.arquivo), "confirmacao": quem}
    if saida and r["pronto"]:
        r["arquivo"] = ctx.gravar(saida, r["rascunho"])
    return r


# ---------- prevenção
CHECAGENS = (("serie_e_numero", "como o número é formado"), ("loteria_federal", "qual extração vale"), ("aproximacao", "o que fazer se o número não servir"),
             ("nao_distribuido", "o que fazer se o número não foi distribuído"), ("desclassificacao", "quando e como se desclassifica"),
             ("datas", "datas de cada etapa"), ("entrega", "prazo de entrega"), ("divulgacao", "como o resultado é divulgado"), ("limite_cpf", "limite por pessoa"))


def _preauditoria(ctx, arquivo, regra):
    if not arquivo and not regra:
        raise ErroUso("informe o regulamento, a regra ou os dois")
    itens, avisos = [], []
    if arquivo:
        d = documentos.ler(ctx.arquivo(arquivo))
        m = documentos.mapear(d["paginas"])
        avisos = d["avisos"]
        for k, q in CHECAGENS:
            v = m["temas"][k]
            itens.append({"pergunta": q, "estado": "localizado" if v else "não localizado", "onde": [x["item"] for x in v][:5]})
    if regra:
        regras.validar_regra(regra)
        for campo, q in (("busca", "aproximação para número não distribuído"), ("busca_desclassificado", "aproximação após desclassificação")):
            itens.append({"pergunta": q, "estado": "declarada" if regra.get(campo) else "lacuna", "onde": []})
        for c in regra["componentes"]:
            maior = 10 ** len(c["digitos"]) - 1
            if c["faixa"][0] > 0 and c.get("ajuste") == "subtrair_ate_caber":
                itens.append({"pergunta": f"{c['nome']}: o que fazer se sair zero", "estado": "lacuna", "onde": []})
            if maior > c["faixa"][1] and c.get("ajuste", "nenhum") == "nenhum":
                itens.append({"pergunta": f"{c['nome']}: valores acima de {c['faixa'][1]}", "estado": "lacuna", "onde": []})
            n = c["faixa"][1] - c["faixa"][0] + 1
            if c.get("ajuste", "nenhum") != "nenhum" and (maior + 1) % n:
                itens.append({"pergunta": f"{c['nome']}: {maior + 1} valores possíveis não se dividem igualmente por {n}; algumas posições saem mais", "estado": "atenção", "onde": []})
    return {"itens": itens, "pontos_a_resolver": sum(i["estado"] in ("não localizado", "lacuna", "atenção") for i in itens), "avisos": avisos,
            "aviso": "Lista de conferência técnica. Não aprova o regulamento nem substitui o exame do órgão."}


REG = dict(arquivo=P("arquivo", "regulamento", posicional=True), regra=P("objeto", "regra em JSON"))
for _n, _i, _a in (("preauditoria", "pre-audit", "Procura lacunas no regulamento antes de publicar"), ("compliance", "compliance-check", "Mesma lista, para rotina interna da promotora"),
                   ("conformidade", "conformity", "Mesma lista, para quem analisa promoção de terceiros")):
    comando(_n, _i, "prevencao", _a, **REG)(_preauditoria)


# ---------- comunidade e pesquisa
@comando("jornalismo", "press-kit", "comunidade", "Roteiro de apuração com contraditório", dados=P("arquivo", "conteúdo do relatório em JSON", posicional=True))
def jornalismo(ctx, dados):
    r = _ler_json(ctx, dados) if dados else None
    if r and (e := relatorio.validar(r)):
        raise ErroUso("; ".join(e))
    return {"demonstrado": [f["texto"] for f in r["fatos"]] if r else [], "nao_demonstrado": r["lacunas"] if r else [],
            "perguntar_a_promotora": ["Qual foi o número de referência e a extração?", "Quantos números foram distribuídos e quantos eram elegíveis?", "Houve substituição? Por qual regra?", "Houve aditamento?"],
            "antes_de_publicar": ["refazer o cálculo sem este programa", "ouvir a promotora com prazo razoável", "publicar a resposta na íntegra", "não identificar ganhador sem necessidade"]}


# ---------- método
_GRUPO_REGRA = dict(regra=P("objeto", "regra declarada, em JSON", obrigatorio=True), bilhetes=P("objeto", "lista de bilhetes, ou {extração: lista}", obrigatorio=True), publicado=P(ajuda="número divulgado", obrigatorio=True),
                    sabido=P("objeto", "o que já se sabe dos elegíveis: {maior, menor, total, contagens: [{de, ate, quantidade}], extracao}"))


@comando("evidencia-minima", "minimal-evidence", "auditoria", "O pedido mais barato que decide cada hipótese, e o que já dá para concluir com dado incompleto", **_GRUPO_REGRA)
def evidencia_minima(ctx, regra, bilhetes, publicado, sabido):
    return metodo.evidencia_minima(regra, bilhetes, publicado, sabido)


@comando("defesa", "best-defense", "auditoria", "Monta a melhor explicação regular ainda de pé, inclusive engano de quem audita, e o que a derrubaria", **_GRUPO_REGRA)
def defesa(ctx, regra, bilhetes, publicado, sabido):
    return metodo.defesa(regra, bilhetes, publicado, sabido)


@comando("leituras", "readings", "auditoria", "Compara interpretações de uma regra ambígua e diz se a diferença muda o resultado", alternativas=P("objeto", "{nome da leitura: regra}, de 2 a 8", obrigatorio=True), bilhetes=P("lista", "bilhetes, para ver este sorteio"), publicado=P(ajuda="número divulgado"))
def leituras(ctx, alternativas, bilhetes, publicado):
    return metodo.leituras(alternativas, bilhetes, publicado)


@comando("fontes-independentes", "source-independence", "auditoria", "Junta fontes que repetem a mesma origem e conta quantos apoios restam", fontes=P("objeto", "lista: {nome, url, texto, data, valor, cita: [nomes], oficial}", obrigatorio=True))
def fontes_independentes(ctx, fontes):
    return metodo.independencia(fontes)


@comando("ao-longo-do-tempo", "over-time", "auditoria", "Compara promoções já examinadas: mudanças de mecanismo e recorrência, com as regulares na conta",
         itens=P("objeto", "lista: {promocao, data, achados: [], regra, fonte, promotora}", obrigatorio=True), selecao=P(ajuda="como as promoções foram escolhidas", opcoes=metodo.SELECAO, obrigatorio=True))
def ao_longo_do_tempo(ctx, itens, selecao):
    return metodo.longitudinal(itens, selecao)


@comando("calibrar", "calibrate", "divulgacao", "Aponta frases mais fortes do que as evidências sustentam", texto=P(ajuda="texto a conferir", obrigatorio=True, posicional=True), nivel=P(ajuda="nível dado por classificar-achado", opcoes=NIVEIS, padrao="divergencia_reproduzivel"))
def calibrar(ctx, texto, nivel):
    return metodo.calibrar(texto, divulgacao.NIVEIS[nivel][0])


@comando("caso-administrativo", "administrative-case", "juridico", "Acompanha uma manifestação: protocolo, prazos, exigências, comprovantes, resposta e complemento. Não consulta nem envia",
         acao=P(ajuda="o que fazer", opcoes=["listar", "abrir", "registrar", "ver", "ler-resposta", "complementar"], padrao="listar", posicional=True), caso=P(ajuda="identificador do caso"), assunto=P(ajuda="assunto, ao abrir"), canal=P(ajuda="canal, ao abrir", opcoes=sorted(juridico.dados()["canais"])),
         promocao=P(ajuda="nome da promoção"), pedidos=P("objeto", "ao abrir: lista {id, texto, decide}"), evento=P("objeto", "ao registrar: {tipo (protocolo|prorrogacao|exigencia|cumprimento|encaminhamento|resposta|complemento|recurso|encerramento), data, protocolo, texto, prazo_dias, prazo_ate, exigencia, respondido}"),
         arquivo=P("arquivo", "comprovante, ou a resposta recebida em PDF ou texto"), fatos=P(ajuda="ao complementar: o que há de novo"), juntados=P("lista", "ao complementar: documentos juntados"), liberados=LIB)
def caso_administrativo(ctx, acao, caso, assunto, canal, promocao, pedidos, evento, arquivo, fatos, juntados, liberados):
    A, hoje = acompanhamento, ctx.hoje.isoformat()
    if acao == "listar":
        return A.listar(ctx.pasta, hoje)
    if acao == "abrir":
        return A.situacao(A.abrir(ctx.pasta, assunto, canal, pedidos or [], promocao), hoje)
    if not caso:
        raise ErroUso("informe o caso")
    if acao == "registrar":
        return A.situacao(A.registrar(ctx.pasta, caso, evento, ctx.arquivo(arquivo) if arquivo else None), hoje)
    c = A.carregar(ctx.pasta, caso)
    if acao == "ler-resposta":
        if not arquivo:
            raise ErroUso("informe o arquivo da resposta")
        d = documentos.ler(ctx.arquivo(arquivo))
        return {"sha256": d["sha256"], "avisos": d["avisos"], "instrucoes_suspeitas": d["instrucoes_suspeitas"], **A.pistas("\n".join(d["paginas"]), c["pedidos"])}
    if acao == "complementar":
        return A.complementar(c, fatos, juntados or (), liberados or (), hoje)
    return A.situacao(c, hoje)


@comando("correspondencia", "correspondence", "juridico", "Mensagem formal a empresa ou órgão: confere o endereço, redige, pede sua aprovação e registra a prova. Quem envia é o seu e-mail, não o PromoAudit",
         acao=P(ajuda="o que fazer", opcoes=["conferir-canal", "anexos", "redigir", "reiterar", "aprovar", "exportar", "registrar-envio", "comprovante", "guardar-originais"], obrigatorio=True, posicional=True), caso=P(ajuda="identificador do caso"),
         para=P(ajuda="e-mail do destinatário"), cc=P("lista", "até 2 em cópia"), site=P(ajuda="site oficial, https"), fonte=P(ajuda="página onde o endereço aparece"), texto_da_fonte=P(ajuda="texto dessa página"), canal_conferido=P(ajuda="estado devolvido por conferir-canal"),
         tipo=P(ajuda="tipo de mensagem", opcoes=correspondencia.TIPOS, padrao="esclarecimento"), assunto=P(ajuda="assunto"), corpo=P(ajuda="texto próprio, no lugar do modelo"), fatos=P(ajuda="o que aconteceu"), nome=P(ajuda="quem assina"), empresa=P(ajuda="empresa"), certificado=P(ajuda="autorização da promoção"),
         prazo_dias=P("inteiro", "prazo que você pede"), motivo=P(ajuda="por que escrever antes do prazo pedido, ou de novo"), anexos=P("lista", "arquivos"), codigo=P(ajuda="código da prévia"), servico=P(ajuda="serviço de e-mail usado"), id_mensagem=P(ajuda="id da mensagem no serviço"), enviado_em=P("data", "data do envio"),
         lido=P("objeto", "{para, cc, cco, assunto, corpo, anexos} como está nos enviados"), arquivo=P("arquivo", "comprovante"), originais=P("lista", "anexos que são documento de terceiro, não texto seu"), liberados=LIB)
def correspondencia_cmd(ctx, acao, caso, para, cc, site, fonte, texto_da_fonte, canal_conferido, tipo, assunto, corpo, fatos, nome, empresa, certificado, prazo_dias, motivo, anexos, codigo, servico, id_mensagem, enviado_em, lido, arquivo, originais, liberados):
    C, hoje = correspondencia, ctx.hoje.isoformat()
    ax = [ctx.arquivo(a) for a in anexos or ()]
    if acao == "conferir-canal":
        if not para or not site:
            raise ErroUso("informe para e site. O endereço sai do regulamento, do site oficial ou do cadastro público")
        return C.conferir_canal(para, site, fonte, texto_da_fonte)
    if acao == "anexos":
        return C.sugerir_anexos(ax)
    if acao == "guardar-originais":
        if not ax:
            raise ErroUso("informe os arquivos em anexos")
        return guardar_originais(ctx.pasta, ax, hoje)
    if not caso:
        raise ErroUso("informe o caso; abra um com 'caso-administrativo abrir'")
    if acao in ("redigir", "reiterar"):
        env = [m for m in acompanhamento.carregar(ctx.pasta, caso).get("mensagens", []) if m["estado"] == "enviada"]
        para = para or (env[-1]["para"] if env and acao == "reiterar" else None)
        return C.redigir(ctx.pasta, caso, "reiteracao" if acao == "reiterar" else tipo, para, hoje, assunto, corpo, fatos, nome, empresa, certificado, cc, ax, prazo_dias, canal_conferido, liberados or (), motivo, originais or ())
    if acao == "comprovante":
        return C.comprovante(acompanhamento.carregar(ctx.pasta, caso), hoje)
    if not codigo:
        raise ErroUso("informe o código da prévia")
    if acao == "aprovar":
        return C.aprovar(ctx.pasta, caso, codigo, ctx.confirmar, hoje)
    if acao == "exportar":
        return C.exportar(ctx.pasta, caso, codigo, hoje)
    return C.registrar_envio(ctx.pasta, caso, codigo, servico, id_mensagem, enviado_em or hoje, lido, ctx.arquivo(arquivo) if arquivo else None)


@comando("descoberta", "discovery", "comunidade", "Diz se um achado é inédito, reprodução independente ou refutação, e registra só neste computador", achado=P("objeto", "{promocao, ponto, conclusao (regular|divergente|ambiguo|sem_dados|refutado), autor, evidencia, viu_conclusoes_anteriores}", obrigatorio=True),
         conhecidos=P("objeto", "achados já conhecidos, no mesmo formato"), registrar=P("sim_nao", "guardar no registro local", padrao=False))
def descoberta(ctx, achado, conhecidos, registrar):
    r = desafios.descoberta(ctx.pasta, achado, conhecidos or (), registrar)
    if r.get("registrado"):  # vale o mesmo confirmar, refutar ou achar diferença
        r["percurso"] = jogo.marcar(ctx.pasta, "descoberta", metodo._chave(achado) if isinstance(metodo._chave(achado), str) else json.dumps(metodo._chave(achado), ensure_ascii=False, sort_keys=True), ctx.hoje)
    return r


@comando("versoes-arquivadas", "archived-versions", "auditoria", "Lista versões antigas de uma página no Internet Archive, separadas pelo conteúdo", url=P(ajuda="endereço da página ou do PDF", obrigatorio=True, posicional=True))
def versoes_arquivadas(ctx, url):
    from urllib.parse import quote
    u, _ = rede.validar_url(url, None)
    q = f"https://web.archive.org/cdx/search/cdx?url={quote(url, safe='')}&output=json&fl=timestamp,original,statuscode,digest&limit=5000"
    corpo = ctx.baixador(q, dominios=rede.OFICIAIS)["corpo"]
    if not corpo.strip() or corpo.strip() == b"[]":
        return {"versoes": [], "total_de_capturas": 0, "leitura": "Não haver captura não quer dizer que a página não existia."}
    return metodo.capturas(corpo)


@comando("desafio", "challenge", "comunidade", "Desafios com promoções inventadas", numero=P(ajuda="número do desafio", posicional=True), conclusao=P(ajuda="sua conclusão", opcoes=desafios.CONCLUSOES), resposta=P(ajuda="número que você calculou"))
def desafio(ctx, numero, conclusao, resposta):
    return desafios.jogar(ctx.pasta, numero, conclusao, resposta, ctx.hoje)


@comando("conquistas", "badges", "comunidade", "Seu progresso, guardado só neste computador", participante=P(ajuda="nome para o certificado local"), saida=P("arquivo", "cartão SVG a criar"))
def conquistas(ctx, participante, saida):
    r = desafios.progresso(ctx.pasta)
    if saida:
        r["cartao"] = ctx.gravar(saida, desafios.cartao(r, participante or "Participante"))
    return r


@comando("quest", "game", "comunidade", "PromoAudit Quest: trilha, ovos, medalhas, certificado e mural voluntário. Tudo guardado só aqui",
         acao=P(ajuda="vazio mostra o percurso; ou etapa (00 a 04), ovo (OVO-01 a OVO-12), dica, certificado, conferir, exportar, importar, mural", posicional=True), valor=P(ajuda="resposta, número do ovo ou arquivo, conforme a ação", posicional=True), nivel=P("inteiro", "qual das três dicas", padrao=1),
         participante=P(ajuda="nome ou apelido no certificado ou no mural"), conta=P(ajuda="sua conta no GitHub, se quiser que apareça no mural"), saida=P("arquivo", "arquivo a criar: .svg ou .json"))
def quest_cmd(ctx, acao, valor, nivel, participante, conta, saida):
    a = (acao or "").strip()
    if not a:
        t = trilha.carregar()
        return {"percurso": jogo.painel(ctx.pasta), "trilha": {e["id"]: e["titulo"] for e in t["etapas"]}, "entrada": "A porta da trilha está escondida. Comece pelo que o README não mostra.", "como": ["promoaudit desafio", "promoaudit aprender", "promoaudit quest 00 RESPOSTA", "promoaudit quest OVO-01 RESPOSTA", "promoaudit quest dica OVO-01"]}
    if re.fullmatch(r"\d{1,2}", a):
        e = next((x for x in trilha.carregar()["etapas"] if x["id"] == a.zfill(2)), None)
        if not e or valor is None:
            raise ErroUso("informe uma etapa existente (00 a 04) e a resposta")
        t = trilha.abrir(e["bloco"], valor)
        return {"certo": False, "dica": "Ainda não. Releia o documento, não o seu cálculo."} if t is None else {"certo": True, "texto": t, **jogo.marcar(ctx.pasta, "trilha", e["id"], ctx.hoje)}
    if re.fullmatch(r"(?i)ovo-\d\d", a):
        if valor is None:
            raise ErroUso("informe a resposta; para uma dica: quest dica " + a.upper())
        return jogo.ovo(ctx.pasta, a, valor, ctx.hoje)
    if a in ("dica", "hint"):
        return jogo.dica(valor or "", nivel)
    if a in ("certificado", "certificate"):
        p = jogo.painel(ctx.pasta)
        if p.get("atencao"):
            raise ErroUso(p["atencao"])
        d = certificado.emitir(certificado.chave(ctx.pasta), participante or "", {"nivel": p["nivel"], "pontos": p["pontos"], "desafios": p["contagem"]["desafio"], "academia": p["contagem"]["academia"], "ovos": p["contagem"]["ovo"], "medalhas": [m["nome"] for m in p["medalhas"]]}, ctx.hoje.isoformat())
        t = json.dumps(d, ensure_ascii=False, indent=1) if saida and saida.lower().endswith(".json") else certificado.svg(d)
        return {"arquivo": ctx.gravar(saida, t)} | {"confira": f"promoaudit quest conferir {saida}", "limite": certificado.LIMITE} if saida else {"certificado": d, "limite": certificado.LIMITE}
    if a in ("conferir", "verify"):
        return certificado.conferir(ctx.arquivo(valor or "").read_text(encoding="utf-8"))
    if a in ("exportar", "export"):
        return {"arquivo": ctx.gravar(saida or "percurso.json", json.dumps(jogo.exportar(ctx.pasta), ensure_ascii=False, indent=1))}
    if a in ("importar", "import"):
        return jogo.importar(ctx.pasta, _ler_json(ctx, valor or ""))
    if a in ("mural", "hall"):
        r = jogo.hall(ctx.pasta, participante or "", conta)
        return {**r, "arquivo": ctx.gravar(saida or r["arquivo"], json.dumps(r["conteudo"], ensure_ascii=False, indent=1) + "\n")}
    raise ErroUso("ação desconhecida; rode 'promoaudit quest' para ver as opções")


@comando("aprender", "learn", "comunidade", "Academia em cinco níveis: ler, comparar, calcular, concluir e refutar", nivel=P(ajuda="nível, de 1 a 5", posicional=True), resposta=P(ajuda="resposta do exercício", posicional=True))
def aprender(ctx, nivel, resposta):
    return jogo.aula(ctx.pasta, nivel, resposta, ctx.hoje)


@comando("benchmark", "eval", "comunidade", "Gera casos novos para medir uma IA, ou corrige as respostas dela", semente=P("inteiro", "semente; guarde em segredo até corrigir", obrigatorio=True), casos=P("inteiro", "quantos casos, de 10 a 1000", padrao=60),
         respostas=P("arquivo", "respostas em JSON: lista de {id, classe, referencia}"))
def benchmark(ctx, semente, casos, respostas):
    from . import avaliacao
    return avaliacao.corrigir(semente, casos, _ler_json(ctx, respostas)) if respostas else avaliacao.gerar(semente, casos)


@comando("contribuir", "contribute", "comunidade", "Confere uma resposta antes de você enviar ao projeto", resposta=P("arquivo", "resposta em JSON", obrigatorio=True, posicional=True))
def contribuir(ctx, resposta):
    v = verificar(ctx, resposta, None)
    t = ctx.arquivo(resposta).read_text(encoding="utf-8")
    b = linguagem.bloqueios(json.loads(t)) or linguagem.bloqueios({"texto": t})
    return {"pronto": v["coerente"] and not b, "erros": v["erros"], "bloqueios": b,
            "passos": ["sele a resposta com 'selar'", "publique só o selo na fase cega", "abra o pull request na abertura", "o mantenedor revisa; nada entra sozinho"]}


@comando("explorar", "explore", "comunidade", "Novos usos possíveis, com benefício, custo, risco e teste", novas_aplicacoes=P("sim_nao", "mostra só o que ainda não existe", padrao=False), profundo=P("sim_nao", "inclui lacunas da sua base local", padrao=False))
def explorar(ctx, novas_aplicacoes, profundo):
    a = json.loads(resources.files("promoaudit").joinpath("dados/aplicacoes.json").read_text(encoding="utf-8"))
    r = {"aplicacoes": [x for x in a if not novas_aplicacoes or x["estado"] == "proposta"], "nota": "Proposta só entra no produto depois de passar no teste indicado e na revisão humana."}
    if profundo:
        proms, meta = _local(ctx, exigir=False)
        r["base_local"] = {"promocoes": len(proms), "sem_certificado": sum(not p["certificado"] for p in proms), "sem_data_de_entrega": sum(not any(x["entrega"] for ap in p["apuracoes"] for x in ap["premios"]) for p in proms), **meta}
    return r


@comando("status", "info", "geral", "Versão, pasta, base local e extras instalados")
def status(ctx):
    from importlib.util import find_spec
    b = ctx.base()
    try:
        n, col = len(b.todas()), b.ultima_coleta()
    finally:
        b.fechar()
    try:
        evidencias._ots()
        ots = True
    except ValueError:
        ots = False
    return {"versao": __version__, "pasta": str(ctx.pasta), "promocoes_na_base": n, "ultima_coleta": col, "extras": {"pdf": bool(find_spec("pypdf")), "mcp": bool(find_spec("mcp")), "ots": ots},
            "telemetria": "nenhuma", "limites": "Não acessa lista de participantes. Não envia nada em seu nome."}


@comando("ajuda", "help", "geral", "Lista os comandos ou explica um deles", nome=P(ajuda="comando", posicional=True))
def ajuda(ctx, nome):
    if nome:
        c = COMANDOS[resolver(nome)]
        return {"comando": c.nome, "ingles": c.ingles, "ajuda": c.ajuda, "parametros": {k: {x: y for x, y in s.items() if y not in (None, "", False)} for k, s in c.params.items()}}
    g = {}
    for c in COMANDOS.values():
        g.setdefault(c.grupo, {})[c.nome] = c.ajuda
    return {"comandos": g, "aviso": divulgacao.RODAPE_PT, "notice": divulgacao.RODAPE_EN}
