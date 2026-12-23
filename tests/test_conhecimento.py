"""O que se aprende num caso só vira capacidade com tipo, código e teste que exista. Ver specs/CONHECIMENTO.md."""
import importlib
import json
import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


class Conhecimento(unittest.TestCase):
    D = json.loads((RAIZ / "lab/conhecimento.json").read_text(encoding="utf-8"))

    def test_itens(self):
        ids = [x["id"] for x in self.D["itens"]]
        self.assertEqual(len(ids), len(set(ids)))
        for x in self.D["itens"]:
            self.assertIn(x["tipo"], self.D["tipos"], x["id"])
            self.assertNotIn(x["tipo"], ("especifico_de_caso", "hipotese_em_investigacao"), x["id"])
            if x["tipo"] in ("heuristica_experimental", "regra_temporal"):
                self.assertTrue(x["limite"], x["id"])
            if x["tipo"] == "regra_temporal":
                self.assertRegex(x["limite"], r"\d{2}/\d{2}/\d{4}")
            self.assertTrue(x["testes"], x["id"])
            for t in x["testes"]:
                mod, cls, m = t.rsplit(".", 2)
                self.assertTrue(hasattr(getattr(importlib.import_module(mod), cls), m), t)
            for parte in x["codigo"].split("; "):
                arq, _, nomes = parte.partition(": ")
                fonte = (RAIZ / "plugin/skills/promoaudit/scripts/promoaudit" / arq).read_text(encoding="utf-8")
                for n in filter(None, nomes.split(", ")):
                    self.assertRegex(fonte, rf"(?m)^(def {re.escape(n)}\(|{re.escape(n)} = )", f"{x['id']}: {n}")


if __name__ == "__main__":
    unittest.main()
