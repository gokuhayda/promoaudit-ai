import tempfile
import unittest
from pathlib import Path

from promoaudit.comandos import Contexto, executar
from promoaudit.contradicoes import confrontar

a = lambda campo, valor, fonte, tipo="texto", **k: {"campo": campo, "valor": valor, "fonte": fonte, "onde": "00:12", "tipo": tipo, **k}


class Contradicoes(unittest.TestCase):
    def test_formas_iguais_nao_sao_contradicao(self):
        r = confrontar([a("Prêmio", "R$ 1.500,00", "vídeo", "dinheiro"), a("premio", "1500", "regulamento", "dinheiro"), a("fim", "31/05/2030", "vídeo", "data"), a("fim", "2030-05-31", "regulamento", "data"),
                        a("séries", "2.500", "vídeo", "numero"), a("séries", 2500, "regulamento", "numero"), a("só aqui", "x", "vídeo")])
        self.assertEqual((r["divergencias"], len(r["coincidem"]), r["em_uma_fonte_so"]), ([], 3, ["só aqui"]))

    def test_divergencia_e_transcricao_incerta(self):
        r = confrontar([a("fim", "2030-05-31", "vídeo", "data"), a("fim", "2030-06-30", "regulamento", "data"), a("desconto", "50%", "vídeo", "percentual", incerto=True), a("desconto", "15", "site", "percentual")])
        self.assertEqual({d["campo"]: d["situacao"] for d in r["divergencias"]}, {"fim": "divergencia", "desconto": "conferir_transcricao"})

    def test_exige_localizador(self):
        for ruim in ([a("x", "1", "v")], [a("x", "1", "v"), {"campo": "x", "valor": "2", "fonte": "y"}], [a("x", "abc", "v", "data"), a("x", "1", "v", "data")]):
            with self.assertRaises(ValueError):
                confrontar(ruim)


class MeusNumeros(unittest.TestCase):
    regra = {"componentes": [{"nome": "n", "digitos": [{"premio": 1, "posicao": 2}, {"premio": 1, "posicao": 1}], "faixa": [0, 99]}], "busca": {"unidade": "n", "sentido": "superior"}}

    def r(self, nums, pub=None):
        with tempfile.TemporaryDirectory() as t:
            r = executar("conferir-numeros", {"regra": self.regra, "numeros": nums, "bilhetes": ["000050"], "publicado": pub}, Contexto(pasta=Path(t)))
            self.assertEqual(list(Path(t).rglob("*")), [], "não pode guardar os números")
            return r

    def test_confere(self):
        self.assertTrue(self.r(["50"])["tem_a_referencia"])
        r = self.r(["10", "55", "70"], "60")
        self.assertEqual((r["mais_perto_na_busca"], r["tem_o_divulgado"]), ({"numero": "55", "posicoes_antes": 5}, False))
        self.assertIn("vem antes", r["atencao"])
        self.assertNotIn("atencao", self.r(["70"], "60"))


if __name__ == "__main__":
    unittest.main()
