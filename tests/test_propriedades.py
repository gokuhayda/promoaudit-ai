"""Propriedades que valem para qualquer entrada, com casos inventados pelo Hypothesis. Pulado quando ele não está instalado."""
import unittest
from fractions import Fraction

try:
    from hypothesis import given, settings, strategies as st
except ImportError:
    raise unittest.SkipTest("hypothesis não instalado") from None

from promoaudit import busca, certificado as C, federal, inferencia, laboratorio as B, linguagem as L, ofertas, pessoal, regras

RAPIDO = settings(max_examples=150, deadline=None, derandomize=True)
SENT = st.sampled_from(["superior", "inferior", "superior_depois_inferior", "inferior_depois_superior", "alternado"])


class Propriedades(unittest.TestCase):
    @RAPIDO
    @given(st.integers(2, 40), st.data(), SENT, st.sampled_from(["superior", "inferior"]))
    def test_posicoes_da_busca_sao_todas_diferentes(self, n, d, s, p):
        i = d.draw(st.integers(0, n - 1))
        v = [x for a in range(n) if (x := busca.antes(n, i, a, s, p)) is not None]
        self.assertEqual(len(v), len(set(v)))
        self.assertEqual(sorted(v), list(range(len(v))))

    @RAPIDO
    @given(st.integers(20, 400), st.integers(2, 60), st.integers(0, 59))
    def test_pesos_somam_todos_os_bilhetes(self, n, h, _):
        r = {"componentes": [{"nome": "cupom", "faixa": [0, h - 1], "digitos": [{"premio": 1, "posicao": 2}, {"premio": 1, "posicao": 1}], "ajuste": "subtrair_ate_caber"}]}
        self.assertEqual(sum(Fraction(*federal.chance(r, n, {"cupom": k})) for k in range(h)), 1)

    @RAPIDO
    @given(st.integers(3, 200), st.data())
    def test_limite_minimo_nunca_passa_do_maximo(self, u, d):
        ms = d.draw(st.sets(st.integers(0, u - 1), min_size=1, max_size=min(8, u)))
        a = d.draw(st.integers(len(ms), u))
        b = d.draw(st.integers(a, u))
        r, s = inferencia.limites_da_chance(u, ms, a, b), inferencia.limites_da_chance(u, ms, a, u)
        self.assertLessEqual(r["minima"], r["maxima"])
        self.assertLessEqual(len(ms) / u, r["minima"])
        self.assertLessEqual(s["minima"], r["minima"])  # saber menos nunca estreita o intervalo

    @RAPIDO
    @given(st.binary(min_size=32, max_size=32), st.binary(max_size=80), st.integers(0, 511))
    def test_assinatura_so_vale_para_o_que_foi_assinado(self, k, m, bit):
        s = bytearray(C.assinar(k, m))
        self.assertTrue(C.assinatura_vale(C.publica(k), m, bytes(s)))
        self.assertFalse(C.assinatura_vale(C.publica(k), m + b"x", bytes(s)))
        s[bit // 8] ^= 1 << bit % 8
        self.assertFalse(C.assinatura_vale(C.publica(k), m, bytes(s)))

    @RAPIDO
    @given(st.binary(max_size=60))
    def test_base58(self, b):
        self.assertEqual(C._de58(C._b58(b)), b)

    @RAPIDO
    @given(st.integers(0, 25), st.integers(0, 25))
    def test_mcnemar_e_simetrico(self, a, b):
        self.assertEqual(B.mcnemar(a, b)["p"], B.mcnemar(b, a)["p"])

    @RAPIDO
    @given(st.text(alphabet="áéãçABCdef ,.\n\t-", max_size=60), st.sampled_from(["\n", " ", "\r\n", "\t", "  "]))
    def test_espaco_nao_muda_a_barreira(self, t, sep):
        ruim = f"{t} A loja cometeu fraude."
        self.assertTrue(L.bloqueios({"t": ruim}))
        self.assertTrue(L.bloqueios({"t": ruim.replace(" ", sep)}))

    @RAPIDO
    @given(st.integers(0, 10 ** 9))
    def test_reais_e_centavos_voltam(self, c):
        self.assertEqual(ofertas.centavos(ofertas.reais(c)), c)

    @RAPIDO
    @given(st.lists(st.integers(0, 99999), min_size=1, max_size=60))
    def test_numeros_pessoais_mantem_zeros(self, ns):
        self.assertEqual(pessoal.ler_numeros("\n".join(f"{n:05d}" for n in ns)), list(dict.fromkeys(f"{n:05d}" for n in ns)))

    @RAPIDO
    @given(st.lists(st.integers(0, 99999), min_size=2, max_size=2), st.integers(1, 40))
    def test_ajuste_cai_na_faixa(self, bs, s):
        r = {"componentes": [{"nome": "serie", "faixa": [0, s - 1], "digitos": [{"premio": 1, "posicao": 2}, {"premio": 2, "posicao": 2}], "ajuste": "subtrair_ate_caber"}]}
        if s >= 1 and len(str(s - 1)) <= 2:
            v = regras.apurar(r, [f"{b:06d}" for b in bs])["valores"]["serie"]
            bruto = int(f"{bs[0]:06d}"[-2] + f"{bs[1]:06d}"[-2])
            self.assertEqual(v, bruto % s)
