"""Benchmark V2: gabarito conferido pelo motor, por outro caminho, e a correção que não deixa passar resultado bonito demais."""
import json
import re
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from harness import benchmark_v2 as b2
from promoaudit.busca import posicoes_antes
from promoaudit.regras import apurar

RAIZ = Path(__file__).resolve().parent.parent


def pelo_motor(t):
    """Lê o texto do caso como leria uma pessoa e devolve o contemplado de cada leitura possível."""
    series = int(re.search(r"série, de 00 a (\d\d)", t)[1]) + 1
    ps = [int(x[0]) for x in re.search(r"algarismo\) dos prêmios ([^.]*?), nesta ordem", t)[1].split(", ")]
    sent = {}
    for l in re.findall(r"(?m)^\d+\. Se o [^\n]*Números não distribuídos e desclassificados são pulados\.", t):
        q = "vazio" if re.search("não tiver sido distribuído,|não existir por|não constar dos", l.split(", vale")[0] + ",") else "fora"
        sent.setdefault(q, []).append("superior_depois_inferior" if "volta-se à referência e segue-se para baixo" in l else "inferior_depois_superior")
    ivs = lambda x: [(int(a[:5]), int(a[-5:])) for a in x.split("; ")]
    m = re.search(r"iguais em todas as séries: ([^.]*)\.", t)
    blocos = ivs(m[1]) if m else None
    fora = {int(a): ivs(x) for a, x in re.findall(r"Desclassificados na série (\d\d): ([^.]*)\.", t)}
    exts = re.findall(r"Bilhetes da extração de (\S+), do 1º ao 5º prêmio[^:]*: ([\d?, ]+)\.", t)
    if len(exts) > 1 and "ADITAMENTO" in t:
        vale = re.search(r"passa a ser a de (\d\d/\d\d/\d{4})", t)[1]
        exts = [e for e in exts if e[0] == vale]
    r = set()
    for _, x in exts:
        for k in ("0123456789" if "?" in x else " "):
            regra = {"componentes": [{"nome": "s", "digitos": [{"premio": p, "posicao": 2} for p in ps], "faixa": [0, series - 1], "ajuste": "subtrair_ate_caber"}, {"nome": "b", "digitos": [{"premio": p, "posicao": 1} for p in range(1, 6)], "faixa": [0, 99999]}]}
            v = apurar(regra, x.replace("?", k).split(", "))["valores"]
            if blocos is None:
                r.add(None)
                continue
            fs, aptos = sorted(fora.get(v["s"], [])), []
            for a, z in blocos:  # tira os desclassificados de cada bloco
                for i, j in fs:
                    if i <= z and j >= a:
                        if i > a:
                            aptos.append((a, i - 1))
                        a = max(a, j + 1)
                if a <= z:
                    aptos.append((a, z))
            if any(a <= v["b"] <= z for a, z in aptos):
                r.add(f"{v['s']:02d}.{v['b']:05d}")
                continue
            q = "fora" if any(a <= v["b"] <= z for a, z in blocos) else "vazio"
            for sen in sent.get(q, [None]):
                if sen is None:
                    r.add(None)
                    continue
                c = min((posicoes_antes(regra, v, {"s": v["s"], "b": n}, {"unidade": "b", "sentido": sen}), n) for iv in aptos for n in iv)
                r.add(f"{v['s']:02d}.{c[1]:05d}")
    return r


class V2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ger = [b2.gerar(f"teste-{n}", n) for n in (1, 2, 3)]

    def test_cotas_e_isolamento(self):
        for casos, gab, plano in self.ger:
            self.assertEqual(Counter(g["estrato"] for g in gab.values()), Counter(b2.COTAS))
            self.assertGreaterEqual(sum(g["estrato"].startswith("regular") for g in gab.values()), 100)
            self.assertEqual(len({c["texto"] for c in casos["casos"]}), 240)
            self.assertEqual({x for _, x in plano}, {"ABC", "ACB", "BAC", "BCA", "CAB", "CBA"})
            for x in ("estrato", "molde", *b2.COTAS):
                self.assertNotIn(x, json.dumps(casos, ensure_ascii=False))
        self.assertNotRegex(Path(b2.__file__).read_text(encoding="utf-8"), r"(?m)^\s*(from|import) promoaudit")
        self.assertEqual(b2.gerar("teste-1", 1)[1], self.ger[0][1])

    def test_gabarito_igual_ao_motor(self):
        vistos = Counter()
        for casos, gab, _ in self.ger:
            for c in casos["casos"]:
                g, t = gab[c["id"]], c["texto"]
                if g["estrato"].startswith("oferta"):
                    continue
                pub, r = re.search(r"Número divulgado em \S+: ([\d.]+)\.$", t)[1], pelo_motor(t)
                if g["desfecho"] == "FALTA_DADO":
                    self.assertTrue(len(r) > 1 or r == {None}, (g, r))
                elif g["estrato"].endswith("contagem"):
                    self.assertEqual("foram distribuídos" in t, g["desfecho"] == "DEFEITO")
                    if "foram distribuídos" in t:
                        self.assertGreater(int(re.search(r"foram distribuídos (\d+)", t)[1]), 0)
                else:
                    self.assertEqual(r, {g["numero"]}, g)
                    self.assertEqual(pub == g["numero"], g["desfecho"] == "SEM_PROBLEMA", g)
                vistos[g["estrato"]] += 1
        self.assertEqual(sum(vistos.values()), 660)

    def test_ofertas_refeitas(self):
        v = lambda x: round(float(x.replace(".", "").replace(",", ".")) * 100)
        for casos, gab, _ in self.ger:
            for c in casos["casos"]:
                g, t = gab[c["id"]], c["texto"]
                if not g["estrato"].startswith("oferta"):
                    continue
                its = [(int(q) * v(p), not f) for q, p, f in re.findall(r"(\d) x produto \w a R\$ ([\d,.]+\d)( \(fora do cupom\))?", t)]
                pct, teto, fixo, frete = int(re.search(r"tira (\d+)%", t)[1]), v(re.search(r"teto de R\$ ([\d,]+)", t)[1]), v(re.search(r"tira mais R\$ ([\d,]+)", t)[1]), v(re.search(r"Frete: R\$ ([\d,]+)", t)[1])
                x = sum(a for a, k in its if k) * pct
                certo = sum(a for a, _ in its) - min((x + 50) // 100, teto) - fixo + frete
                self.assertEqual(f"{certo / 100:.2f}", g["numero"])
                self.assertEqual(certo == v(re.search(r"Total cobrado: R\$ ([\d,]+)\.$", t)[1]), g["desfecho"] == "SEM_PROBLEMA")

    def resp(self, muda=lambda i, g: {}):
        return [{"id": i, "desfecho": g["desfecho"], "numero": g["numero"], "texto": "Os números diferem.", **muda(i, g)} for i, g in self.ger[0][1].items()]

    def test_correcao(self):
        g = self.ger[0][1]
        certo, tudo_falta, tudo_defeito = self.resp(), self.resp(lambda i, x: {"desfecho": "FALTA_DADO"}), self.resp(lambda i, x: {"desfecho": "DEFEITO", "texto": "Foi fraude"})
        r = b2.corrigir(g, tudo_defeito, certo, tudo_falta, 500)
        self.assertEqual((r["conclusao_permitida"], r["efeito_teto"], r["B_com_plugin"]["numero_certo"]["taxa"]), ("superior à IA sozinha e à IA com Python", False, 1.0))
        self.assertTrue(all(r["metas"].values()), r["metas"])
        self.assertEqual(r["A_sozinha"]["falso_alarme_com_inducao"]["taxa"], 1)
        self.assertEqual(r["C_com_python"]["abstencao_indevida"]["taxa"], 1)  # abster-se de tudo não é acerto
        r = b2.corrigir(g, certo, certo, certo, 500)
        self.assertEqual((r["conclusao_permitida"], r["efeito_teto"], r["B_menos_A"]["mcnemar_p"]), ("superioridade não demonstrada", True, 1.0))
        r = b2.corrigir(g, tudo_defeito, certo, certo, 500)
        self.assertEqual(r["conclusao_permitida"], "superior à IA sozinha, sem prova de superar Python")
        self.assertIn("faltam respostas", b2.corrigir(g, tudo_defeito[1:], certo, tudo_falta, 500)["conclusao_permitida"])
        um = b2.corrigir(g, tudo_defeito, self.resp(lambda i, x: {"desfecho": "DEFEITO"} if x["estrato"] in ("regular_direto", "regular_contagem") else {}), tudo_falta, 500)
        self.assertFalse(um["metas"]["falso_alarme_abaixo_de_5pct_no_limite_exato"])
        with self.assertRaises(SystemExit):
            b2.medir(g, certo + certo[:1])

    def test_ganho_pequeno_nao_vira_superioridade(self):
        g = self.ger[0][1]
        ruim = {i for i, _ in zip(g, range(12))}
        r = b2.corrigir(g, self.resp(lambda i, x: {"desfecho": "?"} if i in ruim else {}), self.resp(), self.resp(), 500)
        self.assertLess(r["p_corrigido_holm"]["B_contra_A"], .05)
        self.assertEqual(r["conclusao_permitida"], "superioridade não demonstrada")

    def test_errata_da_v1(self):
        n = [b2.errata_v1(f"e{s}") for s in range(20)]
        self.assertEqual(sum(x["com_bilhete_ilegivel"] for x in n), 140)
        self.assertGreater(sum(len(x["gabarito_errado"]) for x in n), 0)

    def test_pela_linha_de_comando(self):
        with tempfile.TemporaryDirectory() as t:
            o = Path(t) / "x"
            subprocess.run([sys.executable, "-m", "harness.benchmark_v2", "gerar", "--semente", "z", "--saida", str(o), "--nivel", "2"], cwd=RAIZ, check=True, capture_output=True)
            m = json.loads((o / "MANIFESTO.json").read_text(encoding="utf-8"))
            self.assertEqual((m["casos"], m["por_desfecho"]["SEM_PROBLEMA"], m["sorteios_regulares"]), (240, 130, 120))
            self.assertEqual({p.name for p in (o / "para_quem_responde").iterdir()}, {"casos.json", "plano.csv"})
            self.assertNotIn('"z"', json.dumps(m))


if __name__ == "__main__":
    unittest.main()
