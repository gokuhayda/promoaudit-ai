"""Dossiê e conferência antes do protocolo."""
import copy
import csv
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from promoaudit import dossie, evidencias
from promoaudit.comandos import Contexto, executar
from tests.corpus_a21 import ACUSA, ATRIBUI, PESSOAL
from tests.fabrica import pdf
from tests.test_mecanismo import BIL, REGRA

D = {"titulo": "Conferência da promoção inventada Lume", "autor": "Ana Prado", "destinatario": "Secretaria Fictícia de Prêmios", "classe": "REQUIRES_CLARIFICATION", "promocao": {"nome": "Lume", "certificado": "99.000001/2030", "empresa": "Loja Lume"},
     "fatos": [{"texto": "O número calculado difere do divulgado.", "fonte": "cálculo próprio"}], "calculo": {"regra": REGRA, "bilhetes": {"dia 4": BIL, "dia 11": ["000007", "000003", "000002", "000001"]}, "publicado": "0040", "distribuicao": {"sequencial": 41}},
     "contraevidencias": ["A promoção consta como homologada."], "lacunas": ["Quantos números foram distribuídos."], "pedidos": ["Informar o maior número elegível."], "situacao_administrativa": "HOMOLOGADA",
     "linha_do_tempo": [{"evento": "extracao", "data": "2030-12-04", "fonte": "regulamento"}, {"evento": "apuracao", "data": "2030-12-03", "fonte": "regulamento"}]}


class Dossie(unittest.TestCase):
    def setUp(self):
        self.t = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.t)
        self.ctx = Contexto(pasta=self.t)

    def test_completo_e_reproduzivel(self):
        (self.t / "regulamento.pdf").write_bytes(pdf(["original"]))
        r = executar("dossie", {"conteudo": D, "pasta": str(self.t / "d"), "anexos": [str(self.t / "regulamento.pdf")]}, self.ctx)
        self.assertFalse(r["enviado"])
        self.assertTrue({"01_TEXTO.txt", "02_TEXTO_COMPACTO.txt", "03_RELATORIO.html", "03_RELATORIO.md", "04_MATRIZ_DE_EVIDENCIAS.csv", "05_REPRODUCAO.py", "ORDEM_DE_ENVIO.md", "grafico_posicao.svg", "grafico_sensibilidade.svg", "manifesto.json", "SHA256SUMS.txt", "regulamento.pdf"} <= set(r["arquivos"]))
        p = subprocess.run([sys.executable, "-I", str(self.t / "d/05_REPRODUCAO.py")], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual((p.returncode, p.stdout.count("[confere]")), (0, 4), p.stdout + p.stderr)
        man = evidencias.ler_manifesto(self.t / "d/manifesto.json")
        self.assertTrue(evidencias.verificar_manifesto(man, self.t / "d")["integro"])
        rel = (self.t / "d/03_RELATORIO.md").read_text(encoding="utf-8")
        for x in ("## Sumário", "## Memória de cálculo", "## O que teria de ser verdade", "9.959", "## Cenários concorrentes", "## Sensibilidade", "## Equidade", "99,6000%", "## Linha do tempo", "extracao aparece depois de apuracao", "## Evidências contrárias", "## O que falta saber", "## Pedidos", "## Documentos que resolvem", "O PromoAudit AI pode cometer erros"):
            self.assertIn(x, rel)
        for g in ("grafico_posicao.svg", "grafico_sensibilidade.svg"):
            ET.parse(self.t / "d" / g)
        with open(self.t / "d/04_MATRIZ_DE_EVIDENCIAS.csv", encoding="utf-8-sig", newline="") as f:
            self.assertEqual(len(list(csv.DictReader(f, delimiter=";"))), 1)
        self.assertRaises(ValueError, executar, "dossie", {"conteudo": D, "pasta": str(self.t / "d")}, self.ctx)

    def test_reproducao_acusa_conta_trocada(self):
        a, _ = dossie.montar(D)
        (self.t / "r.py").write_text(a["05_REPRODUCAO.py"].replace('"6321"', '"6322"'), encoding="utf-8")
        p = subprocess.run([sys.executable, "-I", str(self.t / "r.py")], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(p.returncode, 1)
        self.assertIn("NÃO CONFERE", p.stdout)

    def test_sem_calculo(self):
        d = {k: v for k, v in D.items() if k != "calculo"}
        a, _ = dossie.montar(d)
        self.assertNotIn("05_REPRODUCAO.py", a)
        self.assertNotIn("programa que refaz", a["01_TEXTO.txt"])

    def test_nada_e_gravado_com_bloqueio(self):
        for x in ACUSA[:12] + ATRIBUI[:3] + PESSOAL[:12]:
            for f in (lambda d: d.update(titulo=x), lambda d: d["pedidos"].append(x), lambda d: d["promocao"].update(empresa=x), lambda d: d["fatos"][0].update(fonte=x), lambda d: d["linha_do_tempo"][0].update(fonte=x), lambda d: d.update(evidencias=[{"descricao": "a", "fonte": "b", "providencia": x}]), lambda d: d["calculo"].update(fonte_bilhetes=x)):
                d = copy.deepcopy(D)
                f(d)
                self.assertRaises(ValueError, dossie.gravar, d, self.t / "x")
                self.assertFalse((self.t / "x").exists())

    def test_exige_o_outro_lado(self):
        for k in ("contraevidencias", "lacunas", "pedidos", "fatos", "promocao"):
            self.assertRaises(ValueError, dossie.montar, {a: b for a, b in D.items() if a != k})
        self.assertRaises(ValueError, dossie.montar, {**D, "extra": 1})

    def test_html_nao_vira_codigo(self):
        d = copy.deepcopy(D)
        d["titulo"] = "x <img src=x onerror=alert(1)>"
        d["fatos"][0]["texto"] = "a | b <script>alert(1)</script> [x](javascript:alert(1))"
        h = dossie.montar(d)[0]["03_RELATORIO.html"]
        self.assertNotRegex(h, r"<(img|script)")
        self.assertNotRegex(h, r'href="?javascript')

    def test_nome_de_extracao_nao_quebra_o_programa(self):
        d = copy.deepcopy(D)
        d["calculo"]["bilhetes"] = {"a''' + \\ \" b": BIL}
        (self.t / "r.py").write_text(dossie.montar(d)[0]["05_REPRODUCAO.py"], encoding="utf-8")
        self.assertEqual(subprocess.run([sys.executable, "-I", str(self.t / "r.py")], capture_output=True).returncode, 0)


class Prontidao(unittest.TestCase):
    TEXTO = "Peço verificação. A diferença pode ter explicação regular. Seguem anexos o relatório técnico, a matriz de evidências e o programa que refaz os cálculos."

    def rodar(self, nomes, texto=None):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            for i, n in enumerate(nomes):
                (t / n).write_bytes(pdf([f"conteudo {i}"]) if n.endswith(".pdf") else f"conteudo {i}".encode())
            (t / "campo").write_text(texto or self.TEXTO, encoding="utf-8")
            r = executar("prontidao-protocolo", {"texto": str(t / "campo"), "anexos": [str(t / n) for n in nomes]}, Contexto(pasta=t))
        return r["pronto"], {i["item"].split(" (")[0]: i["estado"] for i in r["itens"]}

    def test_pronto(self):
        ok, i = self.rodar(["RELATORIO.pdf", "MATRIZ.csv", "REPRODUCAO.py", "REGULAMENTO.pdf"])
        self.assertTrue(ok, i)
        self.assertEqual((i["formatos incomuns"], i["leitura completa por quem assina"]), ("conferir", "só você pode dizer"))

    def test_mencao_sem_anexo_limite_e_repetido(self):
        ok, i = self.rodar(["01_TEXTO.txt", "RELATORIO.pdf", "ORDEM_DE_ENVIO.md", *[f"prova{k}.pdf" for k in range(9)]])
        self.assertFalse(ok)
        for k in ("o texto cita matriz", "o texto cita programa", "quantidade de anexos", "texto da manifestação repetido como anexo", "nota interna entre os anexos"):
            self.assertEqual(i[k], "corrigir", k)

    def test_lacuna_tamanho_e_acusacao(self):
        for t, k in ((self.TEXTO + " [seu nome]", "campos por preencher"), (self.TEXTO + "a " * 4000, "tamanho do texto"), (self.TEXTO + " A loja fraudou.", "linguagem e dados pessoais do texto")):
            ok, i = self.rodar(["RELATORIO.pdf", "MATRIZ.csv", "REPRODUCAO.py"], t)
            self.assertFalse(ok)
            self.assertEqual(i[k], "corrigir")


class Procedencia(unittest.TestCase):
    def test_copia_anotada_nao_toma_o_lugar_do_original(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            (t / "original.pdf").write_bytes(b"a")
            (t / "anotado.pdf").write_bytes(b"b")
            f = lambda p, **k: evidencias.criar_manifesto([t / "original.pdf", t / "anotado.pdf"], p, **k)
            self.assertRaises(ValueError, f, {"anotado.pdf": {"papel": "anotado"}})
            h = evidencias.sha256_arquivo(t / "original.pdf")
            m = f({"anotado.pdf": {"papel": "anotado", "derivado_de": h, "ferramenta": "leitor de PDF"}, "original.pdf": {"fonte": "https://x.test/r.pdf", "obtido_em": "2030-01-02", "papel": "original"}}, indisponiveis=[{"fonte": "https://y.test", "quando": "2030-01-02", "motivo": "HTTP 403"}])
            self.assertEqual((m["itens"][0]["derivado_de"], m["fontes_indisponiveis"][0]["motivo"], "avisos" in m), (h, "HTTP 403", False))
            m = f({"anotado.pdf": {"papel": "derivado", "derivado_de": "0" * 64}})
            self.assertIn("não está neste manifesto", m["avisos"][0])
            self.assertRaises(ValueError, f, {"nao-existe.pdf": "x"})
            self.assertRaises(ValueError, f, {"original.pdf": {"campo": 1}})


if __name__ == "__main__":
    unittest.main()
