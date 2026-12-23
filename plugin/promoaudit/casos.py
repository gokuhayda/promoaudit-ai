"""Validação de casos, respostas e fase cega; selos de compromisso."""
import hashlib
import hmac
import json
import re
import secrets
from datetime import date
from importlib import resources
from pathlib import Path

from .regras import ErroRegra, apurar, validar_regra

ARQUIVOS_FASE_CEGA = {"caso.json", "LEIA.md"}
CHAVES_CASO = {"id", "titulo", "fase", "promotora", "autorizacao", "documentos", "extracoes", "observacoes"}
CHAVES_DOC = {"tipo", "url", "sha256", "nota"}


def ler_json(caminho):
    with open(caminho, encoding="utf-8") as f:
        return json.load(f)


def sha256_arquivo(caminho):
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def extracoes_embutidas():
    return json.loads(resources.files("promoaudit").joinpath("dados/extracoes.json").read_text(encoding="utf-8"))["extracoes"]


def carregar_extracoes(raiz=None):
    """Extrações sintéticas do pacote mais as que o repositório registrar em data/extracoes.json."""
    local = Path(raiz) / "data" / "extracoes.json" if raiz else None
    return {**extracoes_embutidas(), **(ler_json(local)["extracoes"] if local and local.exists() else {})}


def validar_caso(pasta, raiz):
    pasta, erros = Path(pasta), []
    try:
        caso = ler_json(pasta / "caso.json")
    except (OSError, ValueError) as e:
        return [f"caso.json ilegível: {e}"]
    for k in ("id", "titulo", "fase", "promotora", "documentos", "extracoes"):
        if not caso.get(k):
            erros.append(f"falta {k}")
    if caso.get("fase") not in ("cega", "revelada"):
        erros.append("fase deve ser 'cega' ou 'revelada'")
    for d in caso.get("documentos") or []:
        if not str(d.get("url", "")).startswith("https://"):
            erros.append("documento sem URL https")
        if d.get("sha256") and not re.fullmatch(r"[0-9a-f]{64}", d["sha256"]):
            erros.append("sha256 malformado")
        if set(d) - CHAVES_DOC:
            erros.append(f"campos não previstos em documento: {sorted(set(d) - CHAVES_DOC)}")
    extr = carregar_extracoes(raiz)
    for e in caso.get("extracoes") or []:
        if str(e) not in extr:
            erros.append(f"extração {e} não está cadastrada em data/extracoes.json")
    if caso.get("fase") == "cega":
        extras = {str(p.relative_to(pasta)) for p in pasta.rglob("*") if p.is_file()} - ARQUIVOS_FASE_CEGA
        if extras:
            erros.append(f"fase cega não admite outros arquivos: {sorted(extras)}")
        if set(caso) - CHAVES_CASO:
            erros.append(f"fase cega não admite os campos: {sorted(set(caso) - CHAVES_CASO)}")
    return erros


def validar_extracoes(raiz):
    erros = []
    for n, e in carregar_extracoes(raiz).items():
        try:
            date.fromisoformat(e["data"])
        except (KeyError, ValueError):
            erros.append(f"{n}: data inválida")
        if len(e.get("bilhetes", [])) != 5 or any(not re.fullmatch(r"[0-9]{6}", b) for b in e["bilhetes"]):
            erros.append(f"{n}: são necessários 5 bilhetes de 6 dígitos")
        if not e.get("fontes"):
            erros.append(f"{n}: sem fonte")
    return erros


def validar_resposta(resp, extracoes):
    """Confere forma e coerência interna. Nunca diz se a resposta é a esperada."""
    erros = []
    for k in ("caso", "participante", "modelo", "extracao", "regra", "numero_referencia"):
        if not resp.get(k):
            erros.append(f"falta {k}")
    if not isinstance(resp.get("viu_resultado_publicado"), bool):
        erros.append("viu_resultado_publicado deve ser true ou false")
    just = resp.get("justificativas")
    if not isinstance(just, list) or not just or any(not j.get("decisao") or not j.get("localizador") for j in just):
        erros.append("justificativas: cada decisão precisa de um localizador no regulamento")
    for k in ("ambiguidades", "limitacoes"):
        if not isinstance(resp.get(k), list):
            erros.append(f"{k} deve ser uma lista (pode ser vazia)")
    ext = extracoes.get(str(resp.get("extracao")))
    if resp.get("extracao") and not ext:
        erros.append("extração não cadastrada")
    if resp.get("regra"):
        try:
            validar_regra(resp["regra"])
            if ext:
                calc = apurar(resp["regra"], ext["bilhetes"])["numero"]
                if calc != resp.get("numero_referencia"):
                    erros.append("numero_referencia não corresponde à regra que você declarou")
        except (ErroRegra, AttributeError, TypeError, KeyError) as e:
            erros.append(f"regra: {e}")
    return erros


def criar_selo(caminho):
    """Selo com sal: sem o sal, um número curto poderia ser descoberto por força bruta."""
    sal = secrets.token_hex(32)
    return calcular_selo(caminho, sal), sal


def calcular_selo(caminho, sal):
    h = hashlib.sha256(bytes.fromhex(sal))
    h.update(Path(caminho).read_bytes())
    return h.hexdigest()


def conferir_selo(caminho, sal, selo):
    return hmac.compare_digest(calcular_selo(caminho, sal), selo.strip().lower())
