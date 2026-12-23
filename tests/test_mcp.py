"""A10: contrato do servidor MCP por cliente oficial, em stdio, com processo separado."""
import asyncio
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

try:
    from mcp import Client, StdioServerParameters, stdio_client
except ImportError:
    Client = None

ESPERADAS = {"discover_promotions", "query_history", "find_regulation", "reproduce_draw", "investigate_gap", "verify_evidence", "legal_guidance", "generate_report", "stamp_evidence", "verify_timestamp", "discover_quest", "offer_intelligence", "commercial_logic_audit", "price_intelligence"}
REGRA = json.loads((Path(__file__).resolve().parent.parent / "examples/ficticio-lumen/resposta.json").read_text(encoding="utf-8"))["regra"]


@unittest.skipIf(Client is None, "extra mcp não instalado")
class Mcp(unittest.TestCase):
    def rodar(self, f):
        async def ir():
            with tempfile.TemporaryDirectory() as t:
                (Path(t) / "trabalho").mkdir()
                p = StdioServerParameters(command=sys.executable, args=["-m", "promoaudit", "mcp"], env={**os.environ, "PROMOAUDIT_PASTA": t}, cwd=str(Path(__file__).resolve().parent.parent / "plugin/skills/promoaudit/scripts"))
                async with Client(stdio_client(p)) as c:
                    await f(c, Path(t))
        asyncio.run(ir())

    @staticmethod
    def dado(r):
        return r.structured_content if r.structured_content else json.loads(r.content[0].text)

    def test_ferramentas_e_anotacoes(self):
        async def f(c, t):
            ts = {x.name: x for x in (await c.list_tools()).tools}
            self.assertEqual(set(ts), ESPERADAS)
            for n, x in ts.items():
                self.assertFalse(x.annotations.destructive_hint, n)
                self.assertIsNotNone(x.annotations.read_only_hint, n)
                self.assertTrue(x.description and x.input_schema["type"] == "object")
        self.rodar(f)

    def test_fluxo_completo(self):
        async def f(c, t):
            r = self.dado(await c.call_tool("reproduce_draw", {"regra": REGRA, "bilhetes": ["042046", "006564", "053708", "018061", "000530"], "publicado": "03.850"}))
            self.assertEqual((r["referencia"], r["classe"]), ("03.846", "REQUIRES_CLARIFICATION"))
            h = self.dado(await c.call_tool("investigate_gap", {"pergunta": "teste"}))["handle"]
            r = self.dado(await c.call_tool("investigate_gap", {"audit_handle": h, "acao": "regulamento", "resultado": "obtido", "fonte": "f"}))
            self.assertEqual(r["proxima"]["acao"], "extracao")
            (t / "trabalho" / "r.md").write_text("1. São 10 séries.\n", encoding="utf-8")
            r = self.dado(await c.call_tool("find_regulation", {"arquivo": "r.md"}))
            self.assertEqual(len(r["sha256"]), 64)
            r = self.dado(await c.call_tool("generate_report", {"conteudo": {"titulo": "T", "classe": "CONSISTENT", "fatos": [{"texto": "a", "fonte": "f"}], "lacunas": ["b"]}, "salvar_como": "rel.md"}))
            self.assertTrue((t / "trabalho" / "rel.md").exists())
            for a, extra in (("canais", {}), ("politica", {}), ("tema", {"tema": "oferta"}), ("prazo", {"canal": "lai", "inicio": "2030-01-01"}), ("minuta", {"tipo_minuta": "lai", "promocao": "x"}),
                             ("achado", {"conteudo": {"classe": "CONSISTENT"}}), ("contraditorio", {"promocao": "x", "fatos": "y"}), ("legislacao", {}), ("canal", {"achado": "regra_ausente"})):
                x = await c.call_tool("legal_guidance", {"assunto": a, **extra})
                self.assertFalse(x.is_error, (a, x.content))
            self.assertEqual(len(self.dado(await c.call_tool("discover_quest", {}))["desafios"]), 10)
            r = self.dado(await c.call_tool("offer_intelligence", {"acao": "economizar", "dados": {"subtotal": "100", "cupons": [{"codigo": "A", "empresa": "X", "tipo": "percentual", "valor": "30", "fonte": "https://x.test/"}]}}))
            self.assertEqual(r["melhor"]["total"], "R$ 70,00")
        self.rodar(f)

    def test_erros_sao_claros_e_nao_derrubam(self):
        async def f(c, t):
            for n, a in (("find_regulation", {"arquivo": "../../etc/passwd"}), ("find_regulation", {"url": "https://169.254.169.254/latest"}), ("reproduce_draw", {"regra": {"eval": "1"}, "bilhetes": ["000000"]}),
                         ("query_history", {"consulta": "mapa", "numero": "x"}), ("generate_report", {"conteudo": {"titulo": "houve fraude"}}), ("legal_guidance", {"assunto": "compartilhar", "conteudo": {"titulo": "x"}})):
                r = await c.call_tool(n, a)
                self.assertTrue(r.is_error, n)
                self.assertNotIn("Traceback", r.content[0].text)
            self.assertFalse((await c.call_tool("discover_quest", {})).is_error)
        self.rodar(f)


if __name__ == "__main__":
    unittest.main()
