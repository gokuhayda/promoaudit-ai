"""Loteria Federal, inferência e laboratório, contra força bruta e valores conferidos fora daqui. Promoções inventadas."""
import itertools
import random
import tempfile
import unittest
from collections import Counter
from fractions import Fraction
from math import comb, prod
from pathlib import Path

from promoaudit import federal as F, inferencia as I, laboratorio as B, regras
from promoaudit.comandos import Contexto, executar

D = lambda *x: [{"premio": a, "posicao": b} for a, b in x]
REGRA = {"componentes": [{"nome": "cupom", "faixa": [0, 99999], "digitos": D((1, 1), (2, 1), (3, 1), (4, 1), (5, 1))}]}
UM = lambda faixa, digitos, aj="nenhum": {"componentes": [{"nome": "cupom", "faixa": faixa, "digitos": digitos, "ajuste": aj}]}


def bruta(regra, n):
    """Todos os bilhetes possíveis dos prêmios usados, um a um."""
    ps = sorted({d["premio"] for c in regra["componentes"] for d in c["digitos"]})
    r = Counter()
    for bs in itertools.product(range(1, n + 1), repeat=len(ps)):
        t = dict(zip(ps, (f"{b:06d}" for b in bs)))
        r[regras.apurar(regra, [t.get(i, "000001") for i in range(1, 6)])["numero"]] += 1
    return r


class Federal(unittest.TestCase):
    def test_distribuicao_igual_a_forca_bruta(self):
        g = random.Random(5)
        for _ in range(40):
            k, n = g.choice([1, 2, 3]), g.choice([37, 60, 97, 120])
            hi = g.choice([10 ** k - 1, g.randint(3, 10 ** k - 1)])
            r = UM([0, hi], D(*[(g.randint(1, 2), g.randint(1, 3)) for _ in range(k)]), "subtrair_ate_caber")
            real, (r0, tot) = bruta(r, n), F.chance(r, n, {"cupom": 0})
            self.assertEqual(sum(real.values()) * tot, tot * n ** len({d["premio"] for d in r["componentes"][0]["digitos"]}))
            s = F.emissao(r, n)["com_a_emissao"]
            self.assertEqual(s["nunca_saem"], hi + 1 - len(real))
            self.assertEqual(Fraction(s["maior_sobre_menor_exato"]), Fraction(max(real.values()), min(real.values())))
            for v in g.sample(range(hi + 1), min(8, hi + 1)):
                w, t = F.chance(r, n, {"cupom": v})
                self.assertEqual(Fraction(w, t), Fraction(real[regras.formatar(r, {"cupom": v})], sum(real.values())))

    def test_todas_as_medidas_pela_definicao(self):
        """Refaz cada campo a partir de todos os bilhetes, com faixa que não começa em zero, ajuste nos dois sentidos e extração sem resultado."""
        g, vistos = random.Random(17), Counter()
        for _ in range(30):
            lo, n = g.choice((0, 1, 4)), g.choice((23, 50, 87, 100))
            hi = lo + g.randint(2, 40)
            aj = g.choice(("nenhum", "subtrair_ate_caber", "somar_ou_subtrair_ate_caber"))
            cs = [{"nome": "serie", "faixa": [lo, hi], "ajuste": aj, "digitos": D((1, 2), (1, 1))}] + ([{"nome": "cupom", "faixa": [0, 9], "digitos": D((g.randint(1, 2), 1))}] if g.random() < .6 else [])
            r, q, sem = {"componentes": cs}, Counter(), 0
            dois = any(d["premio"] == 2 for c in cs for d in c["digitos"])
            for a in range(1, n + 1):
                for b in range(1, n + 1) if dois else (1,):
                    try:
                        q[regras.apurar(r, [f"{a:06d}", f"{b:06d}"])["numero"]] += 1
                    except regras.ErroRegra:
                        sem += 1
            if not q:
                continue
            x, u = F.emissao(r, n), regras.tamanho_universo(r)
            s, tot, dentro = x["com_a_emissao"], n ** (1 + dois), sum(q.values())
            pesos = Counter(q.values()) + Counter({0: u - len(q)})
            self.assertEqual((s["universo"], s["nunca_saem"]), (u, u - len(q)))
            for k, v in (("parte_que_nunca_sai", (u - len(q)) / u), ("maior_sobre_menor", max(q.values()) / min(q.values())), ("distancia_da_uniforme", sum(c * abs(w / dentro - 1 / u) for w, c in pesos.items()) / 2),
                         ("chance_maior", max(q.values()) / tot), ("chance_menor", min(q.values()) / tot), ("chance_se_uniforme", 1 / u), ("extracoes_sem_resultado", sem / tot)):
                self.assertAlmostEqual(s[k], v, msg=(k, r, n))
            self.assertEqual([(round(f["chance"] * tot), f["numeros"]) for f in s["faixas_de_chance"]], sorted(pesos.items(), reverse=True)[:12])
            self.assertEqual(len(s["exemplos_que_nunca_saem"]) > 0, u > len(q))
            for e in s["exemplos_que_nunca_saem"]:
                if len(cs) == 1:
                    self.assertEqual(q[e.split()[-1]], 0)
                    self.assertTrue(lo <= int(e.split()[-1]) <= hi)
            vistos.update(sem=sem > 0, nunca=u > len(q), dois=dois, muda=x["a_emissao_muda_a_conta"], igual=not x["a_emissao_muda_a_conta"])
        self.assertTrue(all(vistos[k] for k in ("sem", "nunca", "dois", "muda", "igual")), vistos)

    def test_limites_de_bilhetes(self):
        r = UM([0, 9], D((1, 1)))
        self.assertEqual(F.chance(r, 1, {"cupom": 1}), (1, 1))
        self.assertEqual(F.chance(r, 100000, {"cupom": 1}), (10000, 100000))

    def test_faixa_que_nao_comeca_em_zero_e_componentes_ligados(self):
        r = {"componentes": [{"nome": "serie", "faixa": [3, 9], "digitos": D((1, 2)), "ajuste": "somar_ou_subtrair_ate_caber"}, {"nome": "cupom", "faixa": [0, 9], "digitos": D((1, 1))}]}
        real = bruta(r, 83)
        for a, b in itertools.product(range(3, 10), range(10)):
            w, t = F.chance(r, 83, {"serie": a, "cupom": b})
            self.assertEqual(Fraction(w, t), Fraction(real[regras.formatar(r, {"serie": a, "cupom": b})], 83), (a, b))

    def test_emissao_com_final_de_cada_bilhete_e_uniforme(self):
        s = F.emissao(REGRA, 90000)
        self.assertEqual((s["com_a_emissao"]["nunca_saem"], s["com_a_emissao"]["distancia_da_uniforme"], s["a_emissao_muda_a_conta"]), (0, 0, False))

    def test_cinco_algarismos_do_mesmo_bilhete_tem_numero_que_nunca_sai(self):
        r = UM([0, 99999], D(*[(1, p) for p in (5, 4, 3, 2, 1)]))
        s = F.emissao(r, 84000)["com_a_emissao"]
        self.assertEqual((s["nunca_saem"], s["maior_sobre_menor"]), (16000, 1))
        self.assertEqual(F.chance(r, 84000, {"cupom": 84001})[0], 0)
        self.assertEqual(F.chance(r, 84000, {"cupom": 84000}), (1, 84000))
        self.assertTrue(all(int(x.split()[-1]) == 0 or int(x.split()[-1]) > 84000 for x in s["exemplos_que_nunca_saem"]))

    def test_vies_do_resto(self):
        s = F.emissao(UM([0, 29], D((1, 2), (1, 1)), "subtrair_ate_caber"), 100000)["com_a_emissao"]
        self.assertEqual((s["maior_sobre_menor_exato"], round(s["distancia_da_uniforme"], 10)), ("4/3", round(10 * (4 / 100 - 1 / 30), 10)))

    def test_emissoes_diferentes_por_premio(self):
        r = UM([0, 99], D((1, 1), (2, 1)))
        self.assertEqual(F.chance(r, {1: 5, 2: 7}, {"cupom": 57}), (1, 35))
        self.assertEqual(F.chance(r, {"1": 5, "2": 7}, {"cupom": 67})[0], 0)

    def test_recusas(self):
        for n in (0, 100001, "x", None, "90000", ["90000"], [90000, "x"], True, 1.5):
            with self.assertRaises(F.ErroFederal):
                F.distribuicao(REGRA, n)
        with self.assertRaises(F.ErroFederal):
            F.distribuicao(UM([0, 9], D((1, 6))), 90000)

    def test_dia(self):
        self.assertTrue(F.dia("2026-07-18")["dia_de_costume"])
        self.assertFalse(F.dia("2026-07-19")["dias_de_costume"] == F.dia("2026-07-18")["dias_de_costume"])
        self.assertTrue(F.dia("2026-07-19")["dia_de_costume"])
        x = F.dia("2026-07-25")
        self.assertFalse(x["dia_de_costume"])
        self.assertIn("aditamento", x["o_que_fazer"])
        x = F.dia("2026-12-19")
        self.assertEqual((x["excecao_conhecida"]["extracao"], x["o_que_fazer"]), ("6127", None))
        x = F.dia("2026-12-23")
        self.assertEqual((x["emissao_provavel"]["tipo"], x["emissao_provavel"]["bilhetes"]), ("natal", 85000))
        self.assertEqual(F.dia("2026-08-05")["emissao_provavel"]["bilhetes"], 92000)
        outros = lambda d: {e["tipo"] for e in F.dia(d)["tambem_pode_ser"]}
        self.assertEqual([outros(d) for d in ("2026-08-05", "2026-08-09", "2026-12-06", "2026-12-02", "2026-12-23", "2026-08-06")], [set(), {"enricou"}, {"enricou", "natal"}, {"natal"}, set(), set()])
        self.assertIsNone(F.dia("2026-08-06")["emissao_provavel"])
        self.assertIsNone(F.dia("2020-08-05")["emissao_provavel"])  # antes do que foi conferido, não se supõe

    def test_dados_tem_fonte_e_data(self):
        d = F.dados()
        for x in [*d["emissoes"], *d["calendario"], *d["excecoes"], d["regra_do_sorteio"]]:
            self.assertTrue(x["fonte"].startswith("https://"), x)
        self.assertRegex(d["conferido_em"], r"^20\d\d-\d\d-\d\d$")


class Inferencia(unittest.TestCase):
    def test_informacao_esperada(self):
        e = {"ata": {"custo": 2, "resultados": {"a": {"x": 1, "y": 0}, "b": {"x": 0, "y": 1}}}, "nada": {"resultados": {"a": {"x": .5, "y": .5}, "b": {"x": .5, "y": .5}}}, "meio": {"custo": 1, "resultados": {"a": {"x": .9, "y": .1}, "b": {"x": .1, "y": .9}}}}
        r = I.ganho({"x": .5, "y": .5}, e)
        g = {x["documento"]: x for x in r["ordem_de_pedido"]}
        self.assertAlmostEqual(g["ata"]["ganho_bits"], 1)
        self.assertAlmostEqual(g["meio"]["ganho_bits"], 0.5310044064107188)
        self.assertEqual((g["nada"]["ganho_bits"], g["nada"]["nao_ajuda"]), (0, True))
        self.assertEqual([x["documento"] for x in r["ordem_de_pedido"]], ["meio", "ata", "nada"])
        self.assertEqual(g["ata"]["resultados"][0]["depois"], {"x": 1, "y": 0})

    def test_informacao_recusa_conta_que_nao_fecha(self):
        for e in ({"a": {"resultados": {"s": {"x": 1, "y": 1}}}}, {"a": {"resultados": {"s": {"x": .5, "y": .5}, "n": {"x": .4, "y": .5}}}}, {"a": {"custo": 0, "resultados": {"s": {"x": .5, "y": .5}, "n": {"x": .5, "y": .5}}}}):
            with self.assertRaises(I.ErroInferencia):
                I.ganho({"x": .5, "y": .5}, e)

    def test_rivais(self):
        r = I.rivais(["normal", "erro"], {"diferenca": {"normal": .3, "erro": .9}, "ata": {"normal": .8, "erro": .1}, "clima": {"normal": .5, "erro": .5}})
        self.assertAlmostEqual(r["depois_da_evidencia"]["iguais"]["normal"], .24 / .33)
        self.assertEqual((r["nao_separa_nada"], r["depende_de"], r["inconsistencias"]), (["clima"], ["ata"], {"normal": 0, "erro": 1}))
        self.assertTrue(r["matriz"][0]["compatibilidade"]["normal"] == "fraca" and r["robusta"] == (len({max(v, key=v.get) for v in r["depois_da_evidencia"].values()}) == 1))
        z = I.rivais(["a", "b"], {"p": {"a": 0, "b": 1}, "q": {"a": 1, "b": 0}})
        self.assertIn("nenhuma hipótese", z["leitura"])
        self.assertFalse(z["robusta"])
        for h, e in ((["a"], {"p": {"a": 1}}), (["a", "a"], {"p": {"a": 1}}), (["a", "b"], {}), (["a", "b"], {"p": {"a": 2, "b": 1}}), (["a", "b"], {"p": {"a": 0, "b": 0}})):
            with self.assertRaises(I.ErroInferencia):
                I.rivais(h, e)

    def test_limites_da_media(self):
        r = I.limites_media([1, 0, 1], 2, 0, 1)
        self.assertEqual((r["de"], r["ate"]), (2 / 5, 4 / 5))
        with self.assertRaises(I.ErroInferencia):
            I.limites_media([2], 1, 0, 1)

    def test_limites_da_chance_igual_a_forca_bruta(self):
        g = random.Random(3)
        for _ in range(60):
            u = g.randint(3, 9)
            meus = sorted(g.sample(range(u), g.randint(1, min(3, u - 1))))
            a = g.randint(len(meus), u)
            b, s = g.randint(a, u), g.choice(["superior", "inferior"])
            vs, resto = [], [x for x in range(u) if x not in meus]
            for n in range(a, b + 1):
                for o in itertools.combinations(resto, n - len(meus)):
                    d, passo = set(meus) | set(o), 1 if s == "superior" else -1
                    vs.append(sum(next(x for i in range(u) if (x := (r + passo * i) % u) in d) in meus for r in range(u)))
            r = I.limites_da_chance(u, meus, a, b, s)
            self.assertEqual((r["minima_exata"][0], r["maxima_exata"][0]), (min(vs), max(vs)), (u, meus, a, b, s))
        for x in ((10, [], 1, 2), (10, [10], 1, 2), (10, [1, 2], 1, 2), (10, [1], 5, 4), (10, [1], 1, 11)):
            with self.assertRaises(I.ErroInferencia):
                I.limites_da_chance(*x)

    def test_ajuste_igual_a_definicao(self):
        """Somar ou subtrair a quantidade da faixa, um passo por vez, até caber."""
        for lo, hi in ((0, 9), (20, 29), (20, 49), (50, 56), (90, 99), (97, 99), (1, 3)):
            n = hi - lo + 1
            for v in range(100):
                for aj in ("nenhum", "subtrair_ate_caber", "somar_ou_subtrair_ate_caber"):
                    x = v
                    while aj != "nenhum" and x > hi:
                        x -= n
                    while aj.startswith("somar") and x < lo:
                        x += n
                    c = {"faixa": [lo, hi], "ajuste": aj, "digitos": D((1, 2), (1, 1))}
                    self.assertEqual(I._valor(c, [f"0000{v:02d}"]), x if lo <= x <= hi else None, (lo, hi, v, aj))

    def test_chance_de_ninguem_na_faixa_igual_a_fracao_exata(self):
        """Achado no macOS: a conta antiga diferia na nona casa de um sistema para outro."""
        from promoaudit import busca, estatistica
        g = random.Random(12)
        for u, q, n in [(g.randint(3, 60), g.randint(0, 30), g.randint(1, 30)) for _ in range(300)] + [(100000, 70, 5000), (7_000_000, 300, 40_000), (7_000_000, 1, 6_999_999), (10 ** 8, 3000, 3000)]:
            if n <= u - 1 and q <= u - 1:
                certo = float(Fraction(comb(u - 1 - q, n - 1), comb(u - 1, n - 1))) if n < 50_000 else 0.0 if n - 1 > u - 1 - q else None
                if certo is not None:
                    self.assertAlmostEqual(busca.prob_nenhum_antes(u, q, n), certo, delta=1e-13, msg=(u, q, n))
                if n < 50_000 and q + n <= u:
                    self.assertAlmostEqual(estatistica.espacamento(u, n, q), float(Fraction(comb(u - q, n), comb(u, n))), delta=1e-13)
        self.assertEqual(busca.nenhum_na_faixa(10 ** 7, 10 ** 6, 10 ** 6), 0.0)

    def test_chance_de_cada_um_contada_passo_a_passo(self):
        from promoaudit import estatistica
        g = random.Random(8)
        for _ in range(60):
            u = g.randint(3, 14)
            xs = g.sample(range(u), g.randint(1, u))
            for s, passos in (("superior", (1,)), ("inferior", (-1,)), ("alternado", (-1, 1))):
                q = Counter()
                for r in range(u):
                    q[next((r + p * k) % u for k in range(u) for p in passos if (r + p * k) % u in xs)] += 1
                e = estatistica.chance_do_contemplado(u, xs, s, circular=True)
                if s != "alternado":
                    self.assertAlmostEqual(e["menor"], min(q[x] for x in xs) / u)
                    self.assertAlmostEqual(e["maior"]["chance"], max(q.values()) / u)
                    self.assertAlmostEqual(e["razao_maior_menor"], max(q.values()) / min(q[x] for x in xs))
                self.assertAlmostEqual(e["chance_media"], 1 / len(xs))

    def test_regra_provavel(self):
        g, certa = random.Random(9), UM([0, 99999], D((5, 1), (4, 1), (3, 1), (2, 1), (1, 1)))
        cs = []
        for _ in range(3):
            bs = [f"{g.randint(1, 90000):06d}" for _ in range(5)]
            cs.append({"bilhetes": bs, "publicado": regras.apurar(certa, bs)["numero"]})
        r = I.regra_provavel(REGRA, cs)
        self.assertFalse(r["a_declarada_reproduz"])
        self.assertEqual(r["quantas_compativeis"], 1)
        self.assertIn("5º prêmio", r["compativeis"][0][0]["digitos"][0])
        self.assertTrue(I.regra_provavel(certa, cs)["a_declarada_reproduz"])
        self.assertEqual(I.regra_provavel(REGRA, [{**cs[0], "publicado": "99999"}])["compativeis"], [])


class Laboratorio(unittest.TestCase):
    """Valores de referência calculados com SciPy 1.x e conferidos à mão onde dá."""

    def test_valores_conhecidos(self):
        self.assertAlmostEqual(B.binomial(8, 10, .5)["p"], 0.109375)
        self.assertAlmostEqual(B.binomial(8, 10, .5, "maior")["p"], 56 / 1024)
        self.assertAlmostEqual(B.binomial(2, 10, .5, "menor")["p"], 56 / 1024)
        self.assertEqual((B.binomial(3, 3, 1)["p"], B.binomial(0, 3, 0)["p"]), (1, 1))
        self.assertAlmostEqual(B.fisher(8, 2, 1, 5)["p"], 0.03496503496503495)
        self.assertEqual(B.mcnemar(0, 2)["p"], .5)  # o resultado do benchmark V1
        self.assertEqual((B.mcnemar(0, 0)["p"], B.mcnemar(3, 3)["p"], B.mcnemar(0, 6)["p"]), (1, 1, 2 / 64))
        self.assertAlmostEqual(B.permutacao([1, 2, 3], [4, 5, 6])["p"], 2 / 20)

    def test_fisher_igual_a_soma_direta(self):
        g = random.Random(1)
        for _ in range(60):
            a, b, c, d = (g.randint(0, 9) for _ in range(4))
            if a + b and c + d:
                m, n, k = a + b, c + d, a + c
                ws = [comb(m, x) * comb(n, k - x) for x in range(k + 1)]
                self.assertAlmostEqual(B.fisher(a, b, c, d)["p"], sum(w for w in ws if w <= ws[a]) / comb(m + n, k))

    def test_tamanho_pareado_e_o_menor_que_basta(self):
        r = B.tamanho_pareado(.2, .05)
        self.assertEqual(r["n"], 92)
        self.assertGreaterEqual(r["poder"], .8)
        g, ac = random.Random(4), 0
        for _ in range(4000):
            x = y = 0
            for _ in range(r["n"]):
                z = g.random()
                x, y = x + (z < .2), y + (.2 <= z < .25)
            ac += B.mcnemar(x, y)["p"] <= .05
        self.assertAlmostEqual(ac / 4000, r["poder"], delta=.025)

    def test_efeito_minimo(self):
        r = B.efeito_minimo(100, .5)
        p = lambda q, k: sum(comb(100, i) * q ** i * (1 - q) ** (100 - i) for i in range(k, 101))
        self.assertTrue(p(.5, r["corte"]) <= .05 < p(.5, r["corte"] - 1))
        self.assertAlmostEqual(p(r["p_detectavel"], r["corte"]), .8, places=6)
        self.assertIsNone(B.efeito_minimo(3, .5)["corte"])

    def test_calibracao_e_bootstrap(self):
        r = B.calibracao([[1, 1]] * 5 + [[0, 0]] * 5)
        self.assertEqual((r["brier"], r["ganho"], r["erro_de_calibracao"]), (0, 1, 0))
        r = B.calibracao([[.8, 1]] * 6 + [[.8, 0]] * 4)
        self.assertAlmostEqual(r["erro_de_calibracao"], .2)
        self.assertAlmostEqual(r["brier"], .6 * .04 + .4 * .64)
        v = [1, 2, 3, 4, 100]
        a = B.bootstrap(v, "mediana")
        self.assertEqual((a["estimativa"], a), (3, B.bootstrap(v, "mediana")))
        self.assertTrue(1 <= a["intervalo"][0] <= 3 <= a["intervalo"][1] <= 100)
        self.assertEqual(B.bootstrap([5] * 6)["intervalo"], [5, 5])

    def test_dispersao(self):
        self.assertLess(B.dispersao([10] * 10)["p_parecidas_demais"], .01)
        self.assertLess(B.dispersao([50, 0, 0, 0])["p_espalhadas_demais"], .01)
        m = B.dispersao([12, 8, 10, 9, 11, 14, 6])
        self.assertTrue(m["p_parecidas_demais"] > .05 and m["p_espalhadas_demais"] > .05)

    def test_contagem_por_final_do_arquivo_de_exemplo(self):
        ls = [x.split() for x in (Path(__file__).parent / "dados/milhar.txt").read_text(encoding="utf-8").splitlines() if x[:1].isdigit()]
        c = Counter(n % 10000 for n in range(1, 84001))
        self.assertEqual([(int(a), int(b)) for a, b in ls], [(int(a), c[int(a)]) for a, _ in ls])

    def test_rodar_recusa(self):
        for t, d in (("x", {}), ("fisher", {"a": 1}), ("fisher", {"a": 1, "b": 1, "c": 1, "d": 1, "e": 1}), ("binomial", {"sucessos": 5, "n": 3, "p0": .5}), ("binomial", {"sucessos": True, "n": 3, "p0": .5}), ("binomial", {"sucessos": 1, "n": 3, "p0": .5, "lado": "x"}),
                     ("calibracao", {"previsoes": [[.5, 1]]}), ("bootstrap", {"valores": [1, 2]}), ("permutacao", {"a": [1, float("nan")], "b": [1, 2]}), ("tamanho_pareado", {"p01": .1, "p10": .1}), ("dispersao", {"contagens": [1, 2]}), ("dispersao", {"contagens": [0, 0, 0]})):
            with self.assertRaises(B.ErroLaboratorio, msg=t):
                B.rodar(t, d)


class PelosComandos(unittest.TestCase):
    def test_todos_respondem(self):
        with tempfile.TemporaryDirectory() as t:
            x = Contexto(t)
            r = executar("emissao", {"regra": REGRA, "bilhetes_emitidos": 90000, "data": "2026-08-05"}, x)
            self.assertIn("com_a_emissao", str(r))
            self.assertIn("matriz", executar("hipoteses-rivais", {"dados": {"hipoteses": ["a", "b"], "evidencias": {"p": {"a": .1, "b": .9}}}}, x))
            self.assertIn("ordem_de_pedido", executar("proximo-documento", {"dados": {"prioris": {"a": .5, "b": .5}, "evidencias": {"ata": {"resultados": {"s": {"a": 1, "b": 0}, "n": {"a": 0, "b": 1}}}}}}, x))
            self.assertEqual(executar("laboratorio", {"teste": "mcnemar", "dados": {"so_a": 0, "so_b": 2}}, x)["p"], .5)
            self.assertAlmostEqual(executar("laboratorio", {"teste": "limites_media", "dados": {"observados": [1], "faltam": 1, "minimo": 0, "maximo": 1}}, x)["de"], .5)
            c = [{"bilhetes": ["000001", "000002", "000003", "000004", "000005"], "publicado": "12345"}]
            self.assertTrue(executar("regra-provavel", {"regra": REGRA, "casos": c}, x)["a_declarada_reproduz"])
