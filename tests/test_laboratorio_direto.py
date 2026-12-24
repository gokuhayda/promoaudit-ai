"""Laboratório conferido pela definição, em fração exata ou contagem completa, sem depender das respostas guardadas."""
import itertools
import random
import unittest
from fractions import Fraction as F
from math import comb, log10

from promoaudit import estatistica, laboratorio as B


def binom(n, p):
    return [comb(n, k) * p ** k * (1 - p) ** (n - k) for k in range(n + 1)]


class Direto(unittest.TestCase):
    def recusa(self, f, *casos):
        for c in casos:
            with self.assertRaises(B.ErroLaboratorio, msg=c):
                f(*c)

    def test_binomial(self):
        for n in range(1, 16):
            for p in (F(1, 10), F(1, 2), F(7, 10)):
                ps = binom(n, p)
                for k in range(n + 1):
                    r = B.binomial(k, n, float(p))
                    self.assertAlmostEqual(r["p"], float(sum(x for x in ps if x <= ps[k])))
                    self.assertAlmostEqual(B.binomial(k, n, float(p), "maior")["p"], float(sum(ps[k:])))
                    self.assertAlmostEqual(B.binomial(k, n, float(p), "menor")["p"], float(sum(ps[:k + 1])))
                    self.assertAlmostEqual(r["efeito"], float(F(k, n) - p))
                    self.assertEqual((r["observada"], r["intervalo_95"]), (k / n, list(estatistica.clopper_pearson(k, n))))
        self.assertEqual([B.binomial(k, 3, p)["p"] for k, p in ((3, 1), (0, 0), (2, 1), (1, 0))], [1, 1, 0, 0])
        self.recusa(B.binomial, (0, 0, .5), (4, 3, .5), (-1, 3, .5), (1, 3, 1.1), (1, 3, -.1), (1, 100_001, .5), (1.0, 3, .5))
        self.assertEqual(B.binomial(0, 100_000, 0)["p"], 1)

    def test_fisher_e_mcnemar(self):
        for a, b, c, d in itertools.product(range(5), repeat=4):
            if not a + b or not c + d:
                self.recusa(B.fisher, (a, b, c, d))
                continue
            # Todas as maneiras de escolher quem teve o evento, pessoa a pessoa.
            m, n, k = a + b, c + d, a + c
            ws = [sum(1 for _ in itertools.combinations(range(m), x)) * comb(n, k - x) for x in range(min(m, k) + 1)]
            r = B.fisher(a, b, c, d)
            self.assertAlmostEqual(r["p"], sum(w for w in ws if w <= ws[a]) / comb(m + n, k))
            self.assertEqual((r["proporcoes"], r["razao_de_chances"]), ([a / m, c / n], a * d / (b * c) if b * c else None))
            self.assertAlmostEqual(r["diferenca"], a / m - c / n)
        self.assertGreater(B.fisher(1250, 1250, 1250, 1250)["p"], .99)
        self.recusa(B.fisher, (2501, 0, 1250, 1250))
        for a, b in itertools.product(range(9), repeat=2):
            cara = [sum(x) for x in itertools.product((0, 1), repeat=a + b)] if a + b <= 12 else None
            if cara:
                r = B.mcnemar(a, b)
                self.assertEqual(r["p"], sum(abs(2 * x - a - b) >= abs(a - b) for x in cara) / len(cara))
                self.assertEqual((r["discordantes"], r["saldo"]), (a + b, b - a))
        minimo = next(n for n in range(1, 20) if B.mcnemar(0, n)["p"] <= .05)
        self.assertEqual(B.mcnemar(1, 1)["minimo_de_discordantes_para_5pct"], minimo)
        self.assertEqual(B.mcnemar(2500, 2500)["p"], 1)
        self.recusa(B.mcnemar, (2501, 2500))

    def test_permutacao(self):
        g = random.Random(31)
        for _ in range(60):
            a, b = [g.randint(-9, 9) for _ in range(g.randint(2, 5))], [g.randint(-9, 9) for _ in range(g.randint(2, 5))]
            t, obs = a + b, abs(F(sum(a), len(a)) - F(sum(b), len(b)))
            ds = [abs(F(sum(t[i] for i in c), len(a)) - F(sum(t[i] for i in range(len(t)) if i not in c), len(b))) for c in itertools.combinations(range(len(t)), len(a))]
            r = B.permutacao(a, b)
            self.assertEqual((r["p"], r["modo"]), (sum(d >= obs for d in ds) / len(ds), f"exato, {len(ds)} divisões"))
            self.assertAlmostEqual(r["diferenca_das_medias"], sum(a) / len(a) - sum(b) / len(b))
        # Grande demais para contar tudo: sorteia, perto do valor da curva normal, e nunca dá zero.
        a, b = [g.gauss(0, 1) for _ in range(40)], [g.gauss(.5, 1) for _ in range(40)]
        r = B.permutacao(a, b, 4000, 3)
        t, n = a + b, 80
        m = sum(t) / n
        z = abs(sum(a) / 40 - sum(b) / 40) / (sum((x - m) ** 2 for x in t) / (n - 1) * 2 / 40) ** .5
        from statistics import NormalDist
        self.assertAlmostEqual(r["p"], 2 * (1 - NormalDist().cdf(z)), delta=.03)
        self.assertEqual((r["modo"], r), ("4000 sorteios, semente 3", B.permutacao(a, b, 4000, 3)))
        self.assertEqual(B.permutacao([0] * 40, [1] * 40, 100)["p"], 1 / 101)
        self.recusa(B.permutacao, ([1], [1, 2]), ([1, 2], [1, float("inf")]), ([1, 2], [3, 4], 99), ([1, 2], [3, 4], 200_001))

    def test_bootstrap(self):
        v = [3, 1, 4, 1, 5, 9, 2, 6]
        r = B.bootstrap(v, sorteios=1000, semente=5)
        g = random.Random(5)
        ms = sorted(sum(g.choices(v, k=8)) / 8 for _ in range(1000))
        self.assertEqual((r["estimativa"], r["confianca"], r["sorteios"], r["semente"]), (sum(v) / 8, .95, 1000, 5))
        for x, c in zip(r["intervalo"], (.025, .975), strict=True):
            self.assertLessEqual(sum(m < x for m in ms), 1000 * c + 1)
            self.assertGreaterEqual(sum(m <= x for m in ms), 1000 * c)
        self.assertEqual(B.bootstrap(v, "mediana")["estimativa"], 3.5)
        self.assertEqual(B.bootstrap(v[:5], "mediana")["estimativa"], 3)
        self.assertEqual((B.bootstrap(v)["sorteios"], B.bootstrap(v, confianca=.5)["confianca"]), (5000, .5))
        self.recusa(B.bootstrap, ([1, 2, 3, 4],), (v, "moda"), (v, "media", 1), (v, "media", .4), (v, "media", .95, 199))

    def test_efeito_minimo(self):
        for n, p0, alfa in ((5, F(1, 2), F(1, 20)), (30, F(1, 2), F(1, 20)), (40, F(1, 10), F(1, 100)), (1, F(1, 100), F(1, 20)), (1, F(1, 20), F(1, 20))):
            r, ps = B.efeito_minimo(n, float(p0), float(alfa)), binom(n, p0)
            corte = next((k for k in range(n + 1) if sum(ps[k:]) <= alfa), None)
            self.assertEqual(r["corte"], corte, (n, p0))
            self.assertAlmostEqual(r["alfa_real"], float(sum(ps[corte:])))
            self.assertAlmostEqual(sum(binom(n, r["p_detectavel"])[corte:]), .8, places=6)
            self.assertAlmostEqual(r["efeito_minimo"], r["p_detectavel"] - float(p0))
        self.assertEqual(B.efeito_minimo(4, .5), {"corte": None, "efeito_minimo": None, "leitura": "com este n nenhum resultado seria significativo"})
        self.recusa(B.efeito_minimo, (0, .5), (20_001, .5), (10, 2), (10, .5, 1.5))

    def test_tamanho_pareado(self):
        def poder(n, p, q, alfa):
            t = 0
            for d, w in enumerate(binom(n, p + q)):
                t += w * sum(x for i, x in enumerate(binom(d, p / (p + q))) if B.mcnemar(i, d - i)["p"] <= alfa)
            return t
        for p, q, alfa, alvo in ((.4, .05, .05, .8), (.05, .5, .05, .9), (.9, .1, .05, .5), (.5, 0, .05, .8)):
            r = B.tamanho_pareado(p, q, alfa, alvo)
            n = r["n"]
            self.assertAlmostEqual(r["poder"], poder(n, p, q, alfa), places=6)
            for j in range(6):
                self.assertGreaterEqual(poder(n + j, p, q, alfa), alvo - 1e-9)
            if n > 9:
                self.assertTrue(any(poder(n - 1 + j, p, q, alfa) < alvo for j in range(6)), (p, q))
            self.assertEqual((r["alfa"], r["p01"], r["p10"]), (alfa, p, q))
        self.assertEqual(B.tamanho_pareado(.2, .19, limite=100), {"n": None, "leitura": "mais de 100 tarefas"})
        self.recusa(B.tamanho_pareado, (.6, .5), (.2, .2), (-.1, .2))

    def test_calibracao(self):
        g = random.Random(32)
        for k in (1, 4, 10, 100):
            vs = [(F(g.randint(0, 100), 100), g.randint(0, 1)) for _ in range(40)] + [(F(1), 1), (F(0), 0)]
            r, n = B.calibracao([[float(p), y] for p, y in vs], k), len(vs)
            base = F(sum(y for _, y in vs), n)
            br = sum((p - y) ** 2 for p, y in vs) / n
            self.assertAlmostEqual(r["brier"], float(br))
            self.assertAlmostEqual(r["brier_de_quem_diz_sempre_a_media"], float(base * (1 - base)))
            self.assertAlmostEqual(r["ganho"], float(1 - br / (base * (1 - base))))
            self.assertEqual(sum(x["n"] for x in r["por_faixa"]), n)
            erro = 0
            for x in r["por_faixa"]:
                lo, hi = (F(v).limit_denominator(100) for v in x["faixa"])
                self.assertEqual(hi - lo, F(1, k))
                d = [(p, y) for p, y in vs if lo <= p < hi or p == hi == 1]
                if k != 100:  # em centésimos o ponto flutuante pode cair na faixa vizinha
                    self.assertEqual(x["n"], len(d))
                    self.assertAlmostEqual(x["dito"], float(sum(p for p, _ in d) / len(d)))
                    self.assertAlmostEqual(x["aconteceu"], sum(y for _, y in d) / len(d))
                    erro += abs(sum(p - y for p, y in d)) / n
            if k != 100:
                self.assertAlmostEqual(r["erro_de_calibracao"], float(erro))
        self.assertIsNone(B.calibracao([[.5, 1]] * 10)["ganho"])
        self.assertEqual(len(B.calibracao([[i / 10 + .05, 1] for i in range(10)])["por_faixa"]), 10)
        self.recusa(B.calibracao, ([[.5, 1]] * 9,), ([[1.5, 1]] * 10,), ([[.5, 1]] * 10, 0), ([[.5, 1]] * 10, 101))

    def test_dispersao(self):
        """Comparada com todas as distribuições possíveis de poucos eventos."""
        for c in ([2, 2, 2], [6, 0, 0], [3, 2, 1], [1, 4, 0, 1]):
            k, n = len(c), sum(c)
            est = lambda v: sum((x - F(n, k)) ** 2 for x in v) / F(n, k)
            todas = [est([x.count(i) for i in range(k)]) for x in itertools.product(range(k), repeat=n)]
            r = B.dispersao(c, 20_000, 7)
            self.assertAlmostEqual(r["estatistica"], float(est(c)))
            self.assertAlmostEqual(r["p_espalhadas_demais"], sum(x >= est(c) for x in todas) / len(todas), delta=.02)
            self.assertAlmostEqual(r["p_parecidas_demais"], sum(x <= est(c) for x in todas) / len(todas), delta=.02)
        self.assertEqual(B.dispersao([10_000, 0, 0], 100)["p_espalhadas_demais"], 1 / 101)
        self.assertEqual(B.dispersao([100, 100, 100], 1000, 1)["semente"], 1)
        self.recusa(B.dispersao, ([1, 2],), ([0, 0, 0],), ([1, -1, 3],), ([10_000_001, 1, 1],), ([10_000, 10_000, 10_001], 1000))

    def test_potencia_de_dez_nao_estoura(self):
        """Muitos casos: a cauda minúscula continua certa em ordem de grandeza."""
        p = B.binomial(900, 1000, .5, "maior")["p"]
        certo = sum(comb(1000, k) for k in range(900, 1001))
        self.assertAlmostEqual(log10(p), log10(certo) - 1000 * log10(2), places=6)


if __name__ == "__main__":
    unittest.main()
