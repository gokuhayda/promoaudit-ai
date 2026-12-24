"""O que a bateria do dossiê não via na rc.3: números dos gráficos, fronteiras dos limites, contagens e o campo 'enviado'."""
import copy
import csv
import io
import re
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

from promoaudit import dossie, mecanismo, regras
from tests.test_dossie import D

SVG = "{http://www.w3.org/2000/svg}"
SIMPLES = {k: v for k, v in D.items() if k not in ("calculo", "linha_do_tempo")}


def com(**k):
    d = copy.deepcopy(SIMPLES)
    d.update(k)
    return d


class Validacao(unittest.TestCase):
    def test_cada_motivo(self):
        for d, motivo in ((com(x=1), "campos não previstos: ['x']"), (com(promocao={"nome": ""}), "promocao deve ter nome"), (com(promocao={"nome": "a", "z": 1}), "promocao deve ter nome"), (com(promocao="a"), "promocao deve ter nome"),
                          (com(calculo={"regra": {}, "bilhetes": 1, "publicado": 1}), "calculo deve ter"), (com(calculo={"regra": {"a": 1}, "publicado": "1"}), "calculo deve ter"), (com(calculo={"regra": {"a": 1}, "bilhetes": ["1"]}), "calculo deve ter"), (com(calculo=[]), "calculo deve ter"),
                          (com(calculo={"regra": {"a": 1}, "bilhetes": ["1"], "publicado": "1", "z": 1}), "calculo deve ter"), (com(pedidos="um"), "liste os pedidos"), (com(pedidos=[]), "liste os pedidos"), (com(contraevidencias=[]), "contraevidências"),
                          (com(evidencias=[{"descricao": "a"}]), "cada evidência precisa"), (com(evidencias=[{"fonte": "a"}]), "cada evidência precisa"), (com(evidencias=["a"]), "cada evidência precisa"), (com(evidencias=[{"descricao": "a", "fonte": "b", "z": 1}]), "cada evidência precisa")):
            e = dossie.validar(d)
            self.assertEqual(sum(motivo in x for x in e), 1, (motivo, e))
        self.assertEqual(dossie.validar(SIMPLES), [])
        self.assertEqual(dossie.validar(com(evidencias=[{"descricao": "a", "fonte": "b"}])), [])
        self.assertEqual(sum("cada evidência" in x for x in dossie.validar(com(evidencias=["a", "b"]))), 1)
        self.assertRaisesRegex(dossie.ErroDossie, "JSON", dossie.validar, [])

    def test_portal_desconhecido(self):
        self.assertRaises(dossie.ErroDossie, dossie.montar, SIMPLES, "outro")


class Graficos(unittest.TestCase):
    def test_posicao(self):
        """Escala refeita aqui: 0 fica em x=40, o último em x=760."""
        r = ET.fromstring(dossie.grafico_posicao(1001, 250, 750, [(251, 749), (900, 900)], "0250", "0750"))
        cinza = [x for x in r.iter(SVG + "rect") if x.get("fill") == "#cbd5e1"]
        self.assertEqual([(x.get("x"), x.get("y"), x.get("width"), x.get("height")) for x in cinza], [("220.7", "60", "358.6", "26"), ("688.0", "60", "1.5", "26")])
        ls = {x.get("stroke"): x for x in r.iter(SVG + "line")}
        self.assertEqual([(x.get("x1"), x.get("x2"), x.get("y1"), x.get("y2"), x.get("stroke-width")) for x in (ls["#1d4ed8"], ls["#b45309"])], [("220.0", "220.0", "48", "86", "3"), ("580.0", "580.0", "30", "86", "3")])
        ts = {x.text: x for x in r.iter(SVG + "text")}
        self.assertEqual([(ts[k].get("x"), ts[k].get("y"), ts[k].get("font-weight")) for k in ("referência 0250", "divulgado 0750")], [("220.0", "40", "700"), ("580.0", "22", "700")])
        self.assertEqual((r.get("viewBox"), r.get("role"), r.find(SVG + "title").text[:7]), ("0 0 800 130", "img", "Posição"))
        fundo = r.find(SVG + "rect")
        self.assertEqual((fundo.get("width"), fundo.get("height")), ("800", "130"))
        moldura = next(x for x in r.iter(SVG + "rect") if x.get("fill") == "none")
        self.assertEqual([moldura.get(k) for k in ("x", "y", "width", "height")], ["40", "60", "720", "26"])
        rodape = next(x for x in r.iter(SVG + "text") if x.text.startswith("Em cinza"))
        self.assertEqual((rodape.get("x"), rodape.get("y")), ("400", "112"))

    def test_posicao_nas_pontas(self):
        for i, linha, texto in ((0, "40.0", "100.0"), (1000, "760.0", "700.0")):
            r = ET.fromstring(dossie.grafico_posicao(1001, i, 500, [], "a", "b"))
            self.assertEqual(next(x for x in r.iter(SVG + "line") if x.get("stroke") == "#1d4ed8").get("x1"), linha)
            self.assertEqual(next(x for x in r.iter(SVG + "text") if x.text == "referência a").get("x"), texto)
        self.assertIn("40.0", dossie.grafico_posicao(1, 0, 0, [], "a", "b"))  # universo de um só número
        muitas = dossie.grafico_posicao(1001, 0, 1, [(2 * i, 2 * i) for i in range(60)], "a", "b")
        self.assertEqual(muitas.count("#cbd5e1"), 50)

    def test_sensibilidade(self):
        r = ET.fromstring(dossie.grafico_sensibilidade([{"ocupacao": .1, "chance_maxima": .9}, {"ocupacao": 1, "chance_maxima": .001}]))
        self.assertEqual(r.find(SVG + "polyline").get("points"), "138.0,61.0 750.0,249.8")
        self.assertEqual([(c.get("cx"), c.get("cy"), c.get("r")) for c in r.iter(SVG + "circle")], [("138.0", "61.0", "3.5"), ("750.0", "249.8", "3.5")])
        self.assertEqual([(x.get("x1"), x.get("x2"), x.get("y1"), x.get("y2")) for x in r.iter(SVG + "line")], [("70", "750", y, y) for y in ("250.0", "197.5", "145.0", "92.5", "40.0")])
        pct = [(x.text, x.get("x"), x.get("y")) for x in r.iter(SVG + "text") if x.text.endswith("%")]
        self.assertEqual(pct, [y for k, p in ((0, "0%"), (.25, "25%"), (.5, "50%"), (.75, "75%"), (1, "100%")) for y in ((p, "62", f"{254 - 210 * k:.1f}"), (p, f"{70 + 680 * k:.1f}", "270"))])
        self.assertEqual(r.get("viewBox"), "0 0 800 300")
        self.assertEqual([(x.get("x"), x.get("y")) for x in r.iter(SVG + "text") if not x.text.endswith("%")], [("410", "292"), ("70", "22")])

    def test_dossie_usa_os_numeros_do_motor(self):
        a = dossie.montar(D)[0]["grafico_posicao.svg"]
        g = D["calculo"]["regra"]
        v = regras.apurar(g, D["calculo"]["bilhetes"]["dia 4"])
        n = regras.tamanho_universo(g)
        self.assertIn(f'x1="{40 + 720 * regras.indice(g, v["valores"]) / (n - 1):.1f}"', a)
        self.assertIn(f"referência {v['numero']}", a)
        self.assertIn(f'x1="{40 + 720 * 40 / (n - 1):.1f}"', a)


class Texto(unittest.TestCase):
    def test_pct(self):
        for p, t in ((0, "0,0000%"), (1e-6, "0,0001%"), (9.9e-7, "menos de 0,0001%"), (1, "100,0000%"), (.12345678, "12,3457%")):
            self.assertEqual(dossie.PCT(p), t)
        self.assertEqual(dossie.PONTO(1234567), "1.234.567")

    def test_identificacao_destinatario_e_letras(self):
        t = lambda **k: dossie.montar(com(**k))[0]
        a = t(promocao={"nome": "Lume", "processo": "P1"}, destinatario="Secretaria X", autor=None, pedidos=[f"pedido {i}" for i in range(28)])
        self.assertTrue(a["01_TEXTO.txt"].startswith("À Secretaria X\n\nAssunto: pedido de verificação da apuração da promoção Lume, processo P1\n"))
        for x in ("\na) pedido 0\n", "\nz) pedido 25\na) pedido 26\n", "\n1. O número calculado", "[seu nome]\n"):
            self.assertIn(x, a["01_TEXTO.txt"])
        self.assertIn("(1) pedido 0 (2) pedido 1", a["02_TEXTO_COMPACTO.txt"])
        for d in ("Ao Procon", "À Ouvidoria"):
            self.assertTrue(t(destinatario=d)["01_TEXTO.txt"].startswith(d + "\n"))
        a = t(destinatario=None, promocao={"nome": "Lume", "certificado": "C1"})
        self.assertTrue(a["01_TEXTO.txt"].startswith("[órgão competente]\n"))
        self.assertIn("promoção Lume, autorização C1\n", a["01_TEXTO.txt"])
        self.assertNotIn("processo", a["01_TEXTO.txt"].split("\n")[2])

    def test_condicao_vai_ao_texto_so_quando_existe(self):
        x = dossie.montar(D)[0]
        self.assertIn("nenhum dos 9.959 números", x["01_TEXTO.txt"])
        self.assertIn("nenhum dos 9.959 números", x["02_TEXTO_COMPACTO.txt"])
        self.assertIn("programa que refaz", x["01_TEXTO.txt"])
        d = copy.deepcopy(D)
        d["calculo"]["bilhetes"] = d["calculo"]["bilhetes"]["dia 4"]
        d["calculo"]["publicado"] = regras.apurar(d["calculo"]["regra"], d["calculo"]["bilhetes"])["numero"]
        x = dossie.montar(d)[0]
        self.assertNotIn("O QUE ISSO EXIGE", x["01_TEXTO.txt"])
        self.assertIn("o divulgado é a própria referência", x["03_RELATORIO.md"])
        self.assertNotIn("grafico_posicao.svg", x)
        d = copy.deepcopy(D)
        d["calculo"]["regra"] = {k: v for k, v in d["calculo"]["regra"].items() if k != "busca"}
        x = dossie.montar(d)[0]
        self.assertIn("não traz regra de busca", x["03_RELATORIO.md"])
        self.assertNotIn("grafico_sensibilidade.svg", x)

    def test_busca_que_nao_chega(self):
        d = copy.deepcopy(D)
        d["calculo"]["regra"]["busca"] = {"unidade": "numero", "sentido": "superior", "circular": False}
        x = dossie.montar(d)[0]
        g = d["calculo"]["regra"]
        self.assertGreater(int(regras.apurar(g, D["calculo"]["bilhetes"]["dia 4"])["numero"]), 40)
        self.assertIn("a busca não chega ao número divulgado", x["03_RELATORIO.md"])
        self.assertNotIn("grafico_posicao.svg", x)

    def test_formacao_aparece_com_um_motivo_so(self):
        """Chance desigual sem algarismo repetido, e algarismo repetido sem chance desigual: qualquer um basta."""
        c = lambda n, ds, hi: {"nome": n, "digitos": [{"premio": p, "posicao": 1} for p in ds], "faixa": [0, hi], "ajuste": "subtrair_ate_caber"}
        for comps, bil, pub, tem, nao in (([c("s", (1, 2), 29)], ["000001", "000002"], "12", "vai de 3,0000% a 4,0000%", "é usado em"), ([c("s", (1, 2), 99), c("n", (1,), 9)], ["000001", "000002"], "12.1", "é usado em n e s", "a chance de cada valor")):
            r = dossie.montar({**D, "calculo": {"regra": {"componentes": comps}, "bilhetes": bil, "publicado": pub}})[0]["03_RELATORIO.md"]
            self.assertIn("### Formação", r)
            self.assertIn(tem, r)
            self.assertNotIn(nao, r)

    def test_arquivos_gravados(self):
        d = copy.deepcopy(D)
        d["calculo"]["bilhetes"]["última extração"] = ["000009", "000003", "000002", "000001"]
        x = dossie.montar(d)[0]["05_REPRODUCAO.py"]
        self.assertNotIn("última extração", x)  # o programa vai em ASCII: abre em qualquer editor
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "nota lida é ação.txt").write_text("x", encoding="utf-8")
            dossie.gravar(D, Path(t) / "a/b", [Path(t) / "nota lida é ação.txt"])
            m = (Path(t) / "a/b/manifesto.json").read_text(encoding="utf-8")
            self.assertIn("é ação", m)
            self.assertIn('\n  "', m)

    def test_formacao_desigual_aparece(self):
        d = copy.deepcopy(D)
        d["calculo"] = {"regra": {"componentes": [{"nome": "s", "digitos": [{"premio": 1, "posicao": 1}, {"premio": 2, "posicao": 1}], "faixa": [0, 29], "ajuste": "subtrair_ate_caber"}, {"nome": "n", "digitos": [{"premio": 1, "posicao": 1}], "faixa": [0, 9]}]}, "bilhetes": ["000001", "000002"], "publicado": "12.1"}
        r = dossie.montar(d)[0]["03_RELATORIO.md"]
        self.assertIn("s: a chance de cada valor vai de 3,0000% a 4,0000%; 0 de 30 valores nunca saem", r)
        self.assertIn("é usado em n e s", r)
        self.assertNotIn("### Formação", dossie.montar(D)[0]["03_RELATORIO.md"])

    def test_relatorio_corta_e_marca(self):
        r = dossie.montar(com(fatos=[{"texto": f"fato{i}x", "fonte": "f"} for i in range(7)], contatos=["01/02/2030: mensagem"]))[0]["03_RELATORIO.md"]
        self.assertEqual([r.count(f"fato{i}x") for i in range(7)], [2] * 5 + [1] * 2)  # cinco no sumário
        self.assertIn("## Tentativas de resolução\n\n- 01/02/2030", r)
        self.assertNotIn("Tentativas", dossie.montar(SIMPLES)[0]["03_RELATORIO.md"])
        self.assertIn("| sim; peça sem identificação |", dossie.montar(D)[0]["03_RELATORIO.md"])
        self.assertIn("- Nada registrado.", r)

    def test_html(self):
        h = dossie._html("a<b", "# T\n\n## S\n\n- um\n- **dois**\n\n| A | B |\n|---|---|\n| 1 | 2 |\n| 3 | 4 |\n\n![x](g.svg)\n\n\n\nfim **x**", {"g.svg": "<svg/>"})
        c = h[h.index("<body>") + 6:h.index("</body>")]
        self.assertEqual(c, '<h1>T</h1><h2>S</h2><ul><li>um</li><li><strong>dois</strong></li></ul><table><thead><tr><th scope="col">A</th><th scope="col">B</th></tr></thead><tbody><tr><td>1</td><td>2</td></tr><tr><td>3</td><td>4</td></tr></tbody></table><figure><svg/></figure><p>fim <strong>x</strong></p>')
        self.assertIn("<title>a&lt;b</title>", h)

    def test_lista_em_uma_linha_por_item(self):
        self.assertEqual(dossie._lista(["a\nb", {"texto": "c", "fonte": "d"}, {"x": 1}]), "- a b\n- c (fonte: d)\n- {'x': 1}")
        self.assertEqual(dossie._lista([]), "- Nada registrado.")

    def test_campos_opcionais_do_relatorio(self):
        r = dossie.montar(com(situacao_administrativa=None, resposta_da_promotora="explicou o item 4"))[0]["03_RELATORIO.md"]
        for x in ("**Situação administrativa:** não informada.", "explicou o item 4", "## Hipóteses\n\n- Nada registrado."):
            self.assertIn(x, r)
        self.assertIn("ainda não solicitada", dossie.montar(SIMPLES)[0]["03_RELATORIO.md"])
        self.assertIn("**Situação administrativa:** HOMOLOGADA.", dossie.montar(SIMPLES)[0]["03_RELATORIO.md"])
        self.assertIn("hipótese z", dossie.montar(com(hipoteses=["hipótese z"]))[0]["03_RELATORIO.md"])
        t = dossie.montar(com(linha_do_tempo=[{"evento": "extracao", "data": "2030-01-02", "fonte": "f"}]))[0]["03_RELATORIO.md"]
        self.assertIn("Avisos: nenhum.", t)

    def test_matriz(self):
        d = com(evidencias=[{"descricao": "=SOMA(1)", "fonte": "f"}, {"id": "Z", "descricao": "b", "fonte": "g", "contra": "c"}])
        t = dossie._matriz(d)
        self.assertEqual(t[0], "\ufeff")
        ls = list(csv.DictReader(io.StringIO(t[1:]), delimiter=";"))
        self.assertEqual([(x["id"], x["fonte"], x["contra"], x["limitacao"]) for x in ls], [("A1", "f", "", ""), ("Z", "g", "c", "")])
        self.assertNotEqual(ls[0]["descricao"][0], "=")
        self.assertEqual([x["id"] for x in csv.DictReader(io.StringIO(dossie._matriz(SIMPLES)[1:]), delimiter=";")], ["A1"])

    def test_aviso_de_tamanho(self):
        base = len(dossie.montar(com(fatos=[{"texto": "x", "fonte": "f"}]))[0]["01_TEXTO.txt"]) - 1
        for n, avisa in ((7000, False), (7001, True)):
            arq, av = dossie.montar(com(fatos=[{"texto": ("palavra " * 1000)[:n - base], "fonte": "f"}]))
            self.assertEqual((len(arq["01_TEXTO.txt"]), bool(av)), (n, avisa))
            self.assertEqual(f"tem {n} caracteres" in arq["ORDEM_DE_ENVIO.md"], avisa)
        self.assertIn("10 arquivos, 30 MB no total e 7.000 caracteres", arq["ORDEM_DE_ENVIO.md"])

    def test_equidade_de_vinte_mil_sorteios(self):
        with mock.patch.object(mecanismo, "equidade", wraps=mecanismo.equidade) as m:
            r = dossie.montar(D)[0]["03_RELATORIO.md"]
        self.assertEqual(m.call_args.kwargs["simulacoes"], 20_000)
        self.assertIn("Conferência por 20.000 sorteios", r)
        with mock.patch.object(mecanismo, "equidade", side_effect=mecanismo.ErroMecanismo("motivo z")):
            self.assertIn("Equidade não calculada: motivo z.", dossie.montar(D)[0]["03_RELATORIO.md"])


class Gravar(unittest.TestCase):
    def test_nome_repetido_e_reservado(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            for p in ("a", "b"):
                (t / p).mkdir()
            nomes = {"01_TEXTO.txt": "x", "manifesto.json": "{}", "p.txt": "1"}
            for n, x in nomes.items():
                (t / "a" / n).write_text(x, encoding="utf-8")
            (t / "b/p.txt").write_text("2", encoding="utf-8")
            for ax in (["a/01_TEXTO.txt"], ["a/manifesto.json"], ["a/p.txt", "b/p.txt"]):
                with self.assertRaisesRegex(dossie.ErroDossie, "mesmo nome"):
                    dossie.gravar(SIMPLES, t / "d", [t / a for a in ax])
                self.assertFalse((t / "d").exists())
            man, _ = dossie.gravar(SIMPLES, t / "d", [t / "a/p.txt"])
            self.assertEqual({i["arquivo"] for i in man["itens"]} | {"manifesto.json", "SHA256SUMS.txt"}, {p.name for p in (t / "d").iterdir()})
            soma = (t / "d/SHA256SUMS.txt").read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(soma), len(man["itens"]))
            with self.assertRaisesRegex(dossie.ErroDossie, "já existe"):
                dossie.gravar(SIMPLES, t / "d")


class Fronteiras(unittest.TestCase):
    T = "Peço verificação; pode ter explicação regular."

    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.t = Path(t.name)

    def arq(self, n, b):
        a = self.t / n
        a.write_bytes(b if isinstance(b, bytes) else b.encode())
        return a

    def item(self, texto, anexos, nome):
        r = dossie.prontidao(texto, anexos)
        return next(x["estado"] for x in r["itens"] if x["item"].startswith(nome)), r

    def test_nunca_diz_que_enviou(self):
        r = dossie.prontidao(self.T, [])
        self.assertIs(r["enviado"], False)
        self.assertEqual((r["pronto"], r["corrigir"], r["conferir"], r["limites_do_portal"]), (True, 0, 0, dossie.PORTAIS["falabr"]))

    def test_limites_exatos(self):
        for n, e in ((7000, "ok"), (7001, "corrigir")):
            x = (self.T + " palavra" * 1000)[:n]
            self.assertEqual(len(x.strip()), n)
            self.assertEqual(self.item(x, [], "tamanho do texto")[0], e)
        fs = [self.arq(f"f{i}.pdf", f"c{i}") for i in range(11)]
        self.assertEqual((self.item(self.T, fs[:10], "quantidade")[0], self.item(self.T, fs, "quantidade")[0]), ("ok", "corrigir"))
        self.assertEqual(self.item(self.T, [self.arq("g.png", b"\x89PNG" + b"\0" * ((30 << 20) - 4))], "tamanho dos anexos")[0], "ok")
        e, r = self.item(self.T, [self.arq("g.png", b"\x89PNG" + b"\0" * ((30 << 20) - 3))], "tamanho dos anexos")
        self.assertEqual((e, r["pronto"]), ("corrigir", False))
        self.assertIn("tamanho dos anexos (30.0 de 30 MB)", str(r["itens"]))

    def test_iguais(self):
        a, b, c = self.arq("a.txt", "x"), self.arq("b.txt", "x"), self.arq("c.txt", "y")
        e, r = self.item(self.T, [a, b, c], "arquivos iguais")
        self.assertEqual(e, "corrigir")
        self.assertIn("a.txt e b.txt", str(r["itens"]))
        self.assertNotIn("c.txt", str(next(x for x in r["itens"] if x["item"] == "arquivos iguais")))
        self.assertEqual(self.item(self.T, [a, c], "arquivos iguais")[0], "ok")
        self.assertEqual(self.item(self.T, [a, b], "conteúdo dos anexos")[0], "ok")  # repetido tem item próprio

    def test_consolidado_que_repete(self):
        fs = [self.arq("dossie.txt", "z"), *(self.arq(f"p{i}.txt", str(i)) for i in range(4))]
        self.assertEqual((self.item(self.T, fs[:4], "anexo que repete")[0], self.item(self.T, fs, "anexo que repete")[0]), ("ok", "conferir"))
        self.assertEqual(self.item(self.T, fs[1:], "anexo que repete")[0], "ok")

    def test_forca_e_outro_lado(self):
        e, r = self.item("É impossível que o número tenha saído assim.", [], "força das frases")
        self.assertEqual((e, r["conferir"], r["pronto"]), ("conferir", 2, True))
        self.assertEqual(next(x["estado"] for x in r["itens"] if x["item"] == "o texto mostra o outro lado"), "conferir")
        self.assertEqual(self.item(self.T, [], "força das frases")[0], "ok")

    def test_nota_interna_e_texto_repetido(self):
        for n, item in (("ORDEM_DE_ENVIO.md", "nota interna"), ("gabarito.txt", "nota interna"), ("01_TEXTO.txt", "texto da manifestação")):
            e, r = self.item(self.T, [self.arq(n, "x")], item)
            self.assertEqual((e, r["corrigir"]), ("corrigir", 1), n)


if __name__ == "__main__":
    unittest.main()
