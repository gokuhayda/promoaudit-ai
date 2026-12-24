"""Leitor de anexos: CPF, acusação e caso embargado em cada formato, e arquivo hostil sem estouro."""
import io
import json
import os
import tempfile
import unittest
import zipfile
from email.message import EmailMessage
from pathlib import Path
from unittest import mock

from promoaudit import anexos, dossie
from promoaudit.comandos import Contexto, executar

CPF = "529.982." + "247-25"


def zipa(**itens):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for n, t in itens.items():
            z.writestr(n.replace("__", "/").replace("_x_", "."), t)
    return b.getvalue()


def eml(t):
    m = EmailMessage()
    m["Subject"] = "x"
    m.set_content("corpo")
    m.add_attachment(t.encode(), maintype="text", subtype="plain", filename="a.txt")
    return m.as_bytes()


FORMATOS = {"a.txt": str.encode, "a.md": str.encode, "a.csv": str.encode, "a.tsv": str.encode, "a.json": lambda t: json.dumps({"x": t}).encode(), "a.htm": lambda t: f"<p title='{t}'>oi</p>".encode(), "a.html": lambda t: f"<p>oi</p><!-- {t} -->".encode(), "a.xml": lambda t: f"<a>{t}</a>".encode(),
            "a.svg": lambda t: f"<svg><text>{t}</text></svg>".encode(), "u16.txt": lambda t: t.encode("utf-16"), "latin.txt": lambda t: ("ção " + t).encode("latin-1"), "a.rtf": lambda t: ("{\\rtf1\\ansi " + t + "\\par}").encode(), "a.eml": eml, "a.log": str.encode, "sem_extensao": str.encode,
            "a.docx": lambda t: zipa(word__document_x_xml=f"<w:p><w:r><w:t>{t[:6]}</w:t></w:r><w:r><w:t>{t[6:]}</w:t></w:r></w:p>"), "a.xlsx": lambda t: zipa(xl__sharedStrings_x_xml=f"<si><t>{t}</t></si>"), "a.odt": lambda t: zipa(content_x_xml=f"<text:p>{t}</text:p>"),
            "a.zip": lambda t: zipa(b_x_txt=t), "zip.zip": lambda t: zipa(b_x_zip=zipa(c_x_txt=t)), "disfarce.png": lambda t: zipa(b_x_txt=t)}


class Anexos(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.t = Path(t.name)

    def um(self, nome, b):
        a = self.t / nome
        a.write_bytes(b)
        return anexos.conferir([a])[0][0]

    def test_cpf_em_cada_formato(self):
        for n, f in FORMATOS.items():
            self.assertIn("CPF", str(self.um(n, f(CPF)).get("recusado")), n)
            self.assertNotIn("recusado", self.um(n, f("regra do item 4")), n)

    def test_acusacao_e_embargo_recusam(self):
        """Até a rc.4 a acusação em anexo só gerava aviso, e a mensagem saía."""
        for n, f in FORMATOS.items():
            self.assertIn("acusa", str(self.um(n, f("a loja cometeu fraude")).get("recusado")), n)
            r = anexos.conferir([self.t / n], [n])[0][0]  # a pessoa declarou: é documento de outro
            self.assertNotIn("recusado", r, n)
            self.assertIn("documento de terceiro", str(r["conferir"]), n)
        lista = self.t / "lista"
        lista.write_text("Festa Zeta\n", encoding="utf-8")
        with mock.patch.dict(os.environ, {"PROMOAUDIT_EMBARGO": str(lista)}):
            for n, f in FORMATOS.items():
                self.assertIn("embargo", str(self.um(n, f("a festa zeta de verão")).get("recusado")), n)
            self.assertIn("embargo", str(self.um("festa-zeta.png", b"\x89PNG\0").get("recusado")))

    def test_o_que_nao_da_para_ler_e_dito(self):
        for n, b in {"a.exe": b"MZ\0\0", "quebrado.zip": b"PK\x03\x04xxxx", "x.zip": zipa(a_x_exe="MZ\0\0"), "falso.pdf": b"nada"}.items():
            self.assertTrue(self.um(n, b).get("recusado"), n)
        r = self.um("foto.png", b"\x89PNG\r\n\x1a\n\0\0")
        self.assertNotIn("recusado", r)
        self.assertIn("é foto", str(r["conferir"]))

    def test_compactado_hostil(self):
        bomba = zipa(a_x_txt="0" * (60 << 20))
        self.assertIn("suspeita", str(self.um("b.zip", bomba)["recusado"]))
        self.assertIn("2000 itens", str(self.um("m.zip", zipa(**{f"f{i}": "" for i in range(2001)}))["recusado"]))
        z = zipa(a_x_txt=CPF)
        for _ in range(6):
            z = zipa(a_x_zip=z)
        self.assertIn("excesso", str(self.um("f.zip", z)["recusado"]))
        self.assertEqual([x.name for x in self.t.iterdir() if x.suffix != ".zip"], [])  # nada é extraído

    def test_cpf_depois_do_limite_de_uma_leitura(self):
        self.assertIn("CPF", str(self.um("g.txt", (". " * 150000 + CPF).encode()).get("recusado")))

    def test_iguais_e_internos(self):
        for n in ("a.txt", "b.txt", "ORDEM_DE_ENVIO.md"):
            (self.t / n).write_text("x", encoding="utf-8")
        r = anexos.conferir([self.t / n for n in ("a.txt", "b.txt", "ORDEM_DE_ENVIO.md")])[0]
        self.assertEqual([x.get("recusado") for x in r], [None, ["igual a a.txt"], ["igual a a.txt", "material interno"]])


class OndeVale(unittest.TestCase):
    D = {"titulo": "Conferência", "classe": "REQUIRES_CLARIFICATION", "promocao": {"nome": "Festa"}, "fatos": [{"texto": "a", "fonte": "b"}], "contraevidencias": ["c"], "lacunas": ["d"], "pedidos": ["e"]}

    def test_dossie_e_prontidao(self):
        with tempfile.TemporaryDirectory() as t:
            a, d = Path(t) / "lista.htm", Path(t) / "d"
            a.write_text(CPF, encoding="utf-8")
            with self.assertRaises(dossie.ErroDossie):
                dossie.gravar(self.D, d, [a])
            self.assertFalse(d.exists())
            r = dossie.prontidao("Não afirmo nada; peço verificação.", [a])
            self.assertFalse(r["pronto"])
            self.assertIn("CPF", str(r["itens"]))
            a.write_text("regra", encoding="utf-8")
            self.assertTrue(dossie.prontidao("Não afirmo nada; peço verificação.", [a])["pronto"])
            dossie.gravar(self.D, d, [a])

    def test_contribuir_recusa_acusacao(self):
        with tempfile.TemporaryDirectory() as t, mock.patch("promoaudit.comandos.verificar", lambda *a, **k: {"coerente": True, "erros": []}):
            for texto, ok in (("a conta difere", True), ("a loja cometeu fraude", False), ("PromoAudit comprovou o erro", False), ("CPF " + CPF, False)):
                (Path(t) / "r.json").write_text(json.dumps({"j": texto}, ensure_ascii=True), encoding="utf-8")
                self.assertEqual(executar("contribuir", {"resposta": str(Path(t) / "r.json")}, Contexto(pasta=t))["pronto"], ok, texto)


if __name__ == "__main__":
    unittest.main()
