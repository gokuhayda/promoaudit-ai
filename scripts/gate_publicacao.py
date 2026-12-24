"""Gate de publicação, fail-closed: qualquer dúvida bloqueia.

  python scripts/gate_publicacao.py --modo ci                        sem a lista privada: confere o que dá e diz o que faltou
  python scripts/gate_publicacao.py --modo release --embargo ARQ     exige a lista privada, histórico Git e árvore limpa
  python scripts/gate_publicacao.py --modo release --embargo ARQ dist/x.zip ...   inspeciona também artefatos

A lista privada tem um termo por linha e fica FORA do repositório. Linha começada por "+" libera um texto exato que o titular aprovou, e só ele. O gate nunca imprime o termo achado, só o número da linha.
"""
import argparse
import base64
import binascii
import gzip
import hashlib
import html
import io
import json
import re
import struct
import subprocess
import sys
import tarfile
import tempfile
import unicodedata
import urllib.parse
import zipfile
import zlib
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
TETO, PROFUNDIDADE = 200 << 20, 5
IGNORAR = {".git", "__pycache__", ".venv", "node_modules"}
SEGREDOS = {
    "chave privada": rb"-----BEGIN [A-Z ]*PRIVATE KEY-----", "token do GitHub": rb"\bgh[pousr]_[A-Za-z0-9]{30,}|\bgithub_pat_[A-Za-z0-9_]{40,}", "chave de nuvem": rb"\bAKIA[0-9A-Z]{16}\b",
    "chave de API": rb"\bsk-[A-Za-z0-9_-]{24,}", "token do PyPI": rb"\bpypi-[A-Za-z0-9_-]{40,}", "chave do Google": rb"\bAIza[0-9A-Za-z_-]{35}\b"}
CAMINHOS = re.compile(rb"(/home/(?!runner\b)[a-z][\w.-]+/|/Users/[A-Za-z][\w.-]+/|[A-Z]:\\\\?Users\\\\?[A-Za-z])")
DRIVE = re.compile(rb"https?://(docs|drive)\.google\.com/|https?://claude\.ai/(chat|share)/|https?://(chatgpt\.com|chat\.openai\.com)/(c|share)/")
CPF = re.compile(r"(?<!\d)\d{3}\.\d{3}\.\d{3}-\d{2}(?!\d)")
ACUSACAO = re.compile(r"\b(fraude comprovada|cometeu fraude|houve fraude|empresa fraudulenta|direito garantido a indenizacao)\b")
BINARIOS_OK = {".png", ".ico", ".gz", ".zip", ".whl", ".mcpb", ".tar", ".ots"}


PARECIDAS = str.maketrans("аеорсухіјѕԁɡοαερυνκτιβ", "aeopcyxijsdgoaepvvktib")
PNG_OK = {b"IHDR", b"PLTE", b"IDAT", b"IEND", b"tRNS", b"pHYs", b"sRGB", b"gAMA", b"cHRM", b"sBIT", b"bKGD"}


def normal(t):
    t = unicodedata.normalize("NFKD", t.translate(PARECIDAS))
    return re.sub(r"[^a-z0-9]", "", "".join(c for c in t if not unicodedata.combining(c)).lower().translate(PARECIDAS))


def legivel(b):
    """Texto provável dentro de bytes decodificados; None se for ruído."""
    for enc in ("utf-8", "latin-1"):
        try:
            t = b.decode(enc)
        except UnicodeDecodeError:
            continue
        if t and sum(c.isalnum() or c in " .,;:-_/'\"\n\r\t(){}[]=+<>&%#@!?" for c in t) >= .9 * len(t) and sum(ord(c) < 127 for c in t) >= .7 * len(t):
            return t
    return None


class Termos(list):
    """Termos embargados e, à parte, os textos exatos que o titular liberou."""
    liberados = ()

    def __init__(self, *a):
        super().__init__(*a)
        self.liberados = []


def carregar_termos(arq):
    ts = Termos()
    for i, l in enumerate(Path(arq).read_text(encoding="utf-8").splitlines(), 1):
        t = l.split("#")[0].strip()
        if t.startswith("+"):
            if len(t) < 13:
                raise ValueError(f"linha {i}: liberação curta demais")
            ts.liberados.append(t[1:].strip())
        elif t:
            n = normal(t)
            if len(n) < 4:
                raise ValueError(f"linha {i}: termo curto demais, geraria alarme falso")
            ts.append((i, n))
    if not ts:
        raise ValueError("lista de embargo vazia")
    return ts


class Gate:
    def __init__(self, termos, release, ocr=False):
        self.ocr, self.imagens = ocr, {}
        self.termos, self.release, self.achados, self.vistos, self.lidos = termos, release, [], set(), 0

    def erro(self, onde, o_que):
        if (onde, o_que) not in self.vistos:
            self.vistos.add((onde, o_que))
            self.achados.append(f"{onde}: {o_que}")

    def texto(self, onde, t, prof=0):
        vistos, fila = set(), [(t, 0)]
        while fila:
            v, n = fila.pop()
            if v in vistos:
                continue
            vistos.add(v)
            s = v
            for x in getattr(self.termos, "liberados", ()):
                s = re.sub(re.escape(x) + r"(?![\w/-])", "\n", s)
            nv = normal(s)
            for linha, termo in self.termos:
                if termo in nv or termo in nv[::-1]:
                    self.erro(onde, f"termo embargado (linha {linha} da lista privada)")
            if n < 3:
                fila += [(x, n + 1) for x in self.derivados(onde, v, prof)]

    def derivados(self, onde, t, prof):
        """Outras formas do mesmo texto: entidades, marcas retiradas, escapes, base64 e hexadecimal."""
        if "%" in t:
            yield urllib.parse.unquote(t)
        if "&" in t:
            yield html.unescape(t)
        if "<" in t:
            yield re.sub(r"<[^<>]{0,300}>", "", t)
        if "\\u" in t or "\\x" in t:
            yield re.sub(r"\\u([0-9a-fA-F]{4})|\\x([0-9a-fA-F]{2})", lambda m: chr(int(m[1] or m[2], 16)), t)
        blocos = {m[0] for m in re.finditer(r"[A-Za-z0-9+/_-]{12,}={0,2}", t)}
        blocos |= {re.sub(r"[\s\"',\\]+", "", m[0]) for m in re.finditer(r"(?:[A-Za-z0-9+/_-]{8,}={0,2}[\s\"',\\]+){1,}[A-Za-z0-9+/_-]{2,}={0,2}", t)}
        for s in blocos:
            s = s.rstrip("=").replace("-", "+").replace("_", "/")
            for k in range(4 if len(s) < 5000 else 1):
                c = s[k:]
                c = c[:len(c) - (len(c) % 4 == 1)]
                try:
                    b = base64.b64decode(c + "=" * (-len(c) % 4))
                except (binascii.Error, ValueError):
                    continue
                if b[:4] in (b"PK\3\4", b"\x89PNG") or b[:2] == b"\x1f\x8b":
                    self.dados(f"{onde}!base64", b, prof + 1)
                elif (d := legivel(b)):
                    yield d
        for m in re.finditer(r"\b(?:[0-9a-fA-F]{2}){6,}\b", t):
            if (d := legivel(bytes.fromhex(m[0]))):
                yield d

    def dados(self, onde, b, prof=0):
        self.lidos += len(b)
        if self.lidos > 10 * TETO:
            self.erro(onde, "volume excessivo; inspeção interrompida")
            return
        self.texto(f"nome {onde}", re.sub(r"^git:[0-9a-f]+/?", "", onde), prof)
        for nome, r in SEGREDOS.items():
            if re.search(r, b):
                self.erro(onde, f"parece {nome}")
        if CAMINHOS.search(b):
            self.erro(onde, "caminho de computador pessoal")
        if DRIVE.search(b):
            self.erro(onde, "link privado")
        nome = onde.rsplit("/", 1)[-1].lower()
        if prof > PROFUNDIDADE:
            self.erro(onde, "compactados aninhados demais")
        elif b[:4] == b"PK\3\4":
            self.zip(onde, b, prof)
        elif b[:2] == b"\x1f\x8b":
            self.gz(onde, b, prof)
        elif b[:8] == b"\x89PNG\r\n\x1a\n":
            self.png(onde, b)
            self.figura(onde, b, ".png")
        elif b[:6] == b"GIF89a":
            self.gif(onde, b)
            self.figura(onde, b, ".gif")
        elif b[:4] == b"\x1a\x45\xdf\xa3" and nome.endswith(".webm"):
            self.texto(onde, "".join(m.decode("latin-1") + "\n" for m in re.findall(rb"[\x20-\x7e\xa0-\xff]{4,}", b[:4000] + b[-4000:])))
            if b"\x12\x54\xc3\x67" in b[-4000:] and re.search(rb"(?i)title|artist|comment|location", b[-4000:]):
                self.erro(onde, "vídeo com metadado")
            self.figura(onde, b, ".webm")
        elif nome.endswith(".ico"):
            self.texto(onde, b.decode("latin-1"))
        elif len(b) > 262 and b[257:262] == b"ustar":
            self.tar(onde, b, prof)
        else:
            try:
                t = b.decode("utf-8")
            except UnicodeDecodeError:
                self.erro(onde, "arquivo binário de tipo não previsto")
                t = b.decode("latin-1")
            self.texto(onde, t, prof)
            if not re.search(r"(^|[/!])(tests/|scripts/gate_)", onde):
                for m in CPF.finditer(t):
                    self.erro(onde, "número com formato de CPF")
                    break
            semac = "".join(c for c in unicodedata.normalize("NFKD", t) if not unicodedata.combining(c)).lower()
            if ACUSACAO.search(semac) and not re.search(r"(^|[/!])(tests/|scripts/|harness/benchmark_v2\.py$|promoaudit/(relatorio|divulgacao)\.py)", onde):  # o benchmark traz a pessoa pedindo para acusar, sem nome de empresa
                self.erro(onde, "linguagem de acusação")

    def zip(self, onde, b, prof):
        try:
            z = zipfile.ZipFile(io.BytesIO(b))
            if sum(i.file_size for i in z.infolist()) > TETO:
                return self.erro(onde, "conteúdo descompactado grande demais")
            self.texto(onde, z.comment.decode("latin-1"))
            fim = 0
            for i in sorted(z.infolist(), key=lambda i: i.header_offset):
                h = b[i.header_offset:i.header_offset + 30]
                if i.header_offset != fim or h[:4] != b"PK\3\4":
                    return self.erro(onde, "compactado com dados fora do índice")
                n, x = struct.unpack("<HH", h[26:30])
                self.texto(onde, b[i.header_offset + 30:i.header_offset + 30 + n].decode("utf-8", "replace"))
                fim = i.header_offset + 30 + n + x + i.compress_size
                if i.flag_bits & 8:
                    fim += 16 if b[fim:fim + 4] == b"PK\7\x08" else 12
            if z.start_dir != fim:
                return self.erro(onde, "compactado com dados fora do índice")
            for i in z.infolist():
                self.texto(f"{onde}!{i.filename}", i.comment.decode("latin-1") + i.extra.decode("latin-1"))
                if not i.is_dir():
                    self.dados(f"{onde}!{i.filename}", z.read(i), prof + 1)
        except (zipfile.BadZipFile, RuntimeError, zlib.error, NotImplementedError) as e:
            self.erro(onde, f"compactado ilegível ({type(e).__name__})")

    def gz(self, onde, b, prof):
        try:
            if b[3] & 0x1c:
                self.texto(onde, b[10:2000].split(b"\0\0", 1)[0].decode("latin-1"))
                partes = b[10:4000].split(b"\0")
                for x in partes[:2]:
                    self.texto(onde, x.decode("latin-1"))
            with gzip.open(io.BytesIO(b)) as g:
                d = g.read(TETO + 1)
            if len(d) > TETO:
                return self.erro(onde, "conteúdo descompactado grande demais")
            self.dados(re.sub(r"\.t?gz$", "", onde) + "!", d, prof + 1)
        except (OSError, EOFError, zlib.error):
            self.erro(onde, "compactado ilegível")

    def tar(self, onde, b, prof):
        try:
            with tarfile.open(fileobj=io.BytesIO(b)) as t:
                for m in t:
                    self.texto(f"{onde}{m.name}", f"{m.name} {m.linkname} {m.uname} {m.gname} {m.pax_headers}")
                    if m.isfile():
                        self.dados(f"{onde}{m.name}", t.extractfile(m).read(), prof + 1)
                if b[t.offset:].strip(b"\0"):
                    self.erro(onde, "dados sobrando no fim do compactado")
        except tarfile.TarError:
            self.erro(onde, "compactado ilegível")

    def png(self, onde, b):
        p, idat = 8, b""
        while p + 8 <= len(b):
            n, tipo = struct.unpack(">I4s", b[p:p + 8])
            c = b[p + 8:p + 8 + n]
            if tipo not in PNG_OK:
                if tipo == b"zTXt":
                    try:
                        c = c.split(b"\0", 1)[0] + zlib.decompress(c.split(b"\0", 1)[1][1:])
                    except (zlib.error, IndexError):
                        pass
                self.erro(onde, f"imagem com metadado ou bloco não previsto {tipo.decode('latin-1')}")
                self.texto(onde, c.decode("latin-1"))
            if tipo in (b"PLTE", b"tRNS"):
                self.texto(onde, c.decode("latin-1"))
            if tipo == b"IDAT":
                idat += c
            p += 12 + n
        d = zlib.decompressobj()
        try:
            d.decompress(idat, TETO)
            if d.unused_data or not d.eof:
                self.erro(onde, "dados sobrando dentro da imagem")
        except zlib.error:
            self.erro(onde, "imagem ilegível")
        if p != len(b):
            self.erro(onde, "dados sobrando no fim da imagem")

    def gif(self, onde, b):
        """Anda bloco a bloco: comentário, aplicativo desconhecido ou sobra depois do fim não passam."""
        try:
            p = 13 + (3 * 2 ** ((b[10] & 7) + 1) if b[10] & 128 else 0)

            def sub(p):
                d = b""
                while b[p]:
                    d += b[p + 1:p + 1 + b[p]]
                    p += b[p] + 1
                return p + 1, d
            while b[p] != 0x3b:
                if b[p] == 0x21:
                    tipo = b[p + 1]
                    p, d = sub(p + 2)
                    if tipo == 0xfe or tipo == 0x01 or tipo == 0xff and not d.startswith(b"NETSCAPE2.0"):
                        self.erro(onde, "animação com comentário ou bloco não previsto")
                        self.texto(onde, d.decode("latin-1"))
                elif b[p] == 0x2c:
                    p += 10 + (3 * 2 ** ((b[p + 9] & 7) + 1) if b[p + 9] & 128 else 0)
                    p, _ = sub(p + 1)
                else:
                    return self.erro(onde, "animação ilegível")
            if p + 1 != len(b):
                self.erro(onde, "dados sobrando no fim da animação")
        except IndexError:
            self.erro(onde, "animação ilegível")

    def figura(self, onde, b, tipo):
        """Lê o texto que aparece na imagem e o confere como qualquer outro. Animação: um quadro a cada dois segundos."""
        if not self.ocr:
            return
        h = hashlib.sha256(b).hexdigest()
        if h not in self.imagens:
            with tempfile.TemporaryDirectory() as t:
                a = Path(t) / ("a" + tipo)
                a.write_bytes(b)
                if tipo != ".png":
                    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", str(a), "-vf", "fps=1/2", str(Path(t) / "q%03d.png")], check=True, timeout=300)
                qs = [a] if tipo == ".png" else sorted(Path(t).glob("q*.png"))
                if not qs:
                    raise ValueError(f"não consegui tirar quadros de {onde}")
                self.imagens[h] = "\n".join(subprocess.run(["tesseract", str(q), "stdout", "-l", "por+eng", "--psm", "11"], capture_output=True, check=True, timeout=300).stdout.decode("utf-8", "replace") for q in qs)
        x = self.imagens[h]
        self.texto(f"{onde} (texto na imagem)", x)
        if CPF.search(x):
            self.erro(onde, "número com formato de CPF na imagem")

    def arvore(self, raiz):
        for p in sorted(raiz.rglob("*")):
            r = p.relative_to(raiz)
            if IGNORAR & set(r.parts) or r.parts[0] == "dist":  # os artefatos entram pela linha de comando
                continue
            if p.is_symlink():
                self.erro(str(r), "atalho simbólico")
            elif p.is_file():
                self.dados(r.as_posix(), p.read_bytes())

    def historico(self, raiz):
        def git(*a, entrada=None):
            return subprocess.run(["git", "-C", str(raiz), *a], input=entrada, capture_output=True, check=True).stdout
        if (raiz / ".git" / "shallow").exists():
            return self.erro("git", "clone parcial: o histórico completo é obrigatório")
        objs = {}
        for l in git("cat-file", "--batch-all-objects", "--batch-check").decode().splitlines():
            h, tipo, _ = l.split()
            objs[h] = tipo
        caminhos = dict(l.split(" ", 1) for l in git("rev-list", "--all", "--objects").decode("utf-8", "replace").splitlines() if " " in l)
        for h, tipo in objs.items():
            b = git("cat-file", tipo, h)
            if tipo == "blob":
                self.dados(f"git:{h[:10]}/" + caminhos.get(h, ""), b)
            elif tipo in ("commit", "tag"):
                self.texto(f"git:{tipo}:{h[:10]}", b.decode("utf-8", "replace"))
            else:
                self.texto(f"git:tree:{h[:10]}", git("ls-tree", "--name-only", "-z", h).decode("utf-8", "replace"))
        self.texto("git:refs", git("for-each-ref").decode())
        if self.release and git("status", "--porcelain").strip():
            self.erro("git", "há arquivos fora do commit")
        return len(objs)


def licencas(g, raiz):
    t = (raiz / "pyproject.toml").read_text(encoding="utf-8")
    nucleo = re.search(r"^dependencies\s*=\s*\[(.*?)\]", t, re.M | re.S)
    if nucleo is None:
        g.erro("pyproject.toml", "dependências do núcleo não declaradas")
    elif re.search(r"opentimestamps|pymupdf|fitz", nucleo[1], re.I):
        g.erro("pyproject.toml", "dependência LGPL/AGPL no núcleo")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--modo", choices=["ci", "release"], required=True)
    p.add_argument("--embargo")
    p.add_argument("--raiz", default=str(RAIZ))
    p.add_argument("--ocr", action="store_true", help="lê também o texto das imagens (precisa de Tesseract e FFmpeg)")
    p.add_argument("--json", action="store_true")
    p.add_argument("artefatos", nargs="*")
    a = p.parse_args(argv)
    raiz, faltou = Path(a.raiz).resolve(), []
    try:
        if a.embargo:
            if Path(a.embargo).resolve().is_relative_to(raiz):
                raise ValueError("a lista privada não pode ficar dentro do repositório")
            termos = carregar_termos(a.embargo)
        elif a.modo == "release":
            raise ValueError("modo release exige --embargo")
        else:
            termos = []
            faltou.append("termos embargados (sem lista privada)")
        g = Gate(termos, a.modo == "release", a.ocr)
        g.arvore(raiz)
        licencas(g, raiz)
        n = None
        if (raiz / ".git").exists():
            n = g.historico(raiz)
        elif a.modo == "release":
            raise ValueError("modo release exige o repositório Git com histórico completo")
        else:
            faltou.append("histórico Git")
        for x in a.artefatos:
            g.dados(Path(x).name, Path(x).read_bytes())
        if a.modo == "release" and not a.artefatos:
            raise ValueError("modo release exige os artefatos de distribuição")
    except Exception as e:  # fail-closed: qualquer falha bloqueia
        print(f"BLOQUEADO: {type(e).__name__}: {e}")
        return 2
    r = {"modo": a.modo, "aprovado": not g.achados, "achados": g.achados, "nao_conferido": faltou + ([] if a.ocr else ["texto dentro de imagem (rode com --ocr)"]), "termos": len(termos), "objetos_git": n, "artefatos": [Path(x).name for x in a.artefatos],
         "nota": "Aprovação técnica. Publicar ainda depende de autorização humana."}
    print(json.dumps(r, ensure_ascii=False, indent=2) if a.json else "\n".join(["APROVADO" if r["aprovado"] else "BLOQUEADO", *g.achados, *(f"não conferido: {x}" for x in r["nao_conferido"]), r["nota"]]))
    return 0 if r["aprovado"] else 1


if __name__ == "__main__":
    sys.exit(main())
