"""O que os diretórios do Claude, da OpenAI e do Gemini exigem, até onde dá para conferir sem conta. Regras lidas em 23/12/2026."""
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PLUGIN = RAIZ / "plugin"
J = lambda p: json.loads((RAIZ / p).read_text(encoding="utf-8"))
ARQS = [p for p in PLUGIN.rglob("*") if p.is_file() and "__pycache__" not in p.parts]


class Diretorio(unittest.TestCase):
    def test_lancador_com_versoes_exatas(self):
        t = (PLUGIN / "servidor.py.lock").read_text(encoding="utf-8")
        nomes = re.findall(r'(?m)^name = "([^"]+)"\nversion = "[\w.]+"\nsource = \{ registry = "https://pypi\.org/simple" \}', t)
        self.assertEqual(len(nomes), t.count("[[package]]"))
        self.assertTrue({"mcp", "pypdf", "tzdata"} <= set(nomes))
        self.assertEqual(t.count("url = "), t.count('hash = "sha256:'))
        self.assertEqual(set(re.findall(r'url = "(https://[^/]+)', t)), {"https://files.pythonhosted.org"})
        for f in ("plugin/.claude-plugin/plugin.json", "plugin/mcp.json", "plugin/mcp_config.json", "plugin/gemini-extension.json", "gemini-extension.json"):
            a = J(f)["mcpServers"]["promoaudit"]
            self.assertEqual((a["command"], a["args"][:3], a["args"][-1].split("/")[-1]), ("uv", ["run", "--frozen", "--script"], "servidor.py"), f)
        dep = lambda x: sorted(re.findall(r"(mcp|pypdf)(>=[\d.]+,<\d+)", x))
        self.assertEqual(dep((PLUGIN / "servidor.py").read_text(encoding="utf-8")), dep((RAIZ / "pyproject.toml").read_text(encoding="utf-8")))

    def test_pasta_do_plugin(self):
        t = re.sub(r"```.*?```", "", (PLUGIN / "README.md").read_text(encoding="utf-8"), flags=re.S)
        self.assertGreaterEqual(len(t.split()), 40)
        for host in ("SCPC", "CAIXA", "Diário Oficial", "Planalto", "Internet Archive", "PyPI"):
            self.assertIn(host, t, "o README declara tudo o que o plugin consulta")
        self.assertTrue((PLUGIN / "LICENSE").is_file())
        self.assertLessEqual(len(ARQS), 512)
        for p in ARQS:
            self.assertFalse(p.is_symlink(), p)
            self.assertIn(p.suffix, (".md", ".json", ".py", ".txt", ".lock", ".png", ""), p)
            self.assertLess(p.stat().st_size, 256 * 1024 if p.suffix != ".png" else 5 << 20, p)
            self.assertRegex(p.relative_to(PLUGIN).as_posix(), r"^[A-Za-z0-9._/-]+$")
        self.assertFalse((PLUGIN / "bin").exists() or (PLUGIN / "hooks").exists())
        self.assertFalse([p for p in ARQS if p.name in (".npmrc", "uv.toml", "package.json")])
        m = J("plugin/.claude-plugin/plugin.json")
        self.assertTrue(re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", m["name"]) and all(m[k] for k in ("displayName", "description", "author", "version", "license")))

    def test_gemini_na_raiz(self):
        r, p = J("gemini-extension.json"), J("plugin/gemini-extension.json")
        self.assertEqual({k: r[k] for k in ("name", "version", "description")}, {k: p[k] for k in ("name", "version", "description")})
        self.assertTrue((RAIZ / r["contextFileName"]).is_file())
        self.assertTrue((RAIZ / r["mcpServers"]["promoaudit"]["args"][-1].replace("${extensionPath}/", "")).is_file())

    def test_skill_sozinha_traz_o_motor(self):
        """No bate-papo do Claude só a pasta da skill é copiada. Na rc.3 o motor ficava fora dela."""
        with tempfile.TemporaryDirectory() as t:
            shutil.copytree(PLUGIN / "skills/promoaudit", Path(t) / "s", ignore=shutil.ignore_patterns("__pycache__"))
            regra = {"componentes": [{"nome": "s", "digitos": [{"premio": 1, "posicao": 2}, {"premio": 1, "posicao": 1}], "faixa": [0, 99]}]}
            p = subprocess.run([sys.executable, "-I", str(Path(t) / "s/scripts/rodar.py"), "calcular", "--regra", json.dumps(regra), "--bilhetes", "000042", "--json"], cwd=t, capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(json.loads(p.stdout)["referencia"], "42", p.stderr)
        t = (PLUGIN / "skills/promoaudit/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("${CLAUDE_SKILL_DIR}/scripts/rodar.py", t)
        for p in (PLUGIN / "skills").glob("*/SKILL.md"):
            self.assertIn("`promoaudit`" if p.parent.name != "promoaudit" else "rodar.py", p.read_text(encoding="utf-8"), p)

    def test_licencas_conhecidas(self):
        lic = J("scripts/licencas.json")
        nomes = set(re.findall(r'(?m)^name = "([^"]+)"', (PLUGIN / "servidor.py.lock").read_text(encoding="utf-8")))
        self.assertEqual(nomes - set(lic), {"pywin32", "httpx2-jsfetch"})
        self.assertFalse([k for k, v in lic.items() if re.search(r"GPL|^$", v)])


class Anotacoes(unittest.TestCase):
    def test_todas_as_ferramentas_declaram_as_tres(self):
        try:
            import mcp  # noqa: F401
        except ImportError:
            self.skipTest("extra mcp não instalado")
        import asyncio

        from promoaudit.mcp_servidor import criar
        for f in asyncio.run(criar().list_tools()):
            a = f.annotations
            for k in ("read_only_hint", "destructive_hint", "open_world_hint"):
                v = getattr(a, k, None) if hasattr(a, k) else getattr(a, re.sub(r"_(\w)", lambda m: m[1].upper(), k))
                self.assertIsInstance(v, bool, (f.name, k))


if __name__ == "__main__":
    unittest.main()
