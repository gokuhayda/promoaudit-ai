"""Cliente HTTPS mínimo e defensivo: sem redes internas, sem redirecionamento livre, com teto de bytes."""
import http.client
import ipaddress
import socket
import ssl
import zlib
from urllib.parse import urljoin, urlsplit

from . import __version__

OFICIAIS = ("api.scpc.estaleiro.serpro.gov.br", "scpc.seae.fazenda.gov.br", "servicebus2.caixa.gov.br",
            "loterias.caixa.gov.br", "www.gov.br", "www.in.gov.br", "in.gov.br", "www.planalto.gov.br", "portal.stf.jus.br", "jurisprudencia.stf.jus.br", "www.stj.jus.br", "scon.stj.jus.br",
            "falabr.cgu.gov.br", "www.consumidor.gov.br", "consumidor.gov.br", "www2.susep.gov.br", "web.archive.org")
# O programa diz quem é. Se a fonte recusar mesmo assim, a recusa é registrada, não contornada.
AGENTE = f"Mozilla/5.0 (compatible; promoaudit/{__version__}; +https://github.com/gokuhayda/promoaudit-ai)"
MB = 1 << 20
PUBLICO_V6 = ipaddress.ip_network("2000::/3")
EMBUTE_V4 = (ipaddress.ip_network("2002::/16"), ipaddress.ip_network("2001::/32"))


class ErroRede(OSError):
    status = None


def resolver(host, porta):
    try:
        infos = socket.getaddrinfo(host, porta, type=socket.SOCK_STREAM)
    except OSError as e:
        raise ErroRede(f"não foi possível resolver {host}") from e
    ips = list(dict.fromkeys(i[4][0] for i in infos))
    for ip in ips:
        e = ipaddress.ip_address(ip.split("%")[0])
        e = getattr(e, "ipv4_mapped", None) or e
        v6 = e.version == 6 and (e not in PUBLICO_V6 or any(e in r for r in EMBUTE_V4))
        if not e.is_global or e.is_multicast or v6:
            raise ErroRede(f"{host} aponta para endereço não público; acesso recusado")
    return ips


def validar_url(url, dominios=OFICIAIS):
    u = urlsplit(url)
    if u.scheme != "https" or not u.hostname or u.username or u.password or u.port not in (None, 443):
        raise ErroRede("só são aceitas URLs https, sem credenciais e na porta padrão")
    host = u.hostname.lower().rstrip(".")
    if dominios is not None and not any(host == d or host.endswith("." + d) for d in dominios):
        raise ErroRede(f"{host} não está na lista de domínios autorizados")
    return u, host


class _Conexao(http.client.HTTPSConnection):
    """Conecta ao IP já validado, mantendo o nome para TLS. Evita troca de DNS entre a checagem e o uso."""

    def __init__(self, host, ip, prazo):
        super().__init__(host, 443, timeout=prazo, context=ssl.create_default_context())
        self._ip = ip

    def connect(self):
        s = socket.create_connection((self._ip, self.port), self.timeout)
        self.sock = self._context.wrap_socket(s, server_hostname=self.host)


def ler_corpo(resposta, limite):
    cod = [c.strip().lower() for c in (resposta.getheader("Content-Encoding") or "").split(",") if c.strip()]
    if len(cod) > 1 or (cod and cod[0] not in ("gzip", "identity")):
        raise ErroRede("codificação de conteúdo recusada")
    d = zlib.decompressobj(31) if cod == ["gzip"] else None
    saida, total = [], 0
    while True:
        bloco = resposta.read(64 * 1024)
        if not bloco:
            break
        while bloco:
            parte = d.decompress(bloco, MB) if d else bloco
            bloco = d.unconsumed_tail if d else b""
            total += len(parte)
            if total > limite:
                raise ErroRede(f"resposta maior que o limite de {limite // MB} MB")
            saida.append(parte)
    if d and not d.eof:
        raise ErroRede("resposta compactada incompleta")
    return b"".join(saida)


def baixar(url, dominios=OFICIAIS, limite=25 * MB, prazo=60, saltos=5, conexao=_Conexao):
    """Devolve {'url','status','cabecalhos','corpo'}. Cada redirecionamento passa pelas mesmas checagens."""
    for _ in range(saltos + 1):
        u, host = validar_url(url, dominios)
        ip = resolver(host, 443)[0]
        c = conexao(host, ip, prazo)
        try:
            alvo = (u.path or "/") + (f"?{u.query}" if u.query else "")
            c.request("GET", alvo, headers={"Host": host, "User-Agent": AGENTE, "Accept": "text/html,application/xhtml+xml,application/json,application/pdf;q=0.9,*/*;q=0.8",
                                            "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.5", "Accept-Encoding": "gzip", "Connection": "close"})
            r = c.getresponse()
            if r.status in (301, 302, 303, 307, 308):
                url = urljoin(url, r.getheader("Location") or "")
                v = urlsplit(url)
                if v.scheme == "http" and v.netloc.lower().removesuffix(":80") == host:  # o mesmo órgão manda para http: segue em https, nunca sem TLS
                    url = v._replace(scheme="https", netloc=host).geturl()
                continue
            if r.status != 200:
                e = ErroRede(f"{host} respondeu HTTP {r.status}" + (". A fonte recusou o acesso automático: isso não quer dizer que a informação não exista. Abra no navegador e informe o que viu, com o endereço" if r.status in (401, 403, 429) else ""))
                e.status = r.status
                raise e
            return {"url": url, "status": r.status, "cabecalhos": {k.lower(): v for k, v in r.getheaders()},
                    "corpo": ler_corpo(r, limite)}
        except (http.client.HTTPException, ssl.SSLError, TimeoutError, zlib.error) as e:
            raise ErroRede(f"falha ao ler {host}: {type(e).__name__}") from e
        finally:
            c.close()
    raise ErroRede("redirecionamentos demais")
