"""Certificado de percurso: credencial no formato Open Badges 3.0, assinada neste computador (Ed25519, eddsa-jcs-2022).

A assinatura mostra que o arquivo não mudou desde que saiu daqui. Não mostra quem é a pessoa nem que alguém de fora a avaliou:
quem emite é a própria pessoa, com a chave dela, e quem controla o computador pode forjar o percurso.
"""
import hashlib
import html
import json
import os
import re
import secrets
from pathlib import Path

# Ed25519 (RFC 8032) em Python puro: sem dependência, para assinar poucos bytes. Não resiste a medição de tempo; não use para outro fim.
_P, _L = 2 ** 255 - 19, 2 ** 252 + 27742317777372353535851937790883648493
_D = -121665 * pow(121666, -1, _P) % _P
_I = pow(2, (_P - 1) // 4, _P)
B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


class ErroCertificado(ValueError):
    pass


def _h(b):
    return int.from_bytes(hashlib.sha512(b).digest(), "little")


def _x(y, sinal):
    x2 = (y * y - 1) * pow(_D * y * y + 1, -1, _P) % _P
    x = pow(x2, (_P + 3) // 8, _P)
    if (x * x - x2) % _P:
        x = x * _I % _P
    if (x * x - x2) % _P or y >= _P or (x == 0 and sinal):
        raise ErroCertificado("chave ou assinatura malformada")
    return _P - x if x & 1 != sinal else x


def _soma(p, q):
    a, b = (p[1] - p[0]) * (q[1] - q[0]) % _P, (p[1] + p[0]) * (q[1] + q[0]) % _P
    c, d = 2 * p[3] * q[3] * _D % _P, 2 * p[2] * q[2] % _P
    e, f, g, h = b - a, d - c, d + c, b + a
    return e * f % _P, g * h % _P, f * g % _P, e * h % _P


def _vezes(n, p):
    r = (0, 1, 1, 0)
    while n:
        if n & 1:
            r = _soma(r, p)
        p, n = _soma(p, p), n >> 1
    return r


_GY = 4 * pow(5, -1, _P) % _P
_GX = _x(_GY, 0)
_G = (_GX, _GY, 1, _GX * _GY % _P)


def _bytes(p):
    z = pow(p[2], -1, _P)
    return (p[1] * z % _P | (p[0] * z % _P & 1) << 255).to_bytes(32, "little")


def _ponto(b):
    n = int.from_bytes(b, "little")
    y = n & (1 << 255) - 1
    x = _x(y, n >> 255)
    return x, y, 1, x * y % _P


def _segredo(k):
    h = hashlib.sha512(k).digest()
    return int.from_bytes(h[:32], "little") & (1 << 254) - 8 | 1 << 254, h[32:]


def publica(k):
    return _bytes(_vezes(_segredo(k)[0], _G))


def assinar(k, m):
    a, pre = _segredo(k)
    pub = _bytes(_vezes(a, _G))
    r = _h(pre + m) % _L
    R = _bytes(_vezes(r, _G))
    return R + ((r + _h(R + pub + m) * a) % _L).to_bytes(32, "little")


def assinatura_vale(pub, m, s):
    try:
        if len(pub) != 32 or len(s) != 64 or (n := int.from_bytes(s[32:], "little")) >= _L:
            return False
        return _bytes(_vezes(n, _G)) == _bytes(_soma(_ponto(s[:32]), _vezes(_h(s[:32] + pub + m) % _L, _ponto(pub))))
    except ErroCertificado:
        return False


def _b58(b):
    n, r = int.from_bytes(b, "big"), ""
    while n:
        n, x = divmod(n, 58)
        r = B58[x] + r
    return "1" * (len(b) - len(b.lstrip(b"\0"))) + r


def _de58(t):
    n = 0
    for c in t:
        if c not in B58:
            raise ErroCertificado("assinatura malformada")
        n = n * 58 + B58.index(c)
    return b"\0" * (len(t) - len(t.lstrip("1"))) + n.to_bytes((n.bit_length() + 7) // 8, "big")


def jcs(o):
    """RFC 8785 para o que usamos: texto, inteiro, lista e objeto. Número quebrado é recusado."""
    if isinstance(o, float):
        raise ErroCertificado("número quebrado não entra na assinatura")
    if isinstance(o, dict):
        return "{" + ",".join(json.dumps(k, ensure_ascii=False) + ":" + jcs(o[k]) for k in sorted(o, key=lambda x: x.encode("utf-16-be"))) + "}"
    if isinstance(o, list):
        return "[" + ",".join(map(jcs, o)) + "]"
    return json.dumps(o, ensure_ascii=False)


def chave(pasta):
    a = Path(pasta) / ".selo" / "quest"
    if not a.is_file():
        a.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with os.fdopen(os.open(a, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
            f.write(secrets.token_bytes(32))
    k = a.read_bytes()
    if len(k) != 32:
        raise ErroCertificado("a chave do certificado está danificada; apague-a para criar outra")
    return k


CONTEXTO = ["https://www.w3.org/ns/credentials/v2", "https://purl.imsglobal.org/spec/ob/v3p0/context-3.0.3.json"]
LIMITE = "Certificado emitido pela própria pessoa. A assinatura mostra que o arquivo não mudou; não é avaliação de terceiro nem prova sobre promoção real."
PALAVRA = "NAVALHA"  # o ovo do certificado: só aparece para quem confere a assinatura


def _did(pub):
    return "did:key:z" + _b58(b"\xed\x01" + pub)


def _resumo(doc, prova):
    return hashlib.sha256(jcs({**prova, "@context": doc["@context"]}).encode()).digest() + hashlib.sha256(jcs({k: v for k, v in doc.items() if k != "proof"}).encode()).digest()


def emitir(k, participante, percurso, hoje):
    from .linguagem import exigir
    nome = " ".join(str(participante).split())[:60]
    if not nome:
        raise ErroCertificado("escreva o nome ou apelido que vai no certificado")
    exigir({"participante": nome})
    did = _did(publica(k))
    d = {"@context": CONTEXTO, "type": ["VerifiableCredential", "OpenBadgeCredential"], "id": "urn:uuid:" + _uuid(), "name": "PromoAudit Quest: percurso", "validFrom": f"{hoje}T00:00:00Z",
         "issuer": {"id": did, "type": ["Profile"], "name": f"{nome} (emissão própria)"},
         "credentialSubject": {"type": ["AchievementSubject"], "name": nome, "achievement": {"id": f"urn:promoaudit:quest:nivel:{percurso['nivel']['numero']}", "type": ["Achievement"], "name": percurso["nivel"]["titulo"], "description": LIMITE,
                               "criteria": {"narrative": f"Pontos: {percurso['pontos']}. Desafios: {percurso['desafios']}. Níveis da academia: {percurso['academia']}. Ovos: {percurso['ovos']}. Todo desfecho certo vale o mesmo."}}},
         "evidence": [{"type": ["Evidence"], "name": "medalhas", "narrative": ", ".join(percurso["medalhas"]) or "nenhuma ainda"}]}
    pr = {"type": "DataIntegrityProof", "cryptosuite": "eddsa-jcs-2022", "created": f"{hoje}T00:00:00Z", "verificationMethod": f"{did}#{did[8:]}", "proofPurpose": "assertionMethod"}
    return {**d, "proof": {**pr, "proofValue": "z" + _b58(assinar(k, _resumo(d, pr)))}}


def _uuid():
    b = bytearray(secrets.token_bytes(16))
    b[6], b[8] = b[6] & 15 | 64, b[8] & 63 | 128
    h = b.hex()
    return "-".join((h[:8], h[8:12], h[12:16], h[16:20], h[20:]))


def ler(texto):
    """Aceita o JSON ou o SVG que o traz dentro."""
    t = str(texto)
    if "<svg" in t[:2000]:
        m = re.search(r'<metadata id="credencial">([^<]{1,200000})</metadata>', t)
        if not m:
            raise ErroCertificado("este SVG não traz credencial")
        t = html.unescape(m[1])
    try:
        d = json.loads(t)
    except ValueError as e:
        raise ErroCertificado("não é um certificado do PromoAudit") from e
    if not isinstance(d, dict) or not isinstance(d.get("proof"), dict):
        raise ErroCertificado("falta a assinatura")
    return d


def conferir(texto):
    d = ler(texto)
    p = dict(d["proof"])
    v = p.pop("proofValue", "")
    did = (d.get("issuer") or {}).get("id", "")
    ok = False
    if p.get("cryptosuite") == "eddsa-jcs-2022" and str(v).startswith("z") and did.startswith("did:key:z") and str(p.get("verificationMethod")).split("#")[0] == did and p.get("proofPurpose") == "assertionMethod":
        pub = _de58(did[9:])
        ok = pub[:2] == b"\xed\x01" and assinatura_vale(pub[2:], _resumo(d, p), _de58(v[1:]))
    s = d.get("credentialSubject") or {}
    return {"integro": ok, "participante": s.get("name") if ok else None, "nivel": (s.get("achievement") or {}).get("name") if ok else None, "criterio": ((s.get("achievement") or {}).get("criteria") or {}).get("narrative") if ok else None, "emissor": did or None,
            **({"palavra": PALAVRA} if ok else {}), "leitura": "o arquivo não mudou desde que foi assinado" if ok else "a assinatura não confere: o arquivo mudou ou não veio do PromoAudit", "limite": LIMITE}


def svg(d):
    """Cartão legível com a credencial dentro, para conferir depois."""
    s, a = d["credentialSubject"], d["credentialSubject"]["achievement"]
    e = lambda t: html.escape(str(t), quote=True)
    n, corpo = e(s["name"]), e(jcs(d))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 800" role="img" aria-labelledby="t d"><title id="t">Certificado PromoAudit Quest</title><desc id="d">{n}, nível {e(a["name"])}. {e(a["criteria"]["narrative"])}</desc><metadata id="credencial">{corpo}</metadata><rect width="1200" height="800" fill="#0f2136"/><rect x="28" y="28" width="1144" height="744" rx="24" fill="none" stroke="#38bdf8" stroke-width="3"/><g fill="none" stroke-linecap="round" stroke-linejoin="round" transform="translate(80 80) scale(1.35)"><circle cx="53" cy="53" r="30" stroke="#38bdf8" stroke-width="8"/><path d="M75 75l28 28" stroke="#38bdf8" stroke-width="10"/><path d="M37 53l11 11 22-25" stroke="#4ade80" stroke-width="7"/></g><g fill="#fff" font-family="Inter, system-ui, sans-serif"><text x="260" y="150" font-size="34" fill="#a9c7e4">PromoAudit Quest</text><text x="260" y="205" font-size="46" font-weight="700">Certificado de percurso</text><text x="96" y="370" font-size="64" font-weight="700">{n}</text><text x="96" y="450" font-size="40" fill="#facc15">{e(a["name"])}</text><text x="96" y="520" font-size="26" fill="#d5e3f0">{e(a["criteria"]["narrative"][:88])}</text><text x="96" y="556" font-size="26" fill="#d5e3f0">{e(a["criteria"]["narrative"][88:])}</text><text x="96" y="650" font-size="22" fill="#a9c7e4">{e(d["validFrom"][:10])} · emitido pela própria pessoa · confira com: promoaudit quest conferir ARQUIVO</text><text x="96" y="690" font-size="20" fill="#a9c7e4">A assinatura mostra que o arquivo não mudou. Não é avaliação de terceiro.</text><text x="96" y="730" font-size="20" fill="#a9c7e4">O PromoAudit AI pode cometer erros. Verifique os resultados em fontes oficiais.</text></g></svg>\n'''
