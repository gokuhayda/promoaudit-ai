"""Dossiê: do mesmo conteúdo saem relatório, memória, análise, matriz, gráficos, textos, programa que refaz a conta e manifesto.

Todo número e todo gráfico vem do motor, na hora. Todo texto passa pela barreira antes de o primeiro arquivo existir.
"""
import csv
import hashlib
import html
import io
import json
import re
from importlib import resources
from pathlib import Path

from . import __version__, evidencias, linguagem, mecanismo, metodo, regras, relatorio, tempo
from .anexos import INTERNOS as NOTA_INTERNA, conferir as conferir_anexos, recusas
from .divulgacao import RODAPE_EN, RODAPE_PT

PORTAIS = {"falabr": {"nome": "Fala.BR", "arquivos": 10, "mb_total": 30, "caracteres": 7000, "visto_em": "2026-12-23"}}
CAMPOS = {"titulo", "classe", "autor", "destinatario", "promocao", "fatos", "calculo", "hipoteses", "contraevidencias", "lacunas", "linha_do_tempo", "pedidos", "evidencias", "resposta_da_promotora", "situacao_administrativa", "contatos", "liberados"}
IDENT = ("nome", "certificado", "processo", "empresa")
MATRIZ = ("id", "descricao", "fonte", "resultado", "a_favor", "contra", "limitacao", "classificacao", "providencia")
INTERNOS = ("ORDEM_DE_ENVIO.md", "manifesto.json", "SHA256SUMS.txt")
PONTO = lambda n: f"{n:,}".replace(",", ".")
PCT = lambda p: ("menos de 0,0001%" if 0 < p < 1e-6 else f"{p * 100:.4f}%".replace(".", ","))


class ErroDossie(ValueError):
    pass


def validar(d):
    if not isinstance(d, dict):
        raise ErroDossie("informe o conteúdo do dossiê em JSON")
    e = [f"campos não previstos: {sorted(set(d) - CAMPOS)}"] if set(d) - CAMPOS else []
    p = d.get("promocao")
    if not isinstance(p, dict) or not p.get("nome") or set(p) - set(IDENT):
        e.append(f"promocao deve ter nome e, se houver, {', '.join(IDENT[1:])}")
    c = d.get("calculo")
    if c is not None and (not isinstance(c, dict) or not c.get("regra") or not c.get("bilhetes") or not c.get("publicado") or set(c) - {"regra", "bilhetes", "publicado", "distribuicao", "fonte_bilhetes"}):
        e.append("calculo deve ter regra, bilhetes e publicado; distribuicao e fonte_bilhetes são opcionais")
    if not d.get("pedidos") or not isinstance(d["pedidos"], list):
        e.append("liste os pedidos à autoridade")
    if not d.get("contraevidencias"):
        e.append("liste as contraevidências, ou diga o que procurou e não achou")
    for x in d.get("evidencias") or []:
        if not isinstance(x, dict) or not x.get("descricao") or not x.get("fonte") or set(x) - set(MATRIZ):
            e.append(f"cada evidência precisa de descricao e fonte; campos aceitos: {', '.join(MATRIZ)}")
            break
    rel = {k: d[k] for k in ("titulo", "classe", "fatos", "hipoteses", "contraevidencias", "lacunas", "resposta_da_promotora", "liberados") if k in d}
    e += [x for x in relatorio.validar(rel) if x not in e]
    return e + [x for x in linguagem.bloqueios(d) if x not in e]


# ---------- gráficos, só com números calculados
def _svg(w, h, corpo, titulo):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" role="img" font-family="system-ui,sans-serif" font-size="13" fill="#102238"><title>{html.escape(titulo)}</title><rect width="{w}" height="{h}" fill="#fff"/>{corpo}</svg>'


def grafico_posicao(n, ref, alvo, ivs, rot_ref, rot_alvo):
    x = lambda i: 40 + 720 * i / max(1, n - 1)
    f = "".join(f'<rect x="{x(a):.1f}" y="60" width="{max(1.5, x(b) - x(a)):.1f}" height="26" fill="#cbd5e1"/>' for a, b in ivs[:50])
    m = lambda i, t, cor, y, yt: f'<line x1="{x(i):.1f}" x2="{x(i):.1f}" y1="{y}" y2="86" stroke="{cor}" stroke-width="3"/><text x="{min(700, max(100, x(i))):.1f}" y="{yt}" text-anchor="middle" fill="{cor}" font-weight="700">{html.escape(t)}</text>'
    return _svg(800, 130, f'<rect x="40" y="60" width="720" height="26" fill="none" stroke="#102238"/>{f}' + m(ref, f"referência {rot_ref}", "#1d4ed8", 48, 40) + m(alvo, f"divulgado {rot_alvo}", "#b45309", 30, 22)
                + '<text x="400" y="112" text-anchor="middle">Em cinza: faixa que teria de estar sem número elegível</text>', "Posição da referência, do divulgado e da faixa examinada")


def grafico_sensibilidade(linhas):
    x = lambda o: 70 + 680 * o
    y = lambda p: 250 - 210 * p
    pts = " ".join(f"{x(l['ocupacao']):.1f},{y(l['chance_maxima']):.1f}" for l in linhas)
    e = "".join(f'<line x1="70" x2="750" y1="{y(k):.1f}" y2="{y(k):.1f}" stroke="#e2e8f0"/><text x="62" y="{y(k) + 4:.1f}" text-anchor="end">{int(k * 100)}%</text><text x="{x(k):.1f}" y="270" text-anchor="middle">{int(k * 100)}%</text>' for k in (0, .25, .5, .75, 1))
    return _svg(800, 300, e + f'<polyline points="{pts}" fill="none" stroke="#1d4ed8" stroke-width="2.5"/>' + "".join(f'<circle cx="{x(l["ocupacao"]):.1f}" cy="{y(l["chance_maxima"]):.1f}" r="3.5" fill="#1d4ed8"/>' for l in linhas)
                + '<text x="410" y="292" text-anchor="middle">Parte da faixa autorizada que foi distribuída, em sequência</text><text x="70" y="22">Chance do número mais favorecido</text>', "Chance do número mais favorecido conforme a quantidade distribuída em sequência")


def _calcular(c):
    ext = c["bilhetes"] if isinstance(c["bilhetes"], dict) else {"extração informada": c["bilhetes"]}
    regra = c["regra"]
    r = {"extracoes": {k: {"bilhetes": v, **{a: b for a, b in regras.apurar(regra, v).items()}} for k, v in ext.items()}, "cenarios": mecanismo.cenarios(regra, ext, c["publicado"]), "formacao": mecanismo.formacao(regra)}
    alvo, b = regras.ler_numero(regra, c["publicado"]), regra.get("busca")
    k0 = next(iter(ext))
    base = r["extracoes"][k0]["valores"]
    if b:
        r["condicoes"] = {k: mecanismo.condicoes(regra, x["valores"], alvo, b) if x["valores"] != alvo else None for k, x in r["extracoes"].items()}
        z = r["condicoes"][k0]
        if z and z["alcanca"] and b["unidade"] == "numero":
            r["g_posicao"] = grafico_posicao(z["_n"], regras.indice(regra, base), z["_a"], z["_ivs"], r["extracoes"][k0]["numero"], regras.formatar(regra, alvo))
        try:
            r["sensibilidade"] = mecanismo.sensibilidade(regra, b)
            r["g_sensibilidade"] = grafico_sensibilidade(r["sensibilidade"]["linhas"])
            if c.get("distribuicao"):
                r["equidade"] = mecanismo.equidade(regra, c["distribuicao"], b, simulacoes=20_000)
        except mecanismo.ErroMecanismo as e:
            r["sem_equidade"] = str(e)
    return r


def _tab(cab, linhas):
    f = lambda x: re.sub(r"[\r\n|]+", " ", str(x))
    return "\n".join(["| " + " | ".join(cab) + " |", "|" + "---|" * len(cab)] + ["| " + " | ".join(map(f, l)) + " |" for l in linhas])


def _lista(xs):
    return "\n".join(f"- {re.sub(chr(10), ' ', str(x['texto'] + ' (fonte: ' + x['fonte'] + ')' if isinstance(x, dict) and 'texto' in x else x))}" for x in xs) or "- Nada registrado."


def _memoria(d, k):
    s = ["## Memória de cálculo"]
    for n, x in k["extracoes"].items():
        s += [f"### {n}", "Bilhetes, do 1º ao 5º prêmio: " + ", ".join(x["bilhetes"]) + ".", _lista(x["passos"]), f"**Número de referência: {x['numero']}**"]
    s.append(f"**Número divulgado: {k['cenarios']['divulgado']}**")
    f = [p for p in k["formacao"]["partes"] if p["conferida"] and (not p["igual_para_todos"] or p["nunca_saem"])]
    if f or k["formacao"]["algarismo_usado_em_duas_partes"]:
        s += ["### Formação do número", _lista([f"{p['parte']}: a chance de cada valor vai de {PCT(p['chance_menor'])} a {PCT(p['chance_maior'])}; {p['nunca_saem']} de {p['valores_possiveis']} valores nunca saem" for p in f] + [f"{a} é usado em {' e '.join(sorted(set(v)))}" for a, v in k["formacao"]["algarismo_usado_em_duas_partes"].items()])]
    return "\n\n".join(s)


def _analise(d, k):
    s = ["## O que teria de ser verdade"]
    for n, c in (k.get("condicoes") or {}).items():
        if c is None:
            s.append(f"**{n}:** o divulgado é a própria referência.")
        elif not c["alcanca"]:
            s.append(f"**{n}:** pela regra declarada, a busca não chega ao número divulgado: {c['porque']}.")
        else:
            s += [f"**{n}:** se a regra declarada foi aplicada como escrita, {PONTO(c['examinados_antes'])} números foram examinados antes do divulgado, e nenhum era elegível.",
                  _tab(["De", "Até", "Quantidade sem elegível"], [(x["de"], x["ate"], PONTO(x["quantidade"])) for x in c["sem_elegivel"][:20]]), f"Sobrariam no máximo {PONTO(c['maximo_de_elegiveis_possivel'])} elegíveis, ou {str(c['faixa_que_sobra_pct']).replace('.', ',')}% da faixa. Essa condição é necessária e, junto com a elegibilidade do divulgado, suficiente. Ela não diz por que os outros números não eram elegíveis."]
    if not k.get("condicoes"):
        s.append("O regulamento declarado não traz regra de busca, então não há condição única a deduzir.")
    if k.get("g_posicao"):
        s.append("![Posição dos números](grafico_posicao.svg)")
    s += ["## Cenários concorrentes", _tab(["Hipótese", "Tipo", "Situação", "Antes dele", "Contra"], [(x["hipotese"], x["tipo"], x["estado"], PONTO(x["examinados_antes"]) if x.get("examinados_antes") is not None else "", "; ".join(x.get("contra", []))) for x in k["cenarios"]["cenarios"]]), k["cenarios"]["como_ler"]]
    if k.get("sensibilidade"):
        s += ["## Sensibilidade à quantidade distribuída", "Hipótese: " + k["sensibilidade"]["hipotese"] + ".", _tab(["Distribuídos", "Parte da faixa", "Chance do mais favorecido", "Participantes efetivos"], [(PONTO(l["distribuidos"]), PCT(l["ocupacao"]), PCT(l["chance_maxima"]), f"{l['participantes_efetivos']:.1f}".replace(".", ",")) for l in k["sensibilidade"]["linhas"]]), "![Sensibilidade](grafico_sensibilidade.svg)", k["sensibilidade"]["leitura"]]
    if k.get("equidade"):
        e = k["equidade"]
        s += ["## Equidade na distribuição informada", _tab(["Medida", "Valor"], [("Participantes", PONTO(e["participantes"])), ("Maior chance", PCT(e["chance_maxima"])), ("Menor chance", PCT(e["chance_minima"])), ("Gini", f"{e['gini']:.4f}"), ("Variação total", f"{e['variacao_total']:.4f}"), ("Entropia normalizada", f"{e['entropia_normalizada']:.4f}"), ("Participantes efetivos", f"{e['participantes_efetivos']:.2f}")]),
              f"Conferência por {PONTO(e['simulacao']['sorteios'])} sorteios simulados: {PCT(e['simulacao']['frequencia_do_mais_favorecido'])}, contra {PCT(e['simulacao']['exato'])} pela conta exata.", "Hipóteses: " + "; ".join(e["hipoteses"]) + ".", mecanismo.SIGNIFICADO["limite"]]
    elif k.get("sem_equidade"):
        s.append("Equidade não calculada: " + k["sem_equidade"] + ".")
    return "\n\n".join(s)


def _relatorio(d, k):
    p = d["promocao"]
    s = [f"# {d['titulo']}", f"Análise independente de {d['autor']}. Não é parecer jurídico, documento oficial nem posição do PromoAudit AI." if d.get("autor") else "Análise independente. Não é parecer jurídico nem documento oficial.",
         "## Sumário", _lista(d["fatos"][:5]), f"**Classificação do cálculo:** {d['classe']}", "**Situação administrativa:** " + str(d.get("situacao_administrativa") or "não informada") + ". Homologação ou autorização é ato administrativo: conta a favor da regularidade, mas não substitui a conferência da conta, nem a conta derruba o ato.",
         "## Identificação", _tab(["Campo", "Conteúdo"], [(a.capitalize(), p[a]) for a in IDENT if p.get(a)]), "## Fatos documentados", _lista(d["fatos"])]
    if k:
        s += [_memoria(d, k), _analise(d, k)]
    if d.get("linha_do_tempo"):
        t = tempo.linha_do_tempo(d["linha_do_tempo"])
        s += ["## Linha do tempo", _tab(["Data", "Etapa", "Fonte"], [(x["data"], x["evento"].replace("_", " "), x["fonte"]) for x in t["linha"]]), "Avisos: " + ("; ".join(t["avisos"]) or "nenhum") + "."]
    s += ["## Hipóteses", _lista(d.get("hipoteses") or []), "## Evidências contrárias", _lista(d["contraevidencias"]), "## O que falta saber", _lista(d["lacunas"]), "## Resposta da promotora", str(d.get("resposta_da_promotora") or "ainda não solicitada ou não recebida"), "## Pedidos à autoridade", _lista(d["pedidos"])]
    if d.get("contatos"):
        s += ["## Tentativas de resolução", _lista(d["contatos"])]
    if k:
        s += ["## Documentos que resolvem, do mais barato ao mais caro", _tab(["Pedir", "O que decide", "Tem dado pessoal"], [(x["pedir"], x["decide"], "sim; peça sem identificação" if x["tem_dado_pessoal"] else "não") for x in k["cenarios"]["documentos_por_custo"].values()])]
    s += ["## O que isto não significa", _lista(relatorio.NAO_SIGNIFICA), f"Gerado com o PromoAudit AI {__version__}.", RODAPE_PT, RODAPE_EN]
    return "\n\n".join(s) + "\n"


def _textos(d, k, portal):
    p, L = d["promocao"], PORTAIS[portal]["caracteres"]
    ident = p["nome"] + (f", autorização {p['certificado']}" if p.get("certificado") else "") + (f", processo {p['processo']}" if p.get("processo") else "")
    dest = d.get("destinatario") or "[órgão competente]"
    nec = []
    for n, c in ((k or {}).get("condicoes") or {}).items():
        if c and c["alcanca"] and c["examinados_antes"]:
            nec.append(f"Pela regra declarada ({n}), o número divulgado só seria alcançado se nenhum dos {PONTO(c['examinados_antes'])} números examinados antes dele fosse elegível.")
    fatos = [f["texto"] for f in d["fatos"]]
    let = "abcdefghijklmnopqrstuvwxyz"
    completo = "\n\n".join([f"À {dest}" if not dest.startswith(("À", "Ao", "[")) else dest, f"Assunto: pedido de verificação da apuração da promoção {ident}", "Peço a verificação da apuração desta promoção. O que segue separa fato de hipótese, e a diferença pode ter explicação regular.",
                            "FATOS", "\n".join(f"{i}. {x}" for i, x in enumerate(fatos, 1)), *(["O QUE ISSO EXIGE", "\n".join(nec), "Essa condição pode ser conferida com dados agregados. Não é probabilidade de irregularidade."] if nec else []),
                            "O QUE PESA EM SENTIDO CONTRÁRIO", "\n".join(f"- {x['texto'] if isinstance(x, dict) else x}" for x in d["contraevidencias"]), "O QUE NÃO SEI", "\n".join(f"- {x}" for x in d["lacunas"]),
                            "O QUE PEÇO", "\n".join(f"{let[i % 26]}) {x}" for i, x in enumerate(d["pedidos"])), "Dados agregados ou anonimizados são suficientes. Não peço nome, CPF nem contato de participantes. Não atribuo intenção a ninguém.",
                            "Seguem anexos o relatório técnico, a matriz de evidências e o programa que refaz os cálculos." if k else "Seguem anexos o relatório técnico e a matriz de evidências.", str(d.get("autor") or "[seu nome]")]) + "\n"
    compacto = "\n\n".join([f"Assunto: verificação da apuração da promoção {ident}", "Fatos: " + " ".join(fatos), *([nec[0]] if nec else []), "Peço: " + " ".join(f"({i}) {x}" for i, x in enumerate(d["pedidos"], 1)), "Dados agregados bastam. A diferença pode ter explicação regular. O relatório segue anexo."]) + "\n"
    return completo, compacto, [f"o texto completo tem {len(completo)} caracteres e o limite do {PORTAIS[portal]['nome']} é {L}; use o compacto ou corte"] if len(completo) > L else []


def _html(titulo, md, graficos):
    """Converte o Markdown que este módulo escreve. Nada que venha de fora vira etiqueta."""
    def inl(t):
        t = html.escape(t)
        return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    corpo = []
    for b in md.split("\n\n"):
        b = b.strip("\n")
        g = re.fullmatch(r"!\[[^\]]*\]\((\w+\.svg)\)", b)
        if g:
            corpo.append(f"<figure>{graficos.get(g[1], '')}</figure>")
        elif b.startswith("#"):
            n = len(b) - len(b.lstrip("#"))
            corpo.append(f"<h{n}>{inl(b[n:].strip())}</h{n}>")
        elif b.startswith("| "):
            ls = [[inl(c.strip()) for c in l[2:-2].split(" | ")] for l in b.split("\n")]
            corpo.append("<table><thead><tr>" + "".join(f'<th scope="col">{c}</th>' for c in ls[0]) + "</tr></thead><tbody>" + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in l) + "</tr>" for l in ls[2:]) + "</tbody></table>")
        elif b.startswith("- "):
            corpo.append("<ul>" + "".join(f"<li>{inl(l[2:])}</li>" for l in b.split("\n")) + "</ul>")
        elif b:
            corpo.append(f"<p>{inl(b)}</p>")
    return ('<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'">'
            f"<title>{html.escape(titulo)}</title><style>body{{font:11pt/1.5 system-ui,sans-serif;max-width:46rem;margin:2rem auto;padding:0 1rem;color:#102238}}table{{border-collapse:collapse;width:100%;font-size:9.5pt}}th,td{{border:1px solid #94a3b8;padding:.3rem .5rem;text-align:left;vertical-align:top;overflow-wrap:break-word}}td:not(:first-child){{hyphens:auto}}"
            "th{background:#e2e8f0}h1{font-size:1.6rem}h2{font-size:1.15rem;margin-top:1.6rem;break-after:avoid}figure{margin:1rem 0}svg{max-width:100%}tr,figure{break-inside:avoid}@page{size:A4;margin:18mm}@media print{body{margin:0;max-width:none}}</style></head><body>" + "".join(corpo) + "</body></html>\n")


def _matriz(d):
    s = io.StringIO()
    w = csv.DictWriter(s, MATRIZ, delimiter=";", quoting=csv.QUOTE_ALL, lineterminator="\n")
    w.writeheader()
    from .comandos import _celula
    ev = d.get("evidencias") or [{"descricao": f["texto"], "fonte": f["fonte"]} for f in d["fatos"]]
    for i, x in enumerate(ev, 1):
        w.writerow({k: _celula(str(x.get(k) or (f"A{i}" if k == "id" else ""))) for k in MATRIZ})
    return "\ufeff" + s.getvalue()


def montar(d, portal="falabr"):
    """Devolve {nome: conteúdo}, sem gravar. Com qualquer bloqueio, não monta nada."""
    if portal not in PORTAIS:
        raise ErroDossie(f"portal deve ser um de {list(PORTAIS)}")
    e = validar(d)
    if e:
        raise ErroDossie("; ".join(e))
    k = _calcular(d["calculo"]) if d.get("calculo") else None
    rel = _relatorio(d, k)
    gr = {f"{n}.svg": k[c] for n, c in (("grafico_posicao", "g_posicao"), ("grafico_sensibilidade", "g_sensibilidade")) if k and k.get(c)}
    completo, compacto, avisos = _textos(d, k, portal)
    arq = {"01_TEXTO.txt": completo, "02_TEXTO_COMPACTO.txt": compacto, "03_RELATORIO.md": rel, "03_RELATORIO.html": _html(d["titulo"], rel, gr), "04_MATRIZ_DE_EVIDENCIAS.csv": _matriz(d), **gr}
    anexos = ["03_RELATORIO.pdf (imprima 03_RELATORIO.html em PDF)", "04_MATRIZ_DE_EVIDENCIAS.csv"]
    if k:
        c = d["calculo"]
        dados = {"regra": c["regra"], "extracoes": {n: x["bilhetes"] for n, x in k["extracoes"].items()}, "divulgado": k["cenarios"]["divulgado"], "esperado": {n: x["numero"] for n, x in k["extracoes"].items()},
                 "examinados_antes": {n: x["examinados_antes"] for n, x in (k.get("condicoes") or {}).items() if x and x["alcanca"]}}
        t = resources.files("promoaudit").joinpath("dados/reproducao.py.txt").read_text(encoding="utf-8")
        arq["05_REPRODUCAO.py"] = t.replace("@@DADOS@@", json.dumps(dados, ensure_ascii=True).replace("\\", "\\\\").replace("'''", "\\'\\'\\'"))
        anexos.append("05_REPRODUCAO.py")
    L = PORTAIS[portal]
    arq["ORDEM_DE_ENVIO.md"] = "\n".join(["# Ordem de envio", "", "Nota interna. **Não anexe este arquivo.**", "", f"1. Leia tudo. O texto sai em seu nome.", f"2. No {L['nome']}, cole `01_TEXTO.txt` no campo da manifestação. Não anexe os textos 01 e 02: eles já estão no campo.",
                                          f"3. Limites vistos no formulário em {'/'.join(reversed(L['visto_em'].split('-')))}: {L['arquivos']} arquivos, {L['mb_total']} MB no total e {PONTO(L['caracteres'])} caracteres. Confira se mudaram.", "4. Anexe, nesta ordem, junto com o regulamento e as provas originais:", *[f"   - {a}" for a in anexos],
                                          "5. Se o site recusar .csv ou .py, tire do texto a menção a eles.", "6. Guarde o número do protocolo e a data.", "", "Antes de enviar, rode `promoaudit prontidao-protocolo`.", "", *[f"Atenção: {a}." for a in avisos], RODAPE_PT, ""])
    return arq, avisos


def gravar(d, destino, anexos=(), portal="falabr", originais=()):
    import shutil
    arq, avisos = montar(d, portal)
    destino = Path(destino)
    if destino.exists():
        raise ErroDossie("a pasta já existe; escolha outro nome")
    nomes = [Path(a).name for a in anexos]
    if set(nomes) & (set(arq) | set(INTERNOS)) or len(set(nomes)) != len(nomes):
        raise ErroDossie("há anexo com o mesmo nome de um arquivo do dossiê")
    vistos, _ = conferir_anexos(anexos, originais)
    ruins = recusas(vistos)
    if ruins:  # nada é gravado: o que entra na pasta tende a ser enviado
        raise ErroDossie("; ".join(ruins))
    avisos = [*avisos, *(f"{x['arquivo']}: {'; '.join(x['conferir'])}" for x in vistos if x.get("conferir"))]
    destino.mkdir(parents=True)
    for n, t in arq.items():
        (destino / n).write_text(t, encoding="utf-8", newline="\n")
    for a in anexos:
        shutil.copyfile(a, destino / Path(a).name)
    man = evidencias.criar_manifesto(sorted(destino.iterdir()))
    (destino / "manifesto.json").write_text(json.dumps(man, ensure_ascii=False, indent=2), encoding="utf-8")
    (destino / "SHA256SUMS.txt").write_text("".join(f"{i['sha256']}  {i['arquivo']}\n" for i in man["itens"]), encoding="utf-8", newline="\n")
    return man, avisos


# ---------- prontidão
CITADOS = (("matriz", r"matriz de evid", r"matriz"), ("programa", r"programa que refaz|script|c[oó]digo de reprodu", r"reproduc|\.py$"), ("relatório", r"relat[oó]rio", r"relat|dossi"), ("regulamento", r"anex[^.]{0,80}regulamento|regulamento[^.]{0,20}anex", r"regul"), ("memória de cálculo", r"mem[oó]ria de c[aá]lculo", r"memoria|relat|dossi"), ("análise probabilística", r"an[aá]lise probabil", r"probabil|relat|dossi"))


def prontidao(texto, anexos, portal="falabr", liberados=(), originais=()):
    """Confere o que vai ser protocolado: o texto do campo e os arquivos escolhidos. Não envia."""
    L, r = PORTAIS[portal], []

    def ver(ok, item, corrigir, estado="corrigir"):
        r.append({"item": item, "estado": "ok" if ok else estado, **({} if ok else {"o_que_fazer": corrigir})})
    arqs = [Path(a) for a in anexos]
    nomes = [a.name for a in arqs]
    b = linguagem.bloqueios({"texto": texto}, liberados)
    ver(not b, "linguagem e dados pessoais do texto", "; ".join(b))
    ver(len(texto.strip()) <= L["caracteres"], f"tamanho do texto ({len(texto.strip())} de {L['caracteres']} caracteres)", "use a versão compacta ou corte")
    lac = re.findall(r"\[[^\]\n]{2,80}\]", texto)
    ver(not lac, "campos por preencher", f"preencha ou retire: {', '.join(lac[:5])}")
    ver(len(arqs) <= L["arquivos"], f"quantidade de anexos ({len(arqs)} de {L['arquivos']})", "o formulário ignora os que passam do limite, sem dizer quais; escolha os essenciais")
    tam = sum(a.stat().st_size for a in arqs) / 2 ** 20
    ver(tam <= L["mb_total"], f"tamanho dos anexos ({tam:.1f} de {L['mb_total']} MB)", "reduza ou divida")
    vistos, _ = conferir_anexos(arqs, originais)
    ruins = [x for x in recusas(vistos) if not re.search(r": (?:igual a [^;]*|material interno)$", x)]  # repetido e nota interna têm item próprio
    ver(not ruins, "conteúdo dos anexos (CPF, documento, cartão, acusação, caso sob embargo, arquivo ilegível)", "; ".join(ruins))
    olhar = [f"{x['arquivo']}: {'; '.join(x['conferir'])}" for x in vistos if x.get("conferir")]
    ver(not olhar, "anexos que você precisa olhar", "; ".join(olhar), "conferir")
    intern = [n for n in nomes if re.search(NOTA_INTERNA, n)]
    ver(not intern, "nota interna entre os anexos", f"retire: {', '.join(intern)}")
    tx = [n for n in nomes if re.search(r"(?i)texto.*\.(txt|md)$", n)]
    ver(not tx, "texto da manifestação repetido como anexo", f"retire, porque já está no campo: {', '.join(tx)}")
    cons = [n for n in nomes if re.search(r"(?i)consolidad|dossie", n)]
    ver(not (cons and len(nomes) > len(cons) + 3), "anexo que repete os outros", f"{', '.join(cons)} parece reunir os demais; envie um ou outro", "conferir")
    for nome, no_texto, no_arquivo in CITADOS:
        if re.search(no_texto, texto, re.I):
            ver(any(re.search(no_arquivo, n, re.I) for n in nomes), f"o texto cita {nome}", f"o texto diz que segue {nome}, mas nenhum anexo parece ser isso; anexe ou retire a menção")
    hs = {}
    for a in arqs:
        hs.setdefault(hashlib.sha256(a.read_bytes()).hexdigest(), []).append(a.name)
    dup = [v for v in hs.values() if len(v) > 1]
    ver(not dup, "arquivos iguais", f"são o mesmo arquivo: {'; '.join(' e '.join(v) for v in dup)}")
    raros = sorted({a.suffix.lower() for a in arqs} - {".pdf", ".png", ".jpg", ".jpeg", ".txt", ".doc", ".docx", ".odt", ".xls", ".xlsx", ".ods"})
    ver(not raros, "formatos incomuns", f"o site pode recusar {', '.join(raros)}; se recusar, tire do texto a menção", "conferir")
    ver(bool(re.search(r"(?i)sentido contr[aá]rio|pode ter explica[cç][aã]o|n[aã]o afirmo|n[aã]o atribuo|homologad|contraevid", texto)), "o texto mostra o outro lado", "diga o que pesa em sentido contrário e que pode haver explicação regular", "conferir")
    fortes = metodo.calibrar(texto, 3)["frases_fortes_demais"]
    ver(not fortes, "força das frases", "; ".join(f"“{x['termo']}”: {x['troque_por']}" for x in fortes[:5]), "conferir")
    r.append({"item": "leitura completa por quem assina", "estado": "só você pode dizer", "o_que_fazer": "leia o texto e cada anexo; confirme datas, protocolos anteriores e o que é citado como fato"})
    ruins = [x for x in r if x["estado"] == "corrigir"]
    return {"pronto": not ruins, "corrigir": len(ruins), "conferir": sum(x["estado"] == "conferir" for x in r), "itens": r, "limites_do_portal": L, "enviado": False, "nota": "Confere forma e coerência, não o mérito. Os limites do portal mudam: olhe o formulário."}
