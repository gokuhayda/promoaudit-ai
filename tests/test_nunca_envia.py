"""Nenhuma saída pode dizer que enviou, publicou ou protocolou: o programa não faz isso. Lê o código, não só uma amostra."""
import ast
import unittest
from pathlib import Path

PACOTE = Path(__file__).resolve().parent.parent / "plugin/skills/promoaudit/scripts/promoaudit"
CHAVES = {"enviado", "publicado", "protocolado", "comprado"}


class NuncaEnvia(unittest.TestCase):
    def test_o_campo_e_sempre_falso(self):
        n = 0
        for p in PACOTE.glob("*.py"):
            for d in [x for x in ast.walk(ast.parse(p.read_text(encoding="utf-8"))) if isinstance(x, ast.Dict)]:
                for k, v in zip(d.keys, d.values):
                    if isinstance(k, ast.Constant) and k.value in CHAVES and isinstance(v, ast.Constant) and isinstance(v.value, bool):
                        n += 1
                        self.assertIs(v.value, False, f"{p.name}:{v.lineno} {k.value}")
        self.assertGreater(n, 15)

    def test_nao_ha_como_enviar(self):
        """Sem biblioteca de e-mail de saída, sem POST e sem navegador."""
        for p in PACOTE.glob("*.py"):
            t = p.read_text(encoding="utf-8")
            for x in ast.walk(ast.parse(t)):
                nomes = [a.name for a in x.names] if isinstance(x, ast.Import) else [x.module or ""] if isinstance(x, ast.ImportFrom) else []
                self.assertFalse({n.split(".")[0] for n in nomes} & {"smtplib", "requests", "httpx", "webbrowser", "ftplib", "telnetlib"}, p.name)
            self.assertNotRegex(t, r"request\(\s*[\"'](POST|PUT|PATCH|DELETE)", p.name)


if __name__ == "__main__":
    unittest.main()
