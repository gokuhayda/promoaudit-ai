"""Dados sintéticos no formato observado na API do SCPC em dezembro de 2026. Empresas inventadas."""
import csv
import io
import json
from pathlib import Path


def documentos_md(raiz=Path(__file__).resolve().parent.parent):
    """Os .md do projeto. Pasta oculta (como o .venv que o uv cria na raiz), menos .github, e saída de montagem são de terceiros."""
    fora = {"dist", "build", "node_modules", "venv", "env"}
    return [p for p in raiz.rglob("*.md") if not any(x in fora or x.startswith(".") and x not in (".github", ".claude", ".agents") for x in p.relative_to(raiz).parts)]


def cnpj_ficticio(n):
    from promoaudit.cnpj import _dv
    b = f"{n:08d}0001"
    d = _dv(b)
    return b + d + _dv(b + d)


def promo(n, ano=2030, **k):
    p = {"numeroPromocao": f"{ano}/{n:05d}", "nome": f"Promoção Inventada {n}", "modalidade": "Assemelhada a Sorteio", "numeroCA": f"04.{n:06d}/{ano}",
         "codigoAutenticidade": str(n), "situacao": "AUTORIZADA", "dataInicio": f"{ano}-03-01T03:00:00.000+00:00", "dataFim": f"{ano}-05-10T17:00:00.000+00:00",
         "quantidadePremios": "3", "valorTotal": 2500.0, "quantidadeSeries": "10", "abrangencia": "AC, RO",
         "mandatario": {"cnpj": cnpj_ficticio(n), "nomeFantasia": f"LOJA FICTÍCIA {n}", "razaoSocial": None, "endereco": "RUA A", "numero": "1", "complemento": None, "bairro": "B", "cidade": "C", "uf": "AC", "cep": "00000000"},
         "apuracoes": [{"idApuracao": str(n), "localApuracao": "Sede", "inicioApuracao": None, "fimApuracao": f"{ano}-05-10T17:00:00.000+00:00", "inicioParticipacao": f"{ano}-03-01T03:00:00.000+00:00",
                        "fimParticipacao": f"{ano}-05-02T02:59:00.000+00:00", "premios": [{"descricao": "Vale", "quantidade": 2, "valor_unitario": 1000.0, "valor_total": 2000.0, "ordem": "1", "data_entrega": None},
                                                                                       {"descricao": "Brinde", "quantidade": 1, "valor_unitario": 500.0, "valor_total": 500.0, "ordem": "2", "data_entrega": None}],
                        "endereco": "RUA A", "numero": "1", "complemento": "", "bairro": "B", "cidade": "C", "uf": "AC", "cep": "0"}]}
    p.update(k)
    return p


COLUNAS = """sequencia numero_promocao nome_promocao modalidade certificado_autorizacao codigo_autenticidade situacao data_inicio data_fim quantidade_total_premios valor_promocao quantidade_series
abrangencia cnpj_mandatario nome_mandatario endereco_mandatario numero_mandatario complemento_mandatario bairro_mandatario municipio_mandatario uf_mandatario cep_mandatario local_da_apuracao
complemento_apuracao numero_apuracao bairro_apuracao municipio_apuracao uf_apuracao cep_apuracao inicio_apuracao fim_apuracao inicio_participacao fim_participacao descricao_premio quantidade_premio
valor_premio ordem_premio""".split()


def como_csv(proms, sep=";"):
    s = io.StringIO()
    w = csv.DictWriter(s, COLUNAS, delimiter=sep, restval="")
    w.writeheader()
    for p in proms:
        for a in p["apuracoes"]:
            for x in a["premios"]:
                w.writerow({"numero_promocao": p["numeroPromocao"], "nome_promocao": p["nome"], "modalidade": p["modalidade"], "certificado_autorizacao": p["numeroCA"], "codigo_autenticidade": p["codigoAutenticidade"],
                            "situacao": p["situacao"], "data_inicio": "01/03/2030", "data_fim": "10/05/2030", "quantidade_total_premios": p["quantidadePremios"], "valor_promocao": "2.500,00", "quantidade_series": p["quantidadeSeries"],
                            "abrangencia": p["abrangencia"], "cnpj_mandatario": p["mandatario"]["cnpj"], "nome_mandatario": p["mandatario"]["nomeFantasia"], "uf_mandatario": "AC", "local_da_apuracao": a["localApuracao"],
                            "fim_apuracao": "10/05/2030", "descricao_premio": x["descricao"], "quantidade_premio": x["quantidade"], "valor_premio": "1.000,00" if x["quantidade"] == 2 else "500,00", "ordem_premio": x["ordem"]})
    return s.getvalue()


def servidor(por_ano, falhas=()):
    """Baixador falso: responde como a API, por ano."""
    from urllib.parse import parse_qs, urlsplit
    from promoaudit.rede import ErroRede

    def baixar(url, **k):
        ano = int(parse_qs(urlsplit(url).query)["anoPromocao"][0])
        if ano in falhas:
            raise ErroRede("HTTP 503")
        return {"url": url, "status": 200, "cabecalhos": {}, "corpo": json.dumps(por_ano.get(ano, [])).encode()}
    return baixar


def pdf(linhas, extra=b""):
    """PDF mínimo de uma página, com texto simples em latin-1."""
    esc = [l.encode("latin-1", "replace").replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)") for l in linhas]
    fluxo = b"BT /F1 11 Tf 50 780 Td 14 TL " + b" ".join(b"(" + e + b") Tj T*" for e in esc) + b" ET " + extra
    objs = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R]/Count 1>>", b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
            b"<</Length %d>>stream\n" % len(fluxo) + fluxo + b"\nendstream", b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>"]
    s, pos = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        pos.append(len(s))
        s += b"%d 0 obj" % i + o + b"endobj\n"
    x = len(s)
    return s + b"xref\n0 6\n0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % p for p in pos) + b"trailer<</Size 6/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % x
