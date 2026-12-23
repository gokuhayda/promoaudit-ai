"""Metadados de PDF, foto e vídeo, lidos sem biblioteca e sem executar nada do arquivo.

São indícios de baixa força: programas apagam, copiam e reescrevem essas datas. Nada daqui prova adulteração.
"""
import hashlib
import json
import re
import struct
import subprocess
import sys
import zlib
from datetime import datetime, timedelta, timezone
from pathlib import Path

LIMITE, TEXTO = 25 << 20, 300
FERRAMENTA_IA = re.compile(r"(?i)\b(chatgpt|openai|gpt-\d|dall-?e|claude|anthropic|gemini|copilot|midjourney|firefly|stable diffusion|perplexity|notebooklm)\b")
NOTA = ("Metadado é indício fraco. Exportar, assinar, enviar por mensagem ou publicar num site muda ou apaga datas e nomes de programa. Data posterior à do documento não prova alteração, "
        "e falta de metadado não prova que foi retirado. Compare com o cadastro oficial e peça o original.")
EXIF = {0x010E: "descricao", 0x010F: "fabricante", 0x0110: "aparelho", 0x0131: "programa", 0x0132: "modificado", 0x9003: "capturado", 0x9004: "digitalizado", 0x9010: "fuso"}


def _limpo(v):
    v = v.decode("utf-8", "replace") if isinstance(v, bytes) else str(v)
    return re.sub(r"[\x00-\x1f\x7f]+", " ", v).strip()[:TEXTO]


def data_pdf(t):
    m = re.match(r"D:(\d{4})(\d\d)?(\d\d)?(\d\d)?(\d\d)?(\d\d)?(?:([+\-Z])(\d\d)?'?(\d\d)?)?", str(t or ""))
    if not m:
        return None
    a = [int(x) if x else d for x, d in zip(m.groups()[:6], (1, 1, 1, 0, 0, 0))]
    try:
        fuso = None if not m[7] else timezone.utc if m[7] == "Z" else timezone((1 if m[7] == "+" else -1) * timedelta(hours=int(m[8] or 0), minutes=int(m[9] or 0)))
        return datetime(*a, tzinfo=fuso).isoformat()
    except ValueError:
        return None


def _xmp(b):
    i = b.find(b"<x:xmpmeta")
    f = b.find(b"</x:xmpmeta>", i) if i >= 0 else -1
    if f < 0:
        return {}
    bloco, r = b[i:min(f, i + 200_000)], {}
    if re.search(rb"exif:GPS|geo:lat|Iptc4xmpExt:Location", bloco):
        r["tem_localizacao"] = True
    if re.search(rb"trainedAlgorithmicMedia|compositeWithTrainedAlgorithmicMedia", bloco):
        r["declara_uso_de_ia"] = True
    for campo, nome in ((b"xmp:CreateDate", "criado"), (b"xmp:ModifyDate", "modificado"), (b"xmp:CreatorTool", "programa"), (b"pdf:Producer", "produtor"), (b"photoshop:DateCreated", "capturado")):
        v = re.search(re.escape(campo) + rb"(?:=\"([^\"]{1,300})\"|>([^<]{1,300})<)", bloco)
        if v:
            r[nome] = _limpo(v[1] or v[2])
    return r


def _pdf(caminho, b):
    codigo = ("import sys,json\ntry:\n import resource\n resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30))\nexcept Exception: pass\nfrom pypdf import PdfReader\nr=PdfReader(sys.argv[1])\n"
              "if r.is_encrypted: r.decrypt('')\nm=r.metadata or {}\nprint(json.dumps({'info':{str(k)[1:41]:str(v)[:300] for k,v in list(m.items())[:20]},'paginas':len(r.pages)}))")
    try:
        p = subprocess.run([sys.executable, "-I", "-c", codigo, str(caminho)], capture_output=True, timeout=30)
        d = json.loads(p.stdout) if p.returncode == 0 else {"info": {}, "erro": "não foi possível ler as propriedades; instale o extra 'pdf' ou confira o arquivo"}
    except subprocess.TimeoutExpired:
        d = {"info": {}, "erro": "a leitura demorou demais e foi interrompida"}
    i = d["info"]
    r = {"tipo": "PDF", "criado": data_pdf(i.get("CreationDate")), "modificado": data_pdf(i.get("ModDate")), "programa": _limpo(i.get("Creator", "")) or None, "produtor": _limpo(i.get("Producer", "")) or None,
         "titulo": _limpo(i.get("Title", "")) or None, "tem_autor": bool(i.get("Author")), "paginas": d.get("paginas"), "xmp": _xmp(b) or None,
         "gravacoes_no_arquivo": len(re.findall(rb"%%EOF", b)), "assinaturas_digitais": len(re.findall(rb"/ByteRange\s*\[", b)), "erro": d.get("erro")}
    o = []
    if r["criado"] and r["modificado"] and r["criado"] != r["modificado"]:
        o.append("a data de modificação difere da de criação")
    if r["gravacoes_no_arquivo"] > 1:
        o.append("o arquivo foi gravado mais de uma vez; assinar um PDF também faz isso, e arquivos para leitura na web têm duas marcas de fim desde o início")
    if r["assinaturas_digitais"]:
        o.append("há assinatura digital; confira a validade em validar.iti.gov.br. Este programa não a verifica")
    return r, o


def _exif(b):
    """Lê só as etiquetas da tabela EXIF. A posição geográfica nunca é mostrada, apenas se existe."""
    if b[:2] not in (b"II", b"MM"):
        return {}
    e, r, vistos = "<" if b[:2] == b"II" else ">", {}, set()

    def ifd(p, nivel=0):
        if p in vistos or len(vistos) >= 8 or nivel > 3 or p + 2 > len(b):
            return
        vistos.add(p)
        for i in range(min(struct.unpack_from(e + "H", b, p)[0], 200)):
            q = p + 2 + 12 * i
            if q + 12 > len(b):
                return
            tag, tipo, n, v = struct.unpack_from(e + "HHII", b, q)
            if tag == 0x8769:
                ifd(v, nivel + 1)
            elif tag == 0x8825:
                r["tem_localizacao"] = True
            elif tag in EXIF and tipo == 2 and 0 < n < 2000:
                r[EXIF[tag]] = _limpo((b[q + 8:q + 8 + n] if n <= 4 else b[v:v + n]).split(b"\0")[0])
    try:
        ifd(struct.unpack_from(e + "I", b, 4)[0])
    except struct.error:
        pass
    return r


def _jpeg(b):
    p, r = 2, {}
    while p + 4 <= len(b) and b[p] == 0xFF and b[p + 1] not in (0xDA, 0xD9):
        n = struct.unpack_from(">H", b, p + 2)[0]
        s = b[p + 4:p + 2 + n]
        if b[p + 1] == 0xE1 and s.startswith(b"Exif\0\0"):
            r |= _exif(s[6:])
        p += 2 + max(n, 2)
    return {"tipo": "JPEG", **r, "xmp": _xmp(b) or None}


def _png(b):
    p, r, t = 8, {}, {}
    while p + 12 <= len(b):
        n, k = struct.unpack_from(">I", b, p)[0], b[p + 4:p + 8]
        s = b[p + 8:p + 8 + n]
        if k in (b"tEXt", b"zTXt", b"iTXt") and b"\0" in s[:80] and len(t) < 20:
            c, v = s.split(b"\0", 1)
            if k == b"iTXt" and c == b"XML:com.adobe.xmp":
                r["xmp"] = _xmp(v) or None
                p += 12 + n
                continue
            if re.search(rb"(?i)gps|location|latitude|longitude|geo", c):  # diz que existe, nunca onde
                r["tem_localizacao"] = True
                p += 12 + n
                continue
            if k == b"zTXt":
                try:
                    v = zlib.decompressobj().decompress(v[1:], 20000)
                except zlib.error:
                    v = b""
            t[_limpo(c)[:60]] = _limpo(v)
        elif k == b"tIME" and n == 7:
            r["modificado"] = "%04d-%02d-%02dT%02d:%02d:%02d" % struct.unpack(">HBBBBB", s)
        elif k == b"eXIf" and "_e" not in r:
            r |= _exif(s) | {"_e": 1}
        p += 12 + n
    r.pop("_e", None)
    return {"tipo": "PNG", **r, "textos": {c: v for c, v in t.items() if not re.search(r"(?i)gps|latitude|longitude", v)} or None}


def _mp4(f, total):
    """Percorre as caixas sem carregar o vídeo."""
    r, base = {}, datetime(1904, 1, 1, tzinfo=timezone.utc)

    def caixas(p, fim, nivel=0):
        while p + 8 <= fim:
            f.seek(p)
            c = f.read(16)
            n, k, cab = struct.unpack_from(">I", c)[0], c[4:8], 8
            if n == 1 and len(c) == 16:
                n, cab = struct.unpack_from(">Q", c, 8)[0], 16
            n = n or fim - p
            if n < cab:
                return
            if k in (b"moov", b"udta") and nivel < 3:
                caixas(p + cab, min(p + n, fim), nivel + 1)
            elif k == b"mvhd":
                f.seek(p + cab)
                m = f.read(32)
                if len(m) == 32:
                    q, d, esc, dur = struct.unpack_from(">xxxxQQIQ", m) if m[0] else struct.unpack_from(">xxxxIIII", m)
                    r.update(criado=(base + timedelta(seconds=q)).isoformat() if 0 < q < 1 << 33 else None, modificado=(base + timedelta(seconds=d)).isoformat() if 0 < d < 1 << 33 else None, duracao_s=round(dur / esc, 1) if esc else None)
            elif k in (b"\xa9too", b"\xa9swr"):
                r["programa"] = _limpo(f.read(min(n, 200)))
            p += n
    caixas(0, total)
    return {"tipo": "MP4 ou MOV", **r}


def ler(caminho):
    p = Path(caminho)
    total, ini_c2pa = p.stat().st_size, b""
    h, o = hashlib.sha256(), []
    with p.open("rb") as f:
        for x in iter(lambda: f.read(1 << 20), b""):
            h.update(x)
        f.seek(0)
        ini = f.read(16)
        if ini[4:8] == b"ftyp":
            r = _mp4(f, total)
            o = ["em vídeo publicado em rede social, a data costuma ser a do processamento pela plataforma"]
        else:
            if total > LIMITE:
                raise ValueError("arquivo maior que 25 MB")
            f.seek(0)
            b = f.read()
            ini_c2pa = b if b"c2pa" in b else b""
            if ini.startswith(b"%PDF"):
                r, o = _pdf(p.resolve(), b)
            elif ini.startswith(b"\xff\xd8"):
                r = _jpeg(b)
            elif ini.startswith(b"\x89PNG\r\n\x1a\n"):
                r = _png(b)
            else:
                raise ValueError("formato não suportado; use PDF, JPEG, PNG, MP4 ou MOV")
    r = {k: v for k, v in r.items() if v not in (None, "")}
    feito = FERRAMENTA_IA.search(json.dumps(r, ensure_ascii=False))
    if feito or b"c2pa" in ini_c2pa or (r.get("xmp") or {}).get("declara_uso_de_ia"):
        o.append(f"há marca de ferramenta de IA ou de procedência digital{f' ({feito[0]})' if feito else ''}: trate como cópia processada, guarde também o original e ligue um ao outro no manifesto")
    if len(r) <= 1:
        o.append("nenhum metadado útil; é o comum em arquivo que passou por aplicativo de mensagem ou site")
    return {"sha256": h.hexdigest(), "metadados": r, "conteudo_nao_confiavel": True, "observacoes": o, "nota": NOTA}
