"""Valores exatos e beiradas que o teste de mutação mostrou sem cobertura.

As constantes estatísticas vieram do SciPy, fora do projeto; as datas e os limites, de conta à mão.
"""
import random
import unittest
from datetime import date, datetime, timedelta

from promoaudit import busca, estatistica as E, logica_comercial as L, mecanismo as K, ofertas, precos, regras, tempo

N = {"componentes": [{"nome": "n", "digitos": [{"premio": 1, "posicao": 2}, {"premio": 1, "posicao": 1}], "faixa": [0, 99]}], "busca": {"unidade": "numero", "sentido": "superior", "circular": False}}


class Estatistica(unittest.TestCase):
    def perto(self, a, b, casas=9):
        for x, y in zip(a, b, strict=True):
            self.assertAlmostEqual(x, y, places=casas)

    def test_intervalo_exato(self):
        for k, n, ic in ((0, 50, (0, .0711217365)), (3, 20, (.0320709372, .3789268265)), (20, 20, (.831566529, 1)), (7, 11, (.307904715, .8907365562))):
            self.perto(E.clopper_pearson(k, n), ic)
        self.assertEqual(E.clopper_pearson(1, 1)[1], 1.0)
        for k, n in ((-1, 5), (6, 5), (0, 0), (1, 100_001)):
            self.assertRaises(ValueError, E.clopper_pearson, k, n)

    def test_tendencia(self):
        v = [3, 5, 5, 6, 8, 7, 9, 9, 12, 10]
        for x, s in ((v, 39), (v[::-1], -39)):
            r = E.tendencia(x)
            self.assertEqual((r["s"], r["n"]), (s, 10))
            self.assertAlmostEqual(r["p"], .000611763682297501, places=12)
        self.assertEqual(E.tendencia([1] * 8), {"s": 0, "p": 1.0, "n": 8})
        self.assertNotIn("p", E.tendencia([1] * 7))

    def test_poder(self):
        for n, a, b, k, pod, niv in ((20, .1, .4, 5, .9490480468058335, .04317449528446339), (50, .05, .2, 6, .9519727806292664, .037776172989777285)):
            r = E.poder_binomial(n, a, b)
            self.assertEqual(r["rejeita_a_partir_de"], k)
            self.perto((r["poder"], r["nivel_real"]), (pod, niv))
        self.assertIsNone(E.poder_binomial(1, .5, .9)["rejeita_a_partir_de"])
        for a in ((10, 0, .5), (10, .5, .5), (10, .5, 1), (0, .1, .5), (1001, .1, .5)):
            self.assertRaises(ValueError, E.poder_binomial, *a)

    def test_comparacoes_multiplas(self):
        p = [.001, .012, .014, .02, .2]
        self.assertEqual(E.fdr(p), [True] * 4 + [False])
        self.assertEqual(E.fdr(p, dependencia=True), [True] + [False] * 4)
        self.assertEqual(E.holm([.01, .025, .05]), [True, True, True])
        self.assertEqual(E.holm([.01, .026, .001]), [True, True, True])
        self.assertEqual(E.holm([.02, .03, .04]), [False] * 3)
        self.assertEqual(E.bonferroni([.01, .011] + [1] * 3), [True, False] + [False] * 3)
        self.assertEqual(E.fdr([0, 1]), [True, False])
        for ruim in ([], [-.1], [1.1]):
            self.assertRaises(ValueError, E.holm, ruim)

    def test_hipergeometrica_e_uniformidade(self):
        self.perto((E.hipergeometrica_cauda(100, 10, 20, 3), E.hipergeometrica_cauda(50, 5, 5, 1)), (.31877993618231115, .4233613056693538))
        for a in ((10, 11, 1, 1), (10, 1, 11, 1), (10, 1, 1, -1)):
            self.assertRaises(ValueError, E.hipergeometrica_cauda, *a)
        r = E.uniformidade([5, 10, 15])
        self.assertEqual(r["qui_quadrado"], 5.0)
        self.assertAlmostEqual(r["p"], .082, delta=.015)
        self.assertIn("ausência", E.uniformidade([5, 5], 50)["poder"])
        self.assertIn("menos de 5", E.uniformidade([5, 4], 50)["poder"])
        for c in ([5], [0, 0], [-1, 5]):
            self.assertRaises(ValueError, E.uniformidade, c)

    def test_vies_emissao_e_bayes(self):
        r = E.vies_modulo(1000, 300)
        self.assertEqual((r["minimo_de_valores_por_serie"], r["maximo_de_valores_por_serie"], r["series_favorecidas"]), (3, 4, 100))
        self.assertAlmostEqual(r["distancia_da_uniforme"], sum(abs(c / 1000 - 1 / 300) for c in [4] * 100 + [3] * 200) / 2)
        self.assertIn("33.33%", r["leitura"])
        self.assertEqual(E.vies_modulo(5, 5)["leitura"], "sem viés")
        self.assertRaises(ValueError, E.vies_modulo, 5, 6)
        self.assertRaises(ValueError, E.vies_modulo, 5, 0)
        for em, pos in ((92_000, 5), (84_001, 5), (7, 1), (123, 6)):
            conta = [sum(x // 10 ** (pos - 1) % 10 == d for x in range(em)) / em for d in range(10)]
            self.perto(E.digito_por_emissao(em, pos), conta)
        for a in ((0, 1), (10, 0), (10, 7)):
            self.assertRaises(ValueError, E.digito_por_emissao, *a)
        b = E.bayes_sensibilidade({"a": .2, "b": .05}, {"igual": {"a": .5, "b": .5}, "cética": {"a": .1, "b": .9}})
        self.perto([x["posterior"]["a"] for x in b], (.8, .02 / .065))
        for v, pr in (({"a": 1}, {"x": {"b": 1}}), ({"a": 1, "b": 1}, {"x": {"a": .5, "b": .6}}), ({"a": 1, "b": 1}, {"x": {"a": -.5, "b": 1.5}}), ({"a": 0}, {"x": {"a": 1}})):
            self.assertRaises(ValueError, E.bayes_sensibilidade, v, pr)

    def test_espacamento(self):
        self.assertAlmostEqual(E.espacamento(10, 3, 2), 56 / 120)  # C(8,3)/C(10,3)
        self.assertEqual((E.espacamento(10, 8, 3), E.espacamento(10, 10, 0)), (0.0, 1.0))
        for a in ((10, 0, 1), (10, 11, 1), (10, 1, -1), (10, 1, 11)):
            self.assertRaises(ValueError, E.espacamento, *a)
        k = E.sensibilidade_quantidade(100, 10)
        self.assertTrue(E.espacamento(100, k, 10) >= .05 > E.espacamento(100, k + 1, 10))
        m = E.concentracao_minima(1000, 10, 3)
        self.assertTrue(E.hipergeometrica_cauda(1000, m, 10, 3) >= .01 > E.hipergeometrica_cauda(1000, m - 1, 10, 3))

    def test_chance_somada_da_um(self):
        for s in ("superior", "inferior", "alternado"):
            r = E.chance_do_contemplado(20, [3, 10, 11], s)
            self.assertAlmostEqual(r["chance_media"] * 3 + r["sem_contemplado"], 1)
            self.assertAlmostEqual(r["maior"]["chance"], max(r["_peso"].values()) / 20)
            self.assertAlmostEqual(r["menor"], min(r["_peso"].values()) / 20)
        for xs in ([], [-1], [20]):
            self.assertRaises(ValueError, E.chance_do_contemplado, 20, xs)


class Regras(unittest.TestCase):
    def g(self, **k):
        return {"componentes": [{**N["componentes"][0], **k}]}

    def test_recusas(self):
        d = [{"premio": 1, "posicao": 1}]
        for ruim in ({"digitos": []}, {"digitos": d * 13}, {"digitos": "x"}, {"digitos": [{"premio": 0, "posicao": 1}]}, {"digitos": [{"premio": 1, "posicao": 0}]}, {"faixa": [-1, 5]}, {"faixa": [5, 4]}, {"faixa": [0, 10 ** 12]}):
            self.assertRaises(regras.ErroRegra, regras.validar_regra, self.g(**ruim))
        regras.validar_regra(self.g(digitos=d * 12, faixa=[0, 10 ** 12 - 1]))
        regras.validar_regra(self.g(faixa=[5, 5]))
        c = N["componentes"][0]
        self.assertRaises(regras.ErroRegra, regras.validar_regra, {"componentes": [{**c, "nome": f"c{i}"} for i in range(7)]})
        regras.validar_regra({"componentes": [{**c, "nome": f"c{i}"} for i in range(6)]})
        for v in ("x", [""], [1]):
            self.assertRaises(regras.ErroRegra, regras.validar_regra, {**N, "lacunas": v})
        self.assertRaises(regras.ErroRegra, regras.validar_regra, {**N, "busca": {**N["busca"], "circular": "sim"}})
        for b in ([], "012345", None):
            self.assertRaises(regras.ErroRegra, regras.apurar, N, b)

    def test_ajuste_nas_beiradas(self):
        f = lambda b, **k: regras.apurar(self.g(**k), [b])["valores"]["n"]
        s = {"faixa": [0, 49], "ajuste": "subtrair_ate_caber"}
        self.assertEqual([f(b, **s) for b in ("000049", "000050", "000099")], [49, 0, 49])
        s = {"faixa": [10, 49], "ajuste": "somar_ou_subtrair_ate_caber"}
        self.assertEqual([f(b, **s) for b in ("000009", "000010", "000050")], [49, 10, 10])

    def test_ordem_de_exame(self):
        self.assertEqual([busca.antes(10, 5, a, "superior") for a in (5, 6, 9, 4)], [0, 1, 4, None])
        self.assertEqual(busca.antes(10, 5, 4, "superior", circular=True), 9)
        for a in ((10, -1, 5), (10, 10, 5), (10, 5, 10), (10, 5, -1)):
            self.assertRaises(ValueError, busca.antes, *a, "superior")


class Mecanismo(unittest.TestCase):
    def test_metricas_a_mao(self):
        m = K.metricas({1: 1, 3: 1})  # chances 1/4 e 3/4
        self.assertEqual((m["participantes"], m["chance_maxima"], m["chance_minima"], m["razao_maior_menor"]), (2, .75, .25, 3))
        self.assertAlmostEqual(m["variacao_total"], .25)
        self.assertAlmostEqual(m["gini"], .25)
        self.assertAlmostEqual(m["entropia_bits"], .8112781244591328)
        self.assertAlmostEqual(m["participantes_efetivos"], 2 ** .8112781244591328)
        self.assertEqual(m["curva_de_lorenz"][-1], [1, 1])

    def test_condicao_nas_pontas(self):
        c = K.condicoes(N, {"n": 95}, {"n": 99}, N["busca"])
        self.assertEqual((c["examinados_antes"], c["maximo_de_elegiveis_possivel"], c["faixa_que_sobra_pct"]), (4, 96, 96.0))
        b = {**N["busca"], "sentido": "inferior"}
        c = K.condicoes(N, {"n": 99}, {"n": 40}, b)
        self.assertEqual((c["divulgado_seria_o_maior"], c["divulgado_seria_o_menor"]), (True, False))
        c = K.condicoes(N, {"n": 0}, {"n": 40}, N["busca"])
        self.assertEqual((c["divulgado_seria_o_maior"], c["divulgado_seria_o_menor"]), (False, True))
        c = K.condicoes(N, {"n": 98}, {"n": 40}, b)
        self.assertFalse(c["divulgado_seria_o_maior"])

    def test_formacao(self):
        g = {"componentes": [{"nome": "n", "digitos": [{"premio": 1, "posicao": 2}, {"premio": 1, "posicao": 1}], "faixa": [0, 29], "ajuste": "subtrair_ate_caber"}]}
        p = K.formacao(g)["partes"][0]  # 100 valores em 30: 0 a 9 saem 4 vezes, o resto 3
        self.assertEqual((p["valores_possiveis"], p["nunca_saem"], p["chance_menor"], p["chance_maior"], p["igual_para_todos"]), (30, 0, .03, .04, False))
        self.assertTrue(K.formacao(N)["partes"][0]["igual_para_todos"])

    def test_divisores_que_servem(self):
        x = next(l for l in K.cenarios(N, ["000050"], "10")["cenarios"] if "divisores_que_serviriam" in l)
        # 50 a 10: resto 40; divisores de 40 acima de 10
        self.assertEqual(x["divisores_que_serviriam"][0]["quantos"], len([k for k in range(11, 101) if 40 % k == 0]))


class Precos(unittest.TestCase):
    def serie(self, ds, preco="100"):
        return [{"data": d.isoformat(), "preco": preco, "fonte": "f"} for d in ds]

    def ev(self, dias, prep=(1, 15, 30), pos=()):
        e = date(2030, 11, 29)
        return precos.evento(self.serie([e - timedelta(days=d) for d in (*dias, *prep)]) + self.serie([e + timedelta(days=d) for d in pos]), e.isoformat(), "80", "100")

    def test_janelas(self):
        r = self.ev((31, 40, 60, 100, 150))
        self.assertEqual(r["observacoes"], {"base": 5, "30_dias_antes": 3, "30_dias_depois": 0})
        self.assertNotEqual(r["conclusao"], "dados_insuficientes")
        self.assertEqual(self.ev((31, 40, 60, 100, 151))["conclusao"], "dados_insuficientes")
        self.assertEqual(self.ev((31, 34, 37, 40, 44))["conclusao"], "dados_insuficientes")  # 13 dias de intervalo
        self.assertNotEqual(self.ev((31, 34, 37, 40, 45))["conclusao"], "dados_insuficientes")  # 14
        self.assertEqual(self.ev((31, 40, 60, 100, 150), pos=(0, 1, 30, 31))["observacoes"]["30_dias_depois"], 2)

    def test_intervalo_da_mediana(self):
        # menor k tal que 2·P(Bin(n, 1/2) < k) passa de 5%: 0, 1, 2, 4 e 6
        for n, k in ((5, 0), (6, 1), (9, 2), (15, 4), (20, 6)):
            v = list(range(1, n + 1))
            self.assertEqual(precos.ic_mediana(v), (v[k - 1], v[n - k]) if k else None)

    def test_periodo_da_analise(self):
        h = self.serie([date(2030, 1, 1) + timedelta(days=d) for d in range(20)])
        self.assertEqual(precos.analisar(h, 7)["observacoes"], 7)
        self.assertRaises(ValueError, precos.analisar, h, 6)
        self.assertRaises(ValueError, precos.analisar, h, 3661)
        self.assertEqual(precos.analisar(h, 3660)["maior_intervalo_sem_dados"], 1)

    def test_mudanca(self):
        s = [(date(2030, 1, 1) + timedelta(days=i), v) for i, v in enumerate([10000] * 6 + [15000] * 6)]
        m = precos.mudanca(s)
        self.assertEqual((m["data"], m["variacao"]), ("2030-01-07", 50.0))
        self.assertLess(m["p"], .02)
        r = random.Random(3)  # sem mudança, o alarme falso fica perto dos 5% nominais
        falsos = sum(precos.mudanca([(d, r.randrange(9000, 11000)) for d, _ in s], rodadas=99)["p"] <= .05 for _ in range(300))
        self.assertLess(falsos, 30)
        self.assertIsNone(precos.mudanca(s[:9]))
        self.assertIsNone(precos.mudanca([(d, 5) for d, _ in s]))


class Datas(unittest.TestCase):
    def test_fuso(self):
        self.assertEqual(datetime(2030, 7, 1, tzinfo=tempo.BRASILIA).utcoffset(), timedelta(hours=-3))


class Cupons(unittest.TestCase):
    def sim(self, p, c):
        return L.simular(L.politica(p), L.cenario({"data": "2030-06-15", **c}))

    def test_percentual_nas_beiradas(self):
        P = lambda v: {"cupons": [{"codigo": "A", "empresa": "L", "tipo": "percentual", "valor": v}]}
        for v in ("100", "0.01"):
            self.assertIn("total", self.sim(P(v), {"itens": [{"preco": "10", "quantidade": 1}], "cupons": ["A"]}))
        for v in ("100.01", "0", "-1"):
            self.assertRaises(ValueError, self.sim, P(v), {"itens": [{"preco": "10", "quantidade": 1}], "cupons": ["A"]})
        for q in (0, 10001, True, 1.5):
            self.assertRaises(ValueError, self.sim, P("10"), {"itens": [{"preco": "10", "quantidade": q}], "cupons": ["A"]})

    def test_ordem_dos_descontos(self):
        c = {"cupons": [{"codigo": "P", "empresa": "L", "acumula_com": ["V"], "tipo": "percentual", "valor": "10"}, {"codigo": "V", "empresa": "L", "acumula_com": ["P"], "tipo": "valor", "valor": "20"}]}
        x = {"itens": [{"preco": "100", "quantidade": 1}], "cupons": ["P", "V"]}
        self.assertEqual([self.sim({**c, "ordem": o}, x)["total"] for o in ("percentual_primeiro", "valor_primeiro")], [7000, 7200])

    def test_valor_em_reais(self):
        self.assertEqual(ofertas.centavos("0"), 0)
        self.assertEqual(ofertas.centavos("1000000000"), 10 ** 11)
        for v in ("-1", "1000000001", "0.001", "nan", "inf"):
            self.assertRaises(ValueError, ofertas.centavos, v)


if __name__ == "__main__":
    unittest.main()
