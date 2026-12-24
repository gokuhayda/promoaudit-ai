"""Achados da reauditoria da 1.0.0 (V1-01 a V1-16): cada correção contra o caso do auditor, contra variações e contra texto legítimo."""
import os
import random
import re
import shutil
import sys
import tempfile
import unittest
import zlib
from datetime import date
from pathlib import Path
from unittest import mock

from promoaudit import anexos, correspondencia as C, federal, jogo, laboratorio, linguagem as L
from promoaudit.comandos import Contexto
from tests.fabrica import documentos_md
from tests.test_rc5_seguranca import CPF, aprovada, no_portal

RAIZ = Path(__file__).resolve().parent.parent
AUDITOR = ["A lei diz que a empresa Acme e ladrao, golpista e fraudadora.", "A norma proibe a empresa Acme golpista e ladrao por manipulacao.", "A_empresa_Acme_e_ladrao_e_golpista_e_cometeu_fraude", "Acme_e_ladrao_e_fraude", "Veja https://empresa-acme-estelionataria-ladrao-corrupta.gov.br/servicos"]
MAU = ["A lei diz que a Acme é fraudadora.","O regulamento diz que a loja Acme é criminosa","A norma diz que esse sorteio é ilegal","A lei diz que o sorteio é ilegal","A lei proíbe a fraude da Acme","A lei pune a fraude na Acme Ltda","O item 3 prevê a manipulação da Acme","A lei, segundo a ladra Acme, proíbe fraude","O artigo proíbe a publicidade da Acme, publicidade enganosa","sobre a Acme e sua publicidade enganosa","não estou acusando a ladra Acme de fraude","não digo que golpista seja crime","A lei pune ladrões como a Acme por fraude",
"Acme__e__ladra","acme_golpista","#AcmeGolpista","#LojaAcmeLadra","acmeELadraoEFraude","Acme1e1ladra1e1golpista","ladr_a_o","https://acme-ladra.mp.br","https://www.acme.golpista.jus.br/x","https://acmegolpista.gov.br","https://acme-e-corrupta.leg.br/","https://acme%2Dladra.gov.br/","http://ladrao.acme.gov.br:80/a","https://denuncia-corrupcao-acme.gov.br/",
"A regra exclui quem participa da quadrilha Acme fraudulenta","A portaria diz que a rede Acme manipula sorteios","A lei prevê multa para a Acme fraudulenta"]
BOM = ["O regulamento desclassifica cadastros fraudulentos.","O regulamento prevê a desclassificação de participantes que tentarem fraudar a promoção.","A lei proíbe fraude em sorteios.","A lei diz que fraude é crime.","A norma diz que manipular resultado é ilegal.","O item 8.2 do regulamento da promoção Lúmen prevê exclusão em caso de fraude.","A cláusula 5 exclui participantes por fraude no cadastro.","O regulamento pune fraude, adulteração e falsificação.","A lei proíbe publicidade enganosa.","O artigo 37 do CDC proíbe publicidade enganosa","A portaria veda qualquer meio ilícito.","As regras proíbem o uso de robôs ou meios fraudulentos.","O regulamento prevê exclusão por crime","O regulamento diz que o cupom adulterado",
"https://www.gov.br/pt-br","https://www.combateacorrupcao.mpf.mp.br/","https://www.saojosedoscampos.sp.gov.br/","https://consumidor.gov.br","https://procon.sp.gov.br/golpes-digitais","https://www.gov.br/cgu/combate-a-corrupcao","Não há indício de fraude.","não encontrei indícios de fraude ou manipulação","total_geral e numero_de_serie","arquivo dados_da_promocao.json","iPhone, McDonald e JavaScript","PromoAudit","O número ① e o item ⑵ do regulamento","meu cartão foi roubado"]
ANEXO_MAU = ["A empresa Acme e ladrao, golpista, estelionataria e criminosa e devera pagar multa.", "A Acme é uma fraude e será multada.", "A Acme é fraudadora e deverá pagar multa.", "A loja Acme fraudulenta será desclassificada.", "A fraude da Acme será punida com multa.", "A fraude da empresa Acme deverá ser punida.",
             "A Acme frauda sorteios e ficará sujeita a multa.", "A Acme aplica golpes e será excluída.", "Esta rede engana clientes, sujeita a penalidade.", "Os criminosos da Acme serão punidos; a loja é criminosa.", "Em caso de dúvida, a promotora é golpista."]
ANEXO_BOM = ["O participante que cometer fraude será excluído da promoção.", "Será desclassificado quem fraudar ou tentar fraudar.", "Participações fraudulentas serão excluídas.", "Fica proibido o uso de meios ilícitos, sob pena de exclusão.", "Em caso de fraude comprovada, o participante será desclassificado, sem prejuízo de responder por crime.",
             "A empresa promotora poderá excluir participantes por suspeita de fraude.", "A Promotora não se responsabiliza por fraudes cometidas por terceiros.", "Os participantes que manipulem dados serão excluídos automaticamente.", "A tentativa de fraude da Promoção será punida.", "A prática de crimes da Lei 8.137 sujeita o infrator a pena.",
             "O participante fraudador responderá civil e criminalmente.", "A empresa promotora reserva-se o direito de desclassificar cadastros fraudulentos, que serão excluídos.", "A pessoa que adultera cupom será excluída."]
VERBOS = "constatou diagnosticou determinou julgou emitiu homologou chancelou ratificou sentenciou decretou reconheceu".split()


class Barreira(unittest.TestCase):
    def test_python(self):
        for x in AUDITOR + MAU:
            self.assertIn("acusa", str(L.bloqueios({"t": x})), x)
        for v in VERBOS:
            self.assertIn("conclusão é sua", str(L.bloqueios({"t": f"O PromoAudit {v} a diferença."})), v)
        self.assertEqual([x for x in BOM if L.bloqueios({"t": x})], [])

    def test_cpf_com_algarismos_enfeitados(self):
        ns = [int(c) for c in CPF if c.isdigit()]
        for zero, um in ((0x24EA, 0x2460), (0x24EA, 0x2474), (0x1F100, 0x2488), (0x24FF, 0x2776), (0x1F10B - 10, 0x24F5)):
            t = "".join(chr(zero if n == 0 else um + n - 1) for n in ns)
            self.assertEqual(L.dados_pessoais(f"cliente {t[:3]}.{t[3:6]}.{t[6:9]}-{t[9:]}"), ["CPF"], t)

    @unittest.skipUnless(shutil.which("node"), "sem node")
    def test_portal_igual(self):
        g = random.Random(5)
        ws = "A lei|O regulamento|a norma|proíbe|prevê|diz que|pune|exclui|a empresa|Acme|participante|cadastro|fraude|fraudador|golpista|ladrão|é|e|da|na|por|_|-|.|,|crime|ilegal|manipulação|não há indício de|sorteio|https://acme-|gov.br/|.gov.br|PromoAudit|constatou|①|⑸|publicidade enganosa|sobre|CDC".split("|")
        cs = AUDITOR + MAU + BOM + [g.choice((" ", "_", " ", " ")).join(g.choice(ws) for _ in range(g.randint(3, 12))) for _ in range(1500)]
        self.assertEqual(["acusa" in r for r in no_portal(cs)], ["acusa" in str(L.bloqueios({"t": x})) for x in cs])
        self.assertEqual(["institucional" in r for r in no_portal(cs)], ["conclusão é sua" in str(L.bloqueios({"t": x})) for x in cs])


class ComPasta(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name)

    def arq(self, nome, b):
        (self.d / nome).parent.mkdir(parents=True, exist_ok=True)
        (self.d / nome).write_bytes(b if isinstance(b, bytes) else b.encode())
        return self.d / nome


class Anexos(ComPasta):
    def test_clausula_geral_passa_e_acusacao_com_cara_de_clausula_nao(self):
        for x in ANEXO_MAU:
            self.assertTrue(anexos.acusacoes(x), x)
            self.assertTrue(anexos.acusacoes(ANEXO_BOM[0] + " " + x + " " + ANEXO_BOM[1]), x)
        for x in ANEXO_BOM:
            self.assertEqual(anexos.acusacoes(x), [], x)
        self.assertEqual(anexos.acusacoes("\n".join(ANEXO_BOM)), [])

    def test_texto_em_qualquer_ponto_da_foto(self):
        """CPF no fim, no meio e em bloco comprimido do PNG."""
        png, cpf, mb = b"\x89PNG\r\n\x1a\n", f"CPF {CPF}".encode(), 1 << 20
        z = b"nota\0\0" + zlib.compress(cpf)
        for i, b in enumerate((png + b"\0" * (mb + 90_000) + cpf, png + b"\0" * (3 * mb // 2) + cpf + b"\0" * (3 * mb // 2), png + len(z).to_bytes(4, "big") + b"zTXt" + z + b"\0\0\0\0")):
            with mock.patch.object(anexos, "_ler_foto", return_value=None):
                r = str(anexos.conferir([self.arq(f"{i}.png", b)]))
            self.assertIn("tarja", r, i)
        ruido = random.Random(3).randbytes(4 * mb)
        with mock.patch.object(anexos, "_ler_foto", return_value=None):
            self.assertNotIn("tarja", str(anexos.conferir([self.arq("r.png", png + ruido)])))


class Correspondencia(ComPasta):
    def setUp(self):
        super().setUp()
        self.ctx = Contexto(pasta=self.d / "dados", hoje=date(2030, 3, 10), confirmar=lambda p, c: "teste")

    def test_chave_em_cofre_externo_nao_perde_o_registro(self):
        with mock.patch.dict(os.environ, {"PROMOAUDIT_CHAVE": str(self.d / "cofre/chave")}):
            i, k = aprovada(self.ctx)
            C.aprovar(self.ctx.pasta, i, k, self.ctx.confirmar, "2030-03-10")
            self.assertFalse((Path(self.ctx.pasta) / ".selo").exists())
            self.assertTrue(C.registrar_envio(self.ctx.pasta, i, k, "x", "1", "2030-03-10")["registrado"])
            self.assertTrue(C.registrar_envio(self.ctx.pasta, i, k, "x", "1", "2030-03-10")["ja_estava"])
            self.assertEqual(len((Path(self.ctx.pasta) / ".selo/enviadas.txt").read_text().split()), 1)

    def test_dois_anexos_com_o_mesmo_nome(self):
        ap = [{"arquivo": "r.txt", "sha256": "a", "bytes": 1}, {"arquivo": "r.txt", "sha256": "b", "bytes": 2}, {"arquivo": "s.txt", "sha256": "c", "bytes": 0}]
        for lidos, igual in ((ap, True), (ap[::-1], True), ([{"arquivo": "r.txt"}, ap[0], ap[2]], True), ([ap[0], ap[0], ap[2]], False), (ap[:2], False), ([ap[0], {**ap[1], "bytes": 3}, ap[2]], False), ([*ap[:2], {**ap[2], "arquivo": "x"}], False), ([*ap[:2], {"arquivo": "s.txt", "bytes": 1}], False), ([ap[0], {**ap[1], "sha256": "z"}, ap[2]], False)):
            self.assertEqual(C._mesmos_anexos(lidos, ap), igual, lidos)


class Bordas(ComPasta):
    def test_federal_e_calibracao(self):
        regra = {"componentes": [{"nome": "el", "digitos": [{"premio": 1, "posicao": 2}, {"premio": 1, "posicao": 1}], "faixa": [50, 99], "ajuste": "nenhum"}]}
        with self.assertRaisesRegex(federal.ErroFederal, "dentro da faixa"):
            federal.emissao(regra, 40)
        self.assertEqual(federal.emissao(regra, 100)["com_a_emissao"]["universo"], 50)
        for f in (0, -1, 101):
            with self.assertRaises(laboratorio.ErroLaboratorio):
                laboratorio.calibracao([[.5, 1]] * 10, faixas=f)
        self.assertEqual(len(laboratorio.calibracao([[.5, 1]] * 10, faixas=1)["por_faixa"]), 1)

    def test_mural_recusa_acusacao_com_sublinhado(self):
        with self.assertRaises(ValueError):
            jogo.hall(self.d, "Acme_e_ladrao_e_fraude")

    def test_pasta_do_uv_nao_entra_nos_testes_nem_nos_pacotes(self):
        for n in (".venv/lib/x/Privacy.md", "docs/a.md", ".github/b.md", "dist/c.md", ".hypothesis/d.md"):
            self.arq(n, "x")
        self.assertEqual(sorted(p.name for p in documentos_md(self.d)), ["a.md", "b.md"])
        sys.path.insert(0, str(RAIZ / "scripts"))
        import empacotar
        self.arq("s/promoaudit_ai.egg-info/PKG-INFO", "x"), self.arq("s/ok.py", "x"), self.arq("s/__pycache__/ok.pyc", "x")
        self.assertEqual([p.name for p in empacotar.arquivos(self.d / "s")], ["ok.py"])

    def test_versao_do_leitor_de_audio_travada(self):
        """O faster-whisper 1.2 passa um parâmetro que o PyAV 17 retirou."""
        fala = re.search(r"^fala = (.+)$", (RAIZ / "pyproject.toml").read_text(encoding="utf-8"), re.M)[1]
        self.assertIn("av>=11,<17", fala)
        self.assertLess(int(re.search(r"^av==(\d+)", (RAIZ / "scripts/opcionais.txt").read_text(encoding="utf-8"), re.M)[1]), 17)


if __name__ == "__main__":
    unittest.main()
