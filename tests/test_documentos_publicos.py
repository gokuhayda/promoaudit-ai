"""Todo caminho citado nos textos existe, e português e inglês andam juntos."""
import re
import unittest
from pathlib import Path

from promoaudit.comandos import COMANDOS

RAIZ = Path(__file__).resolve().parent.parent
MDS = [p for p in RAIZ.rglob("*.md") if not {".git", "dist", "node_modules"} & set(p.relative_to(RAIZ).parts)]


def ancora(t):
    return re.sub(r"[^\w\- ]", "", re.sub(r"[`*]", "", t).strip().lower()).replace(" ", "-")


class Textos(unittest.TestCase):
    def test_links_locais(self):
        ruim = []
        for p in MDS:
            t = re.sub(r"```.*?```", "", p.read_text(encoding="utf-8"), flags=re.S)
            for u in re.findall(r"\]\(([^)\s]+)\)", t) + re.findall(r'(?:src|srcset|href)="([^"]+)"', t):
                if re.match(r"[a-z]+:", u):
                    continue
                arq, _, anc = u.partition("#")
                alvo = (p.parent / arq).resolve() if arq else p
                if not alvo.exists():
                    ruim.append((p.relative_to(RAIZ).as_posix(), u))
                elif anc and alvo.suffix == ".md" and anc not in {ancora(x) for x in re.findall(r"(?m)^#+ (.+)$", alvo.read_text(encoding="utf-8"))}:
                    ruim.append((p.relative_to(RAIZ).as_posix(), u))
        self.assertEqual(ruim, [])

    def test_par_de_idioma(self):
        for d in ("docs/guias", "docs/academia"):
            pt = {p.stem for p in (RAIZ / d).glob("[1-9]*.md") if not p.stem.endswith(".en")}
            en = {p.stem[:-3] for p in (RAIZ / d).glob("[1-9]*.en.md")}
            self.assertEqual(pt, en, d)

    def test_comandos_citados_existem(self):
        nomes = set(COMANDOS) | {c.ingles for c in COMANDOS.values()} | {"zen", "girar", "apurar", "validar-resposta", "validar-repo", "novo-caso", "selar", "conferir-selo", "hash", "interpretacoes", "comparar-resultado", "mcp", "servidor"}
        for p in MDS:
            for c in re.findall(r"`(?:python3? -m )?promoaudit ([a-z][\w-]+)", p.read_text(encoding="utf-8")) + re.findall(r"(?m)^promoaudit ([a-z][\w-]+)", p.read_text(encoding="utf-8")):
                self.assertIn(c, nomes, p)

    def test_quantidades_citadas(self):
        n = len(list((RAIZ / "plugin/skills").glob("*/SKILL.md")))
        for p in (RAIZ / "docs/INSTALAR.md", RAIZ / "docs/guias/1-claude.md"):
            self.assertEqual({int(x) for x in re.findall(r"(\d+) skills", p.read_text(encoding="utf-8"))}, {n})
