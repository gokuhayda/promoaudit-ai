"""Raciocínio inverso: condições necessárias, cenários, equidade e documentos. Exemplos inventados; oráculos sem usar o motor."""
import json
import os
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from harness import benchmark as bm
from promoaudit import documentos, mecanismo as m, regras
from promoaudit.comandos import APELIDOS, COMANDOS, Contexto, executar

RAIZ = Path(__file__).resolve().parent.parent
D4 = [{"premio": i, "posicao": 1} for i in range(1, 5)]
REGRA = {"componentes": [{"nome": "n", "digitos": D4, "faixa": [0, 9999]}], "busca": {"unidade": "numero", "sentido": "alternado", "primeiro": "inferior"}}
BIL = ["000006", "000003", "000002", "000001"]


class Condicoes(unittest.TestCase):
    def cond(self, pub, b=None, bil=BIL):
        b0 = regras.apurar(REGRA, bil)["valores"]
        return m.condicoes(REGRA, b0, regras.ler_numero(REGRA, pub), b or REGRA["busca"])

    def test_exemplo_a_mao(self):
        """Referência 6321, alternada sem volta, divulgado 0040: tudo de 0041 a 9999 teria de estar vazio."""
        c = self.cond("0040")
        self.assertEqual((c["examinados_antes"], c["maximo_de_elegiveis_possivel"], c["sem_elegivel"]), (9959, 41, [{"de": "0041", "ate": "9999", "quantidade": 9959}]))
        self.assertTrue(c["divulgado_seria_o_maior"] and not c["divulgado_seria_o_menor"])
        c = self.cond("6319")
        self.assertEqual((c["examinados_antes"], c["sem_elegivel"]), (3, [{"de": "6320", "ate": "6322", "quantidade": 3}]))
        c = self.cond("0040", {"unidade": "numero", "sentido": "inferior"})
        self.assertEqual(c["sem_elegivel"], [{"de": "0041", "ate": "6321", "quantidade": 6281}])
        self.assertFalse(self.cond("0040", {"unidade": "numero", "sentido": "superior"})["alcanca"])
        c = self.cond("0040", {"unidade": "numero", "sentido": "superior", "circular": True})
        self.assertEqual([x["quantidade"] for x in c["sem_elegivel"]], [40, 3679])

    def test_reflexo(self):
        """Virar a régua ao contrário troca inferior por superior e nada mais."""
        r, troca = random.Random(5), {"superior": "inferior", "inferior": "superior", "alternado": "alternado", "superior_depois_inferior": "inferior_depois_superior", "inferior_depois_superior": "superior_depois_inferior"}
        for _ in range(3000):
            n = r.randint(1, 60)
            i, a, s, p = r.randrange(n), r.randrange(n), r.choice(list(troca)), r.choice(["inferior", "superior"])
            c = "_depois_" not in s and r.random() < .5
            x, y = m.examinados(n, i, a, s, p, c), m.examinados(n, n - 1 - i, n - 1 - a, troca[s], troca[p], c)
            self.assertEqual(x, None if y is None else sorted((n - 1 - f, n - 1 - g) for g, f in y))

    def test_parte_que_a_busca_nao_muda(self):
        g = {"componentes": [{"nome": "s", "digitos": D4[:1], "faixa": [0, 9]}, {"nome": "n", "digitos": D4[1:3], "faixa": [0, 99]}]}
        c = m.condicoes(g, {"s": 1, "n": 5}, {"s": 2, "n": 5}, {"unidade": "n", "sentido": "superior"})
        self.assertFalse(c["alcanca"])
        c = m.condicoes(g, {"s": 1, "n": 5}, {"s": 1, "n": 9}, {"unidade": "n", "sentido": "superior"})
        self.assertEqual((c["universo_da_busca"], c["sem_elegivel"]), (100, [{"de": "1.05", "ate": "1.08", "quantidade": 4}]))

    def test_desclassificacao_usa_a_regra_propria(self):
        g = {**REGRA, "busca_desclassificado": {"unidade": "numero", "sentido": "superior"}}
        with tempfile.TemporaryDirectory() as t:
            r = executar("condicoes-necessarias", {"regra": g, "bilhetes": BIL, "publicado": "6400"}, Contexto(pasta=Path(t)))["por_extracao"]["extração informada"]
        self.assertGreater(r["se_a_referencia_nao_foi_distribuida"]["examinados_antes"], r["se_a_referencia_foi_desclassificada"]["examinados_antes"])
        self.assertIn("desclassificados depois são situações diferentes", r["se_a_referencia_nao_foi_distribuida"]["suficiente"])

    def test_distribuicao_informada(self):
        with tempfile.TemporaryDirectory() as t:
            f = lambda d: executar("condicoes-necessarias", {"regra": REGRA, "bilhetes": BIL, "publicado": "0040", "distribuicao": d}, Contexto(pasta=Path(t)))["por_extracao"]["extração informada"]["distribuicao_informada"]
            self.assertTrue(f({"sequencial": 41})["compativel"])
            x = f({"sequencial": 43})
            self.assertEqual((x["compativel"], x["exemplo"], x["quantos"]), (False, ["0041", "0042"], 2))
            self.assertIn("não está", f({"numeros": [1, 2]})["porque"])


class Cenarios(unittest.TestCase):
    def test_matriz(self):
        r = m.cenarios(REGRA, {"dia 4": BIL, "dia 11": ["000007", "000003", "000002", "000001"]}, "0040")
        c = r["cenarios"]
        self.assertGreater(len(c), 10)
        for t in ("regularidade", "erro material", "falha de programa", "desequilíbrio probabilístico", "eventual manipulação"):
            self.assertTrue(any(x["tipo"] == t for x in c), t)
        decl = [x for x in c if x.get("origem") == "declarada"]
        self.assertEqual({x["examinados_antes"] for x in decl}, {9959})
        self.assertIn("9.959", r["vale_para_toda_extracao_informada"][0])
        self.assertTrue({d for x in c for d in x.get("documentos", [])} <= set(r["documentos_por_custo"]))
        custos = [d["custo"] for d in r["documentos_por_custo"].values()]
        self.assertEqual(custos, sorted(custos))
        self.assertIn("maior número elegível", r["documentos_por_custo"]["maior_menor"]["decide"])
        x = next(x for x in c if x["tipo"] == "eventual manipulação")
        self.assertEqual(x["estado"], "não avaliável por cálculo")
        t = json.dumps(r, ensure_ascii=False)
        self.assertNotIn("probabilidade de fraude é", t)
        self.assertLess(len(t), 16000)

    def test_promocao_regular(self):
        r = m.cenarios(REGRA, BIL, "6321")
        self.assertEqual((r["cenarios"][0]["estado"], r["cenarios"][0]["tipo"]), ("compatível", "regularidade"))
        self.assertEqual(len([x for x in r["cenarios"] if x["estado"].startswith("compatível")]), 1)

    def test_sem_busca_declarada(self):
        g = {k: v for k, v in REGRA.items() if k != "busca"}
        r = m.cenarios(g, BIL, "0040")
        self.assertFalse([x for x in r["cenarios"] if x.get("origem") == "declarada"])
        self.assertIsNone(r["vale_para_toda_extracao_informada"])

    def test_divisor_que_serve_nao_e_evidencia(self):
        """Taxa de base: para um divulgado sorteado, é comum existir um divisor que 'explica' a diferença."""
        r, acha = random.Random(3), 0
        for _ in range(300):
            c = m.cenarios(REGRA, BIL, f"{r.randrange(6000):04d}")["cenarios"]
            acha += next(x for x in c if x["tipo"] == "falha de programa")["divisores_que_serviriam"][0]["quantos"] > 0
        self.assertGreater(acha / 300, .5)


class Equidade(unittest.TestCase):
    def test_sequencia_com_pouca_ocupacao(self):
        e = m.equidade(REGRA, {"sequencial": 41}, simulacoes=50_000)
        self.assertEqual((e["mais_favorecidos"][0]["numero"], e["chance_maxima"], e["chance_minima"]), ("0040", .996, .0001))
        self.assertTrue(e["simulacao"]["dentro_de_4_erros"])
        self.assertLess(e["participantes_efetivos"], 1.1)

    def test_faixa_cheia_e_igualdade(self):
        e = m.equidade(REGRA, {"sequencial": 10_000})
        self.assertEqual((e["gini"], e["variacao_total"], round(e["entropia_normalizada"], 12), round(e["participantes_efetivos"])), (0.0, 0.0, 1.0, 10_000))

    def test_esparsa_extremos_e_aleatoria(self):
        """Espalhado por igual, a chance fica quase igual; nas pontas, os dois dividem; ao acaso, fica no meio."""
        reg = m.equidade(REGRA, {"numeros": list(range(5, 10_000, 100))})
        self.assertLess(reg["gini"], .02)
        pontas = m.equidade(REGRA, {"numeros": [0, 9999]})
        self.assertEqual(pontas["chance_maxima"], .5)
        r = random.Random(2)
        ale = m.equidade(REGRA, {"numeros": r.sample(range(10_000), 100)})
        self.assertTrue(.2 < ale["gini"] < .7)

    def test_universo_enorme_sem_enumerar(self):
        g = {"componentes": [{"nome": "s", "digitos": D4, "faixa": [0, 9999]}, {"nome": "n", "digitos": [{"premio": i, "posicao": 2} for i in range(1, 6)] + [{"premio": 1, "posicao": 1}], "faixa": [0, 999_999]}], "busca": {"unidade": "numero", "sentido": "alternado", "primeiro": "inferior"}}
        e = m.equidade(g, {"intervalos": [[i * 10 ** 7, i * 10 ** 7 + 999] for i in range(1000)]})
        self.assertEqual(e["participantes"], 1_000_000)
        self.assertAlmostEqual(sum(b[1] for b in e["curva_de_lorenz"][-1:]), 1.0)

    def test_busca_por_grupo_perde_referencia_de_grupo_vazio(self):
        g = {"componentes": [{"nome": "s", "digitos": D4[:1], "faixa": [0, 9]}, {"nome": "n", "digitos": D4[1:3], "faixa": [0, 99]}], "busca": {"unidade": "n", "sentido": "superior", "circular": True}}
        self.assertAlmostEqual(m.equidade(g, {"sequencial": 250})["sem_contemplado"], .7)

    def test_sensibilidade(self):
        ls = m.sensibilidade(REGRA)["linhas"]
        self.assertEqual([l["chance_maxima"] for l in ls], sorted((l["chance_maxima"] for l in ls), reverse=True))
        self.assertAlmostEqual(ls[-1]["chance_maxima"], 1e-4)

    def test_formacao_desigual_e_algarismo_repetido(self):
        g = {"componentes": [{"nome": "a", "digitos": [{"premio": 1, "posicao": 1}, {"premio": 1, "posicao": 1}], "faixa": [0, 99]}, {"nome": "b", "digitos": [{"premio": 1, "posicao": 1}, {"premio": 2, "posicao": 1}], "faixa": [0, 29], "ajuste": "subtrair_ate_caber"}]}
        f = m.formacao(g)
        self.assertEqual((f["partes"][0]["nunca_saem"], f["partes"][1]["chance_maior"], f["partes"][1]["chance_menor"]), (90, .04, .03))
        self.assertEqual(len(f["algarismo_usado_em_duas_partes"]), 1)

    def test_entradas_ruins(self):
        for d in ({}, {"sequencial": 0}, {"sequencial": 10_001}, {"numeros": []}, {"numeros": ["x"]}, {"intervalos": [[5, 2]]}, {"sequencial": 1, "numeros": [1]}, {"sequencial": 5, "inicio": -1}, {"outro": 1}):
            self.assertRaises(ValueError, m.equidade, REGRA, d)


class Regulamento(unittest.TestCase):
    TEXTO = (RAIZ / "tests/dados/regulamento_contraditorio.txt").read_text(encoding="utf-8")

    def test_contradicoes_plantadas(self):
        t = {a["tipo"] for a in documentos.contradicoes([self.TEXTO])["achados"]}
        self.assertEqual(t, {"extrações com datas diferentes", "apuração marcada para antes do sorteio do mesmo dia", "mais de uma regra de busca para desclassificação", "remissão a item que não existe", "mesma rua com números diferentes", "prazos de entrega diferentes"})

    def test_duas_leituras_ficam(self):
        for a in documentos.contradicoes([self.TEXTO])["achados"]:
            self.assertTrue(a["perguntar"].endswith("?") and a["pode_ser"] and a["leituras"])

    def test_regra_herdada_por_remissao(self):
        t = "1. A participação vai de 01/09/2030 a 30/11/2030.\n2. Prêmio único.\n3. Número não distribuído: vale o imediatamente inferior e depois o superior, alternadamente.\n4. Desclassificado o contemplado, repete-se a busca do item 3.\n5. Se houver desclassificação, vale o número subsequente.\n"
        self.assertIn("mais de uma regra de busca para desclassificação", {a["tipo"] for a in documentos.contradicoes([t])["achados"]})

    def test_casos_que_o_detector_nunca_viu(self):
        """O gerador do benchmark foi escrito antes do detector e por outro caminho. Serve de prova de fora."""
        c = [0, 0, 0, 0]
        for s in range(6):
            casos, gab, _, _ = bm.gerar(f"fora-{s}")
            for x in casos["casos"]:
                g = gab[x["id"]]
                if g["familia"].startswith("sorteio"):
                    a, tem = documentos.contradicoes([x["texto"]])["achados"], "contradicao" in g["tipos"]
                    c[0] += tem and any(z["tipo"].startswith("extrações") for z in a)
                    c[1] += tem
                    c[2] += g["desfecho"] == "SEM_PROBLEMA" and bool(a)
                    c[3] += g["desfecho"] == "SEM_PROBLEMA"
        self.assertEqual((c[0], c[1], c[2], c[3]), (30, 30, 0, 240))


class Cadastro(unittest.TestCase):
    def test_homologada_conta_a_favor(self):
        p = [{"numeroPromocao": "2030/00001", "nome": "Lume", "modalidade": "Sorteio", "numeroCA": "99.1/2030", "situacao": "HOMOLOGADA", "dataInicio": "2030-01-01", "dataFim": "2030-02-01", "abrangencia": "SP", "mandatario": {"nomeFantasia": "LOJA"}, "apuracoes": []}]
        with tempfile.TemporaryDirectory() as t:
            c = Contexto(pasta=Path(t), baixador=lambda u, **k: {"corpo": json.dumps(p).encode()})
            executar("descobrir", {"de": "2030-01-01", "ate": "2030-12-31"}, c)
            r = executar("contraevidencias", {"numero": "2030/00001"}, c)
        self.assertTrue(any("HOMOLOGADA" in x for x in r["a_favor_da_regularidade"]))
        self.assertIn("Um não prova nem anula o outro", r["como_usar"])


class Nomes(unittest.TestCase):
    def test_apelidos_nos_dois_idiomas(self):
        self.assertTrue(set(APELIDOS.values()) <= set(COMANDOS))
        self.assertFalse(set(APELIDOS) & set(COMANDOS))
        for n in ("cenarios", "contrafactual", "condicoes-necessarias", "engenharia-reversa", "equidade", "concentracao", "sensibilidade", "contradicoes", "contraevidencias", "documentos-necessarios", "refutar", "dossie", "falabr", "prontidao-protocolo",
                  "scenarios", "counterfactual", "necessary-conditions", "reverse-engineering", "fairness", "concentration", "sensitivity", "contradictions", "counter-evidence", "needed-documents", "refute", "dossier", "filing-readiness"):
            p = subprocess.run([sys.executable, "-m", "promoaudit", n, "--help"], cwd=RAIZ / "plugin/skills/promoaudit/scripts", capture_output=True, text=True, encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
            self.assertEqual(p.returncode, 0, n)


if __name__ == "__main__":
    unittest.main()
