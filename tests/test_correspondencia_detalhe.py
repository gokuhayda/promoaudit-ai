"""Fronteiras da correspondência e dos anexos que a mutação mostrou sem vigia. O campo 'enviado' é conferido em toda saída."""
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from promoaudit import acompanhamento, anexos
from promoaudit import correspondencia as C
from promoaudit.comandos import Contexto, executar

P = [{"id": "1", "texto": "Quantidade de números elegíveis"}, {"id": "2", "texto": "Cópia da ata"}]
FALTA = {"fatos": "O número difere do que calculei.", "nome": "Ana Lima", "empresa": "Loja", "certificado": "0"}


class Base(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.t = Path(t.name)
        self.novo()

    def novo(self, canal="promotora", hoje=date(2030, 3, 10), confirmar=lambda p, c: "teste"):
        self.c = Contexto(pasta=Path(tempfile.mkdtemp(dir=self.t)), hoje=hoje, confirmar=confirmar)
        self.id = executar("caso-administrativo", {"acao": "abrir", "assunto": "Apuração X", "canal": canal, "promocao": "Festa", "pedidos": P}, self.c)["id"]

    def r(self, acao, **v):
        r = executar("correspondencia", {"acao": acao, "caso": self.id, **v}, self.c)
        if "enviado" in r:
            self.assertIs(r["enviado"], False)
        return r

    def redigir(self, **v):
        return self.r("redigir", **{"para": "sac@loja.com.br", **FALTA, **v})

    def pronta(self, **v):
        r = self.redigir(**v)
        self.assertIs(r["pronto"], True, r)
        self.assertIn("enviado", r)
        a = self.r("aprovar", codigo=r["codigo"])
        self.assertIs(a["aprovada"], True)
        self.assertIn("enviado", a)
        return r, a["envio"]

    def arq(self, n, x):
        a = self.t / n
        a.write_bytes(x if isinstance(x, bytes) else x.encode())
        return a


class Saidas(Base):
    def test_enviado_e_falso_em_toda_recusa(self):
        for v in ({"fatos": "a loja fraudou"}, {"certificado": None}, {"tipo": "complemento", "fatos": "a loja fraudou"}):
            if v.get("tipo") == "complemento":
                self.novo("falabr")
                executar("caso-administrativo", {"acao": "registrar", "caso": self.id, "evento": {"tipo": "protocolo", "data": "2030-03-01", "protocolo": "9"}}, self.c)
            r = self.redigir(**v)
            self.assertEqual((r["pronto"], r["enviado"]), (False, False), v)
        # direto no módulo, sem a barreira do comando na frente
        for tipo in ("esclarecimento", "complemento"):
            r = C.redigir(self.c.pasta, self.id, tipo, "sac@loja.com.br", "2030-03-10", fatos="a loja fraudou", **({"nome": "Ana"} if tipo == "esclarecimento" else {}))
            self.assertEqual((r["pronto"], r["enviado"], r["previa"]), (False, False, None))
            self.assertTrue(r["bloqueios"])
        self.novo(confirmar=None)
        r = self.r("aprovar", codigo=self.redigir()["codigo"])
        self.assertEqual((r["aprovada"], r["enviado"], r["confirmacao"]), (False, False, "ausente"))

    def test_complemento_usa_o_protocolo_e_os_anexos(self):
        self.novo("falabr")
        executar("caso-administrativo", {"acao": "registrar", "caso": self.id, "evento": {"tipo": "protocolo", "data": "2030-03-01", "protocolo": "9"}}, self.c)
        r = self.redigir(tipo="complemento", anexos=[str(self.arq("regra.txt", "x"))])
        self.assertIn("Complemento à manifestação de protocolo 9", r["previa"])
        self.assertIn("- regra.txt", r["previa"])

    def test_assunto_assinatura_e_previa(self):
        r = self.redigir(corpo="Texto meu.", assunto="  Um\n assunto  ")
        self.assertIn("Assunto: Um assunto\n", r["previa"])
        self.assertEqual(r["previa"].count("Ana Lima"), 0)  # corpo próprio não recebe assinatura
        self.assertIn("\nTexto meu.\n", r["previa"])
        self.assertIn("Cópia: ninguém\nCópia oculta: ninguém\n", r["previa"])
        self.assertEqual(len(self.redigir(assunto="a" * 300)["previa"].split("Assunto: ")[1].split("\n")[0]), 200)
        r = self.redigir()
        self.assertEqual((r["previa"].count("Ana Lima"), r["previa"].count("Assunto: ")), (1, 1))
        self.assertRegex(r["codigo"], r"^[0-9a-f]{16}$")
        self.assertIn("Assunto: Apuração X\n", self.redigir(corpo="Texto meu.")["previa"])
        a = self.arq("regra.txt", "abc")
        self.assertIn("Anexos: regra.txt (3 bytes, ba7816bf8f01)", self.redigir(anexos=[str(a)])["previa"])

    def test_registro_e_comprovante(self):
        self.pronta_env()
        c = acompanhamento.carregar(self.c.pasta, self.id)
        self.assertEqual((c["eventos"][0]["n"], c["eventos"][0]["prazo_ate"], c["eventos"][0]["comprovante"]), (1, "2030-03-20", {"id_mensagem": "m1", "servico": "não informado"}))
        executar("caso-administrativo", {"acao": "registrar", "caso": self.id, "evento": {"tipo": "resposta", "data": "2030-03-12", "respondido": [{"id": "1", "situacao": "respondido", "trecho": "eram mil"}, {"id": "2", "situacao": "sem_resposta"}]}}, self.c)
        c = acompanhamento.carregar(self.c.pasta, self.id)
        t = C.comprovante(c, "2030-03-13")
        self.assertIn("- **2030-03-12**: chegou resposta.", t["texto"])
        self.assertEqual(t["texto"].count("mensagem enviada"), 0)  # não repete o envio já detalhado
        self.assertIn("Id: m1.", t["texto"])
        d = C.para_dossie(c, "2030-03-13")
        self.assertRegex(d["contatos"][0], r"^10/03/2030: esclarecimento enviada por e-mail ao domínio loja\.com\.br \(envio informado, mensagem [0-9a-f]{16}\)$")
        self.assertEqual((d["contatos"][1:], d["resposta_da_promotora"]), (["12/03/2030: chegou resposta"], "pedido 1: respondido, “eram mil”; pedido 2: sem resposta"))
        self.assertEqual(C.comprovante({**c, "eventos": [], "mensagens": []}, "2030-03-13")["tentativas"], 0)

    def pronta_env(self, **v):
        r, _ = self.pronta(prazo_dias=10, **v)
        e = self.r("registrar-envio", codigo=r["codigo"], id_mensagem="m1")
        self.assertIs(e["registrado"], True)
        self.assertIn("ninguém leu", e["atencao"])
        return r

    def test_registrar_pede_prova_e_nao_repete(self):
        r, _ = self.pronta()
        with self.assertRaises(C.ErroCorrespondencia):
            self.r("registrar-envio", codigo=r["codigo"], id_mensagem="  ")
        with self.assertRaises(C.ErroCorrespondencia):
            self.r("registrar-envio", codigo=r["codigo"], id_mensagem="1", lido={"para": "x"})
        e = self.r("registrar-envio", codigo=r["codigo"], arquivo=str(self.arq("print.png", b"\x89PNG")), servico="s" * 50)
        self.assertEqual((e["envio"]["comprovante"]["arquivo"], e["envio"]["id_mensagem"], len(e["envio"]["servico"])), ("print.png", None, 40))
        b = self.r("registrar-envio", codigo=r["codigo"], id_mensagem="2")
        self.assertEqual((b["registrado"], b["ja_estava"], b["envio"]), (True, True, e["envio"]))
        self.assertEqual(len(acompanhamento.carregar(self.c.pasta, self.id)["eventos"]), 1)

    def test_validade_no_ultimo_dia(self):
        for dia, dif in (("2030-03-11", None), ("2030-03-12", ["prazo da aprovação"])):
            self.novo()
            r, _ = self.pronta()
            self.assertEqual(self.r("registrar-envio", codigo=r["codigo"], id_mensagem="1", enviado_em=dia)["envio"].get("difere_em"), dif)

    def test_bytes_do_anexo_lido(self):
        for b, est in ((3, "conferido em parte"), (4, "diferente do aprovado")):
            self.novo()
            r, env = self.pronta(anexos=[str(self.arq("regra.txt", "abc"))])
            e = self.r("registrar-envio", codigo=r["codigo"], id_mensagem="1", lido={**env, "anexos": [{"arquivo": "regra.txt", "bytes": b}]})["envio"]
            self.assertEqual(e["estado"], est)

    def test_massa_na_fronteira_dos_30_dias(self):
        for dias, preso in ((30, True), (31, False)):
            self.novo(hoje=date(2030, 3, 1))
            for i in range(3):
                self.pronta(para=f"sac@l{i}xyz.com.br")
            self.c.hoje = date.fromordinal(date(2030, 3, 1).toordinal() + dias)
            self.assertEqual("em massa" in str(self.redigir(para="sac@outra.com.br")["bloqueios"]), preso, dias)

    def test_parecido(self):
        t = "um dois tres quatro cinco seis sete oito"
        self.assertEqual((C._parecido(t, t), C._parecido(t, "nada a ver com isso aqui não"), C._parecido("a b", "a b"), C._parecido(t, "um dois tres quatro cinco nove dez onze")), (1, 0, 1, .4))
        for q, preso in ((.85, False), (.851, True)):
            self.novo()
            self.pronta()
            with mock.patch.object(C, "_parecido", lambda a, b: q):
                self.assertEqual("quase igual" in str(self.redigir(fatos="Outra coisa bem diferente.")["bloqueios"]), preso)

    def test_frase_forte_e_avisada(self):
        self.assertIn("“impossivel”", str(self.redigir(fatos="É impossível esse número.")["conferir"]))

    def test_sugestao_explica(self):
        r = C.sugerir_anexos([self.arq("receita.txt", "bolo"), *(self.arq(f"regul{i}.txt", str(i)) for i in range(6))])
        self.assertEqual([x["porque"] for x in r["deixar"]], ["não parece necessário para o pedido", "cinco anexos bastam para um primeiro contato"])
        r = C.sugerir_anexos([self.arq("regul.txt", "CPF 529.982." + "247-25")])
        self.assertIn("tarja", r["deixar"][0]["porque"])


class Canal(unittest.TestCase):
    def test_distancia(self):
        for a, b, n in (("", "", 0), ("a", "", 1), ("", "ab", 2), ("casa", "caso", 1), ("casa", "asa", 1), ("gato", "tago", 2), ("abc", "xyz", 3), ("kitten", "sitting", 3)):
            self.assertEqual(C._distancia(a, b), n, (a, b))

    def test_parecido_por_tamanho_da_raiz(self):
        s = lambda m, d: C.conferir_canal(f"sac@{m}.com.br", f"https://{d}.com.br")["estado"]
        for m, d, e in (("ab", "ac", "não confirmado"), ("abx", "abc", "suspeito"), ("axx", "abc", "não confirmado"), ("abcx", "abcd", "suspeito"), ("abxx", "abcd", "não confirmado"), ("abcxx", "abcde", "suspeito"), ("abxxx", "abcde", "não confirmado"), ("abcd", "abcde", "suspeito")):
            self.assertEqual(s(m, d), e, (m, d))

    def test_parecido_confirmado_na_pagina(self):
        f = lambda m, d: C.conferir_canal(f"sac@{m}.com.br", f"https://{d}.com.br", f"https://{d}.com.br/c", f"sac@{m}.com.br")
        self.assertEqual((f("abcx", "abcd")["pode_usar"], f("abcxe", "abcde")["pode_usar"]), (True, False))  # nome curto: a página decide
        for m, d in (("abcx", "abcd"), ("abcxe", "abcde")):
            self.assertEqual(sum("parecido" in a for a in f(m, d)["alertas"]), 1)
        self.assertFalse(any("parecido" in a for a in f("abcd", "abcd")["alertas"]))
        r = C.conferir_canal("loja@gmail.com", "https://gmaill.com")
        self.assertFalse(any("parecido" in a for a in r["alertas"]))
        self.assertTrue(any("gratuito" in a for a in r["alertas"]))

    def test_site_e_fonte_https(self):
        for site, fonte in (("http://a.com", None), ("https://", None), ("ftp://a.com", None), ("https://a.com", "http://a.com")):
            with self.assertRaises(C.ErroCorrespondencia):
                C.conferir_canal("sac@a.com", site, fonte)


class LeitorDeAnexos(unittest.TestCase):
    def test_teto_de_tamanho_e_de_fundo(self):
        with mock.patch.object(anexos, "MAX_LIDO", 10):
            self.assertEqual(anexos.texto_de("a.txt", b"a" * 10), "a" * 10)
            self.assertRaises(anexos.NaoLido, anexos.texto_de, "a.txt", b"a" * 11)
        self.assertEqual(anexos.texto_de("a.txt", b"a", anexos.MAX_FUNDO), "a")
        self.assertRaises(anexos.NaoLido, anexos.texto_de, "a.txt", b"a", anexos.MAX_FUNDO + 1)

    def test_binario_sem_nulo(self):
        self.assertRaises(anexos.NaoLido, anexos.texto_de, "a.xyz", bytes(range(1, 256)) * 4)
        self.assertEqual(anexos.texto_de("a.xyz", "ação".encode("latin-1")), "ação")

    def test_email_le_cabecalho_e_corpo(self):
        t = anexos.texto_de("a.eml", b"From: a@b.c\r\nBcc: z@b.c\r\nX-Outro: segredo\r\nSubject: oi\r\nContent-Type: text/plain\r\n\r\ncorpo")
        for x in ("a@b.c", "z@b.c", "oi", "corpo"):
            self.assertIn(x, t)
        self.assertNotIn("segredo", t)

    def test_rtf_pela_assinatura(self):
        for n in ("a.rtf", "a.txt"):
            self.assertEqual(anexos.texto_de(n, rb"{\rtf1\ansi a\'e7\'e3o\par b\u233?}").strip().split("\n"), ["ação", "bé"])

    def zip(self, *itens):
        import io
        import zipfile
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
            for n, x in itens:
                z.writestr(n, x)
        return b.getvalue()

    def test_tetos_do_compactado(self):
        z = self.zip(("a.txt", "a" * 6), ("b.txt", "b" * 4))
        with mock.patch.object(anexos, "MAX_LIDO", max(10, len(z))):
            with mock.patch.object(anexos, "MAX_ITENS", 2):
                self.assertIn("bbbb", anexos.texto_de("z.zip", z))
            with mock.patch.object(anexos, "MAX_ITENS", 1):
                self.assertRaisesRegex(anexos.NaoLido, "itens", anexos.texto_de, "z.zip", z)
        for tot, ok in ((1000, True), (999, False)):  # soma do que saiu, não o que o arquivo declara
            z = self.zip(("a.txt", "ab" * 250), ("b.txt", "cd" * 250))
            with mock.patch.object(anexos, "MAX_LIDO", tot):
                (self.assertIn("cdcd", anexos._zip(z, 0, anexos._Teto())) if ok else self.assertRaisesRegex(anexos.NaoLido, "grande demais", anexos._zip, z, 0, anexos._Teto()))
        with mock.patch.object(anexos, "MB", 100), mock.patch.object(anexos, "RAZAO", 5):
            for n, ok in ((100, True), (101, False)):
                z = self.zip(("a.txt", "a" * n))
                (self.assertIn("aaa", anexos._zip(z, 0, anexos._Teto())) if ok else self.assertRaisesRegex(anexos.NaoLido, "suspeita", anexos._zip, z, 0, anexos._Teto()))
            import os
            self.assertRaisesRegex(anexos.NaoLido, "não sei ler", anexos._zip, self.zip(("a.exe", os.urandom(300))), 0, anexos._Teto())  # pouco comprimido não é bomba

    def test_email_dentro_de_email_tem_fim(self):
        from email.message import EmailMessage
        b = b"Subject: x\r\n\r\nfundo"
        for i in range(6):
            m = EmailMessage()
            m.set_content("c")
            m.add_attachment(b, maintype="application", subtype="octet-stream", filename="d.eml")
            b = m.as_bytes()
        self.assertRaisesRegex(anexos.NaoLido, "excesso", anexos.texto_de, "a.eml", b)

    def test_rtf_com_codigo_invalido(self):
        self.assertEqual(anexos._rtf(r"\u-3?\u55296?\u57343?\u57344?\u65?"), chr(65533) + chr(57344) + "A")

    def test_quebra_e_marca(self):
        self.assertEqual(anexos._tags('<p id="x">a</p><td>b'), '\n<p id="x">a\n</p>\n<td>b')
        self.assertEqual(anexos._decodificar(b"\xef\xbb\xbfa") + anexos._decodificar("á".encode("utf-16")), "aá")

    def test_pdf_dentro_e_fora(self):
        for n, b in (("a.pdf", b"x"), ("a.txt", b"%PDF-1")):
            self.assertRaisesRegex(anexos.NaoLido, "não é PDF", anexos.texto_de, n, b)
            self.assertRaisesRegex(anexos.NaoLido, "à parte", anexos.texto_de, n, b, 1)

    def test_soma_e_avisos(self):
        with tempfile.TemporaryDirectory() as t:
            a, b = Path(t) / "a.txt", Path(t) / "b.txt"
            a.write_text("ligue 41 99999-0000 ou 41 99999-0001", encoding="utf-8")
            b.write_text("ok", encoding="utf-8")
            r, tot = anexos.conferir([a, b])
            self.assertEqual((tot, r[1]), (a.stat().st_size + 2, {"arquivo": "b.txt", "sha256": r[1]["sha256"], "bytes": 2}))
            self.assertEqual(r[0]["conferir"], ["parece ter telefone"])
            self.assertEqual(anexos.conferir(None), ([], 0))

    def test_cpf_na_emenda_das_leituras(self):
        from promoaudit.linguagem import MAXIMO
        with tempfile.TemporaryDirectory() as t:
            for corte in (MAXIMO - 5, MAXIMO - 195, 2 * (MAXIMO - 200) - 5):
                a = Path(t) / "a.txt"
                a.write_text((". " * MAXIMO)[:corte] + "529.982." + "247-25", encoding="utf-8")
                self.assertIn("CPF", str(anexos.conferir([a])[0][0].get("recusado")), corte)


if __name__ == "__main__":
    unittest.main()
