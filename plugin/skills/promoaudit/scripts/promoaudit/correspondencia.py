"""Comunicação formal com empresa ou órgão: confere o canal, redige, pede a aprovação da pessoa e registra a prova.

O PromoAudit não envia e-mail nem guarda senha. Quem envia é a integração autorizada do agente (Gmail, Outlook ou outra),
com o conteúdo exato que a pessoa aprovou; depois, o que foi enviado é lido de volta e comparado.
"""
import hashlib
import hmac
import json
import os
import re
import secrets
import unicodedata
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlsplit

from . import acompanhamento as caso
from . import anexos as _anx
from . import juridico, linguagem
from .casos import sha256_arquivo
from .metodo import _dominio
from .tempo import ler_data

TIPOS = ("esclarecimento", "notificacao", "lai", "reiteracao", "complemento")
GRATUITOS = set("gmail.com googlemail.com outlook.com outlook.com.br hotmail.com hotmail.com.br live.com yahoo.com yahoo.com.br ymail.com uol.com.br bol.com.br terra.com.br ig.com.br icloud.com me.com proton.me protonmail.com gmx.com aol.com zipmail.com.br".split())
FUNCAO = r"(sac|contato|contact|atendimento|ouvidoria|suporte|support|faleconosco|fale\.?conosco|juridico|legal|promoc\w*|marketing|imprensa|press|privacidade|dpo|lgpd|encarregado|relacionamento|cliente\w*|consumidor|help|info|sic|protocolo|compliance)"
MAX_MB, MAX_CC, MAX_IGUAIS = 20, 2, 3
VALIDADE_DIAS, QUASE_IGUAL = 1, .85  # a aprovação vale até o fim do dia seguinte


class ErroCorrespondencia(ValueError):
    pass


def _email(e):
    e = str(e or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]{1,64}@(?=.{4,255}$)([A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?\.)+[A-Za-z]{2,24}", e):
        raise ErroCorrespondencia("endereço inválido: use um só, sem nome nem caracteres de outro alfabeto")
    return e.lower()


def _distancia(a, b):
    l = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        n = [i]
        for j, y in enumerate(b, 1):
            n.append(min(n[-1] + 1, l[j] + 1, l[j - 1] + (x != y)))
        l = n
    return l[-1]


def conferir_canal(email, site, fonte=None, texto_da_fonte=None):
    """Compara o endereço com o site oficial e com a página onde ele foi visto. Não testa se a caixa existe."""
    e = _email(email)
    if urlsplit(site).scheme != "https" or not urlsplit(site).hostname:
        raise ErroCorrespondencia("informe o site oficial com https://")
    d, s = _dominio("https://" + e.split("@")[1]), _dominio(site)
    pts = []
    if "xn--" in e:
        pts.append("domínio com letras de outro alfabeto (xn--)")
    raiz, visto = len(s.split(".")[0]), None
    if fonte:
        if urlsplit(fonte).scheme != "https":
            raise ErroCorrespondencia("a fonte precisa ser https")
        visto = _dominio(fonte)
    na_pag = None if texto_da_fonte is None else bool(re.search(rf"(?<![\w.!#$%&'*+/=?^`{{|}}~-]){re.escape(e)}(?![\w-]|\.\w)", re.sub(r"\s*@\s*", "@", str(texto_da_fonte).lower())))
    if na_pag is False:
        pts.append("o endereço não aparece no texto da página informada")
    oficial = visto is not None and (visto == s or visto.endswith(".gov.br") or visto == "gov.br")
    parecido = d != s and d not in GRATUITOS and raiz > 2 and 0 < _distancia(d.split(".")[0], s.split(".")[0]) <= (2 if raiz > 4 else 1)
    dito = f"domínio parecido com o do site, mas diferente: {d} e {s}"
    if parecido and (raiz > 4 or not (oficial and na_pag)):
        pts.append(dito)
    pessoal = not re.search(rf"^{FUNCAO}([.\-_\d]|$)|[.\-_]{FUNCAO}$", e.split("@")[0]) and d not in GRATUITOS
    est = "suspeito" if pts else "conferido" if oficial and na_pag and d == s else "conferido, com domínio de terceiro" if oficial and na_pag else "provável" if d == s else "não confirmado"
    return {"email": e, "estado": est, "dominio_do_email": d, "dominio_do_site": s, "alertas": pts + ([dito] if parecido and dito not in pts else []) + (["é de provedor gratuito: só use se a página oficial o indicar"] if d in GRATUITOS else []) + (["parece endereço de uma pessoa; prefira SAC, ouvidoria ou contato"] if pessoal else []),
            "pode_usar": est.startswith("conferido") or est == "provável", "falta": [] if est.startswith("conferido") else ["abra a página oficial (site da empresa, regulamento ou cadastro público) e passe fonte e texto_da_fonte"],
            "nota": "Confere coerência, não que a caixa existe nem quem a lê. O site oficial é o que consta no regulamento ou no cadastro público, não o primeiro resultado da busca."}


def sugerir_anexos(arquivos, pedidos=()):
    """Escolhe o essencial entre os arquivos dados e diz por que os outros ficam de fora."""
    ESS = ((r"regul", "a regra que se discute"), (r"result|ganhador|contemplad|captura|print", "o que foi divulgado"), (r"extrac|loteria|bilhete", "a extração usada"), (r"memoria|calculo|relat", "a conta"), (r"comprov|protocol|recibo", "o contato anterior"))
    vis, _ = _anx.conferir(arquivos)
    s = {"levar": [], "deixar": [], "nota": "Escolha pelo nome e pelo conteúdo legível. Resultado e captura costumam mostrar nome de ganhador: cubra antes."}
    for x in vis:
        n = linguagem.plano(x["arquivo"])
        m = next((p for k, p in ESS if re.search(k, n)), None)
        if x.get("recusado") or not m or len(s["levar"]) >= 5:
            s["deixar"].append({"arquivo": x["arquivo"], "porque": "; ".join(x.get("recusado") or []) or ("não parece necessário para o pedido" if not m else "cinco anexos bastam para um primeiro contato")})
        else:
            s["levar"].append({"arquivo": x["arquivo"], "porque": m, **({"conferir": x["conferir"]} if x.get("conferir") else {})})
    return s


def _norma(t):
    return re.sub(r"\W+", " ", unicodedata.normalize("NFKC", str(t)).lower()).strip()


def _parecido(a, b):
    p, q = _norma(a).split(), _norma(b).split()
    if min(len(p), len(q)) < 8:  # texto curto não tem sequência de quatro palavras que baste: compara as palavras
        return len({*p} & {*q}) / max(1, len({*p} | {*q})) if p or q else 1.0
    f = lambda t: {tuple(t[i:i + 4]) for i in range(len(t) - 3)}
    x, y = f(p), f(q)
    return len(x & y) / max(1, min(len(x), len(y)))


def _digest(m):
    """Tudo o que sai, mais um número sorteado por rascunho: mudar qualquer parte, ou reaproveitar o código, não funciona."""
    k = {c: m[c] for c in ("tipo", "para", "cc", "assunto", "corpo", "nonce")} | {"cco": [], "anexos": [[x["arquivo"], x["sha256"], x["bytes"]] for x in m["anexos"]]}
    return hashlib.sha256(json.dumps(k, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def _chave(pasta, criar=False):
    """Segredo deste computador, fora do arquivo do caso. PROMOAUDIT_CHAVE pode apontar para outro lugar (pendrive, cofre)."""
    a = Path(os.environ.get("PROMOAUDIT_CHAVE") or Path(pasta) / ".selo" / "chave")
    if not a.is_file():
        if not criar:
            return None
        a.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        try:
            with os.fdopen(os.open(a, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
                f.write(secrets.token_bytes(32))
        except FileExistsError:
            pass
    k = a.read_bytes()
    if len(k) != 32:
        raise ErroCorrespondencia("a chave das aprovações está danificada; apague-a e aprove de novo")
    return k


def _selo(k, id_, m):
    """Prende ao conteúdo inteiro tudo o que a aprovação e o envio registram."""
    v = {"caso": id_, "conteudo": _digest(m), **{c: m.get(c) for c in ("codigo", "estado", "confirmacao", "aprovada_em", "valida_ate", "enviada_em", "envio")}}
    return hmac.new(k, json.dumps(v, sort_keys=True, ensure_ascii=False).encode(), hashlib.sha256).hexdigest()


def _selar(pasta, id_, m):
    m["selo"] = _selo(_chave(pasta, True), id_, m)


def selo_confere(pasta, id_, m):
    k = _chave(pasta)
    return bool(k and hmac.compare_digest(str(m.get("selo") or ""), _selo(k, id_, m)))


def _usados(pasta):
    a = Path(pasta) / ".selo" / "enviadas.txt"
    return set(a.read_text(encoding="ascii").split()) if a.is_file() else set()


def _todas(pasta):
    d = Path(pasta) / "manifestacoes"
    return [m for a in (d.glob("adm_*.json") if d.is_dir() else ()) for m in json.loads(a.read_text(encoding="utf-8")).get("mensagens", [])]


def _reiteracao(c, hoje):
    env = [m for m in c.get("mensagens", []) if m["estado"] == "enviada"]
    if not env:
        raise ErroCorrespondencia("não há envio registrado para reiterar")
    ab = [x for x in caso.situacao(c, hoje)["pedidos"] if x["situacao"] != "respondido"]
    if not ab:
        raise ErroCorrespondencia("todos os pedidos foram respondidos; não há o que reiterar")
    dt = lambda x: "/".join(x.split("-")[::-1])
    return f"Reitero o pedido enviado em {dt(env[-1]['enviada_em'])}, do qual " + ("recebi resposta parcial." if c["respostas"] else "não localizei resposta.") + "\n\nPermanecem em aberto, na numeração original:\n\n" + "\n".join(f"{x['id']}. {x['pedido']}" for x in ab) + "\n\nSe já responderam, por favor me indiquem a data e o protocolo."


def redigir(pasta, id_, tipo, para, hoje, assunto=None, corpo=None, fatos=None, nome=None, empresa=None, certificado=None, cc=(), anexos=(), prazo_dias=None, canal_conferido=None, liberados=(), motivo=None, originais=()):
    """Cria ou refaz o rascunho e devolve a prévia inteira. Nada sai daqui."""
    if tipo not in TIPOS:
        raise ErroCorrespondencia(f"tipo deve ser um de {TIPOS}")
    c = caso.carregar(pasta, id_)
    para, cc = _email(para), [_email(x) for x in cc or ()]
    if len(cc) > MAX_CC or len({para, *cc}) != 1 + len(cc):
        raise ErroCorrespondencia(f"um destinatário e até {MAX_CC} em cópia, sem repetir; cópia oculta e lista não são aceitas")
    if not corpo:
        if tipo == "reiteracao":
            corpo = _reiteracao(c, hoje) + (f"\n\n{fatos}" if fatos else "")
        elif tipo == "complemento":
            r = caso.complementar(c, fatos, [Path(a).name for a in anexos or ()], liberados, hoje)
            if r["bloqueios"]:
                return {"pronto": False, "bloqueios": r["bloqueios"], "previa": None, "enviado": False}
            corpo = r["rascunho"]
        else:
            m = juridico.minuta(tipo, liberados, promocao=c.get("promocao") or c["assunto"], fatos=fatos, nome=nome, empresa=empresa, certificado=certificado)
            if not m["pronto"]:
                return {"pronto": False, "bloqueios": m["bloqueios"], "previa": None, "enviado": False}
            corpo = re.sub(r"(?m)^Assunto: (.*)\n+", "", m["rascunho"], count=1)
            assunto = assunto or (re.search(r"(?m)^Assunto: (.*)$", m["rascunho"]) or [None, None])[1]
        if nome and nome not in corpo:
            corpo += f"\n\n{nome}"
        if prazo_dias:
            corpo += f"\n\nPeço, se possível, resposta em {int(prazo_dias)} dias."
    env = [m for m in c.get("mensagens", []) if m["estado"] == "enviada"]
    assunto = " ".join(str(assunto or (("Reiteração: " + env[-1]["assunto"]) if tipo == "reiteracao" and env else c["assunto"])).split())[:200]
    b = linguagem.bloqueios({"assunto": assunto, "corpo": corpo}, [*(liberados or ()), *([nome] if nome else [])])
    ax, tot = _anx.conferir(anexos, originais)
    b += _anx.recusas(ax)
    if tot > MAX_MB << 20:
        b.append(f"anexos somam {tot / 2 ** 20:.0f} MB; o limite prático é {MAX_MB} MB")
    if re.search(r"\[[a-z_ãáéíóúç ]{2,40}\]", corpo):
        b.append("há campo por preencher: " + ", ".join(sorted(set(re.findall(r"\[[a-z_ãáéíóúç ]{2,40}\]", corpo)))))
    m = {"tipo": tipo, "para": para, "cc": cc, "assunto": assunto, "corpo": corpo.strip() + "\n", "anexos": [{**{k: x[k] for k in ("arquivo", "sha256", "bytes")}, "caminho": str(Path(a).resolve())} for x, a in zip(ax, anexos or ())], "nonce": secrets.token_hex(8), "prazo_dias": int(prazo_dias) if prazo_dias else None, "criada_em": hoje, "estado": "rascunho"}
    m["codigo"] = _digest(m)[:16]
    saiu = [x for x in _todas(pasta) if x["estado"] in ("aprovada", "enviada")]
    if any(x["para"] == para and _norma(x["corpo"]) == _norma(m["corpo"]) for x in saiu):
        b.append("esta mesma mensagem já foi aprovada ou enviada a este destinatário; se aprovou e não enviou, use o código dela")
    elif tipo not in ("reiteracao", "complemento") and not motivo and any(x["para"] == para and _parecido(x["corpo"], m["corpo"]) > QUASE_IGUAL for x in saiu):
        b.append("texto quase igual já foi a este destinatário; use 'reiterar', ou informe o motivo de uma segunda mensagem")
    outros = {x["para"] for x in saiu if x["para"] != para and (ler_data(hoje) - ler_data(x["criada_em"])).days <= 30 and _parecido(x["corpo"], m["corpo"]) > .8}
    if len(outros) >= MAX_IGUAIS:
        b.append(f"texto quase igual já foi a {len(outros)} destinatários em 30 dias; o PromoAudit não faz disparo em massa")
    ult = next((x for x in reversed(env) if x["para"] == para), None)
    if ult and ult.get("prazo_dias") and not c["respostas"] and not motivo:
        ate = ler_data(ult["enviada_em"]) + timedelta(days=ult["prazo_dias"])
        if ate >= ler_data(hoje):
            b.append(f"o prazo que você pediu vai até {ate.isoformat()}; para escrever antes, informe o motivo")
    av = [f"{x['arquivo']}: {'; '.join(x['conferir'])}" for x in ax if x.get("conferir")]
    from .metodo import calibrar
    av += [f"“{x['termo']}”: {x['troque_por']}" for x in calibrar(corpo, 3)["frases_fortes_demais"]]
    if canal_conferido not in ("conferido", "conferido, com domínio de terceiro"):
        av.append("o endereço ainda não foi conferido na página oficial ('conferir-canal')")
    if tipo == "notificacao":
        av.append("notificação extrajudicial pode ter efeito jurídico: mostre a um advogado ou à Defensoria antes")
    if linguagem.embargado("") is None:
        av.append("nenhuma lista de embargo configurada; confira você")
    if b:
        return {"pronto": False, "bloqueios": b, "conferir": av, "previa": None, "enviado": False}
    c["mensagens"] = [x for x in c.get("mensagens", []) if x["estado"] != "rascunho"] + [m]
    caso._salvar(pasta, c)
    return {"pronto": True, "bloqueios": [], "conferir": av, "previa": previa(m), "codigo": m["codigo"], "enviado": False, "proximo_passo": "mostre a prévia inteira à pessoa; a ação 'aprovar', com o código, pede a confirmação dela"}


def previa(m):
    return "\n".join([f"Para: {m['para']}", f"Cópia: {', '.join(m['cc']) or 'ninguém'}", "Cópia oculta: ninguém", f"Assunto: {m['assunto']}", "Anexos: " + ("; ".join(f"{x['arquivo']} ({x['bytes']} bytes, {x['sha256'][:12]})" for x in m["anexos"]) or "nenhum"), "", m["corpo"]])


def _achar(c, codigo):
    m = next((x for x in c.get("mensagens", []) if x["codigo"] == codigo), None)
    if not m:
        raise ErroCorrespondencia("não há mensagem com esse código neste caso; se o texto mudou, o código mudou")
    if "nonce" not in m or _digest(m)[:16] != codigo:  # o arquivo do caso foi mexido, ou é de versão antiga
        raise ErroCorrespondencia("a mensagem guardada não é a que gerou este código; refaça o rascunho")
    return m


def _anexos_iguais(m):
    for x in m["anexos"]:
        a = Path(x["caminho"])
        if not a.is_file() or sha256_arquivo(a) != x["sha256"]:
            raise ErroCorrespondencia(f"o anexo {x['arquivo']} mudou ou sumiu depois da prévia; refaça o rascunho")


def aprovar(pasta, id_, codigo, confirmar, hoje):
    """Só a pessoa aprova, no terminal ou na janela do aplicativo. Cada chamada pede de novo: a aprovação vale para aquele conteúdo, uma vez, até o dia seguinte."""
    c = caso.carregar(pasta, id_)
    m = _achar(c, codigo)
    if m["estado"] == "enviada" or _digest(m) in _usados(pasta):
        raise ErroCorrespondencia("esta mensagem já foi enviada")
    if m["estado"] == "aprovada" and not selo_confere(pasta, id_, m):  # aprovação que não veio daqui não vale: pede de novo
        m["estado"] = "rascunho"
    _anexos_iguais(m)
    quem = confirmar(previa(m), codigo) if confirmar else None
    if not quem:
        return {"aprovada": False, "confirmacao": "ausente", "previa": previa(m), "codigo": codigo, "enviado": False, "orientacao": "Falta a própria pessoa confirmar, no terminal ou na janela do aplicativo. A IA não pode confirmar por ela, nem enviar sem isso."}
    _anexos_iguais(m)  # entre a prévia e o sim, o arquivo pode ter sido trocado
    repetida = m["estado"] == "aprovada"
    m.update(estado="aprovada", confirmacao=quem, aprovada_em=hoje, valida_ate=(ler_data(hoje) + timedelta(days=VALIDADE_DIAS)).isoformat())
    _selar(pasta, id_, m)
    caso._salvar(pasta, c)
    return {"aprovada": True, "confirmacao": m["confirmacao"], "valida_ate": m["valida_ate"], "enviado": False, "envio": {k: m[k] for k in ("para", "cc", "assunto", "corpo", "anexos")} | {"cco": []}, "codigo": codigo,
            **({"atencao": "esta mensagem já tinha sido aprovada antes: confira os enviados para não mandar duas vezes"} if repetida else {}),
            "como_enviar": ["use a integração de e-mail que a pessoa já autorizou no aplicativo, com exatamente estes campos, uma vez, sem cópia oculta", "sem integração, 'exportar' cria um arquivo .eml que o programa de e-mail abre como rascunho; ou a pessoa copia e envia", "leia a mensagem de volta na pasta de enviados e chame 'registrar-envio' com id_mensagem e lido, incluindo cc, cco e anexos", "se der erro ou dúvida, confira os enviados antes de tentar de novo"]}


def _exigir_aprovacao(pasta, id_, m, hoje=None):
    if m["estado"] != "aprovada" or hoje and ler_data(m["valida_ate"]) < ler_data(hoje):
        raise ErroCorrespondencia("só se exporta mensagem aprovada e dentro da validade; peça a aprovação de novo" if hoje else "a mensagem não foi aprovada pela pessoa; não registre como enviada")
    if not selo_confere(pasta, id_, m):
        raise ErroCorrespondencia("não consigo provar que esta aprovação foi dada aqui: o arquivo do caso mudou, a chave sumiu ou é de versão antiga. Aprove de novo")
    if _digest(m) in _usados(pasta):
        raise ErroCorrespondencia("esta mensagem já foi registrada como enviada; faça outro rascunho")


def exportar(pasta, id_, codigo, hoje):
    """Rascunho .eml da mensagem aprovada, para abrir no programa de e-mail. Não envia."""
    import mimetypes
    from email.message import EmailMessage
    from email.policy import SMTP
    m = _achar(caso.carregar(pasta, id_), codigo)
    _exigir_aprovacao(pasta, id_, m, hoje)
    _anexos_iguais(m)
    e = EmailMessage(policy=SMTP)
    e["X-Unsent"], e["To"], e["Subject"] = "1", m["para"], m["assunto"]
    if m["cc"]:
        e["Cc"] = ", ".join(m["cc"])
    e.set_content(m["corpo"])
    for x in m["anexos"]:
        b = Path(x["caminho"]).read_bytes()
        if hashlib.sha256(b).hexdigest() != x["sha256"]:
            raise ErroCorrespondencia(f"o anexo {x['arquivo']} mudou durante a leitura")
        t = (mimetypes.guess_type(x["arquivo"])[0] or "application/octet-stream").split("/")
        e.add_attachment(b, maintype=t[0], subtype=t[1], filename=x["arquivo"])
    a = Path(pasta) / "manifestacoes" / f"rascunho_{codigo}.eml"
    a.write_bytes(e.as_bytes())
    return {"arquivo": str(a), "enviado": False, "proximo_passo": "abra no seu programa de e-mail, confira e envie você mesmo; depois, 'registrar-envio'"}


def _enderecos(v):
    return {x.lower() for t in (v if isinstance(v, list) else [v] if v else []) for x in re.findall(r"[^\s<>,;\"']+@[^\s<>,;\"']+", str(t))}


def _mesmos_anexos(lidos, aprovados):
    """Um a um: dois anexos podem ter o mesmo nome e conteúdos diferentes. O que não foi lido não desmente."""
    casa = lambda y, x: str(y.get("arquivo")) == x["arquivo"] and y.get("sha256") in (None, "", x["sha256"]) and y.get("bytes") in (None, x["bytes"])
    if len(lidos) != len(aprovados):
        return False
    resta = list(aprovados)
    for y in sorted(lidos, key=lambda y: (not y.get("sha256"), y.get("bytes") is None)):  # primeiro os que dizem mais
        x = next((x for x in resta if casa(y, x)), None)
        if x is None:
            return False
        resta.remove(x)
    return True


def _comparar(m, lido):
    """(o que difere, o que não foi lido)."""
    if not isinstance(lido, dict) or not {"para", "assunto", "corpo"} <= set(lido):
        raise ErroCorrespondencia("lido precisa de para, cc, cco, assunto, corpo e anexos, como estão na pasta de enviados")
    dif, falta = [], []
    for k, nome, quer in (("para", "destinatário", {m["para"]}), ("cc", "cópia", set(m["cc"])), ("cco", "cópia oculta", set())):
        if k not in lido and "bcc" in lido and k == "cco":
            lido = {**lido, "cco": lido["bcc"]}
        if k not in lido:
            falta.append(nome)
        elif _enderecos(lido[k]) != quer:
            dif.append(nome)
    dif += [k for k in ("assunto", "corpo") if _norma(lido[k]) != _norma(m[k])]
    if "anexos" not in lido:
        falta.append("anexos")
    else:
        vs = [x if isinstance(x, dict) else {"arquivo": x} for x in lido["anexos"] or []]
        if not _mesmos_anexos(vs, m["anexos"]):
            dif.append("anexos")
        elif any(not y.get("sha256") for y in vs):
            falta.append("conteúdo dos anexos (sha256)")
    return dif, falta


def registrar_envio(pasta, id_, codigo, servico, id_mensagem, enviado_em, lido=None, comprovante=None):
    """`lido`: {para, cc, cco, assunto, corpo, anexos} como está na pasta de enviados. O que não for lido fica dito, não suposto."""
    c = caso.carregar(pasta, id_)
    m = _achar(c, codigo)
    if m["estado"] == "enviada":
        return {"registrado": True, "ja_estava": True, "envio": m["envio"]}
    _exigir_aprovacao(pasta, id_, m)
    if not str(id_mensagem or "").strip() and not comprovante:
        raise ErroCorrespondencia("informe o id da mensagem no serviço ou o arquivo do comprovante")
    dif, falta = _comparar(m, lido) if lido is not None else ([], [])
    d = ler_data(enviado_em).isoformat()
    if d < m["aprovada_em"]:
        raise ErroCorrespondencia("a data do envio é anterior à aprovação; confira")
    if d > m["valida_ate"]:
        dif.append("prazo da aprovação")
    est = "diferente do aprovado" if dif else "informado" if lido is None else "conferido em parte" if falta else "conferido"
    m.update(estado="enviada", enviada_em=d, envio={"servico": str(servico or "não informado")[:40], "id_mensagem": str(id_mensagem or "")[:200] or None, "data": d, "estado": est, **({"difere_em": dif} if dif else {}), **({"nao_lido": falta} if falta else {}), **({"comprovante": {"arquivo": Path(comprovante).name, "sha256": sha256_arquivo(comprovante)}} if comprovante else {})})
    _selar(pasta, id_, m)
    (Path(pasta) / ".selo").mkdir(parents=True, exist_ok=True, mode=0o700)  # com a chave em outro lugar (PROMOAUDIT_CHAVE), ninguém a criou ainda
    with open(Path(pasta) / ".selo" / "enviadas.txt", "a", encoding="ascii") as f:
        f.write(_digest(m) + "\n")
    c["eventos"].append({"tipo": "mensagem", "data": d, "n": len(c["eventos"]) + 1, "texto": f"{m['tipo']} para {m['para']}: {m['assunto']}", "comprovante": m["envio"].get("comprovante") or {"id_mensagem": m["envio"]["id_mensagem"], "servico": m["envio"]["servico"]}, **({"prazo_ate": (date.fromisoformat(d) + timedelta(days=m["prazo_dias"])).isoformat()} if m.get("prazo_dias") else {})})
    c["eventos"].sort(key=lambda x: (x["data"], x["n"]))
    caso._salvar(pasta, c)
    at = f"o que saiu difere do que foi aprovado em: {', '.join(dif)}. Avise a pessoa" if dif else "ninguém leu a mensagem nos enviados: o registro vale como declaração, não como conferência" if lido is None else f"não foi lido: {', '.join(falta)}" if falta else None
    return {"registrado": True, "envio": m["envio"], **({"atencao": at} if at else {}), "proximo_passo": "quando chegar resposta, 'caso-administrativo ler-resposta' e registre cada pedido"}


def comprovante(c, hoje):
    """Registro das tentativas de contato, para guardar ou pôr no dossiê."""
    s = caso.situacao(c, hoje)
    env = [m for m in c.get("mensagens", []) if m["estado"] == "enviada"]
    L = [f"# Registro de contato: {c['assunto']}", "Feito a partir do que a pessoa registrou. Mostra que a mensagem saiu, não que foi lida."]
    for m in env:
        e = m["envio"]
        L.append(f"- **{e['data']}**: {m['tipo']} para {m['para']}, assunto “{m['assunto']}”. Serviço: {e['servico']}. Id: {e['id_mensagem'] or 'sem id'}. Envio {e['estado']}. SHA-256 da mensagem aprovada: `{_digest(m)}`." + (f" Anexos: {', '.join(x['arquivo'] for x in m['anexos'])}." if m["anexos"] else ""))
    L += [f"- **{x['data']}**: {x['evento']}." for x in s["linha_do_tempo"] if x["evento"] != caso.EVENTOS["mensagem"]] if s["situacao"] != "preparando" else []
    ab = [x for x in s.get("pedidos", []) if x["situacao"] != "respondido"]
    L.append(f"\nPedidos sem resposta completa em {hoje}: " + (", ".join(x["id"] for x in ab) or "nenhum") + ".")
    t = "\n".join(L) + "\n"
    return {"tentativas": len(env), "conferidas": sum(m["envio"]["estado"] == "conferido" for m in env), "texto": t, "sha256": hashlib.sha256(t.encode()).hexdigest()}


def para_dossie(c, hoje):
    """Contatos e respostas em linguagem de dossiê, sem endereço de e-mail nem corpo de mensagem."""
    s = caso.situacao(c, hoje)
    dt = lambda x: "/".join(x.split("-")[::-1])
    L = [f"{dt(m['envio']['data'])}: {m['tipo']} enviada por e-mail ao domínio {m['para'].split('@')[1]} (envio {m['envio']['estado']}, mensagem {_digest(m)[:16]})" for m in c.get("mensagens", []) if m["estado"] == "enviada"]
    L += [f"{dt(x['data'])}: {x['evento']}" for x in s.get("linha_do_tempo", []) if x["evento"] != caso.EVENTOS["mensagem"]]
    r = "; ".join(f"pedido {k}: {v['situacao'].replace('_', ' ')}" + (f", “{v['trecho'][:200]}”" if v.get("trecho") else "") for k, v in sorted(c["respostas"].items()))
    return {"contatos": L, "resposta_da_promotora": r if c["canal"] == "promotora" else None, "situacao_administrativa": f"{s['situacao']}, protocolo {c['protocolo']}" if c.get("protocolo") else None}
