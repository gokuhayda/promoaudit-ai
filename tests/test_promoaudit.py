import io
import json
import random
import tempfile
import unittest
from contextlib import redirect_stdout
from math import comb
from pathlib import Path

from promoaudit.busca import antes, contemplado, prob_nenhum_antes
from promoaudit.casos import (carregar_extracoes, conferir_selo, criar_selo, ler_json, validar_caso,
                              validar_extracoes, validar_resposta)
from promoaudit.cli import classificar, main
from promoaudit.regras import ErroRegra, apurar, ler_numero

RAIZ = Path(__file__).resolve().parent.parent
EX = RAIZ / "examples" / "ficticio-lumen" / "resposta.json"


def percurso(n, i0, sentido, primeiro, circular):
    """Referência por força bruta: lista a ordem de exame."""
    ordem = [i0]
    for d in range(1, n):
        lados = {"alternado": [primeiro, "superior" if primeiro == "inferior" else "inferior"]}.get(sentido, [sentido])
        for lado in lados:
            j = i0 - d if lado == "inferior" else i0 + d
            if circular:
                j %= n
            if 0 <= j < n and j not in ordem:
                ordem.append(j)
    return ordem


class Busca(unittest.TestCase):
    def test_formula_igual_forca_bruta(self):
        for n in (1, 2, 5, 6, 9):
            for i0 in range(n):
                for s in ("alternado", "inferior", "superior"):
                    for p in ("inferior", "superior"):
                        for c in (False, True):
                            o = percurso(n, i0, s, p, c)
                            for alvo in range(n):
                                esperado = o.index(alvo) if alvo in o else None
                                self.assertEqual(antes(n, i0, alvo, s, p, c), esperado, (n, i0, alvo, s, p, c))

    def test_probabilidade_exata(self):
        for u, a, n in ((20, 5, 4), (50, 0, 9), (30, 28, 3), (1000, 100, 7)):
            exato = comb(u - 1 - a, n - 1) / comb(u - 1, n - 1)
            self.assertAlmostEqual(prob_nenhum_antes(u, a, n), exato, places=9)


class Regras(unittest.TestCase):
    def setUp(self):
        self.r = ler_json(EX)
        self.ext = carregar_extracoes(RAIZ)

    def test_exemplo(self):
        self.assertEqual(validar_resposta(self.r, self.ext), [])

    def test_ajuste_nas_bordas(self):
        regra = {"componentes": [{"nome": "g", "digitos": [{"premio": 1, "posicao": 2}, {"premio": 1, "posicao": 1}],
                                  "faixa": [1, 30], "ajuste": "subtrair_ate_caber"}]}
        for fim, esp in (("01", "01"), ("30", "30"), ("31", "01"), ("60", "30"), ("61", "01"), ("99", "09")):
            self.assertEqual(apurar(regra, ["0000" + fim])["numero"], esp)
        with self.assertRaises(ErroRegra):
            apurar(regra, ["000000"])

    def test_zeros_a_esquerda_sao_exigidos(self):
        with self.assertRaises(ErroRegra):
            apurar(self.r["regra"], [530, 1, 2, 3, 4])

    def test_numero_incoerente_e_recusado(self):
        self.r["numero_referencia"] = "01.000"
        self.assertTrue(validar_resposta(self.r, self.ext))

    def test_justificativa_exige_localizador(self):
        self.r["justificativas"] = [{"decisao": "x"}]
        self.assertTrue(validar_resposta(self.r, self.ext))


class Classes(unittest.TestCase):
    def setUp(self):
        self.regra = ler_json(EX)["regra"]
        self.base = ler_numero(self.regra, "03.846")

    def c(self, pub, lista=None):
        lista = None if lista is None else [ler_numero(self.regra, x) for x in lista]
        return classificar(self.regra, self.base, pub, lista)[0]

    def test_taxonomia(self):
        self.assertEqual(self.c(None), "INSUFFICIENT_DATA")
        self.assertEqual(self.c("03.846"), "CONSISTENT")
        self.assertEqual(self.c("03.850"), "REQUIRES_CLARIFICATION")
        self.assertEqual(self.c("99.850"), "REQUIRES_CLARIFICATION")
        self.assertEqual(self.c("03.850", ["03.850", "03.100"]), "CONSISTENT")
        self.assertEqual(self.c("03.850", ["03.850", "03.848"]), "INCONSISTENT_RULE")
        self.assertEqual(self.c("03.846", ["03.850"]), "INCONSISTENT_RULE")

    def test_contemplado_simulado(self):
        rnd = random.Random(7)
        lista = [{"grupo": 3, "cupom": rnd.randrange(1000)} for _ in range(40)]
        acima = [v["cupom"] for v in lista if v["cupom"] >= 846]
        self.assertEqual(contemplado(self.regra, self.base, lista)["cupom"], min(acima))


class Integridade(unittest.TestCase):
    def test_repositorio(self):
        self.assertEqual(validar_extracoes(RAIZ), [])
        for p in (RAIZ / "case_studies").iterdir():
            if p.is_dir() and not p.name.startswith("_"):
                self.assertEqual(validar_caso(p, RAIZ), [], p.name)

    def test_fase_cega_recusa_spoiler(self):
        with tempfile.TemporaryDirectory() as t:
            caso = {**ler_json(RAIZ / "case_studies" / "_modelo" / "caso.json"), "id": "000-x", "titulo": "x", "promotora": "x",
                    "documentos": [{"tipo": "regulamento", "url": "https://exemplo.test/r.pdf"}], "extracoes": [90001]}
            caso["fase"] = "cega"
            caso["resultado_publicado"] = "x"
            Path(t, "caso.json").write_text(json.dumps(caso), encoding="utf-8")
            Path(t, "spoiler.md").write_text("x", encoding="utf-8")
            self.assertEqual(len(validar_caso(t, RAIZ)), 2)

    def test_selo(self):
        with tempfile.TemporaryDirectory() as t:
            f = Path(t, "r.json")
            f.write_text("a", encoding="utf-8")
            selo, sal = criar_selo(f)
            self.assertTrue(conferir_selo(f, sal, selo))
            f.write_text("b", encoding="utf-8")
            self.assertFalse(conferir_selo(f, sal, selo))

    def test_cli(self):
        s = io.StringIO()
        with redirect_stdout(s):
            self.assertEqual(main(["validar-repo"]), 0)
            self.assertEqual(main(["validar-resposta", str(EX)]), 0)
            self.assertEqual(main(["comparar", str(EX), "--publicado", "03.850"]), 0)
            self.assertEqual(main(["apurar", "nao-existe.json"]), 1)
        self.assertIn("REQUIRES_CLARIFICATION", s.getvalue())


if __name__ == "__main__":
    unittest.main()
