"""Padrões comerciais que empurram a decisão, lidos em páginas que a pessoa salvou. Classificação da OCDE (2022).

Não acessa loja nenhuma: compara cópias (HTML salvo pelo navegador). Cada achado traz o trecho e a explicação comum que o
desfaz. Padrão de tela não prova ilegalidade.
"""
import re
from decimal import Decimal
from html.parser import HTMLParser

from . import linguagem

VALOR = re.compile(r"R\$\s*(\d{1,3}(?:\.\d{3})+(?:,\d{2})?|\d+(?:,\d{2})?)(?![\d.,]*\d)")
CATEGORIAS = {"pre_marcado": ("ação forçada ou omissão", "opção paga já vem marcada", "pode haver marca que a própria pessoa fez, ou cadastro antigo"), "custo_no_fim": ("preço revelado aos poucos", "custo que não aparece no anúncio aparece no carrinho", "frete depende do CEP; o anúncio pode avisar em letra pequena"),
              "urgencia": ("urgência", "contador ou prazo que recomeça", "o relógio pode ser do dia, com renovação anunciada"), "escassez": ("escassez", "aviso de poucas unidades que não muda", "o estoque pode mesmo não ter mudado"), "vergonha": ("pressão", "botão de recusa com texto que constrange", "pode ser só humor da marca"),
              "assinatura": ("cancelamento difícil", "renovação automática citada longe do botão", "a informação pode estar também no resumo"), "prova_social": ("prova social", "número de pessoas vendo ou comprando", "o contador pode ser real")}


class ErroPadroes(ValueError):
    pass


class _Pagina(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.txt, self.marcados, self.botoes, self._pula, self._bot, self._rot, self._lab = [], [], [], 0, None, {}, None

    def handle_starttag(self, t, a):
        a = dict(a)
        if t in ("script", "style", "noscript", "template"):
            self._pula += 1
        if t == "input" and a.get("type") in ("checkbox", "radio") and "checked" in a:
            self.marcados.append((a.get("type"), a.get("id"), a.get("name") or "", len(self.txt)))
        if t in ("button", "a"):
            self._bot = []
        if t == "label":
            self._lab = (a.get("for"), len(self.txt))
        if t in ("p", "div", "li", "tr", "br", "h1", "h2", "h3", "label", "section", "button"):
            self.txt.append("\n")

    def handle_endtag(self, t):
        if t in ("script", "style", "noscript", "template"):
            self._pula = max(0, self._pula - 1)
        if t in ("button", "a") and self._bot is not None:
            self.botoes.append(" ".join("".join(self._bot).split()))
            self._bot = None
        if t == "label" and self._lab:
            self._rot[self._lab] = " ".join("".join(self.txt[self._lab[1]:]).split())
            self._lab = None

    def handle_data(self, d):
        if not self._pula:
            self.txt.append(d)
            if self._bot is not None:
                self._bot.append(d)


def ler(html):
    if len(html) > 5_000_000:
        raise ErroPadroes("página maior que 5 MB")
    p = _Pagina()
    p.feed(html)
    p.close()
    t = "".join(p.txt)
    marc = []
    for tipo, i, nome, pos in p.marcados:
        rot = next((v for (f, a), v in p._rot.items() if i and f == i), None) or next((v for (f, a), v in p._rot.items() if a <= pos < a + 8), None) or " ".join("".join(p.txt[pos:pos + 6]).split())
        marc.append({"tipo": tipo, "texto": rot[:160]})
    return {"linhas": [" ".join(l.split()) for l in t.split("\n") if l.strip()], "marcados": marc, "botoes": [b for b in p.botoes if b]}


def _dec(t):
    return Decimal(t.replace(".", "").replace(",", ".") if "," in t else t.replace(".", ""))


def _total(ls):
    """Valor da linha de total, sem confundir com subtotal."""
    v = [_dec(m) for i, l in enumerate(ls) if re.search(r"\btotal\b", linguagem.plano(l)) and not re.search(r"sub-?total|total de (itens|produtos)", linguagem.plano(l)) for m in VALOR.findall(l) or VALOR.findall(" ".join(ls[i:i + 2]))[:1]]
    return v[-1] if v else None


EXTRA = r"(frete|entrega|taxa|servico|seguro|garantia|embalagem|montagem|conveniencia|administra\w+|doacao|contribuicao)"


def examinar(paginas):
    """`paginas`: [{nome, tipo: anuncio|produto|carrinho|checkout, visto_em, html}], na ordem em que a pessoa viu."""
    if not paginas or len(paginas) > 20:
        raise ErroPadroes("informe de 1 a 20 páginas salvas")
    r, lidas = [], []

    def achou(c, pg, trecho, **k):
        g, o, d = CATEGORIAS[c]
        r.append({"padrao": c, "categoria": g, "o_que_e": o, "pagina": pg, "trecho": trecho[:200], "pode_ser": d, **k})
    for p in paginas:
        if p.get("tipo") not in ("anuncio", "produto", "carrinho", "checkout") or not isinstance(p.get("html"), str):
            raise ErroPadroes("cada página precisa de tipo (anuncio, produto, carrinho ou checkout) e html")
        x = ler(p["html"])
        n = str(p.get("nome") or p["tipo"])
        lidas.append((p, n, x))
        for m in x["marcados"]:
            pl = linguagem.plano(m["texto"])
            v = [_dec(y) for y in VALOR.findall(m["texto"])]
            if m["tipo"] == "checkbox" and (any(v) or re.search(r"\b(seguro|garantia|doacao|assin\w+|plano|receber (ofertas|promocoes|novidades)|newsletter)\b", pl)):
                achou("pre_marcado", n, m["texto"], tem_custo=any(v))
        for b in x["botoes"]:
            if re.search(r"^nao,? (obrigad\w+,? )?(eu )?(quero|prefiro|gosto|ligo|preciso)\b.{0,60}\b(pagar mais|economizar|desconto|proteg\w+|perder|risco|dinheiro)\b|^prefiro (pagar mais|perder|correr)", linguagem.plano(b)):
                achou("vergonha", n, b)
        for l in x["linhas"]:
            pl = linguagem.plano(l)
            if re.search(r"\brenova\w* automatic\w*|\bcobranca recorrente\b", pl) and len(l) > 200:
                achou("assinatura", n, l)
            if re.search(r"\b\d+ (pessoas|clientes) (estao )?(vendo|olhando|compraram|de olho)\b", pl):
                achou("prova_social", n, l)
    # repetição do mesmo aviso em visitas diferentes
    por = {}
    for p, n, x in lidas:
        for l in x["linhas"]:
            pl = linguagem.plano(l)
            if re.search(r"\b(so |apenas |restam |ultimas? |resta )+\d* ?(unidade|unidades|peca|pecas|vagas?|itens|item)\b|\brestam? (so |apenas )?\d+\b", pl):
                por.setdefault(("escassez", pl), []).append((p.get("visto_em"), n, l))
            m = re.search(r"\b(?:termina|acaba|encerra|expira|valida|faltam)\b[^\d]{0,30}(\d{1,2}:\d{2}(?::\d{2})?|\d+ ?h(?:oras?)?)", pl)
            if m:
                por.setdefault(("urgencia", re.sub(r"\d", "0", pl)), []).append((p.get("visto_em"), n, l))
    for (c, _), v in por.items():
        dias = sorted({str(d)[:10] for d, _, _ in v if d})
        if len(dias) > 1:
            achou(c, v[-1][1], v[-1][2], visto_em_dias=dias)
    # anúncio contra o fim da compra
    an = [(n, x) for p, n, x in lidas if p["tipo"] in ("anuncio", "produto")]
    ck = [(n, x) for p, n, x in lidas if p["tipo"] in ("carrinho", "checkout")]
    conta = None
    if an and ck:
        dito = linguagem.plano(" ".join(l for _, x in an for l in x["linhas"]))
        n, x = ck[-1]
        for i, l in enumerate(x["linhas"]):
            pl = linguagem.plano(l)
            m = re.search(rf"\b{EXTRA}\b", pl)
            v = VALOR.findall(l) or (VALOR.findall(x["linhas"][i + 1]) if m and i + 1 < len(x["linhas"]) and VALOR.match(x["linhas"][i + 1]) else [])
            if m and v and _dec(v[0]) > 0 and not re.search(rf"\b{m[1]}\b", dito):
                achou("custo_no_fim", n, l, valor=str(_dec(v[0])))
        ps = [_dec(v) for l in an[-1][1]["linhas"] for v in VALOR.findall(l)]
        tot = _total(x["linhas"])
        if ps and tot is not None:
            conta = {"menor_preco_visto_no_anuncio": str(min(ps)), "total_no_fim": str(tot), "diferenca": str(tot - min(ps)), "nota": "Confira se é o mesmo produto, quantidade e forma de pagamento."}
    vistos = {x["padrao"] for x in r}
    return {"achados": r, "anuncio_e_fim": conta, "nao_apareceu": sorted(set(CATEGORIAS) - vistos), "paginas": len(lidas), "para_ver_repeticao": None if len({str(p.get("visto_em"))[:10] for p, _, _ in lidas if p.get("visto_em")}) > 1 else "salve a mesma página em outro dia: urgência e escassez só se conferem comparando",
            "limite": "Vê o HTML salvo, não o que o programa da página faz ao vivo. Achado é pergunta, com explicação comum ao lado. Padrão de tela não prova intenção nem ilegalidade; quem decide é o Procon, a Senacon ou o juiz.", "fonte": "OCDE, Dark Commercial Patterns (2022)"}
