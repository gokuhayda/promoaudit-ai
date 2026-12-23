"""Lê por dentro o que vai junto com um texto: CPF, acusação e caso sob embargo também saem por anexo.

Vale para dossiê, prontidão e correspondência. Nada é extraído para o disco; arquivo compactado é lido em memória, com teto.
"""
import email
import email.policy
import hashlib
import io
import re
import zipfile
from pathlib import Path

from . import documentos, linguagem

INTERNOS = r"(?i)ordem_de_envio|manifesto\.json|rascunho|interno|privado|nao_publicar|embargo|gabarito|cofre"
TEXTO = {".txt", ".md", ".csv", ".tsv", ".json", ".html", ".htm", ".xhtml", ".xml", ".svg", ".py", ".ics", ".srt", ".vtt", ".log", ".yaml", ".yml"}
ZIPADO = {".docx", ".xlsx", ".pptx", ".odt", ".ods", ".odp", ".zip"}
MB = 1 << 20
MAX_LIDO, MAX_ITENS, MAX_FUNDO, RAZAO = 40 * MB, 2000, 3, 200


class NaoLido(ValueError):
    pass


def _tags(t):
    """Quebra de linha antes de cada bloco, para parágrafo e célula não emendarem. A marca fica: atributo e comentário também são lidos."""
    return re.sub(r"(</?(?:w:)?(?:p|tr|td|tc|br|div|li|cell|row|text:p|table:table-cell)\b)", r"\n\1", t, flags=re.I)


def _decodificar(b):
    for m, c in ((b"\xef\xbb\xbf", "utf-8-sig"), (b"\xff\xfe", "utf-16"), (b"\xfe\xff", "utf-16")):
        if b.startswith(m):
            return b.decode(c, "replace")
    if b"\0" in b[:4096]:
        raise NaoLido("arquivo binário")
    try:
        return b.decode("utf-8")
    except UnicodeDecodeError:
        t = b.decode("latin-1")
        if sum(c < " " and c not in "\t\n\r\f" for c in t) * 100 > len(t):  # compactado ou cifrado não é texto antigo
            raise NaoLido("arquivo binário")
        return t


def _zip(b, fundo):
    r, lido = [], 0
    try:
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            its = z.infolist()
            if len(its) > MAX_ITENS:
                raise NaoLido(f"compactado com mais de {MAX_ITENS} itens")
            for i in its:
                r.append(i.filename)
                if i.is_dir():
                    continue
                if i.flag_bits & 1:
                    raise NaoLido("compactado com senha")
                if i.file_size > MB and i.file_size > RAZAO * max(1, i.compress_size):
                    raise NaoLido("compactado com expansão suspeita")
                with z.open(i) as f:
                    c = f.read(MAX_LIDO - lido + 1)  # o tamanho declarado pode mentir: conta o que sai
                lido += len(c)
                if lido > MAX_LIDO:
                    raise NaoLido("conteúdo grande demais para conferir")
                e = Path(i.filename).suffix.lower()
                if e in TEXTO | ZIPADO | {".rels", ".rtf", ".eml", ".pdf"}:
                    r.append(texto_de(i.filename, c, fundo + 1))
                elif e not in {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bin", ".emf", ".wmf", ".ttf", ".odttf"}:
                    raise NaoLido(f"há item que não sei ler dentro do compactado: {i.filename[:60]}")
    except (zipfile.BadZipFile, NotImplementedError, RuntimeError, EOFError, OSError) as x:
        raise NaoLido("compactado ilegível") from x
    return "\n".join(r)


def _rtf(t):
    t = re.sub(r"\\'([0-9a-fA-F]{2})", lambda m: bytes.fromhex(m[1]).decode("cp1252", "replace"), t)
    t = re.sub(r"\\u(-?\d{1,6}) ?\??", lambda m: chr(n) if not 0xD800 <= (n := int(m[1]) % 65536) < 0xE000 else "", t)
    t = re.sub(r"\\(?:par|line|tab|cell|row)\b ?", "\n", t)
    return re.sub(r"\\[a-z]{1,32}-?\d{0,10} ?|[{}]", "", t)


def _eml(b, fundo):
    m = email.message_from_bytes(b, policy=email.policy.default)
    r = [f"{k}: {v}" for k, v in m.items() if k.lower() in ("subject", "from", "to", "cc", "bcc")]
    for p in m.walk():
        if p.is_multipart():
            continue
        n = p.get_filename()
        r.append(texto_de(n, p.get_payload(decode=True) or b"", fundo + 1) if n else _tags(_decodificar(p.get_payload(decode=True) or b"")))
        r.append(n or "")
    return "\n".join(r)


def texto_de(nome, b, fundo=0):
    """Texto de um arquivo, ou NaoLido, com o motivo. A extensão ajuda, mas o conteúdo decide."""
    e = Path(nome).suffix.lower()
    if fundo > MAX_FUNDO:
        raise NaoLido("compactado dentro de compactado em excesso")
    if len(b) > MAX_LIDO:
        raise NaoLido("arquivo grande demais para conferir")
    if b[:4] == b"PK\x03\x04":
        return _tags(_zip(b, fundo))
    if b[:5] == b"%PDF-" or e == ".pdf":
        if fundo:
            raise NaoLido("há PDF dentro do compactado; anexe-o à parte")
        raise NaoLido("PDF")  # quem chama com caminho usa documentos.ler
    if b[:5] == b"{\\rtf" or e == ".rtf":
        return _rtf(_decodificar(b))
    if e == ".eml":
        return _eml(b, fundo)
    return _tags(_decodificar(b))


def conferir(arquivos):
    """Lista com `recusado` (não pode ir) e `conferir` (a pessoa olha), e o total de bytes."""
    r, hs, tot = [], {}, 0
    for a in map(Path, arquivos or ()):
        b = a.read_bytes()
        h = hashlib.sha256(b).hexdigest()
        tot += len(b)
        av, nao = [], []
        if h in hs:
            nao.append(f"igual a {hs[h]}")
        hs.setdefault(h, a.name)
        if re.search(INTERNOS, a.name):
            nao.append("material interno")
        t = None
        try:
            if b[:5] == b"%PDF-":
                d = documentos.ler(a)
                t = "\n".join(d["paginas"])
                av += [x for x in d["avisos"] if "pouco texto" in x]
            else:
                t = texto_de(a.name, b)
        except NaoLido as x:
            av.append(f"{x}: confira à mão se há CPF, nome ou acusação")
        except (ValueError, OSError, ImportError):
            av.append("não consegui ler por dentro; confira à mão")
        for x, onde in ((a.name, "no nome"), (t, "")):
            if not x:
                continue
            p = [y for f in range(0, len(x), linguagem.MAXIMO - 200) for y in linguagem.dados_pessoais(x[f:f + linguagem.MAXIMO])]
            if {"CPF", "documento", "cartão"} & set(p):
                nao.append(f"tem CPF, documento ou cartão {onde}".strip() + "; use versão com tarja")
            elif p:
                av.append(f"parece ter {', '.join(dict.fromkeys(p))}")
            if linguagem.acusacao(x[:linguagem.MAXIMO]):
                av.append("tem palavra acusatória; leia antes")
            if linguagem.embargado(x):
                nao.append("trata de caso sob embargo")
        r.append({"arquivo": a.name, "sha256": h, "bytes": len(b), **({"recusado": list(dict.fromkeys(nao))} if nao else {}), **({"conferir": list(dict.fromkeys(av))} if av else {})})
    return r, tot


def recusas(itens):
    return [f"anexo {x['arquivo']}: {'; '.join(x['recusado'])}" for x in itens if x.get("recusado")]
