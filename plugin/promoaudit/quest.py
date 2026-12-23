"""PromoAudit Quest: trilha de enigmas. O texto de cada etapa abre com a resposta da anterior.

A cifra serve só para evitar spoiler acidental. Não protege segredo: respostas curtas podem ser
descobertas por tentativa. Nada que importe a uma auditoria pode ficar aqui.
"""
import base64
import hashlib
import hmac
import json
import re
import secrets
import unicodedata
from importlib import resources

ITERACOES = 200_000


def normalizar(resposta):
    t = unicodedata.normalize("NFKD", str(resposta)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", t)


def _chave(resposta, sal):
    return hashlib.pbkdf2_hmac("sha256", normalizar(resposta).encode(), sal, ITERACOES)


def _fluxo(chave, n):
    blocos = (hmac.new(chave, b"f" + i.to_bytes(4, "big"), hashlib.sha256).digest() for i in range(n // 32 + 1))
    return b"".join(blocos)[:n]


def fechar(texto, resposta):
    sal, dados = secrets.token_bytes(16), texto.encode()
    k = _chave(resposta, sal)
    c = bytes(a ^ b for a, b in zip(dados, _fluxo(k, len(dados))))
    return {"sal": sal.hex(), "texto": base64.b64encode(c).decode(),
            "confere": hmac.new(k, b"t" + c, hashlib.sha256).hexdigest()}


def abrir(bloco, resposta):
    """Devolve o texto, ou None se a resposta estiver errada."""
    k, c = _chave(resposta, bytes.fromhex(bloco["sal"])), base64.b64decode(bloco["texto"])
    if not hmac.compare_digest(hmac.new(k, b"t" + c, hashlib.sha256).hexdigest(), bloco["confere"]):
        return None
    return bytes(a ^ b for a, b in zip(c, _fluxo(k, len(c)))).decode()


def gerar(fonte):
    """fonte: {'inicio': texto, 'etapas': [{'id', 'titulo', 'resposta', 'abre'}]}"""
    return {"inicio": fonte["inicio"],
            "etapas": [{"id": e["id"], "titulo": e["titulo"], "bloco": fechar(e["abre"], e["resposta"])}
                       for e in fonte["etapas"]]}


def carregar():
    return json.loads(resources.files("promoaudit").joinpath("dados/trilha.json").read_text(encoding="utf-8"))


def validar(trilha):
    erros, vistos = [], set()
    if not trilha.get("inicio") or not trilha.get("etapas"):
        return ["trilha sem início ou sem etapas"]
    for e in trilha["etapas"]:
        if set(e) != {"id", "titulo", "bloco"}:
            erros.append(f"etapa com campos inesperados: {sorted(e)}")
            continue
        if e["id"] in vistos:
            erros.append(f"etapa repetida: {e['id']}")
        vistos.add(e["id"])
        b = e["bloco"]
        if set(b) != {"sal", "texto", "confere"} or not re.fullmatch(r"[0-9a-f]{64}", b["confere"]):
            erros.append(f"{e['id']}: bloco malformado")
    return erros
