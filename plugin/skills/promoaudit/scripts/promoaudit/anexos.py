"""Lê por dentro o que vai junto com um texto: CPF, acusação e caso sob embargo também saem por anexo.

Vale para dossiê, prontidão e correspondência. Nada é extraído para o disco; arquivo compactado é lido em memória, com um teto
único para tudo o que estiver aninhado. O que não dá para ler por dentro não vai: a exceção é foto, que a pessoa precisa olhar.
Acusação escrita pela própria pessoa é recusada; documento de terceiro que a contém (notícia, resposta da empresa, decisão) pode
ir, se ela disser que é original e não texto seu (`originais`). O original fica guardado à parte, sem alteração, por `guardar`.
"""
import bz2
import email
import email.policy
import gzip
import hashlib
import io
import json
import lzma
import re
import tarfile
import zipfile
import zlib
from pathlib import Path
from zlib import error as zlib_error

from . import documentos, linguagem

INTERNOS = r"(?i)ordem_de_envio|manifesto\.json|rascunho|interno|privado|nao_publicar|embargo|gabarito|cofre"
TEXTO = {".txt", ".md", ".csv", ".tsv", ".json", ".html", ".htm", ".xhtml", ".xml", ".svg", ".py", ".ics", ".srt", ".vtt", ".log", ".yaml", ".yml"}
ZIPADO = {".docx", ".xlsx", ".pptx", ".odt", ".ods", ".odp", ".zip"}
MB = 1 << 20
MAX_LIDO, MAX_ITENS, MAX_FUNDO, RAZAO, MAX_TEXTO = 40 * MB, 2000, 3, 200, 4_000_000
FOTO = {b"\x89PNG\r\n\x1a\n": "PNG", b"\xff\xd8\xff": "JPEG", b"GIF87a": "GIF", b"GIF89a": "GIF", b"BM": "BMP", b"II*\0": "TIFF", b"MM\0*": "TIFF"}
ESCRITORIO = re.compile(r"(?:xl|word|ppt)/(?:printerSettings/\w+\.bin|fonts/\w+\.(?:odttf|fntdata)|(?:media|embeddings)/\w+\.(?:emf|wmf))|ObjectReplacements/.*|Thumbnails/thumbnail\.png|Configurations2/.*", re.I)


class _Teto:
    """Soma o que saiu de todos os níveis: dez compactados de 39 MB dentro de um não passam."""
    def __init__(self):
        self.lido = self.itens = self.fotos = 0

    def item(self):
        self.itens += 1
        if self.itens > MAX_ITENS:
            raise NaoLido(f"compactado com mais de {MAX_ITENS} itens")

    def ler(self, f):
        try:
            c = f.read(MAX_LIDO - self.lido + 1)  # o tamanho declarado pode mentir: conta o que sai
        except (zlib_error, lzma.LZMAError, EOFError, OSError) as x:
            raise NaoLido("compactado ilegível") from x
        self.lido += len(c)
        if self.lido > MAX_LIDO:
            raise NaoLido("conteúdo grande demais para conferir")
        return c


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


def _foto(b):
    return next((v for k, v in FOTO.items() if b.startswith(k)), None) or ("WEBP" if b[:4] == b"RIFF" and b[8:12] == b"WEBP" else "HEIC" if b[4:8] == b"ftyp" and b[8:12] in (b"heic", b"heix", b"mif1", b"avif") else None)


def _ler_foto(a):
    """Texto da foto, se houver leitor neste computador. Ajuda a achar CPF na captura; não substitui o olho."""
    from . import midia
    try:
        return midia.ocr(a, mascarar=False)["texto"] if a.suffix.lower() in midia.IMAGENS else None
    except (midia.ErroMidia, OSError):
        return None


def _texto_solto(b):
    """Trechos legíveis de um binário, em ASCII e UTF-16: CPF escondido em .bin também é CPF."""
    return "\n".join(m.decode("latin-1") for x in (b, b.replace(b"\0", b"")) for m in re.findall(rb"[\x20-\x7e\xa0-\xff]{6,}", x))


def _texto_de_foto(b):
    """O que está escrito dentro do arquivo da foto: metadados, comentário e o que vier colado no fim, em qualquer posição.

    Foto comprimida é cheia de letras ao acaso. Só conta trecho com cara de texto, com mais rigor no meio, onde não costuma haver metadado.
    """
    def cara_de_texto(x, minimo, parte):
        return [l for l in dict.fromkeys(_texto_solto(x).split("\n")) if len(l) >= minimo and len(re.findall(r"[A-Za-z0-9 .,:;/_<>=\"'()@-]", l)) >= parte * len(l)]
    return "\n".join([*cara_de_texto(b[:MB], 6, .8), *cara_de_texto(b[MB:-MB], 11, .9), *cara_de_texto(b[MB:][-MB:], 6, .8), *_blocos_png(b)])


def _blocos_png(b):
    """Texto comprimido nos blocos zTXt e iTXt do PNG."""
    r, i = [], 8
    while b[:4] == b"\x89PNG" and i + 8 <= len(b) and len(r) < 50:
        n, tipo = int.from_bytes(b[i:i + 4], "big"), b[i + 4:i + 8]
        if tipo in (b"zTXt", b"iTXt"):
            d = b[i + 8:i + 8 + n]
            for k in range(d.find(b"\0") + 1, min(len(d), d.find(b"\0") + 200)):
                if d[k:k + 1] == b"x":
                    try:
                        r.append(zlib.decompressobj().decompress(d[k:], MB).decode("utf-8", "replace"))
                        break
                    except zlib.error:
                        pass
        i += n + 12
    return r


def _item(nome, c, fundo, teto):
    if ESCRITORIO.fullmatch(nome.lstrip("/")):
        return _texto_solto(c)
    if _foto(c):
        teto.fotos += 1
        return _texto_de_foto(c)
    try:
        return texto_de(nome, c, fundo + 1, teto)
    except NaoLido as x:
        raise NaoLido(str(x) if "compactad" in str(x) or "dentro" in str(x) else f"há item que não sei ler dentro do compactado: {nome[:60]}") from x


def _zip(b, fundo, teto):
    r = []
    try:
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            its = z.infolist()
            r.append(z.comment.decode("utf-8", "replace"))
            for i in its:
                teto.item()
                r += [i.filename, i.comment.decode("utf-8", "replace")]
                if i.is_dir():
                    continue
                if i.flag_bits & 1:
                    raise NaoLido("compactado com senha")
                if i.file_size > MB and i.file_size > RAZAO * max(1, i.compress_size):
                    raise NaoLido("compactado com expansão suspeita")
                with z.open(i) as f:
                    c = teto.ler(f)
                r.append(_item(i.filename, c, fundo, teto))
    except (zipfile.BadZipFile, NotImplementedError, RuntimeError, EOFError, OSError, zlib_error) as x:
        raise NaoLido("compactado ilegível") from x
    return "\n".join(r)


def _comprimido(nome, b, fundo, teto):
    """gzip, bzip2 e xz, com ou sem tar dentro."""
    ab = gzip.GzipFile if b[:2] == b"\x1f\x8b" else bz2.BZ2File if b[:3] == b"BZh" else lzma.LZMAFile
    with ab(fileobj=io.BytesIO(b)) if ab is gzip.GzipFile else ab(io.BytesIO(b)) as f:
        c = teto.ler(f)
    if len(c) > MB and len(c) > RAZAO * len(b):
        raise NaoLido("compactado com expansão suspeita")
    teto.item()
    dentro = re.sub(r"(?i)\.t(gz|bz2?|xz)$", ".tar", nome)
    return _item(re.sub(r"(?i)\.(gz|bz2|xz)$", "", dentro), c, fundo, teto)


def _tar(b, fundo, teto):
    r = []
    try:
        with tarfile.open(fileobj=io.BytesIO(b), mode="r:") as z:
            for i in z:
                teto.item()
                r += [i.name, *map(str, (i.pax_headers or {}).values())]
                if i.isdir():
                    continue
                if not i.isreg():
                    raise NaoLido("compactado com atalho ou arquivo especial")
                r.append(_item(i.name, teto.ler(z.extractfile(i)), fundo, teto))
    except (tarfile.TarError, EOFError, OSError, ValueError) as x:
        if isinstance(x, NaoLido):
            raise
        raise NaoLido("compactado ilegível") from x
    return "\n".join(r)


def _e_tar(b):
    if len(b) < 512 or not any(b[:512]):
        return False
    try:
        return sum(b[:148]) + 256 + sum(b[156:512]) == int(b[148:156].strip(b" \0") or b"x", 8)
    except ValueError:
        return False


def _rtf(t):
    t = re.sub(r"\\'([0-9a-fA-F]{2})", lambda m: bytes.fromhex(m[1]).decode("cp1252", "replace"), t)
    t = re.sub(r"\\u(-?\d{1,6}) ?\??", lambda m: chr(n) if not 0xD800 <= (n := int(m[1]) % 65536) < 0xE000 else "", t)
    t = re.sub(r"\\(?:par|line|tab|cell|row)\b ?", "\n", t)
    return re.sub(r"\\[a-z]{1,32}-?\d{0,10} ?|[{}]", "", t)


def _eml(b, fundo, teto):
    m = email.message_from_bytes(b, policy=email.policy.default)
    r = [f"{k}: {v}" for k, v in m.items() if k.lower() in ("subject", "from", "to", "cc", "bcc")]
    for p in m.walk():
        if p.is_multipart():
            continue
        n, c = p.get_filename(), p.get_payload(decode=True) or b""
        teto.item()
        r.append(_item(n, c, fundo, teto) if n or _foto(c) else _tags(_decodificar(c)))
        r.append(n or "")
    return "\n".join(r)


def _sem_marcas(t):
    """O que se lê na tela, sem etiqueta nenhuma: palavra partida por <span> comprido volta a ser uma."""
    return re.sub(r"<[^<>]*>", "", t) if "<" in t else ""


def texto_de(nome, b, fundo=0, teto=None):
    """Texto de um arquivo, ou NaoLido, com o motivo. A extensão ajuda, mas o conteúdo decide."""
    teto, e = teto or _Teto(), Path(nome or "").suffix.lower()
    if fundo > MAX_FUNDO:
        raise NaoLido("compactado dentro de compactado em excesso")
    if len(b) > MAX_LIDO:
        raise NaoLido("arquivo grande demais para conferir")
    if b[:4] in (b"PK\x03\x04", b"PK\x05\x06") or zipfile.is_zipfile(io.BytesIO(b)):  # também o zip com algo colado na frente
        return _tags(_zip(b, fundo, teto))
    if b[:2] == b"\x1f\x8b" or b[:3] == b"BZh" or b[:6] == b"\xfd7zXZ\0":
        return _comprimido(nome, b, fundo, teto)
    if _e_tar(b):
        return _tar(b, fundo, teto)
    if b[:4] in (b"Rar!", b"7z\xbc\xaf") or e in (".rar", ".7z"):
        raise NaoLido("compactado em formato que não leio (use .zip)")
    if b[:5] == b"%PDF-" or e == ".pdf":
        if fundo:
            raise NaoLido("há PDF dentro do compactado; anexe-o à parte")
        raise NaoLido("tem nome de PDF, mas não é PDF")  # PDF de verdade é lido em conferir, por documentos.ler
    if b[:5] == b"{\\rtf" or e == ".rtf":
        return _rtf(_decodificar(b))
    if e == ".eml":
        return _eml(b, fundo, teto)
    return _tags(_decodificar(b))


# Frase de regra, que fala de fraude em geral, não de alguém: comum em regulamento e lei.
NORMATIVA = re.compile(r"\b(ser(a|ao)|poder(a|ao)|dever(a|ao)|fica(m|ra|rao)?|sujeit\w*|respond\w*|vedad\w*|proibid\w*|desclassific\w*|exclu\w*|em caso de|caso (haja|seja)|suspeita de|tentativa de|indicios? de|penalidade\w*|pena|multa|nao se responsabiliza)\b")

PASSADO = re.compile(r"\b(comet(eu|eram)|pratic(ou|aram)|fez|fizeram|houve|viol(ou|aram)|descumpri(u|ram)|fraud(ou|aram)|engan(ou|aram)|manipul(ou|aram)|foi o que|e o que)\b")


# Mas a cláusula deixa de ser geral quando chama alguém de alguma coisa, no presente ou no futuro: "a loja é fraudadora e deverá pagar multa".
_ALVO = r"(empresas?|lojas?|promotoras?|redes?|marcas?|organizadoras?|mandatarias?|companhias?|firmas?|sites?|franquias?)"
_COISA = r"(fraudes?|golpes?|crimes?|roubos?|manipulac(ao|oes)|estelionatos?|adulterac(ao|oes)|falsificac(ao|oes))"
DIRETA = re.compile(rf"{linguagem.DITO_DE_PADRAO.replace('ilega(l|is)|ilicit[oa]s?|fraude|golpe|crime|mentira', 'mentira')}|\b(e|eh|sao|foi|foram|era|eram) (uma?|uns|umas|puro|pura) (fraude|golpe|crime|roubo|enganacao)\b"
                    rf"|\b{_ALVO}\b(?! (que|se|quando)\b)(?:(?! (?:de|por|podera|que|exclui\w*|desclassifica\w*|pune) )[^.;\n]){{0,60}}\b{linguagem.ROTULO_BRANDO}\b(?<!fraude)(?<!golpe)(?<!crime)|\b{linguagem.ROTULO_BRANDO}s? {_ALVO}\b"
                    rf"|\b{_COISA} (d[aeo]s?|n[ao]s?|pel[ao]s?|por parte d[aeo]s?) (ess[ea] |est[ea] )?{_ALVO}\b"
                    r"|(?<!que )(?<!quem )(?<!se )(?<!caso )\b(frauda|manipula|engana|rouba|falsifica|adultera|lesa|aplicam? golpes?|cometem? (fraudes?|crimes?)|praticam? (fraudes?|crimes?|estelionato))m?\b(?! (sera|serao|fica|ficam|respondera|perde)\b)")
DE_ALGUEM = re.compile(r"(?i:\b(?:fraudes?|golpes?|crimes?|roubos?|manipula[cç][aã]o|estelionato|adultera[cç][aã]o|falsifica[cç][aã]o) (?:d[ao]|n[ao]|pel[ao]) )([A-ZÀ-Ý]\w+)")
INSTITUICOES = set("promocao campanha lei codigo internet participante participantes loteria regulamento uniao justica receita concurso sorteio apuracao cadastro inscricao art artigo lgpd cdc cpf caixa secretaria ministerio brasil empresa".split())


def _de_alguem(y):
    p = linguagem.plano(y)
    nome = DE_ALGUEM.search(y)
    return bool(linguagem.ROTULO.search(p) or PASSADO.search(p) or DIRETA.search(p) or nome and linguagem.plano(nome[1]) not in INSTITUICOES)


def acusacoes(t):
    """Frases que acusam. Cláusula que prevê o que acontece com quem frauda, sem dizer que alguém frauda, não conta."""
    r = []
    for f in range(0, len(t), linguagem.MAXIMO - 200):
        x = t[f:f + linguagem.MAXIMO]
        if not linguagem.acusacao(x):
            continue
        fs = [y for y in re.split(r"(?<=[.;!?])\s+|\n\s*\n", x) if y.strip()]
        ac = [y for y in fs if linguagem.acusacao(y)]
        r += [y.strip()[:160] for y in ac if not NORMATIVA.search(linguagem.plano(y)) or _de_alguem(y)] or ([] if ac else [x.strip()[:160]])  # partida entre frases: vale o conjunto
    return r


def conferir(arquivos, originais=()):
    """Lista com `recusado` (não pode ir) e `conferir` (a pessoa olha), e o total de bytes.

    `originais`: nomes dos arquivos que a pessoa declara serem documento de terceiro, não texto dela.
    """
    r, hs, tot, orig = [], {}, 0, {Path(o).name for o in originais or ()}
    for a in map(Path, arquivos or ()):
        b = a.read_bytes()
        h = hashlib.sha256(b).hexdigest()
        tot += len(b)
        av, nao = [], []
        if h in hs:
            nao.append(f"igual a {hs[h]}")
        hs.setdefault(h, a.name)
        if not b:
            nao.append("arquivo vazio")
        if re.search(INTERNOS, a.name):
            nao.append("material interno")
        t, teto = None, _Teto()
        try:
            if b[:5] == b"%PDF-":
                d = documentos.ler(a)
                t = "\n".join(d["paginas"])
                av += [x for x in d["avisos"] if "pouco texto" in x]
            elif _foto(b):
                t = _texto_de_foto(b)
                lido = _ler_foto(a)
                t = "\n".join(filter(None, (t, lido)))
                av.append(f"é foto ({_foto(b)}): olhe se aparece CPF, nome ou acusação" + ("; o leitor automático já passou, mas erra" if lido is not None else ""))
            else:
                t = texto_de(a.name, b, teto=teto)
        except NaoLido as x:
            nao.append(f"{x}: não consigo conferir por dentro; mande o conteúdo em PDF, foto ou texto")
        except (ValueError, OSError) as x:
            if "instale o extra" in str(x):  # PDF íntegro, sem o leitor nesta instalação
                av.append("sem o leitor de PDF instalado não conferi por dentro; leia tudo antes")
            else:
                nao.append("não consegui ler por dentro; mande o conteúdo em outro formato")
        if teto.fotos:
            av.append(f"tem {teto.fotos} imagem(ns) dentro: olhe se aparece CPF, nome ou acusação")
        if t and len(t) > MAX_TEXTO:
            nao.append(f"texto com mais de {MAX_TEXTO // 1_000_000} milhões de letras: divida para eu conferir inteiro")
            t = None
        for x, onde in ((a.name, "no nome"), (t, "")):
            if not x:
                continue
            x = "\n".join(filter(None, (x, _sem_marcas(x))))
            p = [y for f in range(0, len(x), linguagem.MAXIMO - 200) for y in linguagem.dados_pessoais(x[f:f + linguagem.MAXIMO])]
            if {"CPF", "documento", "cartão"} & set(p):
                nao.append(f"tem CPF, documento ou cartão {onde}".strip() + "; use versão com tarja")
            elif p:
                av.append(f"parece ter {', '.join(dict.fromkeys(p))}")
            ac = acusacoes(x)
            if ac and a.name in orig and not onde:
                av.append(f"documento de terceiro, declarado por você, com frase acusatória: “{ac[0]}”. Cite-o como do autor dele, não como seu")
            elif ac:
                nao.append(f"acusa {onde}".strip() + f": “{ac[0]}”. Se o texto é seu, descreva o que verificou; se é documento de outra pessoa, declare-o em 'originais'")
            if any(linguagem.institucional(x[f:f + linguagem.MAXIMO]) for f in range(0, len(x), linguagem.MAXIMO - 200)):
                nao.append("atribui conclusão ao PromoAudit; a conclusão é sua")
            if linguagem.embargado(x):
                nao.append("trata de caso sob embargo")
        r.append({"arquivo": a.name, "sha256": h, "bytes": len(b), **({"recusado": list(dict.fromkeys(nao))} if nao else {}), **({"conferir": list(dict.fromkeys(av))} if av else {})})
    return r, tot


def guardar(pasta, arquivos, hoje):
    """Copia cada original, sem mudar um byte, para a área privada. Ela nunca entra em dossiê, minuta ou mensagem."""
    d = Path(pasta) / "privado" / "originais"
    d.mkdir(parents=True, exist_ok=True, mode=0o700)
    ind = d / "indice.json"
    r = json.loads(ind.read_text(encoding="utf-8")) if ind.is_file() else []
    for a in map(Path, arquivos):
        b = a.read_bytes()
        h = hashlib.sha256(b).hexdigest()
        if not any(x["sha256"] == h for x in r):
            c = d / h
            c.write_bytes(b)
            c.chmod(0o600)
            r.append({"arquivo": a.name, "sha256": h, "bytes": len(b), "guardado_em": hoje})
    ind.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    ind.chmod(0o600)
    return {"guardados": r, "onde": str(d), "alterados_depois": [x["arquivo"] for x in r if not (d / x["sha256"]).is_file() or hashlib.sha256((d / x["sha256"]).read_bytes()).hexdigest() != x["sha256"]],
            "nota": "Cópia exata, só neste computador. O resumo prova que não mudou desde esta data, não quem escreveu nem quando."}


def recusas(itens):
    return [f"anexo {x['arquivo']}: {'; '.join(x['recusado'])}" for x in itens if x.get("recusado")]
