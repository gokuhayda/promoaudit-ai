"""Radar nacional: lê o SCPC (SPA/MF) e a Loteria Federal, deduplica, versiona e consulta offline."""
import csv
import hashlib
import io
import json
import re
import sqlite3
import time
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from urllib.parse import urlencode

from . import cnpj, tempo
from .rede import MB, ErroRede, baixar

SCPC = "https://api.scpc.estaleiro.serpro.gov.br/v1/promocao-comercial/export/"
CAIXA = "https://servicebus2.caixa.gov.br/portaldeloterias/api/federal"
MODALIDADES = ("Sorteio", "Assemelhado a Sorteio", "Concurso", "Assemelhado a Concurso", "Vale-Brinde",
               "Assemelhado a Vale-Brinde")
UFS = ("AC AL AM AP BA CE DF ES GO MA MG MS MT PA PB PE PI PR RJ RN RO RR RS SC SE SP TO").split()


class ErroRadar(ValueError):
    pass


def chave_texto(t):
    t = unicodedata.normalize("NFKD", str(t or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def modalidade(texto):
    """A API devolve 'Assemelhada a Sorteio'; a documentação diz 'Assemelhado'. As duas valem."""
    k = chave_texto(texto).replace("assemelhada", "assemelhado")
    for m in MODALIDADES:
        if chave_texto(m) == k:
            return m
    return str(texto or "").strip() or None


def _dinheiro(v):
    if v in (None, ""):
        return None
    t = str(v).strip()
    if "," in t:
        t = t.replace(".", "").replace(",", ".")
    try:
        return str(Decimal(t).quantize(Decimal("0.01")))
    except InvalidOperation as e:
        raise ErroRadar(f"valor monetário ilegível: {v!r}") from e


def _inteiro(v):
    if v in (None, ""):
        return None
    try:
        return int(Decimal(str(v)))
    except (InvalidOperation, ValueError) as e:
        raise ErroRadar(f"número ilegível: {v!r}") from e


def _ufs(t):
    itens = [x.strip().upper() for x in str(t or "").split(",") if x.strip()]
    return UFS[:] if "BR" in itens else itens


def normalizar_json(p):
    if not isinstance(p, dict) or not p.get("numeroPromocao"):
        raise ErroRadar("registro sem numeroPromocao: o formato da fonte pode ter mudado")
    m = p.get("mandatario") or {}
    return {
        "numero": p["numeroPromocao"], "nome": (p.get("nome") or "").strip(), "modalidade": modalidade(p.get("modalidade")),
        "certificado": p.get("numeroCA") or None, "autenticidade": p.get("codigoAutenticidade") or None,
        "situacao": p.get("situacao") or None, "inicio": p.get("dataInicio"), "fim": p.get("dataFim"),
        "quantidade_premios": _inteiro(p.get("quantidadePremios")), "valor_total": _dinheiro(p.get("valorTotal")),
        "series": _inteiro(p.get("quantidadeSeries")), "ufs": _ufs(p.get("abrangencia")),
        "promotora": {"cnpj": m.get("cnpj"), "nome": m.get("nomeFantasia") or m.get("razaoSocial"), "uf": m.get("uf")},
        "apuracoes": [{
            "id": a.get("idApuracao"), "local": a.get("localApuracao"), "data": a.get("fimApuracao") or a.get("inicioApuracao"),
            "participacao_inicio": a.get("inicioParticipacao"), "participacao_fim": a.get("fimParticipacao"),
            "premios": [{"descricao": (x.get("descricao") or "").strip(), "quantidade": _inteiro(x.get("quantidade")),
                         "valor_unitario": _dinheiro(x.get("valor_unitario")), "ordem": str(x.get("ordem") or ""),
                         "entrega": x.get("data_entrega")} for x in a.get("premios") or []],
        } for a in p.get("apuracoes") or []],
        # a documentação da fonte não prevê aderentes na resposta; se um dia vierem, não se perdem
        **({"aderentes": [{"cnpj": x.get("cnpj"), "nome": x.get("nomeFantasia") or x.get("razaoSocial"), "uf": x.get("uf")} for x in p["aderentes"] if isinstance(x, dict)]} if isinstance(p.get("aderentes"), list) else {}),
    }


COLUNAS_CSV = ("numero_promocao", "nome_promocao", "modalidade", "certificado_autorizacao", "situacao", "data_inicio",
               "data_fim", "quantidade_total_premios", "valor_promocao", "quantidade_series", "abrangencia",
               "cnpj_mandatario", "nome_mandatario", "descricao_premio", "quantidade_premio", "valor_premio")


def ler_csv(texto):
    """O CSV traz uma linha por prêmio. Somar linhas contaria a mesma promoção várias vezes."""
    cab = texto.lstrip("\ufeff").split("\n", 1)[0]
    leitor = csv.DictReader(io.StringIO(texto.lstrip("\ufeff")), delimiter=";" if cab.count(";") >= cab.count(",") else ",")
    faltam = [c for c in COLUNAS_CSV if c not in (leitor.fieldnames or [])]
    if faltam:
        raise ErroRadar(f"CSV sem as colunas {faltam}: o formato da fonte pode ter mudado")
    proms = {}
    for l in leitor:
        if any(l[c] is None for c in COLUNAS_CSV):
            raise ErroRadar("o CSV tem linha incompleta, sinal de arquivo cortado: baixe de novo")
        n = l["numero_promocao"]
        if not n:
            raise ErroRadar("linha do CSV sem numero_promocao")
        p = proms.setdefault(n, {
            "numero": n, "nome": l["nome_promocao"].strip(), "modalidade": modalidade(l["modalidade"]),
            "certificado": l["certificado_autorizacao"] or None, "autenticidade": l.get("codigo_autenticidade") or None,
            "situacao": l["situacao"] or None, "inicio": l["data_inicio"] or None, "fim": l["data_fim"] or None,
            "quantidade_premios": _inteiro(l["quantidade_total_premios"]), "valor_total": _dinheiro(l["valor_promocao"]),
            "series": _inteiro(l["quantidade_series"]), "ufs": _ufs(l["abrangencia"]),
            "promotora": {"cnpj": l["cnpj_mandatario"] or None, "nome": l["nome_mandatario"] or None, "uf": l.get("uf_mandatario") or None},
            "_a": {}})
        k = (l.get("inicio_apuracao"), l.get("fim_apuracao"), l.get("inicio_participacao"), l.get("fim_participacao"), l.get("local_da_apuracao"))
        a = p["_a"].setdefault(k, {"id": None, "local": k[4] or None, "data": k[1] or k[0] or None,
                                   "participacao_inicio": k[2] or None, "participacao_fim": k[3] or None, "premios": []})
        a["premios"].append({"descricao": l["descricao_premio"].strip(), "quantidade": _inteiro(l["quantidade_premio"]),
                             "valor_unitario": _dinheiro(l["valor_premio"]), "ordem": l.get("ordem_premio") or "", "entrega": None})
    if proms and sum(x["quantidade"] or 0 for a in p["_a"].values() for x in a["premios"]) != p["quantidade_premios"]:
        p["possivel_corte"] = True  # pode ser corte do arquivo ou erro do próprio cadastro
    for p in proms.values():
        p["apuracoes"] = list(p.pop("_a").values())
    return list(proms.values())


def deduplicar(promocoes):
    """Une por número da promoção; aponta certificado usado por números diferentes, sem fundir."""
    por_num, certs = {}, defaultdict(set)
    for p in promocoes:
        por_num[p["numero"]] = p
        if p["certificado"]:
            certs[p["certificado"]].add(p["numero"])
    return list(por_num.values()), {c: sorted(n) for c, n in certs.items() if len(n) > 1}


def _certificado(t):
    """A fonte só acha o certificado sem pontuação; o regulamento o mostra como 01.012345/2026."""
    d = re.sub(r"[\s./-]", "", str(t))
    if not re.fullmatch(r"[0-9]{4,20}", d):
        raise ErroRadar("certificado deve ter só números, com ou sem ponto e barra")
    return d


def consulta_url(ano, formato="json", **f):
    if not re.fullmatch(r"\d{4}", str(ano)):
        raise ErroRadar("ano deve ter 4 dígitos")
    q = {"anoPromocao": ano}
    if f.get("uf"):
        if f["uf"].upper() not in UFS:
            raise ErroRadar("UF inválida")
        q["uf"] = f["uf"].upper()
    if f.get("cnpj"):
        if not cnpj.valido(f["cnpj"]):
            raise ErroRadar("CNPJ inválido")
        q["cnpjMandatario"] = cnpj.limpar(f["cnpj"])
    if f.get("modalidade"):
        m = modalidade(f["modalidade"])
        if m not in MODALIDADES:
            raise ErroRadar(f"modalidade deve ser uma de {list(MODALIDADES)}")
        q["modalidade"] = m
    for k, api in (("promotora", "nomeMandatario"), ("certificado", "numeroCertificado"), ("nome", "nomePromocao")):
        if f.get(k):
            q[api] = _certificado(f[k]) if k == "certificado" else f[k]
    return SCPC + formato + "?" + urlencode(q)


def _com_nova_tentativa(baixador, url, espera, **k):
    """Repete até três vezes quando a fonte está instável. Recusa (403, 404) não é insistida."""
    for i in range(3):
        try:
            return baixador(url, **k)
        except ErroRede as e:
            if i == 2 or getattr(e, "status", None) not in (429, 500, 502, 503, 504):
                raise
            time.sleep(espera * 4 ** i)


def buscar_scpc(anos, baixador=baixar, pausa=1.0, uf=None, **filtros):
    """Consulta ano a ano. Falha em um ano vira lacuna declarada, não resultado vazio.

    O estado é filtrado aqui, não na fonte: lá, promoção de abrangência nacional (BR) fica fora do filtro por UF.
    """
    if uf and uf.upper() not in UFS:
        raise ErroRadar("UF inválida")
    todas, cobertura = [], []
    for i, ano in enumerate(anos):
        if i:
            time.sleep(pausa)
        url = consulta_url(ano, **filtros)
        try:
            r = _com_nova_tentativa(baixador, url, 2 * pausa, limite=300 * MB, prazo=180)
            bruto = json.loads(r["corpo"])
            if not isinstance(bruto, list):
                raise ErroRadar("a fonte não devolveu uma lista")
            regs = [normalizar_json(x) for x in bruto]
            if uf:
                regs = [p for p in regs if uf.upper() in p["ufs"]]
            todas += regs
            cobertura.append({"ano": ano, "estado": "ok", "registros": len(regs), "url": url,
                              "sha256": hashlib.sha256(r["corpo"]).hexdigest()})
        except (ErroRede, ErroRadar, ValueError) as e:
            cobertura.append({"ano": ano, "estado": "falhou", "erro": str(e), "url": url})
    proms, repetidos = deduplicar(todas)
    return {"promocoes": proms, "cobertura": cobertura, "certificados_repetidos": repetidos}


def ler_extracao(corpo):
    d = json.loads(corpo)
    bil = [str(x).zfill(6) for x in (d.get("listaDezenas") or [])[:5]]
    if len(bil) != 5 or any(not re.fullmatch(r"\d{6}", b) for b in bil) or not d.get("numero"):
        raise ErroRadar("resposta da CAIXA sem os cinco bilhetes: o formato pode ter mudado")
    return {"extracao": int(d["numero"]), "data": tempo.ler_data(d["dataApuracao"]).isoformat(), "bilhetes": bil,
            "aviso": "Confira a ordem dos prêmios na página da CAIXA antes de usar."}


def buscar_extracao(numero=None, baixador=baixar):
    if numero is not None and not re.fullmatch(r"\d{1,6}", str(numero)):
        raise ErroRadar("número de extração inválido")
    return ler_extracao(baixador(CAIXA + (f"/{numero}" if numero else ""), limite=MB)["corpo"])


def auditabilidade(p, tem=()):
    """Classifica pelo que está em mãos: 'regulamento', 'extracao', 'resultado', 'elegiveis'."""
    tem = set(tem)
    if p.get("modalidade") and "Sorteio" not in p["modalidade"]:
        return "INSUFFICIENT_DATA" if not tem else "DOCS_AVAILABLE", "a modalidade não usa número calculável; cabe conferência documental"
    if {"regulamento", "extracao", "resultado", "elegiveis"} <= tem:
        return "FULL_MATH_AUDITABLE", "há regra, extração, resultado e lista de elegíveis"
    if {"regulamento", "extracao"} <= tem:
        return "PARTIAL_AUDITABLE", "dá para calcular a referência, não para confirmar quem estava na disputa"
    if "regulamento" in tem:
        return "DOCS_AVAILABLE", "falta a extração aplicável"
    return "DISCOVERED", "só há dados cadastrais; falta o regulamento"


class Base:
    """Histórico local em SQLite. Cada mudança observada vira uma versão nova; nada é sobrescrito."""

    def __init__(self, caminho):
        self.c = sqlite3.connect(str(caminho))
        self.c.executescript("""
            create table if not exists versao(numero text, capturado text, hash text, dados text, primary key(numero, hash, capturado));
            create table if not exists atual(numero text primary key, hash text, capturado text, dados text);
            create table if not exists coleta(quando text, dados text);
            create table if not exists associacao(nome text, numero text, primary key(nome, numero));""")

    def fechar(self):
        self.c.close()

    def gravar(self, promocoes, cobertura=(), quando=None):
        quando = quando or datetime.now(timezone.utc).isoformat(timespec="seconds")
        novas, mudaram = [], []
        with self.c:
            for p in promocoes:
                dados = json.dumps(p, ensure_ascii=False, sort_keys=True)
                h = hashlib.sha256(dados.encode()).hexdigest()
                ant = self.c.execute("select hash from atual where numero=?", (p["numero"],)).fetchone()
                if ant and ant[0] == h:
                    continue
                (mudaram if ant else novas).append(p["numero"])
                self.c.execute("insert or ignore into versao values(?,?,?,?)", (p["numero"], quando, h, dados))
                self.c.execute("insert or replace into atual values(?,?,?,?)", (p["numero"], h, quando, dados))
            self.c.execute("insert into coleta values(?,?)", (quando, json.dumps(list(cobertura), ensure_ascii=False)))
        return {"novas": novas, "alteradas": mudaram}

    def associar(self, nome, promocoes):
        with self.c:
            self.c.executemany("insert or ignore into associacao values(?,?)", [(chave_texto(nome), p["numero"]) for p in promocoes])

    def associadas(self, nome):
        k = chave_texto(nome)
        return {n for g, n in self.c.execute("select nome, numero from associacao") if k and (k in g or g in k)}

    def todas(self):
        return [json.loads(d) for (d,) in self.c.execute("select dados from atual order by numero")]

    def ultima_coleta(self):
        r = self.c.execute("select quando, dados from coleta order by rowid desc limit 1").fetchone()
        return {"quando": r[0], "cobertura": json.loads(r[1])} if r else None

    def versoes(self, numero):
        vs = [(q, json.loads(d)) for q, d in self.c.execute(
            "select capturado, dados from versao where numero=? order by rowid", (numero,))]
        saida = []
        for i, (q, d) in enumerate(vs):
            saida.append({"capturado": q, "mudancas": [] if i == 0 else diferencas(vs[i - 1][1], d)})
        return saida


def diferencas(a, b, prefixo=""):
    if isinstance(a, dict) and isinstance(b, dict):
        return [x for k in sorted(set(a) | set(b)) for x in diferencas(a.get(k), b.get(k), f"{prefixo}{k}.")]
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        return [x for i, (m, n) in enumerate(zip(a, b)) for x in diferencas(m, n, f"{prefixo}{i}.")]
    return [] if a == b else [{"campo": prefixo.rstrip("."), "antes": a, "depois": b}]


def filtrar(proms, **f):
    r = proms
    if f.get("uf"):
        r = [p for p in r if f["uf"].upper() in p["ufs"]]
    if f.get("modalidade"):
        m = modalidade(f["modalidade"])
        r = [p for p in r if p["modalidade"] == m]
    if f.get("situacao"):
        r = [p for p in r if chave_texto(p["situacao"]) == chave_texto(f["situacao"])]
    if f.get("certificado"):
        r = [p for p in r if p["certificado"] and re.sub(r"\D", "", p["certificado"]) == _certificado(f["certificado"])]
    if f.get("cnpj"):
        r = [p for p in r if p["promotora"]["cnpj"] == cnpj.limpar(f["cnpj"])]
    if f.get("premio_minimo") is not None:
        r = [p for p in r if p["valor_total"] and Decimal(p["valor_total"]) >= Decimal(str(f["premio_minimo"]))]
    if f.get("premio_maximo") is not None:
        r = [p for p in r if p["valor_total"] and Decimal(p["valor_total"]) <= Decimal(str(f["premio_maximo"]))]
    if f.get("premio"):
        k = chave_texto(f["premio"])
        r = [p for p in r if any(k in chave_texto(x["descricao"]) for a in p["apuracoes"] for x in a["premios"])]
    for campo in ("promotora", "texto"):
        if f.get(campo):
            k = chave_texto(f[campo])
            r = [p for p in r if k in chave_texto(p["promotora"]["nome"] if campo == "promotora"
                                                  else f"{p['nome']} {p['promotora']['nome']}")]
    return r


def resumo(proms):
    v = [Decimal(p["valor_total"]) for p in proms if p["valor_total"]]
    por = Counter(p["promotora"]["nome"] or "não informado" for p in proms)
    return {"promocoes": len(proms), "valor_planejado": str(sum(v, Decimal(0))), "sem_valor": len(proms) - len(v),
            "por_modalidade": dict(Counter(p["modalidade"] or "não informada" for p in proms).most_common()),
            "por_situacao": dict(Counter(p["situacao"] or "não informada" for p in proms).most_common()),
            "por_uf": dict(Counter(u for p in proms for u in p["ufs"]).most_common()),
            "maiores_promotoras": dict(por.most_common(10)),
            "aviso": "Valores autorizados no plano, não prêmios comprovadamente entregues. Promoções nacionais contam em todas as UFs."}


def inconsistencias(p):
    """Conferências exatas sobre o próprio cadastro. Achado aqui é pergunta sobre o dado, não sobre a conduta."""
    a = []
    if p["inicio"] and p["fim"] and tempo.dia_brasilia(p["inicio"]) > tempo.dia_brasilia(p["fim"]):
        a.append("início posterior ao fim")
    if p["promotora"]["cnpj"] and not cnpj.valido(p["promotora"]["cnpj"]):
        a.append("CNPJ da promotora não passa na validação")
    itens = [x for ap in p["apuracoes"] for x in ap["premios"]]
    if itens and all(x["quantidade"] is not None and x["valor_unitario"] for x in itens) and p["valor_total"]:
        soma = sum(Decimal(x["valor_unitario"]) * x["quantidade"] for x in itens)
        if abs(soma - Decimal(p["valor_total"])) > Decimal("0.01") * len(itens):
            a.append(f"soma dos prêmios ({soma}) difere do valor total ({p['valor_total']})")
        q = sum(x["quantidade"] for x in itens)
        if p["quantidade_premios"] is not None and q != p["quantidade_premios"]:
            a.append(f"soma das quantidades ({q}) difere do total de prêmios ({p['quantidade_premios']})")
    for ap in p["apuracoes"]:
        d, f = tempo.dia_brasilia(ap["data"]), tempo.dia_brasilia(ap["participacao_fim"])
        if d and f and d < f:
            a.append(f"apuração {ap['id']}: data anterior ao fim da participação")
    if p["modalidade"] and "Sorteio" in p["modalidade"] and p["series"] == 0:
        a.append("sorteio com zero séries informadas")
    return a
