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

    def test_inferencia(self):
        self._grupo("inferencia")

    def test_laboratorio(self):
        self._grupo("laboratorio")

    def test_telas(self):
        self._grupo("telas")

    def test_percurso(self):
        self._grupo("percurso")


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


class FaixaQueNaoComecaEmZero(unittest.TestCase):
    """Séries de 1 a 30 e cupons a partir de 1 são comuns. Confere contra uma busca feita passo a passo sobre a lista aberta de números."""

    def regra(self, g, b=None):
        ls = [(g.choice((0, 1, 3)), g.randint(3, 6)), (g.choice((0, 1, 7)), g.randint(5, 12))]
        cs = [{"nome": n, "faixa": [lo, lo + t - 1], "digitos": [{"premio": p, "posicao": 2}, {"premio": p, "posicao": 1}], "ajuste": "somar_ou_subtrair_ate_caber"} for n, p, (lo, t) in zip(("serie", "cupom"), (1, 2), ls)]
        return {"componentes": cs, **({"busca": b} if b else {})}, [(s, c) for s in range(ls[0][0], sum(ls[0])) for c in range(ls[1][0], sum(ls[1]))]

    def test_condicoes_equidade_e_evidencia(self):
        from promoaudit import metodo, regras
        g = random.Random(31)
        for _ in range(120):
            b = {"unidade": g.choice(("numero", "cupom")), "sentido": g.choice(("superior", "inferior")), "circular": g.random() < .6}
            r, todos = self.regra(g, b)
            passo, k = 1 if b["sentido"] == "superior" else -1, len(todos)
            anel = lambda x: todos if b["unidade"] == "numero" else [y for y in todos if y[0] == x[0]]

            def caminho(x):
                a = anel(x)
                i = a.index(x)
                return [a[(i + passo * j) % len(a)] for j in range(len(a)) if b["circular"] or 0 <= i + passo * j < len(a)]
            base, alvo = g.choice(todos), g.choice(todos)
            v = lambda x: {"serie": x[0], "cupom": x[1]}
            f = lambda x: regras.formatar(r, v(x))
            c, cam = mecanismo.condicoes(r, v(base), v(alvo), b), caminho(base)
            self.assertEqual(c["alcanca"], alvo in cam)
            if c["alcanca"]:
                antes = cam[:cam.index(alvo)]
                self.assertEqual(c["examinados_antes"], len(antes))
                self.assertEqual(c["maximo_de_elegiveis_possivel"], len(anel(base)) - len(antes))
                abre = {x for z in c["sem_elegivel"] for x in todos[[f(y) for y in todos].index(z["de"]):[f(y) for y in todos].index(z["ate"]) + 1]}
                self.assertEqual(abre, set(antes))
                resto = [x for x in anel(base) if x not in antes]
                if antes:
                    self.assertEqual((c["divulgado_seria_o_maior"], c["divulgado_seria_o_menor"]), (max(resto) == alvo and max(anel(base)) != alvo, min(resto) == alvo and min(anel(base)) != alvo), (b, base, alvo, anel(base)))
            dist = sorted(g.sample(todos, g.randint(1, k)))
            e = mecanismo.equidade(r, {"numeros": [todos.index(x) for x in dist]}, topo=1)
            q = Counter(next((y for y in caminho(x) if y in dist), None) for x in todos)
            sem = q.pop(None, 0)
            mais = max(q.values())
            self.assertAlmostEqual(e["sem_contemplado"], sem / k)
            self.assertEqual(e["mais_favorecidos"][0], {"numero": f(min(x for x in q if q[x] == mais)), "referencias_que_levam_a_ele": mais, "chance": mais / k})
            if b["unidade"] == "numero":
                bs = [f"{base[0]:06d}", f"{base[1]:06d}"]
                h = metodo.evidencia_minima(r, bs, f(alvo), {"maior": f(max([alvo, *dist])), "menor": f(min([alvo, *dist])), "total": len(set(dist) | {alvo})})
                self.assertTrue(h["coerente"])
                d = next((x for x in h["hipoteses"] if x.get("declarada") or "é a referência" in x["hipotese"]), None)
                if d and alvo in cam and base != alvo and d["estado"] != "em aberto":
                    vale = not set(cam[:cam.index(alvo)]) & (set(dist) | {alvo})
                    self.assertEqual(d["estado"] == "condição satisfeita", vale) if d["estado"] == "condição satisfeita" else self.assertFalse(vale)

    def test_contemplado_e_posicoes(self):
        from promoaudit import busca
        g = random.Random(5)
        for _ in range(200):
            b = {"unidade": g.choice(("numero", "cupom")), "sentido": g.choice(("superior", "inferior")), "circular": g.random() < .5}
            r, todos = self.regra(g, b)
            passo, base = 1 if b["sentido"] == "superior" else -1, g.choice(todos)
            anel = todos if b["unidade"] == "numero" else [y for y in todos if y[0] == base[0]]
            i = anel.index(base)
            cam = [anel[(i + passo * j) % len(anel)] for j in range(len(anel)) if b["circular"] or 0 <= i + passo * j < len(anel)]
            v = lambda x: {"serie": x[0], "cupom": x[1]}
            for x in todos:
                self.assertEqual(busca.posicoes_antes(r, v(base), v(x)), cam.index(x) if x in cam else None)
            dist = g.sample(todos, g.randint(1, min(6, len(todos))))
            quer = next((x for x in cam if x in dist), None)
            self.assertEqual(busca.contemplado(r, v(base), [v(x) for x in dist]), quer and v(quer))
        for u in range(1, 9):
            for q in range(u + 1):
                for n in range(1, u + 1):
                    # o alvo existe; os outros n-1 caem ao acaso nas u-1 posições restantes, e nenhum antes dele
                    from math import comb
                    certo = comb(u - 1 - q, n - 1) / comb(u - 1, n - 1) if q <= u - 1 and n - 1 <= u - 1 - q else 0
                    if q < u:
                        self.assertAlmostEqual(busca.prob_nenhum_antes(u, q, n), certo, msg=(u, q, n))
