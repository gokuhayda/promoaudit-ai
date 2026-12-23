import io
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from harness.quest import jogar
from promoaudit import quest
from promoaudit.cli import main

RAIZ = Path(__file__).resolve().parent.parent


class Quest(unittest.TestCase):
    def test_trilha_publicada(self):
        self.assertEqual(quest.validar(quest.carregar()), [])

    def test_ida_e_volta(self):
        fonte = {"inicio": "x", "etapas": [{"id": "0", "titulo": "t", "resposta": "Não", "abre": "olá, ção", "erradas": ["sim"]}]}
        trilha = quest.gerar(fonte)
        self.assertEqual(jogar(trilha, fonte), [])
        self.assertEqual(quest.abrir(trilha["etapas"][0]["bloco"], " nao. "), "olá, ção")
        self.assertIsNone(quest.abrir(trilha["etapas"][0]["bloco"], "outra"))

    def test_comandos(self):
        s = io.StringIO()
        with redirect_stdout(s):
            self.assertEqual(main(["quest"]), 0)
            self.assertEqual(main(["girar"]), 0)
            self.assertEqual(main(["quest", "00", "errado"]), 1)
            self.assertEqual(main(["quest", "99", "x"]), 1)


if __name__ == "__main__":
    unittest.main()
