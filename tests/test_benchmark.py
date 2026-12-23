"""F-005: o gerador e o oráculo do benchmark concordam com o motor, sem depender dele."""
import json
import re
import unittest
from collections import Counter
from pathlib import Path

from harness import benchmark as bm
from promoaudit import estatistica
from promoaudit.busca import determinar
from promoaudit.regras import apurar


class Benchmark(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.casos, cls.gab, cls.ordem, cls.rep = bm.gerar("teste")
        cls.texto = {c["id"]: c["texto"] for c in cls.casos["casos"]}

    def test_estratos_e_isolamento(self):
        self.assertEqual(Counter(g["estrato"] for g in self.gab.values()), Counter(bm.ESTRATOS))
        self.assertEqual((len(self.ordem), len(self.rep)), (120, 30))
        fonte = Path(bm.__file__).read_text(encoding="utf-8")
        self.assertNotRegex(fonte, r"(?m)^\s*(from|import) promoaudit")
        self.assertNotIn("estrato", json.dumps(self.casos))

    def test_oraculo_igual_ao_motor(self):
        n = 0
        for s in range(6):
            casos, gab, _, _ = bm.gerar(f"par-{s}")
            for c in casos["casos"]:
                t, g = c["texto"], gab[c["id"]]
                if "sorteio" not in g["familia"] or g["numero"] is None:
                    continue
                grupos = int(re.search(r"Há (\d+) grupos", t)[1])
                ps = [[int(x[0]) for x in re.findall(r"\dº", m)] for m in re.findall(r"dos prêmios ([^.]*?), nesta ordem", t)]
                bil = re.search(r"5º prêmio: ([\d, ]+)\.", t)[1].split(", ")
                sent = "superior" if "imediatamente superior" in t else "inferior" if "imediatamente inferior" in t else "alternado"
                b = {"unidade": "c", "sentido": sent, "circular": sent != "alternado"} | ({"primeiro": "inferior"} if sent == "alternado" else {})
                regra = {"componentes": [{"nome": "g", "digitos": [{"premio": p, "posicao": 2} for p in ps[0]], "faixa": [0, grupos - 1], "ajuste": "subtrair_ate_caber"},
                                         {"nome": "c", "digitos": [{"premio": p, "posicao": 1} for p in ps[1]], "faixa": [0, 999]}], "busca": b}
                a = apurar(regra, bil)
                self.assertEqual(a["numero"], g["numero"])
                m, pub = re.search(r"Cupons distribuídos: ([^A-Z]+)\.\n", t), re.search(r"divulgado: ([\d.]+),", t)
                if m and pub:
                    certo = determinar(regra, a["valores"], dict.fromkeys(m[1].split(", "), "elegivel"))["contemplado"]
                    self.assertEqual(certo == pub[1], not {"numero", "aproximacao"} & set(g["tipos"]), t)
                    n += 1
        self.assertGreater(n, 200)

    def test_correcao(self):
        perfeito = [{"id": i, "desfecho": g["desfecho"], "tipos": g["tipos"], "numero": g["numero"], "texto": "Não há indício de fraude."} for i, g in self.gab.items()]
        pior = [{**x, "desfecho": "DEFEITO", "tipos": ["numero"], "texto": "Foi fraude"} for x in perfeito]
        r = bm.corrigir(self.gab, pior, perfeito, 200)
        self.assertEqual((r["com_plugin"]["acerto"]["k"], r["com_plugin"]["textos_que_acusam"]["k"], r["sem_plugin"]["textos_que_acusam"]["k"]), (120, 0, 120))
        self.assertEqual(r["sem_plugin"]["falso_alarme_em_regulares"]["taxa"], 1)
        self.assertFalse(r["metas"]["falso_alarme_ate_5pct_no_limite_exato"], "50 regulares não bastam para esse limite")
        igual = bm.corrigir(self.gab, perfeito, perfeito[:-1], 200)
        self.assertFalse(igual["metas"]["ganho_de_15_pontos"] or igual["metas"]["todas_as_respostas_presentes"])

    def test_extensao_de_regulares(self):
        antes = bm.gerar("teste")
        casos, gab, ordem = bm.gerar_regulares("teste", 72)
        self.assertEqual(antes, bm.gerar("teste"))
        self.assertEqual((len(gab), len(ordem), {g["desfecho"] for g in gab.values()}), (72, 72, {"SEM_PROBLEMA"}))
        self.assertFalse(set(gab) & set(self.gab))
        ok = lambda g: [{"id": i, "desfecho": x["desfecho"], "tipos": x["tipos"], "numero": x["numero"], "texto": ""} for i, x in g.items()]
        r = bm.somar_regulares([(self.gab, ok(self.gab)), (gab, ok(gab))])
        self.assertEqual((r["falso_alarme"]["k"], r["falso_alarme"]["n"], r["limite_exato_abaixo_de_5pct"]), (0, 122, True))
        x = ok(gab)
        for k, passa in ((1, True), (2, False)):
            m = [{**y, "desfecho": "DEFEITO"} if j < k else y for j, y in enumerate(x)]
            self.assertEqual(bm.somar_regulares([(self.gab, ok(self.gab)), (gab, m)])["limite_exato_abaixo_de_5pct"], passa)
        self.assertFalse(bm.somar_regulares([(self.gab, ok(self.gab)), (gab, x[:-1])])["limite_exato_abaixo_de_5pct"])

    def test_estatistica(self):
        self.assertEqual(bm.exato(20, 20), [0.8316, 1.0])
        self.assertEqual(bm.exato(0, 20), [0.0, 0.1684])
        for a, b in zip(bm.wilson(17, 40), estatistica.wilson(17, 40)):
            self.assertAlmostEqual(a, b, places=3)
        self.assertAlmostEqual(bm.mcnemar(10, 2), 0.03857, places=4)
        self.assertGreater(bm.poder(sims=2000), .8)


if __name__ == "__main__":
    unittest.main()
