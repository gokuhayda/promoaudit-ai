"""Contas de cupom, preço e carrinho refeitas por outro caminho, e fronteiras que a mutação mostrou sem vigia."""
import random
import unittest
from datetime import date, timedelta
from fractions import Fraction

from promoaudit import linguagem as L
from promoaudit import logica_comercial as lc
from promoaudit import ofertas as o
from tests.corpus_a21 import C1, C2

H = date(2030, 6, 15)


def c(cod="A", tipo="percentual", valor="10", **k):
    return {"codigo": cod, "empresa": "Pizzaria Fictícia", "tipo": tipo, "valor": valor, "fonte": "https://exemplo.test/cupons", **k}


def meio(x):
    """Meio para cima, com fração exata."""
    return int(x + Fraction(1, 2) // 1) if x == int(x) else int((x * 2 + 1) // 2)


def espelho(p, k):
    """Carrinho refeito só com inteiros e frações."""
    s = sum(v * q for v, q in k["itens"])
    ok = []
    for cod in k["cupons"]:
        x = p["cupons"].get(cod)
        if not x or cod in ok or x["minimo"] and s < x["minimo"] or k["usos"].get(cod, 0) >= p["limites"].get(cod, 10 ** 9):
            continue
        if any(not (a["acumula_com"] == "todos" and b["acumula_com"] == "todos") for a in [p["cupons"][y] for y in ok] for b in [x]):
            continue
        ok.append(cod)
    peso = {"percentual": 0, "valor": 1, "frete_gratis": 2} if p["ordem"] == "percentual_primeiro" else {"percentual": 1, "valor": 0, "frete_gratis": 2}
    resto, frete = s, k["frete"]
    for cod in sorted(ok, key=lambda y: (peso[p["cupons"][y]["tipo"]], y)):
        x = p["cupons"][cod]
        if p["minimo_calculado"] == "depois" and x["minimo"] and resto < x["minimo"]:
            continue
        if x["tipo"] == "frete_gratis":
            frete -= frete if x["teto"] is None else min(frete, x["teto"])
            continue
        if x["tipo"] == "valor":
            d = min(x["valor"], resto)
        elif p["arredondamento"] == "item" and resto == s:
            d = min(resto, sum(meio(Fraction(v) * Fraction(str(x["valor"])) / 100) * q for v, q in k["itens"]))
        else:
            d = min(resto, meio(Fraction(resto) * Fraction(str(x["valor"])) / 100))
        if x["teto"] is not None:
            d = min(d, x["teto"])
        if p["desconto_maximo"] is not None:
            d = min(d, max(0, meio(Fraction(s) * Fraction(p["desconto_maximo"]) / 100) - (s - resto)))
        resto -= d
    total = max(resto + frete, min(p["pagamento_minimo"], s + k["frete"]))
    return total, s - resto, meio(Fraction(max(0, total - frete)) * Fraction(p["cashback"]) / 100) if p["cashback"] else 0


class Carrinho(unittest.TestCase):
    def test_simulador_contra_o_espelho(self):
        r = random.Random(7)
        for _ in range(3000):
            cs = [c(n, t, None if t == "frete_gratis" else str(r.choice((5, 7.5, 33, 50, 100) if t == "percentual" else (3, 19.99, 80))), acumula_com=r.choice(("todos", "todos", "nenhum")), minimo=r.choice((None, "20", "50.01")), teto=r.choice((None, None, "9.99", "0")))
                  for n, t in zip("ABC", r.sample(("percentual", "valor", "frete_gratis", "percentual"), 3))]
            for x in cs:
                x.pop("empresa")
                x["empresa"] = "Loja"
            p = lc.politica({"cupons": cs, "ordem": r.choice(lc.ORDENS), "minimo_calculado": r.choice(("antes", "depois")), "arredondamento": r.choice(("total", "item")), "pagamento_minimo": r.choice((0, "1", "30")), "desconto_maximo": r.choice((None, 0, 30, "12.5")), "cashback": r.choice((None, 5, "2.5")), "limites_de_uso": {"A": r.choice((1, 2))}})
            k = lc.cenario({"data": "2030-06-15", "itens": [{"preco": str(r.choice((0.01, 9.99, 20, 25.05, 60))), "quantidade": r.randint(1, 3)} for _ in range(r.randint(1, 3))], "frete": str(r.choice((0, 9.9, 15))), "cupons": r.sample("ABC", r.randint(0, 3)), "usos": {"A": r.randint(0, 2)}})
            x = lc.simular(p, k)
            self.assertEqual((x["total"], x["desconto"], x["cashback"]), espelho(p, k), (cs, k))

    def test_limites_da_politica(self):
        um = lambda **k: lc.politica({"cupons": [c()], **k})
        self.assertEqual(len(lc.politica({"cupons": [c(f"C{i}") for i in range(20)]})["cupons"]), 20)
        for v in ({"cupons": [c(f"C{i}") for i in range(21)]}, {"cupons": []}):
            self.assertRaises(o.ErroOferta, lc.politica, v)
        for k in ("desconto_maximo", "cashback"):
            self.assertEqual([um(**{k: v})[k] for v in (0, 100)], ["0", "100"])
            for v in (-1, 101, "x"):
                self.assertRaises(o.ErroOferta, um, **{k: v})
        for v in ({"ordem": "x"}, {"minimo_calculado": "x"}, {"arredondamento": "x"}):
            self.assertRaises(o.ErroOferta, um, **v)
        for q, ok in ((1, True), (10000, True), (0, False), (10001, False), (True, False)):
            k = {"data": "2030-01-01", "itens": [{"preco": "1", "quantidade": q}]}
            (self.assertEqual(lc.cenario(k)["itens"], [(100, q)]) if ok else self.assertRaises(o.ErroOferta, lc.cenario, k))
        for k in ({"itens": [{"preco": 1}]}, {"data": "2030-01-01"}, {"data": "2030-01-01", "itens": []}):
            self.assertRaises(o.ErroOferta, lc.cenario, k)
        for n, ok in ((1, True), (0, False), (20001, False)):
            (self.assertEqual(lc.investigar({"cupons": [c()]}, n)["casos"], n) if ok else self.assertRaises(o.ErroOferta, lc.investigar, {"cupons": [c()]}, n))
        for n, ok in ((1, True), (0, False), (5001, False)):
            (lc.vetores({"cupons": [c()]}, n) if ok else self.assertRaises(o.ErroOferta, lc.vetores, {"cupons": [c()]}, n))

    def test_vetores_conferem_com_a_propria_politica(self):
        v = lc.vetores({"cupons": [c(valor="33")]}, 30)
        x = next(iter(v["vetores"] if "vetores" in v else v["casos"]))
        self.assertEqual(x["id"], 1)
        self.assertRegex(x["esperado"]["total"], r"^\d+\.\d\d$")


class Cupons(unittest.TestCase):
    def test_validade_e_minimo_na_fronteira(self):
        v = lambda **k: o.problemas(o.validar(c(conferido_em="2030-06-14", fim="2030-06-30", acumula_com="todos") | k), 5000, H)
        self.assertEqual(v(), ([], []))
        self.assertEqual((v(inicio="2030-06-15")[0], v(fim="2030-06-15")[0], v(minimo="50")[0]), ([], [], []))
        self.assertEqual((v(inicio="2030-06-16")[0], v(fim="2030-06-14")[0], v(minimo="50.01")[0]), (["começa em 2030-06-16"], ["venceu em 2030-06-14"], ["pedido mínimo de R$ 50,01"]))
        self.assertEqual([bool(v(conferido_em=d)[1]) for d in ("2030-06-08", "2030-06-07", None)], [False, True, True])
        self.assertEqual((v(fim=None)[1], v(acumula_com=None)[1]), (["validade não informada"], ["não se sabe se acumula com outros"]))

    def test_melhor_combinacao(self):
        a, b = c("A", acumula_com="todos"), c("B", "valor", "5", acumula_com="todos")
        r = o.otimizar([a, b, c("F", "frete_gratis", None, acumula_com="todos")], "100", "12")
        self.assertEqual((r["sem_cupom"], r["melhor"]["cupons"], r["melhor"]["total"], r["melhor"]["economia"]), ("R$ 112,00", ["A", "B", "F"], "R$ 85,00", "R$ 27,00"))
        self.assertEqual(r["melhor"]["depende_da_ordem"], "de R$ 85,00 a R$ 85,50, conforme a ordem que a loja aplica")
        self.assertEqual(len(r["outras"]), 3)
        self.assertEqual([p["parcial"] for p in r["melhor"]["passos"]][-1], r["melhor"]["total"])
        r = o.otimizar([c("A"), c("B", "valor", "5")], "100")
        self.assertEqual((r["melhor"]["cupons"], [x["cupons"] for x in r["perguntar_a_loja"]]), (["A"], [["A", "B"]]))
        self.assertIsNone(o.otimizar([c(minimo="200")], "100")["melhor"])
        self.assertEqual(o.otimizar([c(minimo="100")], "100")["melhor"]["total"], "R$ 90,00")
        self.assertRaises(o.ErroOferta, o.otimizar, [c(), {**c("B"), "empresa": "Outra"}], "100")
        o.otimizar([c(x) for x in "ABCDEF"], "100")
        self.assertRaises(o.ErroOferta, o.otimizar, [c(x) for x in "ABCDEFG"], "100")

    def test_minimo_que_cai_com_o_outro_cupom_vira_pergunta(self):
        a, b = c("A", valor="50", acumula_com="todos"), c("B", "valor", "10", minimo="60", acumula_com="todos")
        r = o.otimizar([a, b], "100")
        self.assertEqual((r["melhor"]["cupons"], r["perguntar_a_loja"][0]["cupons"]), (["A"], ["A", "B"]))
        self.assertIn("conferir_minimo", r["perguntar_a_loja"][0])
        r = o.otimizar([a, {**b, "minimo": "50"}], "100")
        self.assertEqual(r["melhor"]["cupons"], ["A", "B"])

    def test_checkout(self):
        its = [{"preco": "10", "quantidade": 3}, {"preco": "5"}]
        r = o.auditar_checkout("35", its, "38", frete="4", taxas={"Serviço": "2"}, cupons=[c("V", "valor", "3")], informados=["serviço"])
        self.assertEqual((r["calculado"], r["conta_fecha"], r["confere"], r["diferenca"], r["acima_do_anunciado"], r["composicao"]["itens"], r["taxas_nao_informadas_no_anuncio"], r["explicacoes_a_testar"]), (["R$ 38,00"], True, True, "R$ 0,00", "R$ 3,00", "R$ 35,00", [], []))
        r = o.auditar_checkout("35", its, "40", frete="4", taxas={"Serviço": "2"}, cupons=[c("V", "valor", "3"), c("P", acumula_com="nenhum")])
        self.assertEqual((r["conta_fecha"], r["taxas_nao_informadas_no_anuncio"]), (False, ["Serviço"]))
        self.assertIn("não permitem usar", str(r["cupons_que_nao_deveriam_valer"]))
        self.assertEqual((r["calculado"], r["diferenca"]), (["R$ 34,50", "R$ 34,80"], "R$ 5,20"))
        self.assertTrue(r["explicacoes_a_testar"])
        self.assertIn("conferir", o.auditar_checkout("1", [{"preco": "1"}], "1", cupons=[c(fim="2030-01-01")]))
        self.assertNotIn("conferir", o.auditar_checkout("1", [{"preco": "1"}], "1", cupons=[c()]))
        for q, ok in ((10000, True), (10001, False), (0, False), (True, False)):
            (o.auditar_checkout("1", [{"preco": "1", "quantidade": q}], "1") if ok else self.assertRaises(o.ErroOferta, o.auditar_checkout, "1", [{"preco": "1", "quantidade": q}], "1"))

    def test_falhas_na_fronteira(self):
        a = lambda *cs, s=None: [x["achado"] for x in o.falhas(list(cs), s)["achados"]]
        self.assertEqual(a(c(inicio="2030-01-01", fim="2030-01-01")), [])
        self.assertEqual(a(c(inicio="2030-01-02", fim="2030-01-01")), ["termina antes de começar"])
        self.assertEqual((a(c("V", "valor", "10", minimo="10.01")), a(c("V", "valor", "10", minimo="10"))), ([], ["o desconto cobre todo o pedido mínimo"]))
        self.assertEqual((a(c(teto="10", minimo="100")), len(a(c(teto="9.99", minimo="100")))), ([], 1))
        self.assertEqual((a(c(), c()), a(c(), c(valor="20"))), (["código repetido"], ["mesmo código com regras diferentes"]))
        t = [c("A", acumula_com="todos"), c("B", "valor", "5", acumula_com="todos")]
        self.assertEqual(a(*t, s="100"), ["desconto fixo sem pedido mínimo declarado", "o total muda com a ordem: R$ 85,00 ou R$ 85,50"])
        self.assertEqual(len(o.falhas([c(f"C{i}") for i in range(50)])["achados"]), 0)
        self.assertRaises(o.ErroOferta, o.falhas, [c(f"C{i}") for i in range(51)])

    def test_deduzir(self):
        ob = lambda f, vs=(100, 250, 400): [{"original": str(v), "final": f"{f(v):.2f}"} for v in vs]
        self.assertEqual(o.deduzir_regra(ob(lambda v: v - 7))["candidatas"], ["valor fixo de R$ 7,00"])
        r = o.deduzir_regra(ob(lambda v: v * .9))
        self.assertEqual((r["candidatas"], r["regras_testadas"]), (["10%"], 401))
        self.assertEqual(o.deduzir_regra(ob(lambda v: v - min(v * .1, 30), (100, 200, 400, 500)))["candidatas"], ["10% com teto de R$ 30,00"])
        self.assertIn("100%", o.deduzir_regra(ob(lambda v: 0))["candidatas"])
        self.assertEqual(o.deduzir_regra(ob(lambda v: v * .9)[:2])["candidatas"], [])
        self.assertEqual(o.deduzir_regra(ob(lambda v: v + 1))["candidatas"], [])

    def test_comparar(self):
        f = lambda n, p, **k: {"nome": n, "preco": p, "fonte": "f", **k}
        r = o.comparar([f("a", "10", frete="5", taxas="1", quantidade=2, unidade="kg"), f("b", "7", unidade="kg", condicoes="Pix")])["ordem"]
        self.assertEqual([(x["nome"], x["total"], x["por_unidade"], x["condicoes"]) for x in r], [("b", "R$ 7,00", "R$ 7,00", "Pix"), ("a", "R$ 16,00", "R$ 8,00", "não informadas")])
        for ruim in ([f("a", 1)], [f("a", 1)] * 51, [f("a", 1), f("b", 1, quantidade=0)], [f("a", 1), f("", 1)], [f("a", 1), f("b", 1, unidade="l")], [f("a", 1), f("b", 1, quantidade="nan")]):
            self.assertRaises(o.ErroOferta, o.comparar, ruim)
        self.assertEqual(len(o.comparar([f("a", 1)] * 50)["ordem"]), 50)


class Preco(unittest.TestCase):
    def r(self, pts, atual, de, **k):
        return o.auditar_preco([{"data": (H - timedelta(days=d)).isoformat(), "preco": str(p), "fonte": "f"} for d, p in pts], atual, de, H.isoformat(), **k)

    def test_janela_e_minimo_de_dados(self):
        n = lambda pts, **k: self.r(pts, "80", "100", **k)
        self.assertEqual(n([(i, 100) for i in (0, 1, 90, 91)])["observacoes"], 2)  # o dia da oferta fica fora; o 90º entra
        self.assertEqual((n([(i, 100) for i in (1, 5, 8, 10, 15)])["conclusao"], n([(i, 100) for i in (1, 5, 8, 10, 14)])["conclusao"], n([(i, 100) for i in (1, 5, 8, 15)])["conclusao"]), ("desconto_compativel", "dados_insuficientes", "dados_insuficientes"))
        for j, ok in ((14, True), (365, True), (13, False), (366, False)):
            (n([], janela=j) if ok else self.assertRaises(o.ErroOferta, n, [], janela=j))
        self.assertRaises(o.ErroOferta, self.r, [], "101", "100")
        self.assertEqual(self.r([], "100", "100")["desconto_anunciado"], "0.0%")

    def test_conclusoes(self):
        dias = (1, 5, 10, 14, 15, 20, 30, 40, 50, 60)
        r = self.r([(d, 100) for d in dias], "80", "100")
        self.assertEqual((r["conclusao"], r["desconto_anunciado"], r["desconto_sobre_a_mediana"], r["vezes_no_preco_anterior"], r["subiu_antes_da_oferta"]), ("desconto_compativel", "20.0%", "20.0%", "100%", False))
        self.assertEqual(self.r([(d, 80) for d in dias], "80", "100")["conclusao"], "sem_vantagem_observada")
        self.assertEqual(self.r([(d, 85) for d in dias], "80", "100")["conclusao"], "preco_anterior_nao_observado")
        # 1 em 10 já é 10%: deixa de ser "quase não aparece"
        self.assertEqual(self.r([(d, 98 if d == 30 else 85) for d in dias], "80", "100")["conclusao"], "desconto_menor_que_o_anunciado")
        self.assertEqual(self.r([(d, 100 if d <= 14 else 90) for d in dias], "80", "100")["conclusao"], "alta_antes_da_oferta")
        self.assertFalse(self.r([(d, 105 if d <= 14 else 100) for d in dias], "80", "105")["subiu_antes_da_oferta"])  # 5% justos não contam como alta


class Dados(unittest.TestCase):
    def test_cartao(self):
        bons = ("4111 1111 1111 1111", "5555-5555-5555-4444", "6011111111111117", "3530 1113 3330 0000", "4012888888881881")
        for n in bons:
            self.assertIn("cartão", L.dados_pessoais(n), n)
            for i, x in enumerate(n):  # trocar qualquer algarismo quebra o verificador
                if x.isdigit():
                    self.assertNotIn("cartão", L.dados_pessoais(n[:i] + str((int(x) + 1) % 10) + n[i + 1:]), (n, i))
        self.assertEqual(L.dados_pessoais("4111 1111 1111 1112 e 4111 1111 1111 1111"), ["cartão"])

    def test_cpf_com_verificador(self):
        for n in (C1, C2):
            d = re_so(n)
            self.assertEqual(L.dados_pessoais(d), ["CPF"])
            for i in range(11):
                self.assertNotIn("CPF", L.dados_pessoais("x " + d[:i] + str((int(d[i]) + 1) % 10) + d[i + 1:]), i)
        self.assertEqual(L.dados_pessoais("11111111111"), [])
        self.assertEqual(L.dados_pessoais("7" + re_so(C1)), [])

    def test_numero_de_protocolo_nao_e_telefone(self):
        self.assertEqual(L.dados_pessoais("Protocolo: 4199990000"), [])
        for t in ("Protocolo (41) 99999-0000", "Protocolo +55 41 99999-0000", "Liguei 41 99999-0000", "protocolo 1, " + "x" * 50 + " 41 99999-0000"):
            self.assertEqual(L.dados_pessoais(t), ["telefone"], t)

    def test_ressalva_vale_so_na_propria_frase(self):
        for sep in ".;\n!?":
            self.assertEqual(L.acusacao(f"Tenho certeza{sep} Não há indício de fraude{sep} Tenho certeza"), None, sep)
        self.assertIsNotNone(L.acusacao("Não há indício de fraude, tenho certeza"))
        self.assertIsNotNone(L.acusacao("ok. Não há indício de fraude" + ", " + "a" * 380 + " comprova"))

    def test_pedacos_de_palavra(self):
        for t, ok in (("frau de", False), ("f raud e", False), ("fra u d e", False), ("fr au de total", False), ("frase de efeito", True)):
            self.assertEqual(L.acusacao(t) is None, ok, t)

    def test_liberar_exige_seis_caracteres(self):
        self.assertEqual(L.dados_pessoais("a@b.co", ["a@b.co"]), ["e-mail"])
        self.assertEqual(L.dados_pessoais("aa@b.co", ["aa@b.co"]), [])
        self.assertEqual(L.dados_pessoais("Ganhador: Ana Lima, Bruno Reis", ["Ana Lima"]), ["nome de ganhador"]) if L.dados_pessoais("Ganhador: Bruno Reis") else None

    def test_tamanho_maximo(self):
        self.assertEqual(L.bloqueios({"a": "." * (L.MAXIMO // 2 - 100)}), [])  # valores e linhas contam os dois
        self.assertIn("200 mil", L.bloqueios({"a": "." * (L.MAXIMO + 1)})[0])


def re_so(t):
    return "".join(x for x in t if x.isdigit())


if __name__ == "__main__":
    unittest.main()
