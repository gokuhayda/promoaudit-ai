"""Comunicação formal com empresa ou órgão: confere o canal, redige, pede a aprovação da pessoa e registra a prova.

O PromoAudit não envia e-mail nem guarda senha. Quem envia é a integração autorizada do agente (Gmail, Outlook ou outra),
com o conteúdo exato que a pessoa aprovou; depois, o que foi enviado é lido de volta e comparado.
"""
import hashlib
import json
import re
import unicodedata
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlsplit

from . import acompanhamento as caso
from . import divulgacao, documentos, juridico, linguagem
from .casos import sha256_arquivo
from .metodo import _dominio
from .tempo import ler_data

TIPOS = ("esclarecimento", "notificacao", "lai", "reiteracao", "complemento")
GRATUITOS = set("gmail.com googlemail.com outlook.com outlook.com.br hotmail.com hotmail.com.br live.com yahoo.com yahoo.com.br ymail.com uol.com.br bol.com.br terra.com.br ig.com.br icloud.com me.com proton.me protonmail.com gmx.com aol.com zipmail.com.br".split())
FUNCAO = r"(sac|contato|contact|atendimento|ouvidoria|suporte|support|faleconosco|fale\.?conosco|juridico|legal|promoc\w*|marketing|imprensa|press|privacidade|dpo|lgpd|encarregado|relacionamento|cliente\w*|consumidor|help|info|sic|protocolo|compliance)"
MAX_MB, MAX_CC, MAX_IGUAIS = 20, 2, 3
INTERNOS = r"(?i)ordem_de_envio|manifesto\.json|rascunho|interno|privado|nao_publicar|embargo|gabarito|cofre"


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
    if d != s and d not in GRATUITOS and _distancia(d.split(".")[0], s.split(".")[0]) in (1, 2) and len(s.split(".")[0]) > 4:
        pts.append(f"domínio parecido com o do site, mas diferente: {d} e {s}")
    visto = None
    if fonte:
        if urlsplit(fonte).scheme != "https":
            raise ErroCorrespondencia("a fonte precisa ser https")
        visto = _dominio(fonte)
    na_pag = None if texto_da_fonte is None else e in re.sub(r"\s", "", str(texto_da_fonte).lower())
    if na_pag is False:
        pts.append("o endereço não aparece no texto da página informada")
    oficial = visto is not None and (visto == s or visto.endswith("gov.br") or visto == "gov.br")
    pessoal = not re.search(rf"^{FUNCAO}([.\-_\d]|$)|[.\-_]{FUNCAO}$", e.split("@")[0]) and d not in GRATUITOS
    est = "suspeito" if pts else "conferido" if oficial and na_pag and d == s else "conferido, com domínio de terceiro" if oficial and na_pag else "provável" if d == s else "não confirmado"
    return {"email": e, "estado": est, "dominio_do_email": d, "dominio_do_site": s, "alertas": pts + (["é de provedor gratuito: só use se a página oficial o indicar"] if d in GRATUITOS else []) + (["parece endereço de uma pessoa; prefira SAC, ouvidoria ou contato"] if pessoal else []),
            "pode_usar": est.startswith("conferido") or est == "provável", "falta": [] if est.startswith("conferido") else ["abra a página oficial (site da empresa, regulamento ou cadastro público) e passe fonte e texto_da_fonte"],
            "nota": "Confere coerência, não que a caixa existe nem quem a lê. O site oficial é o que consta no regulamento ou no cadastro público, não o primeiro resultado da busca."}


def _anexos(arquivos, corpo=""):
    r, hs, tot = [], {}, 0
    for a in map(Path, arquivos or ()):
        h, n = sha256_arquivo(a), a.stat().st_size
        tot += n
        av, nao = [], []
        if h in hs:
            nao.append(f"igual a {hs[h]}")
        hs.setdefault(h, a.name)
        if re.search(INTERNOS, a.name):
            nao.append("material interno")
        t = None
        if a.suffix.lower() in (".txt", ".md", ".csv", ".json", ".html", ".pdf"):
            try:
                t = "\n".join(documentos.ler(a)["paginas"])
            except (ValueError, OSError, ImportError):
                av.append("não consegui ler por dentro; confira à mão")
        else:
            av.append("não é lido por dentro; confira à mão")
        if t:
            p = linguagem.dados_pessoais(t)
            if "CPF" in p or "documento" in p or "cartão" in p:
                nao.append("tem CPF, documento ou cartão; use versão com tarja")
            elif p:
                av.append(f"parece ter {', '.join(p)}")
            if linguagem.acusacao(t):
                av.append("tem palavra acusatória; leia antes")
        if divulgacao.embargado(a.name + "\n" + (t or "")):
            nao.append("trata de caso sob embargo")
        r.append({"arquivo": a.name, "sha256": h, "bytes": n, **({"recusado": nao} if nao else {}), **({"conferir": av} if av else {})})
    return r, tot


def sugerir_anexos(arquivos, pedidos=()):
    """Escolhe o essencial entre os arquivos dados e diz por que os outros ficam de fora."""
    ESS = ((r"regul", "a regra que se discute"), (r"result|ganhador|contemplad|captura|print", "o que foi divulgado"), (r"extrac|loteria|bilhete", "a extração usada"), (r"memoria|calculo|relat", "a conta"), (r"comprov|protocol|recibo", "o contato anterior"))
    vis, _ = _anexos(arquivos)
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
    f = lambda t: {tuple(t[i:i + 4]) for i in range(len(t) - 3)}
    x, y = f(_norma(a).split()), f(_norma(b).split())
    return len(x & y) / max(1, min(len(x), len(y)))


def _digest(m):
    k = {c: m[c] for c in ("para", "cc", "assunto", "corpo")} | {"anexos": [x["sha256"] for x in m["anexos"]]}
    return hashlib.sha256(json.dumps(k, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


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


def redigir(pasta, id_, tipo, para, hoje, assunto=None, corpo=None, fatos=None, nome=None, empresa=None, certificado=None, cc=(), anexos=(), prazo_dias=None, canal_conferido=None, liberados=(), motivo=None):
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
    ax, tot = _anexos(anexos, corpo)
    b += [f"anexo {x['arquivo']}: {'; '.join(x['recusado'])}" for x in ax if x.get("recusado")]
    if tot > MAX_MB << 20:
        b.append(f"anexos somam {tot / 2 ** 20:.0f} MB; o limite prático é {MAX_MB} MB")
    if re.search(r"\[[a-z_ãáéíóúç ]{2,40}\]", corpo):
        b.append("há campo por preencher: " + ", ".join(sorted(set(re.findall(r"\[[a-z_ãáéíóúç ]{2,40}\]", corpo)))))
    emb = divulgacao.embargado(f"{assunto}\n{corpo}")
    if emb:
        b.append("o texto trata de caso sob embargo")
    m = {"tipo": tipo, "para": para, "cc": cc, "assunto": assunto, "corpo": corpo.strip() + "\n", "anexos": [{k: x[k] for k in ("arquivo", "sha256", "bytes")} for x in ax], "prazo_dias": int(prazo_dias) if prazo_dias else None, "criada_em": hoje, "estado": "rascunho"}
    m["codigo"] = _digest(m)[:12]
    saiu = [x for x in _todas(pasta) if x["estado"] in ("aprovada", "enviada")]
    if any(x["para"] == para and _norma(x["corpo"]) == _norma(m["corpo"]) for x in saiu):
        b.append("esta mesma mensagem já foi aprovada ou enviada a este destinatário")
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
    if emb is None:
        av.append("nenhuma lista de embargo configurada; confira você")
    if b:
        return {"pronto": False, "bloqueios": b, "conferir": av, "previa": None, "enviado": False}
    c["mensagens"] = [x for x in c.get("mensagens", []) if x["estado"] != "rascunho"] + [m]
    caso._salvar(pasta, c)
    return {"pronto": True, "bloqueios": [], "conferir": av, "previa": previa(m), "codigo": m["codigo"], "enviado": False, "proximo_passo": "mostre a prévia inteira à pessoa; a ação 'aprovar', com o código, pede a confirmação dela"}


def previa(m):
    return "\n".join([f"Para: {m['para']}", f"Cópia: {', '.join(m['cc']) or 'ninguém'}", f"Assunto: {m['assunto']}", "Anexos: " + ("; ".join(f"{x['arquivo']} ({x['bytes']} bytes, {x['sha256'][:12]})" for x in m["anexos"]) or "nenhum"), "", m["corpo"]])


def _achar(c, codigo):
    m = next((x for x in c.get("mensagens", []) if x["codigo"] == codigo), None)
    if not m:
        raise ErroCorrespondencia("não há mensagem com esse código neste caso; se o texto mudou, o código mudou")
    return m


def aprovar(pasta, id_, codigo, confirmar, hoje):
    """Só a pessoa aprova, no terminal ou na janela do aplicativo. A aprovação vale para aquele conteúdo, uma vez."""
    c = caso.carregar(pasta, id_)
    m = _achar(c, codigo)
    if m["estado"] == "enviada":
        raise ErroCorrespondencia("esta mensagem já foi enviada")
    if m["estado"] == "rascunho":
        quem = confirmar(previa(m), codigo) if confirmar else None
        if not quem:
            return {"aprovada": False, "confirmacao": "ausente", "previa": previa(m), "codigo": codigo, "enviado": False, "orientacao": "Falta a própria pessoa confirmar, no terminal ou na janela do aplicativo. A IA não pode confirmar por ela, nem enviar sem isso."}
        m.update(estado="aprovada", confirmacao=quem, aprovada_em=hoje)
        caso._salvar(pasta, c)
    return {"aprovada": True, "confirmacao": m["confirmacao"], "enviado": False, "envio": {k: m[k] for k in ("para", "cc", "assunto", "corpo", "anexos")}, "codigo": codigo,
            "como_enviar": ["use a integração de e-mail que a pessoa já autorizou no aplicativo, com exatamente estes campos, uma vez", "sem integração, a pessoa copia e envia; um rascunho na caixa dela também serve", "leia a mensagem de volta na pasta de enviados e chame 'registrar-envio' com id_mensagem e lido", "se der erro ou dúvida, confira os enviados antes de tentar de novo"]}


def registrar_envio(pasta, id_, codigo, servico, id_mensagem, enviado_em, lido=None, comprovante=None):
    """`lido`: {para, assunto, corpo} como está na pasta de enviados. Sem isso, o envio fica 'informado', não 'conferido'."""
    c = caso.carregar(pasta, id_)
    m = _achar(c, codigo)
    if m["estado"] == "enviada":
        return {"registrado": True, "ja_estava": True, "envio": m["envio"]}
    if m["estado"] != "aprovada":
        raise ErroCorrespondencia("a mensagem não foi aprovada pela pessoa; não registre como enviada")
    if not str(id_mensagem or "").strip() and not comprovante:
        raise ErroCorrespondencia("informe o id da mensagem no serviço ou o arquivo do comprovante")
    dif = []
    if lido is not None:
        if not isinstance(lido, dict) or not {"para", "assunto", "corpo"} <= set(lido):
            raise ErroCorrespondencia("lido precisa de para, assunto e corpo, como estão na pasta de enviados")
        pr = lido["para"] if isinstance(lido["para"], list) else [lido["para"]]
        ex = {x.lower() for t in pr for x in re.findall(r"[^\s<>,;]+@[^\s<>,;]+", str(t))}
        dif += [] if ex == {m["para"]} else ["destinatário"]
        dif += [] if _norma(lido["assunto"]) == _norma(m["assunto"]) else ["assunto"]
        dif += [] if _norma(lido["corpo"]) == _norma(m["corpo"]) else ["corpo"]
    d = ler_data(enviado_em).isoformat()
    m.update(estado="enviada", enviada_em=d, envio={"servico": str(servico or "não informado")[:40], "id_mensagem": str(id_mensagem or "")[:200] or None, "data": d, "estado": "diferente do aprovado" if dif else "conferido" if lido is not None else "informado", **({"difere_em": dif} if dif else {}), **({"comprovante": {"arquivo": Path(comprovante).name, "sha256": sha256_arquivo(comprovante)}} if comprovante else {})})
    c["eventos"].append({"tipo": "mensagem", "data": d, "n": len(c["eventos"]) + 1, "texto": f"{m['tipo']} para {m['para']}: {m['assunto']}", "comprovante": m["envio"].get("comprovante") or {"id_mensagem": m["envio"]["id_mensagem"], "servico": m["envio"]["servico"]}, **({"prazo_ate": (date.fromisoformat(d) + timedelta(days=m["prazo_dias"])).isoformat()} if m.get("prazo_dias") else {})})
    c["eventos"].sort(key=lambda x: (x["data"], x["n"]))
    caso._salvar(pasta, c)
    return {"registrado": True, "envio": m["envio"], **({"atencao": f"o que saiu difere do que foi aprovado em: {', '.join(dif)}. Avise a pessoa"} if dif else {}), "proximo_passo": "quando chegar resposta, 'caso-administrativo ler-resposta' e registre cada pedido"}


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
