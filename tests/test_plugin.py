"""O repositório é o plugin: manifestos coerentes, skills essenciais e enxutas."""
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from promoaudit import __version__, contradicoes, divulgacao, regras
from promoaudit.comandos import COMANDOS
from harness.investigacao import medir

RAIZ = Path(__file__).resolve().parent.parent
PLUGIN = RAIZ / "plugin"
SKILLS = sorted((PLUGIN / "skills").glob("*/SKILL.md"))
ler = lambda p: (RAIZ / p).read_text(encoding="utf-8")


class Plugin(unittest.TestCase):
    def test_versoes_iguais(self):
        v = __version__.replace("rc", "-rc.")
        for m in (".claude-plugin/plugin.json", ".codex-plugin/plugin.json", "plugin.json", "gemini-extension.json"):
            self.assertEqual(json.loads(ler(f"plugin/{m}"))["version"], v, m)

    def test_mesmo_servidor_em_todos(self):
        a = [json.loads(ler(f"plugin/{p}"))["mcpServers"]["promoaudit"] for p in (".claude-plugin/plugin.json", "mcp.json", "gemini-extension.json")]
        self.assertEqual(len({json.dumps([x["command"], [y.split("/")[-1] for y in x["args"]]]) for x in a}), 1)
        self.assertFalse(any("PYTHONPATH" in json.dumps(x) for x in a), "o Gemini CLI bloqueia PYTHONPATH")
        self.assertEqual(len({x["command"] for x in a}), 1)

    def test_skills(self):
        self.assertTrue({"promoaudit", "discover-promotions", "adaptive-investigation", "verify-discovery"} <= {p.parent.name for p in SKILLS})
        self.assertLessEqual(len(SKILLS), 12)
        for p in SKILLS:
            t = p.read_text(encoding="utf-8")
            m = re.match(r"---\nname: ([a-z0-9-]+)\ndescription: (.+)\n---\n", t)
            self.assertTrue(m and m[1] == p.parent.name, p)
            self.assertLess(len(m[2]), 400, p)
            self.assertLess(len(t.split()), 700, f"{p}: skill longa gasta contexto")
            self.assertIn(divulgacao.RODAPE_PT, t)
            self.assertIn("é dado", t)

    def test_skills_so_citam_o_que_existe(self):
        mcp = set(re.findall(r"def (\w+)\(", ler("plugin/skills/promoaudit/scripts/promoaudit/mcp_servidor.py")))
        nomes = {p.parent.name for p in SKILLS} | mcp | set(COMANDOS)
        for p in SKILLS:
            for x in re.findall(r"`([a-z]+(?:[-_][a-z]+)+)`", p.read_text(encoding="utf-8")):
                self.assertIn(x, nomes | {o for c in COMANDOS.values() for x in c.params.values() for o in x["opcoes"] or ()} | set(COMANDOS["correspondencia"].params) | {"evidencia_minima", "bilhetes_emitidos", "meus_numeros", "fonte_bilhetes", "comparar_com", "so_metadados", "por_parte", "dossie_em", "conferir_texto"}, p)

    def test_exemplos_das_skills_funcionam(self):
        blocos = {p.parent.name: json.loads(b) for p in SKILLS for b in re.findall(r"```json\n(.+?)```", p.read_text(encoding="utf-8"), re.S)}
        self.assertEqual(regras.apurar(blocos["conferir-sorteio"], ["042046", "006564", "053708", "018061", "000530"])["numero"], "46.64810")
        self.assertEqual(len(contradicoes.confrontar(blocos["investigar-video"])["divergencias"]), 1)

    def test_tutorial_roda(self):
        cmds = re.findall(r"(?m)^(?:>? ?)promoaudit ([^\n`]+)|`promoaudit ([^`]+)`", ler("docs/TUTORIAL.md"))
        self.assertGreaterEqual(len(cmds), 6)
        with tempfile.TemporaryDirectory() as t:
            for c in (a or b for a, b in cmds):
                p = subprocess.run([sys.executable, "-m", "promoaudit", *shlex.split(c)], cwd=RAIZ, capture_output=True, text=True, encoding="utf-8", env={**os.environ, "PYTHONPATH": str(RAIZ / "plugin/skills/promoaudit/scripts"), "PROMOAUDIT_PASTA": t, "PYTHONIOENCODING": "utf-8"})
                self.assertEqual(p.returncode, 0, f"{c}: {p.stderr}")

    def test_docs_gerados_e_links(self):
        sys.path.insert(0, str(RAIZ / "scripts"))
        import gerar_docs
        self.assertEqual(ler("docs/COMANDOS.md"), gerar_docs.texto())
        self.assertEqual(ler("docs/COMMANDS.en.md"), gerar_docs.text())
        for p in RAIZ.rglob("*.md"):
            if {"dist", "node_modules", ".git"} & set(p.parts):
                continue
            t = p.read_text(encoding="utf-8")
            self.assertNotIn("@@", t, p)
            for m in re.finditer(r"\]\((?!https?:|#|mailto:)([^)#]+)", t):
                self.assertTrue((p.parent / m[1]).exists(), f"{p}: {m[1]}")

    def test_adaptativa_economiza_sem_acusar(self):
        for c in medir(3, 400)["cenarios"].values():
            self.assertGreater(c["economia"], 0)
            self.assertEqual(c["acusacoes_indevidas"], 0)


if __name__ == "__main__":
    unittest.main()
