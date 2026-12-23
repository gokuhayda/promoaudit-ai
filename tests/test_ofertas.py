"""Ofertas: contas exatas, combinação só com permissão, abstenção e limites de uso."""
import random
import tempfile
import unittest
from datetime import date, timedelta
from itertools import permutations
from pathlib import Path

from promoaudit import ofertas as o
from promoaudit.comandos import Contexto, executar
from promoaudit.divulgacao import sem_acento
from promoaudit.linguagem import ACUSACAO

HOJE = date(2030, 6, 15)


def c(cod="A", tipo="percentual", valor="10", **k):
    return {"codigo": cod, "empresa": "Pizzaria Fictícia", "tipo": tipo, "valor": valor, "fonte": "https://exemplo.test/cupons", "fim": "2030-06-30", "conferido_em": "2030-06-14", **k}


class Contas(unittest.TestCase):
    def test_dinheiro(self):
        for t, v in (("1.234,56", 123456), ("R$ 10", 1000), ("0,10", 10), (0.1, 10), ("1234.5", 123450)):
            self.assertEqual(o.centavos(t), v, t)
        for t in ("abc", "-1", "nan", "1,234", None, True, "1e20"):
            with self.assertRaises(ValueError, msg=t):
                o.centavos(t)
        self.assertEqual(o.reais(123456), "R$ 1.234,56")

    def test_exemplo_30_por_cento(self):
        r = o.otimizar([c(valor="30")], "100", hoje=HOJE)
        self.assertEqual((r["melhor"]["total"], r["melhor"]["economia"]), ("R$ 70,00", "R$ 30,00"))

    def test_teto_minimo_frete_e_arredondamento(self):
        self.assertEqual(o.otimizar([c(valor="50", teto="20")], "100", hoje=HOJE)["melhor"]["total"], "R$ 80,00")
        self.assertIn("A", o.otimizar([c(minimo="200")], "100", hoje=HOJE)["nao_valem"])
        self.assertEqual(o.otimizar([c(tipo="frete_gratis", valor=None)], "50", "12,90", HOJE)["melhor"]["total"], "R$ 50,00")
        self.assertEqual(o.otimizar([c(tipo="valor", valor="80")], "50", "5", HOJE)["melhor"]["total"], "R$ 5,00")
        self.assertEqual(o.otimizar([c(valor="15")], "0,10", hoje=HOJE)["melhor"]["total"], "R$ 0,08")

    def test_otimo_igual_a_forca_bruta(self):
        r = random.Random(4)
        for _ in range(300):
            cs = [c(f"C{i}", r.choice(["percentual", "valor"]), str(r.randint(1, 40)), acumula_com=r.choice(["todos", "nenhum", None, ["C0", "C1"]]), teto=r.choice([None, "15"])) for i in range(r.randint(1, 4))]
            s = r.randint(500, 20000)
            v = [o.validar(x) for x in cs]
            melhor = s
            for k in range(1, len(v) + 1):
                for g in permutations(v, k):
                    livre = all(a is b or a["acumula_com"] == "todos" or (isinstance(a["acumula_com"], list) and b["codigo"] in a["acumula_com"]) for a in g for b in g)
                    if livre:
                        melhor = min(melhor, max(o.aplicar(p, s, 0)[0] for p in permutations(g)))
            m = o.otimizar(cs, f"{s / 100:.2f}", hoje=HOJE)["melhor"]
            pior = max(o.aplicar(p, s, 0)[0] for p in permutations([x for x in v if x["codigo"] in m["cupons"]]))
            self.assertEqual(pior, melhor)


class Regras(unittest.TestCase):
    def test_combinacao_exige_os_dois_lados(self):
        a, b = c("A", acumula_com="todos"), c("B", acumula_com=["A"])
        self.assertTrue(o.combinavel([o.validar(a), o.validar(b)]))
        self.assertIs(o.combinavel([o.validar(a), o.validar(c("B", acumula_com="nenhum"))]), False)
        self.assertIsNone(o.combinavel([o.validar(a), o.validar(c("B"))]))
        r = o.otimizar([a, c("B")], "100", hoje=HOJE)
        self.assertEqual(len(r["melhor"]["cupons"]), 1)
        self.assertEqual(r["perguntar_a_loja"][0]["cupons"], ["A", "B"])

    def test_ordem_que_muda_o_total_e_dita(self):
        r = o.otimizar([c("A", valor="50", acumula_com="todos"), c("B", "valor", "20", acumula_com="todos")], "100", hoje=HOJE)
        self.assertIn("de R$ 30,00 a R$ 40,00", r["melhor"]["depende_da_ordem"])

    def test_vencido_futuro_e_nao_conferido(self):
        r = o.otimizar([c("V", fim="2030-06-14"), c("F", inicio="2030-07-01", fim=None)], "100", hoje=HOJE)
        self.assertEqual((r["melhor"], set(r["nao_valem"])), (None, {"V", "F"}))
        self.assertIn("fonte não conferida nos últimos 7 dias", o.problemas(o.validar(c(conferido_em="2030-06-01")), None, HOJE)[1])
        self.assertEqual(o.problemas(o.validar(c(fim="2030-06-15")), None, HOJE)[0], [])

    def test_limites_de_uso(self):
        for ruim in (c(publico=False), c(fonte=""), c(fonte="grupo secreto"), {**c(), "script": "x"}, c(valor="150"), c(tipo="hack")):
            with self.assertRaises(ValueError):
                o.validar(ruim)
        x = Contexto(pasta=tempfile.mkdtemp(), hoje=HOJE)
        with self.assertRaises(ValueError):
            executar("testar-cupom", {"cupom": [c(f"PIZZA{i}") for i in range(100)], "subtotal": "50"}, x)
        with self.assertRaises(ValueError):
            o.otimizar([c(f"PIZZA{i}") for i in range(7)], "50")

    def test_falhas(self):
        r = o.falhas([c("A", inicio="2030-07-30"), c("B", "valor", "50", minimo="40", acumula_com="nenhum"), c("C", valor="50", teto="10", minimo="100", acumula_com="todos")])
        self.assertEqual(len(r["achados"]), 4)
        self.assertEqual(o.falhas([c()])["achados"], [])

    def test_deduzir_regra(self):
        d = lambda *p: o.deduzir_regra([{"original": a, "final": b} for a, b in p])["candidatas"]
        self.assertEqual(d(("100", "70"), ("50", "35"), ("33,30", "23,31")), ["30%"])
        self.assertEqual(d(("100", "80"), ("200", "180"), ("60", "40")), ["valor fixo de R$ 20,00"])
        self.assertEqual(d(("50", "45"), ("100", "90"), ("300", "280"), ("500", "480")), ["10% com teto de R$ 20,00"])
        self.assertEqual(d(("100", "71"), ("50", "33"), ("30", "29")), [])
        self.assertEqual(d(("100", "70")), [])


class Precos(unittest.TestCase):
    def h(self, valores, passo=5):
        ini = date(2030, 6, 1)
        return [{"data": str(ini - timedelta(days=passo * (len(valores) - i))), "preco": v, "fonte": "captura"} for i, v in enumerate(valores)]

    def a(self, valores, atual, de, **k):
        return o.auditar_preco(self.h(valores), atual, de, "2030-06-01", **k)["conclusao"]

    def test_conclusoes(self):
        self.assertEqual(self.a(["100"] * 12, "70", "100"), "desconto_compativel")
        self.assertEqual(self.a(["70"] * 12, "70", "100"), "sem_vantagem_observada")
        self.assertEqual(self.a(["80"] * 12, "70", "140"), "preco_anterior_nao_observado")
        self.assertEqual(self.a(["80"] * 10 + ["100"] * 2, "70", "100"), "alta_antes_da_oferta")
        self.assertEqual(self.a(["100"] * 3, "70", "100"), "dados_insuficientes")

    def test_texto_nao_acusa(self):
        for v, at, de in ((["70"] * 12, "70", "100"), (["80"] * 12, "70", "140")):
            self.assertIsNone(ACUSACAO.search(sem_acento(str(o.auditar_preco(self.h(v), at, de, "2030-06-01")))))

    def test_historico_guardado(self):
        x = Contexto(pasta=Path(tempfile.mkdtemp()), hoje=HOJE)
        for p in self.h(["100"] * 12):
            executar("historico-precos", {"produto": "Fogão X, Loja Y", "registrar": p["preco"], "data": p["data"], "fonte": p["fonte"]}, x)
        r = executar("auditar-preco", {"produto": "fogao x loja y", "preco_atual": "70", "preco_anterior": "100", "inicio": "2030-06-01"}, x)
        self.assertEqual(r["conclusao"], "desconto_compativel")

    def test_checkout(self):
        k = dict(anunciado="70", itens=[{"nome": "pizza", "preco": "100", "quantidade": 1}], cupons=[c(valor="30")])
        r = o.auditar_checkout(total="79,90", taxas={"serviço": "9,90"}, **k)
        self.assertEqual((r["confere"], r["acima_do_anunciado"], r["taxas_nao_informadas_no_anuncio"]), (True, "R$ 9,90", ["serviço"]))
        r = o.auditar_checkout(total="85", **k)
        self.assertEqual((r["confere"], r["diferenca"]), (False, "R$ 15,00"))
        self.assertTrue(r["explicacoes_a_testar"])

    def test_comparar(self):
        f = "https://exemplo.test"
        r = o.comparar([{"nome": "A", "preco": "30", "quantidade": 2, "unidade": "kg", "fonte": f}, {"nome": "B", "preco": "10", "frete": "8", "unidade": "kg", "fonte": f}])
        self.assertEqual([x["nome"] for x in r["ordem"]], ["A", "B"])
        with self.assertRaises(ValueError):
            o.comparar([{"nome": "A", "preco": "3", "unidade": "kg", "fonte": f}, {"nome": "B", "preco": "1", "unidade": "L", "fonte": f}])

    def test_cupons_registrados(self):
        x = Contexto(pasta=Path(tempfile.mkdtemp()), hoje=HOJE)
        executar("cupom", {"registrar": c("OI10")}, x)
        executar("cupom", {"registrar": c("VELHO", fim="2030-01-01")}, x)
        r = executar("cupom", {"empresa": "pizzaria"}, x)
        self.assertEqual(([i["codigo"] for i in r["ativos"]], [i["codigo"] for i in r["fora_da_validade"]]), (["OI10"], ["VELHO"]))
        self.assertEqual(executar("cupom", {"empresa": "100%_"}, x)["ativos"], [])
        self.assertIn("promocoes_com_premio_vigentes", executar("descontos", {"empresa": "pizzaria"}, x))


if __name__ == "__main__":
    unittest.main()
