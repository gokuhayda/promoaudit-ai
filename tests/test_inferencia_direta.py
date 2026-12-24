"""Inferência conferida pela definição, sem depender das respostas guardadas."""
import itertools
import random
import unittest
from fractions import Fraction
from math import log2

from promoaudit import inferencia as I, regras

D = lambda *x: [{"premio": a, "posicao": b} for a, b in x]
UM = lambda faixa, digitos, aj="nenhum": {"componentes": [{"nome": "cupom", "faixa": faixa, "digitos": digitos, "ajuste": aj}]}


def sorteio(g, n, zeros=False):
    """n chances em fração exata que somam 1."""
    v = [g.randint(0 if zeros else 1, 9) for _ in range(n)]
    v[0] += not sum(v)
    return [Fraction(x, sum(v)) for x in v]


def bits(ps):
    return sum(float(p) * log2(1 / p) for p in ps if p)


class Ganho(unittest.TestCase):
    def caso(self, g, zeros):
        hs, os = ["a", "b", "c"][:g.randint(2, 3)], ["s", "n", "t"][:g.randint(2, 3)]
        pr, ev = dict(zip(hs, sorteio(g, len(hs)))), {}
        for d in ("ata", "lista", "nota")[:g.randint(1, 3)]:
            col = {h: sorteio(g, len(os), zeros) for h in hs}
            ev[d] = {"custo": g.choice([1, 2, .5]), "resultados": {o: {h: col[h][i] for h in hs} for i, o in enumerate(os)}}
        return hs, pr, ev

    def test_igual_a_definicao(self):
        """Ganho = incerteza de agora menos a que se espera depois, na tabela conjunta em fração exata."""
        def por_custo(pr, e):
            junta = {o: {h: pr[h] * v[h] for h in pr} for o, v in e["resultados"].items()}
            depois = sum(float(sum(l.values())) * bits([x / sum(l.values()) for x in l.values()]) for l in junta.values() if sum(l.values()))
            return bits(pr.values()) - depois, junta
        g, trocas = random.Random(21), 0
        for i in range(250):
            hs, pr, ev = self.caso(g, i % 2)
            r = I.ganho(pr, ev)
            self.assertAlmostEqual(r["incerteza_atual_bits"], bits(pr.values()))
            for x in r["ordem_de_pedido"]:
                e = ev[x["documento"]]
                certo, junta = por_custo(pr, e)
                self.assertAlmostEqual(x["ganho_bits"], certo)
                self.assertGreaterEqual(x["ganho_bits"], 0)
                self.assertEqual((x["custo"], x["nao_ajuda"]), (e["custo"], x["ganho_bits"] < 1e-9))
                self.assertAlmostEqual(x["ganho_por_custo"], certo / e["custo"])
                for y in x["resultados"]:
                    l = junta[y["resultado"]]
                    self.assertAlmostEqual(y["chance"], float(sum(l.values())))
                    self.assertEqual(set(y["depois"]), set(hs) if sum(l.values()) else set())
                    for h, v in y["depois"].items():
                        self.assertAlmostEqual(v, float(l[h] / sum(l.values())))
            ordem = [x["ganho_por_custo"] for x in r["ordem_de_pedido"]]
            self.assertEqual(ordem, sorted(ordem, reverse=True))
            # Favorecer cada hipótese com 60% e dividir o resto.
            muda = []
            for h in hs:
                q = {k: Fraction(6, 10) if k == h else Fraction(4, 10) / (len(hs) - 1) for k in hs}
                notas = {d: por_custo(q, e)[0] / e["custo"] for d, e in ev.items()}
                m = max(notas, key=notas.get)
                if len(notas) > 1 and sorted(notas.values())[-1] - sorted(notas.values())[-2] < 1e-9:
                    break
                if m != r["ordem_de_pedido"][0]["documento"]:
                    muda.append({"se_favorecer": h, "primeiro": m})
            else:
                trocas += bool(muda)
                self.assertEqual(r["sensibilidade"], {"primeiro_estavel": not muda, **({"muda_se": muda} if muda else {})})
        self.assertGreater(trocas, 5)

    def test_empate_vai_por_nome_e_custo_padrao_e_um(self):
        e = {"resultados": {"s": {"x": .9, "y": .1}, "n": {"x": .1, "y": .9}}}
        r = I.ganho({"x": .5, "y": .5}, {"b": e, "a": e})
        self.assertEqual([(x["documento"], x["custo"]) for x in r["ordem_de_pedido"]], [("a", 1), ("b", 1)])
        self.assertEqual(r["sensibilidade"], {"primeiro_estavel": True})
        # Sem "custo", vale 1 também na conta de sensibilidade: o documento com metade do ganho e custo declarado 1 não pode passar à frente.
        fraco = {"custo": 1, "resultados": {"s": {"x": .8, "y": .2}, "n": {"x": .2, "y": .8}}}
        self.assertEqual(I.ganho({"x": .5, "y": .5}, {"forte": e, "fraco": fraco})["sensibilidade"], {"primeiro_estavel": True})

    def test_bordas_das_prioris(self):
        certo = {"s": {"x": 1, "y": 0}, "n": {"x": 0, "y": 1}}
        self.assertEqual(I.ganho({"x": 1, "y": 0}, {"a": {"resultados": certo}})["incerteza_atual_bits"], 0)
        for pr in ({"x": 1}, {"x": .5, "y": .4}, {"x": 1.5, "y": -.5}, {"x": .6, "y": .6}, {}):
            with self.assertRaises(I.ErroInferencia, msg=pr):
                I.ganho(pr, {"a": {"resultados": certo}})
        for res in ({"s": {"x": 1.5, "y": 0}, "n": {"x": -.5, "y": 1}}, {"s": {"x": 1}, "n": {"x": 0}}, {"s": {"x": 1, "y": 1}}, {}):
            with self.assertRaises(I.ErroInferencia, msg=res):
                I.ganho({"x": .5, "y": .5}, {"a": {"resultados": res}})
        with self.assertRaises(I.ErroInferencia):
            I.ganho({"x": .5, "y": .5}, {"a": {"custo": -1, "resultados": certo}})
        self.assertEqual(I.ganho({"x": .5, "y": .5}, {"a": {"custo": .25, "resultados": certo}})["ordem_de_pedido"][0]["ganho_por_custo"], 4)


class Rivais(unittest.TestCase):
    def test_igual_a_definicao(self):
        g, vistos = random.Random(22), {"robusta": set(), "chave": 0, "sem": 0}
        for i in range(400):
            hs = ["a", "b", "c"][:g.randint(2, 3)]
            ev = {}
            for n in range(g.randint(1, 4)):
                v = {h: Fraction(g.randint(0 if i % 3 == 0 else 1, 10), 10) for h in hs}
                if any(v.values()):
                    ev[f"e{n}"] = v
            if not ev:
                continue
            suas = dict(zip(hs, sorteio(g, len(hs)))) if i % 2 else None
            r = I.rivais(hs, ev, suas)

            def depois(q, sem=None):
                w = {h: q[h] for h in hs}
                for n, v in ev.items():
                    if n != sem:
                        w = {h: w[h] * v[h] for h in hs}
                return {h: x / sum(w.values()) for h, x in w.items()} if any(w.values()) else None
            iguais = {h: Fraction(1, len(hs)) for h in hs}
            qs = {"iguais": iguais, **({"suas": suas} if suas else {}), **{f"favorece {h}": {k: Fraction(7, 10) if k == h else Fraction(3, 10) / (len(hs) - 1) for k in hs} for h in hs}}
            self.assertEqual(set(r["depois_da_evidencia"]), set(qs))
            primeiros, empate = set(), False
            for n, q in qs.items():
                p, x = depois(q), r["depois_da_evidencia"][n]
                self.assertEqual(p is None, x is None)
                if p:
                    for h in hs:
                        self.assertAlmostEqual(x[h], float(p[h]))
                    topo = [h for h in hs if p[h] == max(p.values())]
                    empate |= len(topo) > 1
                    primeiros.add(topo[0])
            graus = {n: {h: "contradiz" if v[h] == 0 else "inconsistente" if v[h] / max(v.values()) < Fraction(1, 5) else "fraca" if v[h] / max(v.values()) < Fraction(1, 2) else "consistente" for h in hs} for n, v in ev.items()}
            for l in r["matriz"]:
                v = ev[l["evidencia"]]
                self.assertEqual(l["compatibilidade"], graus[l["evidencia"]])
                self.assertEqual(l["chances"], {h: float(v[h]) for h in hs})
                self.assertEqual(l["diagnostica"], min(v.values()) / max(v.values()) < Fraction(1, 2))
                if min(v.values()):
                    self.assertAlmostEqual(l["separa"], float(max(v.values()) / min(v.values())))
                else:
                    self.assertIsNone(l["separa"])
            inc = {h: sum(x[h] in ("inconsistente", "contradiz") for x in graus.values()) for h in hs}
            self.assertEqual(r["inconsistencias"], inc)
            self.assertEqual(r["menos_contrariada"], sorted(h for h in hs if inc[h] == min(inc.values())))
            self.assertEqual(r["nao_separa_nada"], [l["evidencia"] for l in r["matriz"] if not l["diagnostica"]])
            if empate:
                continue
            base = depois(iguais)
            self.assertEqual(r["robusta"], bool(base) and len(primeiros) == 1)
            vistos["robusta"].add(r["robusta"])
            if base is None:
                vistos["sem"] += 1
                self.assertEqual(r["depende_de"], [])
                self.assertIn("nenhuma hipótese explica", r["leitura"])
                continue
            self.assertIn("fica à frente" if len(primeiros) == 1 else "depende do que se supõe", r["leitura"])
            chave, limpo = [], True
            for n in ev:
                p = depois(iguais, n)
                topo = [h for h in hs if p[h] == max(p.values())]
                limpo &= len(topo) == 1
                if topo[0] != max(base, key=base.get):
                    chave.append(n)
            if limpo:
                vistos["chave"] += bool(chave)
                self.assertEqual(r["depende_de"], chave)
        self.assertEqual(vistos["robusta"], {True, False})
        self.assertGreater(min(vistos["chave"], vistos["sem"]), 3)

    def test_bordas_dos_graus(self):
        """20% e 50% da maior chance já não são 'inconsistente' nem 'fraca'."""
        r = I.rivais(["a", "b"], {"vinte": {"a": 1, "b": .2}, "metade": {"a": 1, "b": .5}, "zero": {"a": 1, "b": 0}})
        self.assertEqual([l["compatibilidade"]["b"] for l in r["matriz"]], ["fraca", "consistente", "contradiz"])
        self.assertEqual([l["diagnostica"] for l in r["matriz"]], [True, False, True])

    def test_recusas(self):
        ev = {"p": {"a": .5, "b": 1}}
        for hs, e, pr in ((["a", "b", "a"], ev, None), (["a", "b"], {"p": {"a": 1}}, None), (["a", "b"], {"p": {"a": -.1, "b": 1}}, None), (["a", "b"], {"p": {"a": 0, "b": 0}}, None), (["a", "b"], ev, {"a": .5, "c": .5}), (["a", "b"], ev, {"a": .5, "b": .6})):
            with self.assertRaises(I.ErroInferencia, msg=(hs, e, pr)):
                I.rivais(hs, e, pr)
        self.assertEqual(I.rivais([1, 2], {"p": {"1": 1, "2": 0}})["menos_contrariada"], ["1"])


class Limites(unittest.TestCase):
    def test_media_igual_a_todas_as_possibilidades(self):
        g = random.Random(23)
        for _ in range(200):
            lo, hi = g.randint(-3, 2), g.randint(2, 6)
            vs, f = [g.randint(lo, hi) for _ in range(g.randint(0, 4))], g.randint(0, 3)
            if not vs and not f:
                continue
            ms = [Fraction(sum(vs) + sum(x), len(vs) + f) for x in itertools.product(range(lo, hi + 1), repeat=f)]
            r = I.limites_media(vs, f, lo, hi)
            self.assertAlmostEqual(r["de"], float(min(ms)))
            self.assertAlmostEqual(r["ate"], float(max(ms)))
            self.assertAlmostEqual(r["largura"], float(max(ms) - min(ms)))
            if vs:
                self.assertAlmostEqual(r["observada"], sum(vs) / len(vs))
            else:
                self.assertIsNone(r["observada"])
        self.assertEqual(I.limites_media([], 1, 2, 2)["de"], 2)
        self.assertEqual(I.limites_media([0, 1], 0, 0, 1)["largura"], 0)
        for x in (([], 0, 0, 1), ([1], -1, 0, 1), ([1], 1, 1, 0), ([-1], 1, 0, 1), ([2], 1, 0, 1)):
            with self.assertRaises(I.ErroInferencia, msg=x):
                I.limites_media(*x)

    def test_da_chance_o_que_devolve(self):
        r = I.limites_da_chance(100, [10, 20, 20], 5, 40)
        self.assertEqual((r["universo"], r["seus_numeros"], r["se_todos_iguais"]), (100, 2, [2 / 40, 2 / 5]))
        self.assertEqual((r["minima"], r["maxima"]), (r["minima_exata"][0] / 100, r["maxima_exata"][0] / 100))
        self.assertEqual((r["minima_exata"], r["maxima_exata"]), ([2, 100], [97, 100]))
        self.assertEqual(I.limites_da_chance(10, [9], 1, 10)["maxima_exata"], [10, 10])
        self.assertEqual(I.limites_da_chance(10, [0], 1, 1)["minima"], 1)
        for x, k in (((10, [-1], 1, 2), {}), ((10, [1], 0, 2), {}), ((10, [1], 1, 2, "alternado"), {}), ((10, [1], 1, 2), {"circular": False})):
            with self.assertRaises(I.ErroInferencia, msg=(x, k)):
                I.limites_da_chance(*x, **k)


class RegraProvavel(unittest.TestCase):
    def leituras(self, declarada, premios, tam):
        """As leituras que a documentação promete, montadas aqui de novo."""
        k = len(declarada)
        s = {tuple(declarada)}
        if k <= premios:
            for q in range(1, tam + 1):
                for i in range(premios):
                    t = tuple(((i + j) % premios + 1, q) for j in range(k))
                    s |= {t, t[::-1]}
        for p in range(1, premios + 1):
            for q in range(1, tam + 1):
                t = tuple((p, q + j) for j in range(k))
                if q + k - 1 <= tam:
                    s |= {t, t[::-1]}
        if k <= 3:
            s |= set(itertools.product(itertools.product(range(1, premios + 1), range(1, tam + 1)), repeat=k))
        return s

    def ler(self, ds, faixa, aj, bs):
        v, (lo, hi) = int("".join(bs[p - 1][len(bs[p - 1]) - q] for p, q in ds)), faixa
        while aj != "nenhum" and v > hi:
            v -= hi - lo + 1
        while aj.startswith("somar") and v < lo:
            v += hi - lo + 1
        return v if lo <= v <= hi else None

    def test_igual_a_busca_completa(self):
        g, quantas = random.Random(24), []
        for i in range(40):
            k, premios, tam = g.choice([1, 2, 2, 4, 5]), g.choice([2, 3, 5]), g.choice([5, 6])
            faixa = g.choice([[0, 10 ** k - 1], [1, max(1, 10 ** k // 2)]])
            ds = [(g.randint(1, premios), g.randint(1, tam)) for _ in range(k)]
            aj = g.choice(regras.AJUSTES)
            regra = UM(faixa, D(*ds), aj)
            regra["componentes"][0]["largura"] = k
            cs = []
            while len(cs) < g.randint(1, 3):
                bs = [f"{g.randrange(10 ** tam):0{tam}d}" for _ in range(premios)]
                v = self.ler(ds, faixa, aj, bs) if i % 4 else g.randint(*faixa)
                if v is not None:
                    cs.append({"bilhetes": bs, "publicado": f"{v:0{k}d}"})
            todas = self.leituras(ds, premios, tam)
            acham = {(x, a) for x in todas for a in regras.AJUSTES if all(self.ler(x, faixa, a, c["bilhetes"]) == int(c["publicado"]) for c in cs)}
            r = I.regra_provavel(regra, cs, limite=10 ** 6)
            self.assertEqual(r["testadas"], len(todas) * len(regras.AJUSTES))
            if not acham:
                self.assertEqual((r["compativeis"], r["sem_leitura"]), ([], ["cupom"]))
                quantas.append(0)
                continue
            quantas.append(len({x for x, _ in acham}))
            self.assertEqual(r["quantas_compativeis"], quantas[-1])
            texto = lambda x, a: (tuple(f"{p}º prêmio, {q}º algarismo a partir da direita" for p, q in x), a)
            self.assertEqual({(tuple(x["digitos"]), x["ajuste"]) for x in r["compativeis"][0]}, {texto(*x) for x in acham})
            self.assertEqual([(tuple(x["digitos"]), x["ajuste"]) for x in r["compativeis"][0] if x["e_a_declarada"]], [texto(tuple(ds), aj)] if (tuple(ds), aj) in acham else [])
            self.assertEqual(r["a_declarada_reproduz"], (tuple(ds), aj) in acham)
            self.assertAlmostEqual(r["coincidencias_esperadas_por_acaso"], min(1, len(todas) / (faixa[1] - faixa[0] + 1) ** len(cs)))
            self.assertIn("várias leituras" if quantas[-1] > 1 else "uma só leitura", r["leitura"])
            self.assertIn("três ou mais" if len(cs) < 3 else "Confirme no texto", r["leitura"])
            self.assertLessEqual(len(I.regra_provavel(regra, cs, limite=2)["compativeis"][0]), 2)
        self.assertTrue(0 in quantas and 1 in quantas and max(quantas) > 1, quantas)

    def test_dois_componentes(self):
        regra = {"componentes": [{"nome": "serie", "faixa": [0, 9], "digitos": D((1, 1))}, {"nome": "ordem", "faixa": [0, 99999], "digitos": D((1, 1), (2, 1), (3, 1), (4, 1), (5, 1))}]}
        cs = [{"bilhetes": ["012345", "067891", "023456", "078912", "034567"], "publicado": "551627"}]
        r = I.regra_provavel(regra, cs)
        self.assertEqual(r["quantas_compativeis"], len({tuple(x["digitos"]) for x in r["compativeis"][0]}) * len({tuple(x["digitos"]) for x in r["compativeis"][1]}))
        self.assertTrue(r["a_declarada_reproduz"])
        cs[0]["publicado"] = "599999"
        self.assertEqual(I.regra_provavel(regra, cs)["sem_leitura"], ["ordem"])
        for x in ([], None):
            with self.assertRaises(I.ErroInferencia):
                I.regra_provavel(regra, x)

    def test_guarda_ate_cinquenta(self):
        r = I.regra_provavel(UM([0, 9], D((1, 1))) | {}, [{"bilhetes": ["777777"] * 5, "publicado": "7"}])
        self.assertEqual((r["quantas_compativeis"], len(r["compativeis"][0])), (30, 50))


if __name__ == "__main__":
    unittest.main()
