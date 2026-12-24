"""Manifestos SHA-256, certificado em três eixos e OpenTimestamps opcional, em programa separado."""
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from .casos import sha256_arquivo
from .divulgacao import RODAPE_PT

RECONHECIMENTO = ("nenhum", "participacao", "verificacao_independente", "refutacao")
VALIDACAO = ("REPRODUCED", "PARTIAL", "INSUFFICIENT_DATA", "DISPUTED")
ANCORA = ("SHA256_ONLY", "PENDING", "CONFIRMED_BITCOIN_NODE", "INVALID")


PAPEIS = ("original", "copia", "derivado", "anotado")


def _procedencia(p):
    """Registro de um arquivo: de onde veio, quando, e de qual original foi feito."""
    if isinstance(p, str):
        p = {"fonte": p}
    if not isinstance(p, dict) or set(p) - {"fonte", "obtido_em", "papel", "derivado_de", "ferramenta"}:
        raise ValueError("procedência aceita: fonte, obtido_em, papel, derivado_de (sha256 do original) e ferramenta")
    r = {"fonte": str(p.get("fonte") or "não informada")}
    if p.get("obtido_em"):
        from .tempo import ler_data
        r["obtido_em"] = ler_data(p["obtido_em"]).isoformat()
    if p.get("papel"):
        if p["papel"] not in PAPEIS:
            raise ValueError(f"papel deve ser um de {PAPEIS}")
        r["papel"] = p["papel"]
    if p.get("papel") in ("derivado", "anotado") and not re.fullmatch(r"[0-9a-f]{64}", str(p.get("derivado_de") or "")):
        raise ValueError("arquivo derivado ou anotado precisa do sha256 do original em 'derivado_de'; sem isso ele tomaria o lugar da evidência")
    if p.get("derivado_de"):
        r["derivado_de"] = str(p["derivado_de"])
    if p.get("ferramenta"):
        r["ferramenta"] = str(p["ferramenta"])[:120]
    return r


def criar_manifesto(arquivos, fontes=None, indisponiveis=None):
    """`fontes`: {nome: endereço ou {fonte, obtido_em, papel, derivado_de, ferramenta}}. `indisponiveis`: fontes que recusaram ou não abriram."""
    fontes, itens = fontes or {}, []
    for a in sorted({Path(x) for x in arquivos}, key=str):
        if not a.is_file():
            raise ValueError(f"{a.name} não é um arquivo")
        itens.append({"arquivo": a.name, "bytes": a.stat().st_size, "sha256": sha256_arquivo(a),
                      **_procedencia(fontes.get(a.name, "não informada"))})
    if not itens or len({i["arquivo"] for i in itens}) != len(itens):
        raise ValueError("informe ao menos um arquivo, sem nomes repetidos")
    if set(fontes) - {i["arquivo"] for i in itens}:
        raise ValueError(f"procedência de arquivo que não está na lista: {sorted(set(fontes) - {i['arquivo'] for i in itens})}")
    fora = []
    for x in indisponiveis or []:
        if not isinstance(x, dict) or not x.get("fonte") or not x.get("quando") or not x.get("motivo"):
            raise ValueError("cada fonte indisponível precisa de fonte, quando e motivo")
        fora.append({k: str(x[k])[:300] for k in ("fonte", "quando", "motivo")})
    hs = {i["sha256"] for i in itens}
    soltos = [i["arquivo"] for i in itens if i.get("derivado_de") and i["derivado_de"] not in hs]
    return {"formato": "promoaudit-manifesto/1", "gerado": datetime.now(timezone.utc).isoformat(timespec="seconds"), "itens": itens, **({"fontes_indisponiveis": fora} if fora else {}),
            **({"avisos": [f"{x}: o original de que ele foi feito não está neste manifesto" for x in soltos]} if soltos else {}),
            "limite": "O hash prova que o arquivo não mudou desde aqui. Não prova origem, autoria nem que o conteúdo é verdadeiro."}


def verificar_manifesto(man, pasta):
    if man.get("formato") != "promoaudit-manifesto/1" or not man.get("itens"):
        raise ValueError("manifesto em formato desconhecido")
    r = []
    for i in man["itens"]:
        nome = i["arquivo"]
        if Path(nome).name != nome or nome in ("", ".", ".."):
            raise ValueError("manifesto com caminho inválido")
        a = Path(pasta) / nome
        r.append({"arquivo": nome, "estado": "ausente" if not a.is_file() else
                  "ok" if sha256_arquivo(a) == i["sha256"] else "alterado"})
    return {"integro": all(x["estado"] == "ok" for x in r), "itens": r}


def certificado(titulo, participante, reconhecimento, validacao, ancora="SHA256_ONLY", sha256=None):
    if reconhecimento not in RECONHECIMENTO or validacao not in VALIDACAO or ancora not in ANCORA:
        raise ValueError(f"use {RECONHECIMENTO}, {VALIDACAO} e {ANCORA}")
    from .linguagem import bloqueios
    if sha256 is not None and not re.fullmatch(r"[0-9a-f]{64}", str(sha256)):
        raise ValueError("sha256 inválido")
    b = bloqueios({"titulo": titulo, "participante": participante})
    if b:
        raise ValueError("; ".join(b))
    return {"formato": "promoaudit-certificado/1", "titulo": titulo, "participante": participante, "emitido": datetime.now(timezone.utc).date().isoformat(),
            "reconhecimento_comunitario": reconhecimento, "validacao_cientifica": validacao, "ancora_criptografica": ancora, "sha256": sha256,
            "nota": "Reconhece participação. Não prova irregularidade nem regularidade de promoção alguma. Emitido localmente por quem o gerou; não é documento oficial.",
            "rodape": RODAPE_PT, "note": "Recognises participation. It is not evidence for or against any promotion, and not an official document."}


def _ots():
    ao_lado = Path(sys.executable).with_name("ots")
    c = str(ao_lado) if ao_lado.exists() else shutil.which("ots")
    if not c:
        raise ValueError("OpenTimestamps não instalado: pip install 'promoaudit-ai[ots]' (LGPL, em programa separado)")
    return c


def _rodar(args, prazo=120):
    try:
        r = subprocess.run([_ots(), *args], capture_output=True, text=True, errors="replace", timeout=prazo)
    except subprocess.TimeoutExpired as e:
        raise ValueError("o serviço de carimbo não respondeu a tempo") from e
    return r.returncode, (r.stdout + r.stderr).strip()


def carimbar(arquivo, calendarios=()):
    """Envia só um resumo com nonce, nunca o arquivo. A prova nasce pendente e leva horas para confirmar."""
    a, prova = Path(arquivo), Path(str(arquivo) + ".ots")
    if prova.exists():
        raise ValueError("já existe prova para este arquivo; atualize-a em vez de carimbar de novo")
    extra = [x for c in calendarios for x in ("-c", c)] + (["-m", "1"] if len(calendarios) == 1 else [])
    cod, saida = _rodar(["stamp", *extra, "--", str(a)])
    if cod or not prova.exists():
        return {"estado": "CALENDAR_UNAVAILABLE", "sha256": sha256_arquivo(a), "detalhe": saida[-300:],
                "aviso": "O hash continua válido como registro de integridade, sem data externa."}
    return {"estado": "PENDING", "prova": prova.name, "sha256": sha256_arquivo(a)}


def atualizar(prova):
    cod, saida = _rodar(["upgrade", "--", str(prova)])
    return {"estado": "UPGRADED_UNVERIFIED" if cod == 0 else "PENDING", "detalhe": saida[-300:]}


def verificar_prova(arquivo, prova):
    """CONFIRMED só quando um nó Bitcoin local confirma. Sem nó, o programa não afirma a data."""
    cod, info = _rodar(["info", "--", str(prova)])
    if cod:
        return {"estado": "INVALID", "detalhe": info[-300:]}
    h = sha256_arquivo(arquivo)
    if f"File sha256 hash: {h}" not in info:
        return {"estado": "INVALID", "detalhe": "a prova é de outro arquivo ou o arquivo foi alterado", "sha256": h}
    if "BitcoinBlockHeaderAttestation" not in info:
        return {"estado": "PENDING", "detalhe": "aguardando inclusão em bloco; rode a atualização mais tarde", "sha256": h}
    cod, saida = _rodar(["verify", "-f", str(arquivo), "--", str(prova)])
    if cod == 0 and "Success!" in saida:
        return {"estado": "CONFIRMED_BITCOIN_NODE", "detalhe": saida[-300:], "sha256": h}
    return {"estado": "UPGRADED_UNVERIFIED", "sha256": h,
            "detalhe": "a prova cita um bloco, mas não houve nó Bitcoin local para conferir"}


def ler_manifesto(caminho):
    return json.loads(Path(caminho).read_text(encoding="utf-8"))
