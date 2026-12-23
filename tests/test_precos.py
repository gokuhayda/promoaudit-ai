"""Preços: exemplo do mandato, Black Friday, controles regulares, abstenção e condições separadas."""
import random
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from promoaudit import precos as p
from promoaudit.comandos import COMANDOS, Contexto, executar

EV = date(2030, 11, 29)


def serie(faixas, passo=5, **k):
    """faixas: [(dias_antes_inicial, dias_antes_final, preço)]"""
    return [{"data": str(EV - timedelta(days=d)), "preco": str(v), "fonte": "captura", **k} for a, b, v in faixas for d in range(a, b, -passo)]


class DescontoReal(unittest.TestCase):
    def test_exemplo_52_por_cento_anunciado_20_acima(self):
        r = p.desconto_real("100", "250", "120")
        self.assertEqual((r["desconto_anunciado"], r["desconto_real"]), (52.0, -20.0))
        self.assertIn("20,0% a mais", r["leitura"])

    def test_frete_que_anula(self):
        r = p.desconto_real("100", "100", "90", "0", "10")
        self.assertEqual((r["desconto_real"], r["desconto_real_com_frete"], r["economia"]), (10.0, 0.0, "R$ 0,00"))


class Evento(unittest.TestCase):
    def c(self, faixas, oferta, de=None, **k):
        return p.evento(serie(faixas), str(EV), oferta, de, **k)

    def test_controles_regulares(self):
        self.assertEqual(self.c([(150, 0, 100)], "70", "100")["conclusao"], "economia_real")
        self.assertEqual(self.c([(150, 30, 100), (30, 0, 103)], "70", "103")["conclusao"], "economia_real")

    def test_metade_do_dobro_e_alta_previa(self):
        r = self.c([(150, 30, 100), (30, 0, 200)], "100", "200")
        self.assertEqual((r["conclusao"], r["desconto_anunciado"], r["desconto_real"]), ("sem_economia_real", 50.0, 0.0))
        r = self.c([(150, 30, 100), (30, 0, 140)], "90", "180")
        self.assertEqual(r["conclusao"], "desconto_menor_que_o_anunciado")
        self.assertEqual(len(r["achados"]), 2)
        self.assertTrue(r["explicacoes_a_testar"])

    def test_preco_depois(self):
        r = p.evento(serie([(150, 0, 100), (-1, -30, 60)][:1]) + [{"data": str(EV + timedelta(days=i)), "preco": "60", "fonte": "x"} for i in (3, 9, 15)], str(EV), "70", "100")
        self.assertEqual(r["preco_depois"], "R$ 60,00")

    def test_abstencao(self):
        self.assertEqual(self.c([(20, 0, 100)], "70")["conclusao"], "dados_insuficientes")

    def test_nao_mistura_condicoes(self):
        h = serie([(150, 0, 100)], vendedor="A") + serie([(150, 0, 200)], vendedor="B")
        with self.assertRaises(ValueError):
            p.evento(h, str(EV), "90")
        r = p.evento(h, str(EV), "90", contexto={"vendedor": "a"})
        self.assertEqual((r["preco_habitual"], r["outras_condicoes_ignoradas"]), ("R$ 100,00", 1))

    def test_alarme_falso_em_preco_que_so_oscila(self):
        r, n = random.Random(8), 0
        for _ in range(200):
            h = [{"data": str(EV - timedelta(days=d)), "preco": f"{r.uniform(97, 103):.2f}", "fonte": "x"} for d in range(150, 0, -4)]
            n += p.evento(h, str(EV), "80", "100")["conclusao"] != "economia_real"
        self.assertEqual(n, 0)


class Series(unittest.TestCase):
    def test_mudanca_de_nivel(self):
        s = [(date(2030, 1, 1) + timedelta(days=i), 10000 + (i * 7) % 90 + (3000 if i >= 20 else 0)) for i in range(40)]
        m = p.mudanca(s)
        self.assertEqual(m["data"], "2030-01-21")
        self.assertLess(m["p"], .01)
        self.assertIsNone(p.mudanca(s[:5]))
        r = random.Random(2)
        falsos = sum((p.mudanca([(date(2030, 1, 1) + timedelta(days=i), r.randint(9000, 11000)) for i in range(20)], rodadas=199) or {"p": 1})["p"] <= .05 for _ in range(100))
        self.assertLessEqual(falsos, 12)

    def test_ic_da_mediana_cobre(self):
        r, ok = random.Random(3), 0
        for _ in range(1000):
            a, b = p.ic_mediana([r.gauss(100, 10) for _ in range(15)])
            ok += a <= 100 <= b
        self.assertGreaterEqual(ok, 940)
        self.assertIsNone(p.ic_mediana([1, 2, 3]))

    def test_melhor_momento(self):
        h = lambda f, anos: [{"data": f"{a}-{m:02d}-{d:02d}", "preco": str(f(m)), "fonte": "x"} for a in anos for m in range(1, 13) for d in (5, 15, 25)]
        self.assertEqual(p.melhor_momento(h(lambda m: 80 if m == 7 else 100, (2028, 2029)))["meses_mais_baratos"], [7])
        self.assertEqual(p.melhor_momento(h(lambda m: 100, (2028, 2029)))["conclusao"], "sem_padrao_claro")
        self.assertEqual(p.melhor_momento(h(lambda m: 80 if m == 7 else 100, (2029,)))["conclusao"], "dados_insuficientes")


class Alegacoes(unittest.TestCase):
    def u(self, *pares):
        return p.urgencia([{"quando": a, "termina_em": b, "fonte": "tela"} for a, b in pares])["conclusao"]

    def test_urgencia(self):
        self.assertEqual(self.u(("2030-01-01T10:00", "2030-01-03T00:00"), ("2030-01-01T20:00", "2030-01-03T00:00"), ("2030-01-02T10:00", "2030-01-03T00:00")), "prazo_estavel")
        self.assertEqual(self.u(("2030-01-01T10:00", "2030-01-01T12:00"), ("2030-01-02T09:00", "2030-01-02T11:00"), ("2030-01-03T15:00", "2030-01-03T17:00")), "prazo_acompanha_o_visitante")
        self.assertEqual(self.u(("2030-01-01T10:00", "2030-01-02T00:00"), ("2030-01-02T09:00", "2030-01-03T00:00"), ("2030-01-03T15:00", "2030-01-04T00:00")), "prazo_renovado_depois_de_vencer")
        self.assertEqual(self.u(("2030-01-01T10:00", "2030-01-02T00:00")), "dados_insuficientes")

    def test_estoque(self):
        f = lambda *v: p.estoque([{"quando": f"2030-01-{1 + 4 * i:02d}", "alegado": x, "fonte": "tela"} for i, x in enumerate(v)])["conclusao"]
        self.assertEqual(f(9, 7, 5, 2, 1), "compativel_com_vendas")
        self.assertEqual(f(3, 3, 3, 3, 3), "alegacao_nao_muda")
        self.assertEqual(f(3, 2, 9, 4, 1), "quantidade_voltou_a_subir")
        self.assertEqual(f(3, 2), "dados_insuficientes")

    def test_tipos_personalizado_e_isca(self):
        self.assertEqual(len(p.ALEGACOES), 12)
        for t, (_, cmd) in p.ALEGACOES.items():
            self.assertTrue(cmd is None or cmd in COMANDOS, cmd)
            self.assertIn("o_que_reunir", p.alegacao(t))
        o = [{"quando": f"2030-01-0{d}T10:05", "acesso": a, "preco": v, "fonte": "x"} for d in range(1, 7) for a, v in (("anônimo", "100"), ("logado", "110" if d % 2 else "100"))]
        self.assertEqual(p.alegacao("preco_personalizado", o)["com_diferenca"], 3)
        i = [{"quando": f"2030-01-0{d}T10:00", "disponivel": False, "fonte": "x"} for d in range(1, 6)]
        self.assertEqual(p.alegacao("oferta_isca", i)["conclusao"], "nunca_disponivel_nas_tentativas")

    def test_loja_nao_vira_ranking_de_suspeita(self):
        s = [{"data": "2030-01-01", "fonte": "x", "resultado": "a_esclarecer", "selecao": "suspeita"}] * 50
        self.assertIsNone(p.loja(s)["taxa"])
        a = [{"data": "2030-01-01", "fonte": "x", "resultado": "regular", "selecao": "aleatoria"}] * 20
        self.assertEqual(p.loja(s + a)["taxa"]["a_esclarecer"], 0)

    def test_monitorar_e_guardar(self):
        x = lambda d: Contexto(pasta=self.t, hoje=d)
        self.t = Path(tempfile.mkdtemp())
        executar("monitorar-preco", {"produto": "TV", "preco": "100", "fonte": "a", "vendedor": "L"}, x(date(2030, 1, 1)))
        r = executar("monitorar-preco", {"produto": "tv", "preco": "80", "fonte": "a", "vendedor": "L", "alvo": "85"}, x(date(2030, 1, 2)))
        self.assertEqual((r["mudou"], r["atingiu_o_alvo"]), ("-R$ 20,00", True))
        self.assertEqual(len(executar("historico-precos", {"produto": "TV", "dias": 365}, x(date(2030, 1, 2)))["observacoes"]), 2)


if __name__ == "__main__":
    unittest.main()
