"""A12: o gate acha termos plantados em todas as superfícies e bloqueia na dúvida."""
import base64
import contextlib
import gzip
import importlib.util
import io
import shutil
import struct
import subprocess
import tarfile
import tempfile
import unittest
import zipfile
import zlib
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
s = importlib.util.spec_from_file_location("gate", RAIZ / "scripts" / "gate_publicacao.py")
gate = importlib.util.module_from_spec(s)
s.loader.exec_module(gate)
T = "Loja Canário Azul"


def zipar(nome, b):
    o = io.BytesIO()
    with zipfile.ZipFile(o, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(nome, b)
    return o.getvalue()


def png(extra=b"", fim=b""):
    def ch(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    return b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 0, 0, 0, 0)) + extra + ch(b"IDAT", zlib.compress(b"\0\0")) + ch(b"IEND", b"") + fim


class Gate(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name)
        self.r = self.d / "repo"
        self.r.mkdir()
        (self.r / "pyproject.toml").write_text('[project]\ndependencies = []\n', encoding="utf-8")
        (self.r / "a.md").write_text("texto limpo\n", encoding="utf-8")
        self.e = self.d / "embargo.txt"
        self.e.write_text(T + "\n12.345.678/0001\n", encoding="utf-8")

    def rodar(self, *a):
        o = io.StringIO()
        with contextlib.redirect_stdout(o):
            c = gate.main([*a, "--raiz", str(self.r)])
        return c, o.getvalue()

    def git(self, *a):
        subprocess.run(["git", "-C", str(self.r), "-c", "user.name=t", "-c", "user.email=t@t.test", *a], check=True, capture_output=True)

    def test_superficies(self):
        b = T.encode()
        tar = io.BytesIO()
        with tarfile.open(fileobj=tar, mode="w") as t:
            i = tarfile.TarInfo("x.txt")
            i.size = len(b)
            t.addfile(i, io.BytesIO(b))
        casos = {"claro.md": b, "caixa.md": "LOJA CANARIO AZUL".encode(), "pontuado.md": "l.o.j.a-c_a_n_á_r_i_o azul".encode(), "invertido.md": T[::-1].encode(), "b64.md": b"x " + base64.b64encode(b"prefixo " + b), "hex.md": b.hex().encode(),
                 "url.md": b"https://x.test/loja%20can%C3%A1rio%20azul", "uni.json": b'"Loja Can\\u00e1rio Azul"', "ent.html": "Loja Can&#225;rio Azul".encode(), "fig.svg": b"<svg><text>" + b + b"</text></svg>", "z.zip": zipar("a/b.txt", b), "zz.zip": zipar("i.zip", zipar("x", b)),
                 "nome.zip": zipar("loja-canario-azul.txt", b"x"), "g.gz": gzip.compress(b), "t.tar": tar.getvalue(), "loja_canario_azul.txt": b"x", "num.md": b"CNPJ 12345678/0001", "m.png": png(struct.pack(">I", len(b) + 2) + b"tEXt" + b"a\0" + b + b"\0\0\0\0")}
        for n, dado in casos.items():
            (self.r / n).write_bytes(dado)
            c, o = self.rodar("--modo", "ci", "--embargo", str(self.e))
            (self.r / n).unlink()
            self.assertEqual(c, 1, n)
            self.assertIn("embargado", o, n)
            self.assertNotIn(T, o.replace(n, ""), "o relatório não pode repetir o termo")

    def test_controle_limpo_passa(self):
        (self.r / "ok.png").write_bytes(png())
        self.assertEqual(self.rodar("--modo", "ci", "--embargo", str(self.e))[0], 0)

    def test_segredo_pii_caminho_acusacao_e_binario(self):
        for n, b in {"k": b"gh" + b"p_" + b"a" * 36, "p": b"-----BEGIN RSA " + b"PRIVATE KEY-----", "c": b"529.982.247-25", "h": b"/ho" + b"me/fulano/x", "g": b"https://docs.goo" + b"gle.com/document/d/1", "f": b"houve fra" + b"ude", "bin": b"\xff\xfe\x00\x80", "e.png": png(fim=b"zz")}.items():
            (self.r / n).write_bytes(b)
            self.assertEqual(self.rodar("--modo", "ci")[0], 1, n)
            (self.r / n).unlink()

    def test_historico_guarda_o_que_foi_apagado(self):
        self.git("init", "-q")
        (self.r / "s.md").write_text(T, encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-qm", "um")
        (self.r / "s.md").unlink()
        self.git("add", "-A")
        self.git("commit", "-qm", "dois")
        self.assertEqual(self.rodar("--modo", "ci", "--embargo", str(self.e))[0], 1)

    def test_texto_exato_liberado_pelo_titular(self):
        """Uma linha "+texto" libera aquele endereço inteiro, e mais nada com o mesmo termo."""
        end = f"exemplo.test/in/{T}"
        for libera, texto, c in ((False, f"https://{end}", 1), (True, f"https://{end}).", 0), (True, f"https://{end} e {T}", 1), (True, f"https://{end}-outro", 1), (True, f"https://{end}/x", 1), (True, f"exemplo.test/{T}", 1)):
            self.e.write_text(T + "\n" + f"+{end}\n" * libera, encoding="utf-8")
            (self.r / "a.md").write_text(texto, encoding="utf-8")
            self.assertEqual(self.rodar("--modo", "ci", "--embargo", str(self.e))[0], c, texto)
        self.e.write_text(T + "\n+curto\n", encoding="utf-8")
        self.assertNotEqual(self.rodar("--modo", "ci", "--embargo", str(self.e))[0], 0)

    def test_mensagem_de_commit(self):
        self.git("init", "-q")
        self.git("add", "-A")
        self.git("commit", "-qm", f"ajuste {T}")
        self.assertEqual(self.rodar("--modo", "ci", "--embargo", str(self.e))[0], 1)

    def test_release_e_fail_closed(self):
        art = self.d / "x.zip"
        art.write_bytes(zipar("a", b"limpo"))
        self.assertEqual(self.rodar("--modo", "release", str(art))[0], 2)
        self.assertEqual(self.rodar("--modo", "release", "--embargo", str(self.d / "nada"), str(art))[0], 2)
        self.assertEqual(self.rodar("--modo", "release", "--embargo", str(self.e), str(art))[0], 2, "sem git")
        self.git("init", "-q")
        self.git("add", "-A")
        self.git("commit", "-qm", "limpo")
        self.assertEqual(self.rodar("--modo", "release", "--embargo", str(self.e))[0], 2, "sem artefatos")
        self.assertEqual(self.rodar("--modo", "release", "--embargo", str(self.e), str(art))[0], 0)
        art.write_bytes(zipar("a", T.encode()))
        self.assertEqual(self.rodar("--modo", "release", "--embargo", str(self.e), str(art))[0], 1)
        art.write_bytes(b"PK\3\4lixo")
        self.assertEqual(self.rodar("--modo", "release", "--embargo", str(self.e), str(art))[0], 1)
        (self.r / "novo").write_text("x", encoding="utf-8")
        art.write_bytes(zipar("a", b"limpo"))
        self.assertEqual(self.rodar("--modo", "release", "--embargo", str(self.e), str(art))[0], 1, "árvore suja")
        dentro = self.r / "e.txt"
        dentro.write_text(T, encoding="utf-8")
        self.assertEqual(self.rodar("--modo", "release", "--embargo", str(dentro), str(art))[0], 2)

    def test_lista_vazia_ou_curta_bloqueia(self):
        for c in ("", "# só comentário\n", "ab\n"):
            self.e.write_text(c, encoding="utf-8")
            self.assertEqual(self.rodar("--modo", "ci", "--embargo", str(self.e))[0], 2)


    def test_auditoria_disfarces(self):
        b = T.encode()
        e = lambda x: base64.b64encode(x).decode()
        lat = T.encode("latin-1")
        z = zipar("x.txt", b)
        corpo = zipar("limpo.txt", b"ok") 
        formas = {
            "entidade": "Loja Can&aacute;rio Azul", "escape": r"Loja Can\xe1rio Azul", "marca": "Loja Can<b>á</b>rio <i>Azul</i>", "duplo": e(e(b).encode()), "latin": e(lat * 2),
            "quebrado": "\n".join(e(b * 2)[i:i + 16] for i in range(0, len(e(b * 2)), 16)), "prefixo": "a/" + e(b), "zip64": e(z), "cirilico": "Lоjа Cаnárіо Аzul"}
        for n, t in formas.items():
            (self.r / "a.md").write_text(t, encoding="utf-8")
            c, o = self.rodar("--modo", "ci", "--embargo", str(self.e))
            self.assertEqual(c, 1, n)
            self.assertIn("embargado", o, n)
        (self.r / "a.md").write_text("limpo", encoding="utf-8")
        (self.r / "x.png").write_bytes(png(struct.pack(">I", 4) + b"prVt" + b"abcd" + struct.pack(">I", zlib.crc32(b"prVtabcd"))))
        self.assertEqual(self.rodar("--modo", "ci", "--embargo", str(self.e))[0], 1)
        (self.r / "x.png").unlink()
        g = io.BytesIO()
        with gzip.GzipFile(filename=T, fileobj=g, mode="wb") as f:
            f.write(b"ok")
        (self.r / "x.gz").write_bytes(g.getvalue())
        self.assertEqual(self.rodar("--modo", "ci", "--embargo", str(self.e))[0], 1)
        (self.r / "x.gz").unlink()
        (self.r / "x.zip").write_bytes(z[:z.index(b"PK\1\2")] + corpo)
        self.assertEqual(self.rodar("--modo", "ci", "--embargo", str(self.e))[0], 1)
        (self.r / "x.zip").write_bytes(corpo)
        self.assertEqual(self.rodar("--modo", "ci", "--embargo", str(self.e))[0], 0)

    def test_auditoria_isencao_por_caminho_vale_no_historico(self):
        (self.r / "tests").mkdir()
        (self.r / "tests/t.py").write_text("# houve fraude\n", encoding="utf-8")
        self.git("init", "-q")
        self.git("add", ".")
        self.git("commit", "-qm", "um")
        self.assertEqual(self.rodar("--modo", "ci", "--embargo", str(self.e))[0], 0)
        (self.r / "b.md").write_text("houve fraude\n", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-qm", "dois")
        (self.r / "b.md").unlink()
        self.assertEqual(self.rodar("--modo", "ci", "--embargo", str(self.e))[0], 1)



class ImagensRC5(unittest.TestCase):
    def test_gif(self):
        G = gate
        b = (RAIZ / "marca/demo/demo-pt.gif").read_bytes()

        def achados(x):
            g = G.Gate([(1, "segredoinventado")], False)
            g.dados("a.gif", x)
            return g.achados
        self.assertEqual(achados(b), [])
        com = b[:-1] + b"\x21\xfe\x10segredo inventad\x01o\x00;"
        self.assertTrue(any("comentário" in a for a in achados(com)) and any("embargado" in a for a in achados(com)))
        self.assertTrue(any("sobrando" in a for a in achados(b + b"x")))
        self.assertTrue(any("ilegível" in a for a in achados(b[:-1])))

    @unittest.skipUnless(shutil.which("tesseract") and importlib.util.find_spec("PIL"), "sem leitor de imagem")
    def test_texto_dentro_da_imagem(self):
        import io
        from PIL import Image, ImageDraw, ImageFont
        G = gate
        i = Image.new("RGB", (900, 120), "white")
        ImageDraw.Draw(i).text((20, 30), "Segredo Inventado", fill="black", font=ImageFont.load_default(56))
        s = io.BytesIO()
        i.save(s, "PNG")
        for ocr, n in ((False, 0), (True, 1)):
            g = G.Gate([(1, "segredoinventado")], False, ocr)
            g.dados("a.png", s.getvalue())
            self.assertEqual(len(g.achados), n, g.achados)


if __name__ == "__main__":
    unittest.main()