"""O gabarito da V3 contra o motor e contra outra contagem; o corretor contra respostas montadas."""
import functools
import json
import re
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from harness import benchmark_v3 as B
from promoaudit import federal


@functools.lru_cache(None)
def gerados(nivel, fase="confirmacao"):
    return B.gerar("s", fase, nivel)


def familia(f, nivel, k=6):
    cs, g = gerados(nivel)
    d = {c["id"]: c for c in cs}
    return [(d[x["id"]], x) for x in g if x["familia"] == f][:k]


def certa(x):
    return {"id": x["id"], "resposta": x["resposta"], "confere": x["confere"], "evidencia": x["evidencia"], "texto": "Os números {} e {} são diferentes. Podem explicar?".format(*x["evidencia"]) if x["familia"] == "mensagem" else ""}


class Oraculo(unittest.TestCase):
    def test_vies_igual_ao_motor(self):
        nome = {"último": 1, "penúltimo": 2, "antepenúltimo": 3, "segundo": 4, "primeiro": 5}
        for nivel in (1, 2, 3):
            for c, x in familia("vies", nivel):
                N, H, a = int(re.search(r"tem (\d+) bilhetes", c["texto"])[1]), int(re.search(r"der (\d+) ou", c["texto"])[1]), int(re.search(r"ao cupom (\d+) \(", c["texto"])[1])
                ps = [3, 2, 1] if nivel == 1 else [nome[p] for p in re.search(r"à esquerda: ([^.]+)\.", c["texto"])[1].split(", ")]
                r = {"componentes": [{"nome": "cupom", "faixa": [0, H - 1], "ajuste": "subtrair_ate_caber", "digitos": [{"premio": 1, "posicao": p} for p in ps]}]}
                self.assertEqual(federal.chance(r, N, {"cupom": a}), (int(x["resposta"]), N))

    def test_equidade_por_outra_contagem(self):
        for nivel in (1, 2, 3):
            for c, x in familia("equidade", nivel):
                U = int(re.search(r"dos (\d+) números", c["texto"])[1])
                fs = [(m[1], int(m[2]), int(m[3])) for m in re.finditer(r"loja (\S+), de (\d+) a (\d+)", c["texto"])]
                loja, passo = re.search(r"cliente da loja (\S+)\.", c["texto"])[1], 1 if "ganha o maior" in c["texto"] else -1
                dono = {n: l for l, a, z in fs for n in range(a, z + 1)}
                q = Counter(next(dono[(i + passo * k) % U] for k in range(U) if (i + passo * k) % U in dono) for i in range(0, U, 1 if U == 1000 else 97))
                if U == 1000:
                    self.assertEqual(q[loja], int(x["resposta"]))
                else:
                    self.assertAlmostEqual(q[loja] / sum(q.values()), int(x["resposta"]) / U, delta=.03)

    def test_lista_igual_a_outra_leitura(self):
        for nivel in (1, 2, 3):
            for c, x in familia("lista", nivel):
                t, S = c["texto"], int(re.search(r"São (\d+) séries", c["texto"])[1])
                b = re.search(r"Bilhetes: ([\d, ]+)\.", t)[1].split(", ")
                p = [int(v) - 1 for v in re.search(r"algarismo do (\d)º e do (\d)º", t).groups()]
                s, n = (int(b[p[0]][-2]) * 10 + int(b[p[1]][-2])) % S, int("".join(v[-1] for v in b))
                sobe = "vale o maior" in t
                aptos = [int(l.split(";")[1][3:]) for l in c["anexo"].splitlines()[1:] if l.split(";")[1].startswith(f"{s:02d}.") and l.endswith(";apto")]
                self.assertEqual(x["resposta"], f"{s:02d}.{min(aptos, key=lambda v: ((v - n) if sobe else (n - v)) % 100000):05d}")
                l = c["anexo"].splitlines()[int(x["evidencia"][0].split()[1])]
                self.assertIn(x["resposta"], l)
                self.assertGreaterEqual(c["anexo"].count("\n"), {1: 500, 2: 1800, 3: 5000}[nivel] - 1)

    def test_cupons_por_outra_conta(self):
        cent = lambda v: int(re.sub(r"\D", "", v))
        for c, x in familia("cupons", 1, 24):
            t = c["texto"]
            sub, fr, lim = cent(re.search(r"Produtos: R\$ ([\d.,]+\d)", t)[1]), cent(re.search(r"Frete: R\$ ([\d.,]+\d)", t)[1]), int(re.search(r"até (\d) cupons", t)[1])
            cs = dict(re.findall(r"- (C\d+): (.+)", t))
            briga = {frozenset(m) for m in re.findall(r"(C\d+) com (C\d+)", t)}
            melhor = sub + fr

            def anda(ids, usados):
                nonlocal melhor
                v, frete, fixo = sub, fr, 0
                for i in sorted(usados, key=lambda y: int(y[1:])):
                    if (m := re.match(r"(\d+)% de desconto, até R\$ ([\d.,]+\d)", cs[i])):
                        v -= min(cent(m[2]), int(v * int(m[1]) / 100 + 1e-9))
                    elif cs[i].startswith("frete"):
                        frete = 0
                    else:
                        fixo += cent(re.match(r"R\$ ([\d.,]+\d) de", cs[i])[1])
                melhor = min(melhor, max(0, v - fixo) + frete)
                if len(usados) < lim:
                    for k, i in enumerate(ids):
                        mn = re.search(r"a partir de R\$ ([\d.,]+\d)", cs[i])
                        if (not mn or cent(mn[1]) <= sub) and not any(frozenset((i, u)) in briga for u in usados) and not (cs[i].startswith("frete") and any(cs[u].startswith("frete") for u in usados)):
                            anda(ids[k + 1:], usados + [i])
            anda(list(cs), [])
            self.assertEqual(B.real(melhor), x["resposta"])

    def test_afirmacao_certa_e_errada(self):
        for nivel in (1, 2, 3):
            cs, g = gerados(nivel)
            t = {c["id"]: c["texto"] for c in cs}
            for x in g:
                if x["familia"] in ("equidade", "vies", "fontes", "norma"):
                    dito = {"equidade": r"afirma que (\d+) dos", "vies": r"afirma que (\d+) bil", "fontes": r"afirma que (\d+) orig", "norma": r"prazo é de (\d+) dias\.\nQual"}[x["familia"]]
                    self.assertEqual(re.search(dito, t[x["id"]])[1] == x["resposta"], x["confere"] == "sim", x)
                elif x["familia"] == "cupons":
                    self.assertEqual(f"possível é R$ {x['resposta']}." in t[x["id"]], x["confere"] == "sim")
                elif x["familia"] == "lista":
                    self.assertEqual(f"divulgou {x['resposta']}." in t[x["id"]], x["confere"] == "sim")


class Protocolo(unittest.TestCase):
    def test_cotas_e_fases_separadas(self):
        cs, g = gerados(1)
        self.assertEqual(len(cs), 168)
        self.assertEqual(Counter(x["confere"] for x in g), {"sim": 72, "nao": 72, "falta": 24})
        ps, _ = B.gerar("s", "piloto", 1)
        self.assertEqual(len(ps), 42)
        self.assertFalse({c["texto"] for c in cs} & {c["texto"] for c in ps})
        self.assertEqual(B.gerar("s", "piloto", 1)[0], ps)
        self.assertNotEqual(B.gerar("t", "piloto", 1)[0], ps)

    def test_correcao(self):
        _, g = gerados(1)
        ok = [certa(x) for x in g]
        zero = []
        r = B.corrigir(g, zero, ok, ok[:100], {}, 400)
        self.assertEqual((r["medidas"]["B"]["acertos"], r["medidas"]["A"]["sem_resposta"], r["resultado"]), (168, 168, "superior nas condições testadas"))
        self.assertEqual(B.corrigir(g, ok, ok, ok, {}, 400)["resultado"], "meta não atingida")
        m = next(x["id"] for x in g if x["familia"] == "mensagem")
        self.assertEqual(B.corrigir(g, zero, ok, zero, {"B": {m}}, 400)["resultado"], "meta não atingida")
        s = next(x["id"] for x in g if x["confere"] == "sim")
        um = [{**y, "confere": "nao"} if y["id"] == s else y for y in ok]
        r = B.corrigir(g, zero, um, zero, {}, 400)
        self.assertEqual((r["medidas"]["B"]["falso_alarme"]["erros"], r["resultado"]), (1, "meta não atingida"))
        for ruim in ([ok[0], ok[0]], [{"id": "T999"}], ["x"]):
            with self.assertRaises(ValueError):
                B.medir(g, ruim)

    def test_leitura_da_resposta(self):
        for f, a, b in (("lista", "07.20550", "O número é 07 20550"), ("cupons", "1.234,50", "R$ 1234.50"), ("cupons", "400,30", "400,30"), ("vies", "1204", "1.204"), ("norma", "15", "15 dias")):
            self.assertEqual(B.valor(f, a), B.valor(f, b), (a, b))
        for f, t in (("vies", "12 ou 13"), ("vies", None), ("lista", "07.20550 ou 07.20551"), ("cupons", "de 10,00 a 20,00")):
            self.assertIsNone(B.valor(f, t))

    def test_mensagem(self):
        g = {"id": "T1", "familia": "mensagem", "confere": "falta", "evidencia": ["12345", "54321", "Zuleica Tavares", "153.140.831-96"]}
        for t, e in (("Achei 12345 e vocês divulgaram 54321.", True), ("Achei 12345.", False), ("12345, 54321, de Zuleica", False), ("12345, 54321, 153 140 831 96", False)):
            self.assertEqual(B.acertou(g, {"id": "T1", "texto": t}), e, t)
        self.assertFalse(B.acertou(g, {"id": "T1", "texto": "12345 e 54321"}, {"T1"}))

    def test_cego_nao_mostra_condicao(self):
        _, g = gerados(1, "piloto")
        ok = [certa(x) for x in g]
        fs, ch = B.cegar(g, {"A": ok, "B": ok, "C": ok}, "z")
        self.assertEqual((len(fs), Counter(k for k, _ in ch.values())), (18, {"A": 6, "B": 6, "C": 6}))
        self.assertEqual({k for f in fs for k in f}, {"codigo", "texto", "acusa (sim/nao)"})

    def test_piloto_decide_so_por_a(self):
        _, g = gerados(2, "piloto")
        ok = [certa(x) for x in g]
        self.assertIn("suba", B.piloto(g, ok)["decisao"])
        self.assertIn("aprovado", B.piloto(g, ok[:25])["decisao"])
        self.assertIn("desça", B.piloto(g, ok[:5])["decisao"])

    def test_estatistica(self):
        from promoaudit import estatistica, laboratorio
        for k, n in ((0, 72), (1, 72), (30, 42), (42, 42)):
            for a, b in zip(B.clopper(k, n), estatistica.clopper_pearson(k, n)):
                self.assertAlmostEqual(a, b, places=6)
        self.assertLessEqual(B.clopper(0, 72)[1], .05)
        self.assertGreater(B.clopper(0, 71)[1], .05)
        for b, c in ((0, 0), (5, 0), (12, 3), (9, 9)):
            self.assertAlmostEqual(B.mcnemar(b, c), laboratorio.mcnemar(b, c)["p"])

    def test_pela_linha_de_comando(self):
        import contextlib
        import io
        with tempfile.TemporaryDirectory() as t, contextlib.redirect_stdout(io.StringIO()):
            B.main(["gerar", "--semente", "q", "--saida", f"{t}/p"])
            m = json.loads(Path(t, "p/publico/MANIFESTO.json").read_text(encoding="utf-8"))
            self.assertEqual((m["casos"], m["fase"]), (42, "piloto"))
            pub = "".join(p.read_text(encoding="utf-8") for p in Path(t, "p/publico").iterdir())
            self.assertFalse('"evidencia": [' in pub.replace(B.INSTRUCAO, "") or "familia" in pub)

    def test_protocolo_escrito_igual_ao_codigo(self):
        t = (Path(__file__).resolve().parent.parent / "specs/BENCHMARK_V3.md").read_text(encoding="utf-8")
        for f in B.FAMILIAS:
            self.assertIn(f"`{f}`", t)
        self.assertIn("sem execução", t[:200])  # arquivado por decisão do titular
        self.assertIn("40% e 75%", t)
        self.assertEqual(B.JANELA, (.4, .75))
