"""A01, A03, A04, A05, A06: motor contra oráculo, DSL estrita, elegibilidade, estatística e tempo."""
import json
import random
import unittest
from datetime import date
from math import comb

from promoaudit import cnpj, estatistica as est, tempo
from promoaudit.busca import antes, determinar
from promoaudit.comandos import classificar
from promoaudit.regras import ErroRegra, SENTIDOS, apurar, formatar, validar_regra
from tests import oraculo


def regra_aleatoria(r):
    cs = []
    for nome in ("a", "b"):
        lo, n = r.choice([0, 1, 3]), r.choice([4, 7, 10, 12])
        cs.append({"nome": nome, "digitos": [{"premio": r.randint(1, 5), "posicao": r.randint(1, 6)} for _ in range(r.randint(1, 3))],
                   "faixa": [lo, lo + n - 1], "ajuste": r.choice(["subtrair_ate_caber", "somar_ou_subtrair_ate_caber"]), "largura": 3})
    def b():
        s = r.choice(SENTIDOS)
        return {"unidade": r.choice(["numero", "a", "b"]), "sentido": s, "primeiro": r.choice(["inferior", "superior"]), "circular": "_depois_" not in s and r.random() < .5}
    return {"componentes": cs, "busca": b(), "busca_desclassificado": r.choice([None, b()])}


class Oraculo(unittest.TestCase):
    def test_motor_igual_ao_oraculo_independente(self):
        r, feitos = random.Random(2026), 0
        while feitos < 1500:
            regra, bil = regra_aleatoria(r), [f"{r.randrange(10**6):06d}" for _ in range(5)]
            esperado = oraculo.numero(regra["componentes"], bil)
            if esperado is None:
                with self.assertRaises(ErroRegra):
                    apurar(regra, bil)
                continue
            base = apurar(regra, bil)["valores"]
            self.assertEqual(list(base.values()), esperado)
            est_o, est_m = {}, {}
            for _ in range(r.randint(0, 12)):
                v = [r.randint(*c["faixa"]) for c in regra["componentes"]]
                e = r.choice(["elegivel", "elegivel", "cancelado", "desclassificado"])
                est_o[tuple(v)] = e
                est_m[formatar(regra, dict(zip("ab", v)))] = e
            o = oraculo.contemplado(regra["componentes"], esperado, regra["busca"], regra["busca_desclassificado"], est_o)
            m = determinar(regra, base, est_m)["contemplado"]
            self.assertEqual(m, None if o is None else formatar(regra, dict(zip("ab", o))), (regra, bil, est_m))
            feitos += 1

    def test_fronteira_99995(self):
        f = lambda alvo, s, **k: antes(100000, 99995, alvo, s, **k)
        self.assertLess(f(2, "superior", circular=True), f(99990, "superior", circular=True))
        self.assertLess(f(99990, "superior_depois_inferior"), f(2, "superior_depois_inferior"))
        self.assertLess(f(99990, "inferior", circular=True), f(2, "inferior", circular=True))
        self.assertLess(f(99990, "alternado", primeiro="superior", circular=True), f(2, "alternado", primeiro="superior", circular=True))
        self.assertIsNone(f(2, "superior"))

    def test_indice_zero_e_um(self):
        def g(faixa):
            return apurar({"componentes": [{"nome": "s", "digitos": [{"premio": 1, "posicao": 2}, {"premio": 1, "posicao": 1}], "faixa": faixa, "ajuste": "subtrair_ate_caber"}]}, ["000030"])["valores"]["s"]
        self.assertEqual((g([0, 14]), g([1, 15])), (0, 15))


class Dsl(unittest.TestCase):
    ok = {"componentes": [{"nome": "n", "digitos": [{"premio": 1, "posicao": 1}], "faixa": [0, 9]}]}

    def recusa(self, **m):
        with self.assertRaises(ErroRegra):
            validar_regra({**self.ok, **m})

    def test_recusa_incompleta_conflitante_e_estranha(self):
        validar_regra(self.ok)
        self.recusa(componentes=[])
        self.recusa(formula="__import__('os').system('x')")
        self.recusa(componentes=[{**self.ok["componentes"][0], "eval": "1"}])
        self.recusa(componentes=[{"nome": "n", "digitos": [{"premio": 1, "posicao": 1}]}])
        self.recusa(componentes=self.ok["componentes"] * 2)
        self.recusa(componentes=[{**self.ok["componentes"][0], "faixa": [0, 10 ** 13]}])
        self.recusa(componentes=[{**self.ok["componentes"][0], "digitos": [{"premio": True, "posicao": 1}]}])
        self.recusa(busca={"unidade": "n", "sentido": "alternado"})
        self.recusa(busca={"unidade": "n", "sentido": "superior_depois_inferior", "circular": True})
        self.recusa(busca={"unidade": "x", "sentido": "superior"})
        self.recusa(lacunas="texto")
        self.recusa(versao="9")

    def test_valor_que_nao_cabe_nao_e_ajustado_em_silencio(self):
        r = {"componentes": [{"nome": "n", "digitos": [{"premio": 1, "posicao": 1}], "faixa": [1, 5]}]}
        for b in ("000000", "000009"):
            with self.assertRaises(ErroRegra):
                apurar(r, [b])


class Elegibilidade(unittest.TestCase):
    regra = {"componentes": [{"nome": "n", "digitos": [{"premio": 1, "posicao": 2}, {"premio": 1, "posicao": 1}], "faixa": [0, 99]}],
             "busca": {"unidade": "n", "sentido": "superior"}}

    def d(self, base, estados, regra=None, **k):
        return determinar(regra or self.regra, {"n": base}, estados, **k)

    def test_situacoes_separadas(self):
        self.assertEqual(self.d(50, {"50": "elegivel"})["contemplado"], "50")
        r = self.d(50, {"51": "cancelado", "53": "elegivel"})
        self.assertEqual((r["situacao_referencia"], r["contemplado"]), ("nao_distribuido", "53"))
        self.assertEqual([p["estado"] for p in r["percurso"]], ["cancelado", "elegivel"])

    def test_desclassificacao_sem_regra_vira_lacuna(self):
        r = self.d(50, {"50": "desclassificado", "51": "elegivel"})
        self.assertIsNone(r["contemplado"])
        self.assertIn("busca_desclassificado", r["lacuna"])
        self.assertEqual(classificar(self.regra, {"n": 50}, "51", {"50": "desclassificado", "51": "elegivel"})[0], "AMBIGUOUS")
        nova = {**self.regra, "busca_desclassificado": {"unidade": "n", "sentido": "inferior"}}
        self.assertEqual(self.d(50, {"50": "desclassificado", "51": "elegivel", "40": "elegivel"}, nova)["contemplado"], "40")

    def test_premiado_nao_ganha_de_novo_e_busca_vazia(self):
        self.assertEqual(self.d(50, {"60": "elegivel", "70": "elegivel"}, ja_premiados=["60"])["contemplado"], "70")
        self.assertIsNotNone(self.d(50, {"10": "elegivel"})["lacuna"])

    def test_classes(self):
        c = lambda pub, e=None, r=self.regra: classificar(r, {"n": 50}, pub, e)[0]
        self.assertEqual(c("51", {"50": "elegivel", "51": "elegivel"}), "INCONSISTENT_RULE")
        self.assertEqual(c("51", {"51": "elegivel"}), "CONSISTENT")
        self.assertEqual(c("51"), "REQUIRES_CLARIFICATION")
        self.assertEqual(c("51", None, {**self.regra, "conflitos": ["7 e 12"]}), "AMBIGUOUS")
        self.assertEqual(c("50", {"50": "cancelado"}, {**self.regra, "busca_desclassificado": self.regra["busca"]}), "INCONSISTENT_RULE")  # F-07: até a rc.2, saía AMBIGUOUS


class Estatistica(unittest.TestCase):
    def test_valores_exatos(self):
        self.assertAlmostEqual(est.espacamento(1000, 7, 100), comb(900, 7) / comb(1000, 7), places=12)
        self.assertAlmostEqual(est.hipergeometrica_cauda(50, 10, 5, 2), sum(comb(10, i) * comb(40, 5 - i) for i in range(2, 6)) / comb(50, 5), places=12)
        self.assertAlmostEqual(est.wilson(114, 120)[0], 0.8952, places=3)

    def test_simulacao_confirma_formula(self):
        r, m, k, d = random.Random(5), 2000, 20, 120
        s = sum(min(r.sample(range(m), k)) >= d for _ in range(20000)) / 20000
        self.assertAlmostEqual(s, est.espacamento(m, k, d), delta=0.015)

    def test_multiplicidade_controla_alarme_falso(self):
        r, sem, bonf, fdr = random.Random(9), 0, 0, 0
        for _ in range(400):
            ps = [r.random() for _ in range(200)]
            sem += any(p <= .05 for p in ps)
            bonf += any(est.bonferroni(ps))
            fdr += any(est.fdr(ps))
        self.assertGreater(sem, 395)
        self.assertLess(bonf, 40)
        self.assertLess(fdr, 40)

    def test_fdr_por_definicao(self):
        self.assertEqual(est.fdr([.01, .02, .03, .5]), [True, True, True, False])
        self.assertEqual(est.holm([.01, .02, .03, .5]), [True, False, False, False])
        self.assertLessEqual(sum(est.fdr([.01, .02, .03, .5], dependencia=True)), 3)

    def test_abstencao(self):
        self.assertIn("poucos", est.tendencia([1, 2, 3])["conclusao"])
        self.assertLess(est.tendencia(list(range(12)))["p"], .001)
        self.assertGreater(est.uniformidade([10] * 10, 2000)["p"], .9)
        self.assertLess(est.uniformidade([50] + [5] * 9, 2000)["p"], .01)
        self.assertEqual(est.sensibilidade_quantidade(100000, 1500, .05), next(k for k in range(1, 400) if est.espacamento(100000, k + 1, 1500) < .05))
        with self.assertRaises(ValueError):
            est.bayes_sensibilidade({"a": .5}, {"x": {"a": .9}})


class Tempo(unittest.TestCase):
    def test_limites_inclusivos_e_fuso(self):
        self.assertEqual(tempo.dia_brasilia("2026-09-02T01:00:00.000+00:00"), date(2026, 9, 1))
        self.assertEqual(tempo.dia_brasilia("2019-01-10T01:30:00Z"), date(2019, 1, 9))
        p = {"apuracoes": [{"data": "2026-09-02T01:00:00+00:00"}]}
        q = {"apuracoes": []}
        self.assertEqual(tempo.filtrar([p, q], "apuracao", date(2026, 9, 1), date(2026, 9, 1)), ([p], [q]))
        self.assertEqual(tempo.filtrar([p], "apuracao", date(2026, 9, 2), None), ([], []))

    def test_intersecao_e_datas_nao_oferecidas(self):
        p = {"inicio": "2026-01-10", "fim": "2026-03-10"}
        self.assertEqual(tempo.filtrar([p], "vigencia", date(2026, 3, 10), date(2026, 4, 1))[0], [p])
        self.assertEqual(tempo.filtrar([p], "vigencia", date(2026, 3, 11), None)[0], [])
        with self.assertRaises(ValueError):
            tempo.filtrar([p], "extracao")

    def test_relativos(self):
        h = date(2026, 3, 31)
        self.assertEqual(tempo.intervalo(ultimos="1d", hoje=h), (h, h))
        self.assertEqual(tempo.intervalo(ultimos="30d", hoje=h)[0], date(2026, 3, 2))
        self.assertEqual(tempo.intervalo(ultimos="1m", hoje=h)[0], date(2026, 3, 1))
        self.assertEqual(tempo.intervalo(ultimos="1a", hoje=date(2028, 2, 29))[0], date(2027, 3, 1))
        for ruim in (dict(ultimos="0d"), dict(ultimos="3x"), dict(ultimos="3d", de="2026-01-01"), dict(de="2026-02-01", ate="2026-01-01")):
            with self.assertRaises(ValueError):
                tempo.intervalo(hoje=h, **ruim)

    def test_linha_do_tempo(self):
        r = tempo.linha_do_tempo([{"evento": "apuracao", "data": "2030-05-02", "fonte": "quadro"}, {"evento": "apuracao", "data": "2030-05-09", "fonte": "item 3"},
                                  {"evento": "extracao", "data": "2030-05-10", "fonte": "item 4"}, {"evento": "entrega", "data": None}])
        self.assertEqual(len(r["avisos"]), 3)


class Cnpj(unittest.TestCase):
    def test_numerico_e_alfanumerico(self):
        for c in ("33.000.167/0001-01", "12.ABC.345/01DE-35", "12abc34501de35"):
            self.assertTrue(cnpj.valido(c), c)
        for c in ("12.ABC.345/01DE-36", "00000000000000", "123", "33.000.167/0001-0A"):
            self.assertFalse(cnpj.valido(c), c)


if __name__ == "__main__":
    unittest.main()
