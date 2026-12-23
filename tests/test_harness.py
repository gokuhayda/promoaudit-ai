import re
import unittest
from pathlib import Path

from harness.controles import rodar
from promoaudit.regras import apurar

RAIZ = Path(__file__).resolve().parent.parent


class Harness(unittest.TestCase):
    def test_controles_sinteticos(self):
        m = rodar(300, 11)
        self.assertEqual((m["falsos_positivos"], m["falsos_negativos"]), (0, 0))
        self.assertEqual(m["abstencao_correta"], m["sem_lista"])
        self.assertGreater(m["com_erro"], 100)

    def test_subtracao_sucessiva_igual_a_resto(self):
        for tamanho in (7, 360, 1000, 4096):
            regra = {"componentes": [{"nome": "g", "digitos": [{"premio": 1, "posicao": p} for p in (4, 3, 2, 1)],
                                      "faixa": [0, tamanho - 1], "ajuste": "subtrair_ate_caber"}]}
            for v in range(10000):
                self.assertEqual(apurar(regra, [f"{v:06d}"])["valores"]["g"], v % tamanho)

    def test_skills_bem_formadas(self):
        pastas = [p for p in (RAIZ / "lab" / "skills").iterdir() if p.is_dir()]
        self.assertGreater(len(pastas), 0)
        for p in pastas:
            t = (p / "SKILL.md").read_text(encoding="utf-8")
            self.assertRegex(t, rf"\A---\nname: {re.escape(p.name)}\ndescription: .+\n---\n")


if __name__ == "__main__":
    unittest.main()
