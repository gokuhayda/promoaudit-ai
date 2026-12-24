"""Fronteiras: o resultado de hoje contra o guardado, e as medidas de equidade contra a definição."""
import json
import random
import unittest
from collections import Counter
from math import log2

from promoaudit import mecanismo
from tests import congelado

ESPERADO = json.loads(congelado.ARQ.read_text(encoding="utf-8"))


class Guardado(unittest.TestCase):
    maxDiff = 1500

    def _grupo(self, g):
        r = congelado.medir(g)
        self.assertEqual(set(r), set(ESPERADO[g]))
        for k, v in r.items():
            if v != ESPERADO[g][k]:
                self.assertEqual(json.dumps(v, ensure_ascii=False), json.dumps(ESPERADO[g][k], ensure_ascii=False), k)

    def test_mecanismo(self):
        self._grupo("mecanismo")

    def test_fontes(self):
        self._grupo("fontes")

    def test_comercio(self):
        self._grupo("comercio")

    def test_cupons(self):
        self._grupo("cupons")

    def test_estatistica(self):
        self._grupo("estatistica")


class Definicao(unittest.TestCase):
    def test_metricas_pela_definicao(self):
        """Refaz cada medida a partir da lista de pesos aberta, sem agrupar."""
        g = random.Random(12)
        for _ in range(60):
            ws = [g.choice((0, 1, 1, 1, 2, 5, 40, g.randint(1, 300))) for _ in range(g.choice((1, 2, 7, 99, 100, 101, 250)))]
            if not sum(ws):
                continue
            r, n, t = mecanismo.metricas(Counter(ws)), len(ws), sum(ws)
            ps = sorted(w / t for w in ws)
            self.assertAlmostEqual(r["variacao_total"], sum(abs(p - 1 / n) for p in ps) / 2)
            self.assertAlmostEqual(r["gini"], sum(abs(a - b) for a in ps for b in ps) / (2 * n))
            h = -sum(p * log2(p) for p in ps if p)
            self.assertAlmostEqual(r["entropia_bits"], h)
            self.assertAlmostEqual(r["entropia_normalizada"], h / log2(n) if n > 1 else 1)
            self.assertAlmostEqual(r["participantes_efetivos_simpson"], 1 / sum(p * p for p in ps))
            k = max(1, n // 100)
            self.assertEqual(r["parte_do_1pct_mais_favorecido"]["numeros"], k)
            self.assertAlmostEqual(r["parte_do_1pct_mais_favorecido"]["chance_somada"], sum(ps[-k:]))
            self.assertAlmostEqual(r["chance_maxima"], ps[-1])
            self.assertEqual(r["razao_maior_menor"] is None, ps[0] == 0)
            for x, y in r["curva_de_lorenz"]:
                self.assertAlmostEqual(y, sum(ps[:round(x * n)]), places=5)
            self.assertEqual((r["curva_de_lorenz"][0], r["curva_de_lorenz"][-1]), ([0, 0], [1, 1]))
