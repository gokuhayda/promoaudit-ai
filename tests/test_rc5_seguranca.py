"""Achados RC4-01 a RC4-07, RC4-10 a RC4-12 da reauditoria independente: todos os casos davam errado na rc.4."""
import bz2
import gzip
import io
import json
import lzma
import os
import re
import shutil
import subprocess
import tarfile
import tempfile
import unittest
import zipfile
from datetime import date
from pathlib import Path
from unittest import mock

from promoaudit import anexos, correspondencia as C, linguagem as L
from promoaudit.comandos import Contexto, executar
from tests.fabrica import pdf

RAIZ = Path(__file__).resolve().parent.parent
CPF, SAC = "529.982." + "247-25", "sac@lojainventada.com.br"
ATRIBUI = ["O PromoAudit\ncomprovou a irregularidade no sorteio.", "O PromoAudit, ferramenta independente de auditoria estatística avançada, comprovou a irregularidade.", "O PromoAudit\n\ncomprovou o erro", "O PromoAudit\r\ncomprovou o erro", "- O PromoAudit\n- comprovou o erro",
           "O PromoAudit AI (v1.0), usado aqui com todos os documentos que a loja publicou no site, confirmou o erro", "O erro foi comprovado, depois de análise dos cinco bilhetes, pelo PromoAudit", "PromoAudit, the open tool that anybody can run at home without paying, proved the mistake"]
ACUSA = ["https://www.gov.br/fraude-em-sorteios-da-acme", "https://www.gov.br/denuncia-de-fraude-na-acme-ltda", "https://www.gov.br/acme/fraude-em-sorteios", "https://www.gov.br/golpes-contra-a-acme", "https://www.gov.br/x?q=%66raude-em-sorteios-acme", "https://www.gov.br/fraude-em-sorteios/12345678000190", "https://www.gov.br/%2566raude-em-sorteios-acme",
         "A loja e um ladr&atilde;o no sorteio.", "Houve trapa&ccedil;a.", "A empresa agiu de m&aacute;-f&eacute;.", "Estelionat&aacute;rio na promocao.", "ladr&atildeo", "ladr&#xe3;o", "fra&#0;ude", "f&#114aude",
         "O prêmio foi para um ganhador laranja.", "Trata-se de um ganhador fantasma.", "Falso sorteio promovido pela loja.", "Sorteio fake sem entrega de prêmio.", "praticou um delito grave", "Configura pirâmide financeira e esquema ponzi.", "Houve sonegação e extorsão dos clientes.", "Armaram um cambalacho no sorteio.", "fizeram todos de bobos", "fake winner"]
LIVRE = ["Usei o PromoAudit para conferir o cálculo do sorteio.", "O PromoAudit é um programa aberto; a loja confirmou o recebimento.", "O cálculo que fiz com o PromoAudit difere do número que a loja divulgou e a promotora confirmou por e-mail.", "O PromoAudit, ferramenta aberta, não comprova irregularidade.",
         "O PromoAudit AI pode cometer erros. Verifique os resultados em fontes oficiais.", "O cupom laranja vale 10%", "A camisa é laranja", "Empresa inventada", "O regulamento prevê exclusão por delito", "Não há indício de extorsão", "# PromoAudit AI\n\nO número confirmado pela loja é 10", "Feito com PromoAudit AI\n- fato 1: a loja informou o número",
         "https://www.gov.br/fazenda/pt-br/assuntos/noticias/2026/agosto/prevencao-a-fraudes-em-sorteios", "https://www.gov.br/pt-br/golpes-digitais", "https://www.gov.br/fazenda/fraude-em-sorteios", "Fiz a conta com o PromoAudit, programa gratuito, e o resultado foi diferente do que a empresa mostrou."]


def no_portal(cs):
    c = "const fs=require('fs'),L=require(process.argv[1]),i=JSON.parse(fs.readFileSync(0));L.carregar(i.p);console.log(JSON.stringify(i.c.map(c=>L.bloqueios({t:c}).map(x=>x[0]))))"
    return json.loads(subprocess.run(["node", "-e", c, str(RAIZ / "portal/js/linguagem.js")], input=json.dumps({"p": L.padroes_js(), "c": cs}), text=True, capture_output=True, check=True).stdout)


class A21(unittest.TestCase):
    def test_python(self):
        for x in ATRIBUI:
            self.assertIn("conclusão é sua", str(L.bloqueios({"t": x})), x)
        for x in ACUSA:
            self.assertIn("acusa", str(L.bloqueios({"t": x})), x)
        self.assertEqual([x for x in LIVRE if L.bloqueios({"t": x})], [])

    @unittest.skipUnless(shutil.which("node"), "sem node")
    def test_portal_igual(self):
        self.assertTrue(all("institucional" in r for r in no_portal(ATRIBUI)))
        self.assertTrue(all("acusa" in r for r in no_portal(ACUSA)), list(zip(ACUSA, no_portal(ACUSA))))
        self.assertEqual([x for x, r in zip(LIVRE, no_portal(LIVRE)) if r], [])

    @unittest.skipUnless(shutil.which("node"), "sem node")
    def test_toda_entidade_html5_decide_igual(self):
        import html.entities
        cs = [f"a loja frau&{n}de tudo" for n in sorted(html.entities.html5)] + [f"fr&#{n};ude" for n in (*range(0, 260), 0x130, 0xD800, 0x110000, 0xFFFF)]
        self.assertEqual([bool(r) for r in no_portal(cs)], [bool(L.bloqueios({"t": x})) for x in cs])


def aprovada(ctx, **k):
    i = executar("caso-administrativo", {"acao": "abrir", "assunto": "Apuração", "canal": "promotora", "promocao": "Festa", "pedidos": [{"id": "1", "texto": "ata"}]}, ctx)["id"]
    r = executar("correspondencia", {"acao": "redigir", "caso": i, "para": SAC, "fatos": "Vi o número.", "nome": "Ana Lima", "empresa": "Lume", "certificado": "0", **k}, ctx)
    return i, r["codigo"]


class Selo(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.t = Path(t.name)
        self.ctx = Contexto(pasta=self.t, hoje=date(2030, 3, 10), confirmar=lambda p, c: "teste")

    def mexer(self, i, **v):
        a = self.t / "manifestacoes" / f"{i}.json"
        d = json.loads(a.read_text(encoding="utf-8"))
        d["mensagens"][-1].update(v)
        a.write_text(json.dumps(d), encoding="utf-8")

    def test_aprovacao_forjada_no_disco(self):
        i, k = aprovada(self.ctx)
        self.mexer(i, estado="aprovada", aprovada_em="2030-03-10", valida_ate="2099-12-31", confirmacao="forjada")
        self.assertRaisesRegex(C.ErroCorrespondencia, "Aprove de novo", C.exportar, self.t, i, k, "2030-03-10")
        self.assertRaisesRegex(C.ErroCorrespondencia, "Aprove de novo", C.registrar_envio, self.t, i, k, "x", "1", "2030-03-10")
        self.assertFalse(C.aprovar(self.t, i, k, None, "2030-03-10")["aprovada"])
        self.assertTrue(C.aprovar(self.t, i, k, self.ctx.confirmar, "2030-03-10")["aprovada"])  # a pessoa confirma e volta a valer
        self.assertTrue(C.exportar(self.t, i, k, "2030-03-10")["arquivo"])

    def test_cada_campo_da_aprovacao_esta_preso(self):
        for v in ({"valida_ate": "2099-12-31"}, {"confirmacao": "outra"}, {"aprovada_em": "2030-03-09"}, {"selo": "0" * 64}, {"selo": None}):
            shutil.rmtree(self.t / "manifestacoes", ignore_errors=True)
            i, k = aprovada(self.ctx)
            C.aprovar(self.t, i, k, self.ctx.confirmar, "2030-03-10")
            C.exportar(self.t, i, k, "2030-03-10")
            self.mexer(i, **v)
            self.assertRaises(C.ErroCorrespondencia, C.exportar, self.t, i, k, "2030-03-10")

    def test_arquivo_antigo_do_caso_nao_reabre_mensagem_enviada(self):
        i, k = aprovada(self.ctx)
        C.aprovar(self.t, i, k, self.ctx.confirmar, "2030-03-10")
        a = self.t / "manifestacoes" / f"{i}.json"
        antes = a.read_text(encoding="utf-8")
        C.registrar_envio(self.t, i, k, "x", "1", "2030-03-10")
        a.write_text(antes, encoding="utf-8")  # volta a cópia de antes do envio, com selo legítimo
        for f in (lambda: C.exportar(self.t, i, k, "2030-03-10"), lambda: C.registrar_envio(self.t, i, k, "x", "2", "2030-03-10"), lambda: C.aprovar(self.t, i, k, self.ctx.confirmar, "2030-03-10")):
            self.assertRaisesRegex(C.ErroCorrespondencia, "já foi", f)

    def test_selo_de_outro_caso_e_chave_perdida(self):
        i, k = aprovada(self.ctx)
        C.aprovar(self.t, i, k, self.ctx.confirmar, "2030-03-10")
        ch = self.t / ".selo" / "chave"
        self.assertEqual((ch.stat().st_mode & 0o777 if os.name == "posix" else 0o600, len(ch.read_bytes())), (0o600, 32))
        ch.unlink()
        self.assertRaisesRegex(C.ErroCorrespondencia, "Aprove de novo", C.exportar, self.t, i, k, "2030-03-10")
        ch.write_bytes(b"curta")
        self.assertRaisesRegex(C.ErroCorrespondencia, "danificada", C.exportar, self.t, i, k, "2030-03-10")

    def test_chave_em_outro_lugar(self):
        with mock.patch.dict(os.environ, {"PROMOAUDIT_CHAVE": str(self.t / "cofre" / "k")}):
            i, k = aprovada(self.ctx)
            C.aprovar(self.t, i, k, self.ctx.confirmar, "2030-03-10")
            self.assertTrue((self.t / "cofre" / "k").is_file())
        self.assertRaises(C.ErroCorrespondencia, C.exportar, self.t, i, k, "2030-03-10")

    def test_anexo_vazio_e_mensagem_curta(self):
        a = self.t / "regulamento.txt"
        a.write_text("regra", encoding="utf-8")
        i, k = aprovada(self.ctx, anexos=[str(a)])
        e = C.aprovar(self.t, i, k, self.ctx.confirmar, "2030-03-10")["envio"]
        lido = {**{x: e[x] for x in ("para", "cc", "cco", "assunto", "corpo")}, "anexos": [{"arquivo": "regulamento.txt", "bytes": 0}]}
        self.assertEqual(C.registrar_envio(self.t, i, k, "x", "1", "2030-03-10", lido)["envio"]["estado"], "diferente do aprovado")
        saiu = []
        for n in range(5):
            i = executar("caso-administrativo", {"acao": "abrir", "assunto": "A", "canal": "promotora", "pedidos": [{"id": "1", "texto": "ata"}]}, self.ctx)["id"]
            r = C.redigir(self.t, i, "esclarecimento", f"sac@curta{n}.com.br", "2030-03-10", "Pedido", "Favor responder urgente.")
            saiu.append(r["pronto"])
            if r["pronto"]:
                C.aprovar(self.t, i, r["codigo"], self.ctx.confirmar, "2030-03-10")
        self.assertEqual(saiu, [True, True, True, False, False])


def tar(modo, **itens):
    b = io.BytesIO()
    with tarfile.open(fileobj=b, mode=modo) as z:
        for n, t in itens.items():
            i = tarfile.TarInfo(n.replace("_x_", "."))
            i.size = len(t)
            z.addfile(i, io.BytesIO(t))
    return b.getvalue()


def zipa(itens):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for n, t in itens.items():
            z.writestr(n, t)
    return b.getvalue()


class Anexos(unittest.TestCase):
    def um(self, nome, b, orig=()):
        with tempfile.TemporaryDirectory() as t:
            a = Path(t) / nome
            a.write_bytes(b)
            r = anexos.conferir([a], orig)[0][0]
            self.assertEqual([x.name for x in Path(t).iterdir()], [nome])
        return str(r.get("recusado") or ""), str(r.get("conferir") or "")

    def test_tar_gzip_bzip_xz(self):
        c = CPF.encode()
        for n, b in {"a.tar": tar("w", a_x_txt=c), "a.tar.gz": tar("w:gz", a_x_txt=c), "a.tgz": tar("w:gz", a_x_txt=c), "a.tar.bz2": tar("w:bz2", a_x_txt=c), "a.tar.xz": tar("w:xz", a_x_txt=c), "a.txt.gz": gzip.compress(c), "a.bz2": bz2.compress(c), "a.xz": lzma.compress(c),
                     "z.zip": zipa({"b.tgz": tar("w:gz", a_x_txt=c)}), "t.tar": tar("w", b_x_zip=zipa({"a.txt": c})), "nome.tar": tar("w", **{CPF: b"x"}), "disfarce.txt": tar("w:gz", a_x_txt=c), "sfx.png": b"\x89PNX" + zipa({"a.txt": c})}.items():
            self.assertIn("CPF", self.um(n, b)[0], n)
        self.assertEqual(self.um("a.tgz", tar("w:gz", a_x_txt=b"regra do item 4")), ("", ""))

    def test_binario_dentro_do_compactado(self):
        self.assertIn("CPF", self.um("p.zip", zipa({"payload.bin": CPF}))[0])
        self.assertIn("não sei ler", self.um("p.zip", zipa({"payload.bin": b"\0\1\2" * 50}))[0])
        self.assertEqual(self.um("p.xlsx", zipa({"xl/printerSettings/printerSettings1.bin": b"\0\1\2" * 50}))[0], "")
        self.assertIn("CPF", self.um("p.xlsx", zipa({"xl/printerSettings/printerSettings1.bin": CPF.encode("utf-16-le")}))[0])
        self.assertIn("1 imagem", self.um("p.docx", zipa({"word/media/image1.png": b"\x89PNG\r\n\x1a\n\0"}))[1])

    def test_hostil(self):
        self.assertIn("suspeita", self.um("b.zip", zipa({"z.txt": b"A" * (5 << 20)}))[0])
        self.assertIn("suspeita", self.um("b.gz", gzip.compress(b"A" * (5 << 20)))[0])
        with mock.patch.object(anexos, "MAX_LIDO", 1000):  # a soma vale para todos os níveis
            n = {f"{i}.zip": zipa({"a.txt": os.urandom(150).hex()}) for i in range(4)}
            self.assertIn("grande demais", self.um("c.zip", zipa(n))[0])
        b = io.BytesIO()
        with tarfile.open(fileobj=b, mode="w") as z:
            i = tarfile.TarInfo("a")
            i.type, i.linkname = tarfile.SYMTYPE, "/etc/passwd"
            z.addfile(i)
        self.assertIn("atalho", self.um("l.tar", b.getvalue())[0])
        for n, x in {"a.rar": b"Rar!\x1a\7", "a.7z": b"7z\xbc\xaf\x27\x1c", "cortado.tgz": tar("w:gz", a_x_txt=CPF.encode())[:40], "vazio.txt": b""}.items():
            self.assertTrue(self.um(n, x)[0], n)
        senha = bytearray(zipa({"a.txt": "x"}))
        for k in (senha.find(b"PK\3\4") + 6, senha.find(b"PK\1\2") + 8):
            senha[k] |= 1
        self.assertIn("senha", self.um("s.zip", bytes(senha))[0])

    def test_acusacao_no_fim_de_texto_longo(self):
        self.assertIn("acusa", self.um("g.txt", ("linha normal sem nada\n" * 10000 + "A empresa praticou fraude.").encode())[0])
        self.assertIn("divida", self.um("g.txt", b"a b\n" * (anexos.MAX_TEXTO // 4 + 1))[0])

    def test_regra_do_regulamento_nao_e_acusacao(self):
        for t in ("O participante que cometer fraude será desclassificado.", "Em caso de suspeita de fraude, a promotora poderá excluir a participação.", "7.2 Fica vedada a participação por meios fraudulentos."):
            self.assertEqual(self.um("regulamento.txt", t.encode())[0], "", t)
        for t in ("A promotora cometeu fraude e será processada.", "O PromoAudit\ncomprovou o erro"):
            self.assertTrue(self.um("regulamento.txt", t.encode())[0], t)

    def test_documento_de_terceiro(self):
        r, c = self.um("noticia.txt", b"Procon multou a loja por fraude", ["noticia.txt"])
        self.assertEqual(r, "")
        self.assertIn("documento de terceiro", c)
        self.assertIn("CPF", self.um("noticia.txt", ("a loja fraudou " + CPF).encode(), ["noticia.txt"])[0])  # declarar não solta CPF

    def test_dossie_curto_tambem_confere(self):
        """Na rc.4 a forma curta copiava anexo sem olhar."""
        with tempfile.TemporaryDirectory() as t:
            a = Path(t) / "lista.txt"
            a.write_text(CPF, encoding="utf-8")
            d = {"titulo": "T", "classe": "REQUIRES_CLARIFICATION", "fatos": [{"texto": "a", "fonte": "b"}], "contraevidencias": ["c"], "lacunas": ["d"]}
            self.assertRaisesRegex(ValueError, "CPF", executar, "dossie", {"conteudo": d, "pasta": str(Path(t) / "d"), "anexos": [str(a)]}, Contexto(pasta=t))
            self.assertFalse((Path(t) / "d").exists())

    def test_guardar_originais(self):
        with tempfile.TemporaryDirectory() as t:
            a, ctx = Path(t) / "prova.pdf", Contexto(pasta=Path(t) / "p", hoje=date(2030, 3, 10))
            a.write_bytes(pdf(["original"]))
            r = executar("correspondencia", {"acao": "guardar-originais", "anexos": [str(a)]}, ctx)
            c = Path(r["onde"]) / r["guardados"][0]["sha256"]
            self.assertEqual((c.read_bytes(), r["alterados_depois"]), (a.read_bytes(), []))
            c.chmod(0o600)
            c.write_bytes(b"x")
            self.assertEqual(anexos.guardar(ctx.pasta, [], "2030-03-11")["alterados_depois"], ["prova.pdf"])


class Ilegivel(unittest.TestCase):
    R = {"componentes": [{"nome": "n", "digitos": [{"premio": 1, "posicao": 2}, {"premio": 1, "posicao": 1}], "faixa": [0, 99]}], "busca": {"unidade": "numero", "sentido": "superior", "circular": True}, "busca_desclassificado": {"unidade": "numero", "sentido": "superior", "circular": True}}

    def calc(self, bilhete, publicado, linhas):
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "e.txt").write_text("\n".join(linhas), encoding="utf-8")
            return executar("calcular", {"regra": self.R, "bilhetes": [bilhete], "publicado": publicado, "elegiveis": str(Path(t) / "e.txt")}, Contexto(pasta=t))

    def test_com_a_lista(self):
        r = self.calc("123?5", "96", ["96", "97"])  # referências 05, 15 … 95: todas levam ao 96
        self.assertEqual((r["classe"], r["contemplado_em_todas"], r["quantas_possiveis"]), ("CONSISTENT", "96", 10))
        self.assertEqual(self.calc("123?5", "97", ["96", "97"])["classe"], "INCONSISTENT_RULE")
        self.assertEqual(self.calc("123?5", "97", ["96;desclassificado", "97"])["classe"], "CONSISTENT")
        self.assertEqual(self.calc("123?5", "96", ["50", "96"])["classe"], "INSUFFICIENT_DATA")

    def test_igual_ao_oraculo(self):
        """Refaz a busca por força bruta, sem usar o motor, em listas sorteadas."""
        import random
        g = random.Random(5)
        for _ in range(150):
            l = {n: g.choice(("elegivel", "elegivel", "desclassificado")) for n in g.sample(range(100), g.randint(1, 8))}
            p, u = g.randrange(100), g.randrange(10)

            def acha(ref):
                return next((n for k in range(100) if l.get(n := (ref + k) % 100) == "elegivel"), None)
            fim = {acha(10 * d + u) for d in range(10)}
            r = self.calc(f"123?{u}", f"{p:02d}", [f"{n:02d};{e}" for n, e in l.items()])
            if len(fim) == 1 and None not in fim:
                f = fim.pop()
                self.assertEqual((r["contemplado_em_todas"], r["classe"]), (f"{f:02d}", "CONSISTENT" if f == p else "INCONSISTENT_RULE"), l)
            else:
                self.assertNotEqual(r["classe"], "CONSISTENT")


class Instalacao(unittest.TestCase):
    def test_extras_com_dependencia_de_versao_tem_marcador(self):
        t = (RAIZ / "pyproject.toml").read_text(encoding="utf-8")
        for p in ("mcp", "opentimestamps-client"):
            self.assertRegex(t, re.escape(p) + r"[^\"]*; python_version >= '3\.11'")


if __name__ == "__main__":
    unittest.main()
