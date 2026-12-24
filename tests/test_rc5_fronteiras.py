"""O último valor aceito e o primeiro recusado, onde a rodada de mutação mostrou que ninguém olhava."""
import calendar
import gzip
import io
import json
import os
import stat
import tarfile
import tempfile
import unittest
import zipfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from promoaudit import anexos as A, linguagem as G, logica_comercial as L, ofertas as O, precos as P, regras as R, tempo as T
from tests.fabrica import pdf

CPF = "529.982." + "247-25"


def zipa(d, **k):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for n, c in d.items():
            z.writestr(n, c)
        if k.get("comentario"):
            z.comment = k["comentario"]
    return b.getvalue()


class Anexos(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name)

    def um(self, nome, b):
        (self.d / nome).write_bytes(b)
        r = A.conferir([self.d / nome])[0][0]
        return str(r.get("recusado", "")), str(r.get("conferir", ""))

    def test_toda_foto_e_reconhecida(self):
        caixa = lambda m: b"\0\0\0\x18ftyp" + m + b"\0" * 9
        for b, n in ((b"\x89PNG\r\n\x1a\n", "PNG"), (b"\xff\xd8\xff\xe0", "JPEG"), (b"GIF87a..", "GIF"), (b"GIF89a..", "GIF"), (b"BM....", "BMP"), (b"II*\0..", "TIFF"), (b"MM\0*..", "TIFF"), (b"RIFF\1\2\3\4WEBPVP8 ", "WEBP"), *((caixa(m), "HEIC") for m in (b"heic", b"heix", b"mif1", b"avif"))):
            self.assertEqual(A._foto(b), n)
            self.assertIn(f"é foto ({n})", self.um("x.bin", b)[1])
        for b in (b"RIFF\1\2\3\4WAVEfmt ", b"XXXX\1\2\3\4WEBP", caixa(b"isom"), b"\0\0\0\x18xxxxheic", b"RIFF"):
            self.assertIsNone(A._foto(b), b)

    def test_razao_de_expansao(self):
        """Até 1 MB, ou até 200 vezes, passa; acima dos dois, não."""
        class I:
            def __init__(self, **k):
                self.__dict__.update(k)
        n, um = A.MB, zipa({"a.txt": "x"})
        for tam, comp, ruim in ((n, 1, False), (n + 1, (n + 1) // 200 + 1, False), (n + 1, 10, True), (200 * 8000, 8000, False), (200 * 8000 + 1, 8000, True)):
            z = zipfile.ZipInfo("a.txt")
            z.file_size, z.compress_size = tam, comp
            with mock.patch.object(zipfile.ZipFile, "infolist", return_value=[z]), mock.patch.object(zipfile.ZipFile, "open", return_value=io.BytesIO(b"x")):
                try:
                    A._zip(um, 0, A._Teto())
                    r = False
                except A.NaoLido as e:
                    r = "suspeita" in str(e)
            self.assertEqual(r, ruim, (tam, comp))
        with mock.patch.object(A, "MB", 50_000):
            mole = lambda k: gzip.compress(b"a " * (k // 2))
            self.assertNotIn("suspeita", self.um("a.txt.gz", mole(50_000))[0])
            self.assertIn("suspeita", self.um("a.txt.gz", mole(50_002))[0])
            self.assertNotIn("suspeita", self.um("a.txt.gz", gzip.compress(os.urandom(30_000).hex().encode()))[0])

    def test_tetos(self):
        n = lambda k: zipa({f"{i}.txt": "a" for i in range(k)})
        with mock.patch.object(A, "MAX_ITENS", 5):
            self.assertEqual(self.um("a.zip", n(5))[0], "")
            self.assertIn("mais de 5", self.um("a.zip", n(6))[0])
        with mock.patch.object(A, "MAX_LIDO", 400):
            self.assertEqual(self.um("a.zip", zipa({"a.txt": "a" * 200, "b.txt": "b" * 200}))[0], "")
            self.assertIn("grande demais", self.um("a.zip", zipa({"a.txt": "a" * 200, "b.txt": "b" * 201}))[0])
            self.assertEqual(self.um("a.txt", b"a" * 400)[0], "")
            self.assertIn("grande demais", self.um("a.txt", b"a" * 401)[0])
        with mock.patch.object(A, "MAX_TEXTO", 100):
            self.assertEqual(self.um("a.txt", b"a " * 50)[0], "")
            self.assertIn("divida", self.um("a.txt", b"a " * 50 + b"a")[0])
        b = b"dentro"
        for i in range(1, 6):
            b = zipa({"a.txt" if i == 1 else "a.zip": b})
            self.assertEqual("em excesso" in self.um("a.zip", b)[0], i > 3, i)

    def test_binario(self):
        self.assertIn("binário", self.um("a.dat", b"a" * 4095 + b"\0")[0])
        self.assertEqual(self.um("a.dat", b"a" * 4096 + b"\0")[0], "")
        self.assertEqual(self.um("a.dat", b"\xe9" + b"a" * 98 + b"\1")[0], "")  # 1 em 100
        self.assertIn("binário", self.um("a.dat", b"\xe9" + b"a" * 97 + b"\1\1")[0])
        self.assertEqual(self.um("a.dat", b"\xe9\t\n\r\f" * 9)[0], "")

    def test_tar_e_formatos_que_nao_leio(self):
        b = io.BytesIO()
        with tarfile.open(fileobj=b, mode="w", format=tarfile.PAX_FORMAT) as z:
            i = tarfile.TarInfo("a.txt")
            i.size, i.pax_headers = 1, {"comment": CPF}
            z.addfile(i, io.BytesIO(b"x"))
            z.addfile(tarfile.TarInfo("b.txt"), io.BytesIO(b""))
        self.assertIn("CPF", self.um("a.tar", b.getvalue())[0])
        self.assertFalse(A._e_tar(b.getvalue()[:511]))
        self.assertTrue(A._e_tar(b.getvalue()[:512]))
        self.assertFalse(A._e_tar(b"\0" * 1024))
        for n, x in (("a.txt", b"Rar!\x1a"), ("a.txt", b"7z\xbc\xaf\1"), ("a.rar", b"texto"), ("a.7z", b"texto")):
            self.assertIn("formato que não leio", self.um(n, x)[0])
        self.assertIn("PDF dentro", self.um("a.zip", zipa({"x.bin": pdf(["a"])}))[0])
        self.assertIn("não é PDF", self.um("a.pdf", b"texto")[0])
        self.assertIn("há item que não sei ler dentro do compactado: " + "x" * 60 + ":", self.um("a.zip", zipa({"x" * 80: b"\0" * 9}))[0])

    def test_dado_na_emenda_dos_pedacos(self):
        """Texto longo é lido em pedaços que se sobrepõem: nada se perde no corte."""
        m = A.linguagem.MAXIMO
        for k in (m - 205, m - 8):
            for frase, quer in ((CPF, "CPF"), ("O PromoAudit comprovou o erro.", "conclusão"), ("A loja praticou fraude.", "acusa")):
                b = (b"ab " * (k // 3 + 1))[:k - 1] + b"\n" + frase.encode() + b"\n" + b"cd " * 200
                self.assertIn(quer, self.um("a.txt", b)[0], (k, frase))

    def test_frase_citada_tem_ate_160_letras(self):
        r = A.acusacoes("A loja praticou fraude " + "e mais " * 60 + ".")
        self.assertEqual([len(x) for x in r], [160])
        self.assertEqual(A.acusacoes("O participante que cometer fraude será excluído. A loja cometeu fraude."), ["A loja cometeu fraude."])
        self.assertEqual(A._sem_marcas("sem etiqueta"), "")
        self.assertEqual(A._sem_marcas("fr<b>au</b>de"), "fraude")

    def test_originais_repetidos_e_permissao(self):
        a, b = self.d / "a.txt", self.d / "b.txt"
        a.write_text("um", encoding="utf-8"), b.write_text("dois", encoding="utf-8")
        A.guardar(self.d / "p", [a, a], "2030-01-01")
        r = A.guardar(self.d / "p", [a, b], "2030-01-02")
        self.assertEqual([(x["arquivo"], x["guardado_em"]) for x in r["guardados"]], [("a.txt", "2030-01-01"), ("b.txt", "2030-01-02")])
        d = Path(r["onde"])
        self.assertEqual(len(json.loads((d / "indice.json").read_text(encoding="utf-8"))), 2)
        if os.name == "posix":
            self.assertEqual({stat.S_IMODE(p.stat().st_mode) for p in d.iterdir()}, {0o600})
            self.assertEqual(stat.S_IMODE(d.stat().st_mode) & 0o077, 0)


class Tempo(unittest.TestCase):
    def test_dia_de_brasilia_para_qualquer_hora(self):
        self.assertEqual(T.dia_brasilia("10/05/2030 23:30"), date(2030, 5, 10))
        for h in range(24):
            i = datetime(2030, 5, 10, h, 30, tzinfo=timezone.utc)
            self.assertEqual(T.dia_brasilia(i.isoformat()), (i - timedelta(hours=3)).date())
            self.assertEqual(T.dia_brasilia(f"10/05/2030 {h:02d}:30+00:00"), (i - timedelta(hours=3)).date())

    def test_ultimos_meses_pela_definicao(self):
        d = date(2027, 1, 1)
        while d < date(2029, 3, 5):
            for n in (1, 2, 11, 12, 13):
                a, m = divmod(d.year * 12 + d.month - 1 - n, 12)
                alvo = date(a, m + 1, min(d.day, calendar.monthrange(a, m + 1)[1])) + timedelta(days=1)
                self.assertEqual(T.intervalo(ultimos=f"{n}m", hoje=d), (alvo, d))
            d += timedelta(days=1)

    def test_filtro_com_uma_ponta_so(self):
        p = lambda a, b: {"inicio": a, "fim": b, "apuracoes": []}
        ps = [p("2030-01-10", None), p(None, "2030-01-10"), p(None, None), p("2030-01-05", "2030-01-20")]
        for de, ate, n in ((None, None, 3), (date(2030, 1, 10), date(2030, 1, 10), 3), (date(2030, 1, 11), None, 1), (None, date(2030, 1, 9), 1), (date(2030, 1, 21), None, 0), (None, date(2030, 1, 4), 0)):
            d, s = T.filtrar(ps, "vigencia", de, ate)
            self.assertEqual((len(d), s), (n, [ps[2]]), (de, ate))
        self.assertEqual(T.intervalo("2030-01-01", "2030-01-01"), (date(2030, 1, 1),) * 2)
        with self.assertRaises(ValueError):
            T.intervalo("2030-01-02", "2030-01-01")
        with self.assertRaisesRegex(ValueError, "depende de documento"):
            T.filtrar(ps, "autorizacao")
        with self.assertRaisesRegex(ValueError, "desconhecido"):
            T.filtrar(ps, "x")


class Regra(unittest.TestCase):
    c = staticmethod(lambda **k: {"nome": "cupom", "digitos": [{"premio": 1, "posicao": 1}], "faixa": [0, 9], **k})

    def test_limites(self):
        m = R.MAX_DIGITOS
        ds = lambda n: [{"premio": 1, "posicao": 1}] * n
        R.validar_regra({"componentes": [self.c(digitos=ds(m), faixa=[0, 10 ** m - 1])]})
        R.validar_regra({"componentes": [self.c(faixa=[3, 3])]})
        for k in ({"digitos": []}, {"digitos": ds(m + 1)}, {"faixa": [0, 10 ** m], "largura": m + 2}, {"faixa": [4, 3]}, {"faixa": [-1, 3]}, {"digitos": [{"premio": 0, "posicao": 1}]}, {"digitos": [{"premio": 1, "posicao": 0}]}, {"digitos": None}):
            with self.assertRaises(R.ErroRegra, msg=str(k)):
                R.validar_regra({"componentes": [self.c(**k)]})
        for b in (None, [], "000001", [1], ["1234"], ["1234567"], [None]):
            with self.assertRaises(R.ErroRegra, msg=str(b)):
                R.apurar({"componentes": [self.c()]}, b)

    def test_ilegivel(self):
        r = {"componentes": [self.c(faixa=[0, 4])]}
        x, fora = R.ilegiveis(r, ["00000?"])
        self.assertEqual((sorted(x), fora), (["0", "1", "2", "3", "4"], 5))
        self.assertEqual(len(R.ilegiveis({"componentes": [self.c()]}, ["????00"])[0]), 1)
        for b in (["000001"], ["?????0"], "00000?", [5], ["00?"], None):
            with self.assertRaises(R.ErroRegra, msg=str(b)):
                R.ilegiveis(r, b)

    def test_ler_numero(self):
        r = {"componentes": [self.c(faixa=[0, 99], digitos=[{"premio": 1, "posicao": 1}] * 2)]}
        self.assertEqual(R.ler_numero(r, "07"), {"cupom": 7})
        for t in ("7", "007", "a7", "", "0x"):
            with self.assertRaises(R.ErroRegra, msg=t):
                R.ler_numero(r, t)


class Comercio(unittest.TestCase):
    def test_historico(self):
        h = [{"data": "2030-01-01", "preco": "10", "frete": "3", "fonte": "x"}, {"data": "2030-01-01", "preco": "12", "fonte": "x"}, {"data": "2030-01-02", "preco": "9", "fonte": "x", "vendedor": "B"}]
        g, sem = P.ler(h)
        self.assertEqual((g[("", "", "")], sem), ([(date(2030, 1, 1), 1200)], 2))
        self.assertRaises(O.ErroOferta, P.escolher, h)
        self.assertEqual(P.escolher(h, {"vendedor": "b"})[2], 1)
        for x in ({}, {"data": "2030-01-01", "preco": 1}, {"fonte": "x", "preco": 1}, "x"):
            with self.assertRaises(O.ErroOferta):
                P.ler([x])
        for a in ((0, 100, 50), (100, 0, 50)):
            with self.assertRaises(O.ErroOferta):
                P.desconto_real(*a)
        self.assertEqual(P.desconto_real("100", "100", "90", "10", "20")["economia"], "R$ 0,00")
        self.assertEqual(P.desconto_real("100", "100", "100")["leitura"], "Você paga o mesmo que o habitual.")
        self.assertEqual(P.desconto_real("100", "100", "99.5")["leitura"], "Você paga 0,5% a menos que o habitual.")
        self.assertEqual(P._instante("2030-01-01T10:00-03:00"), datetime(2030, 1, 1, 13))

    def test_mediana_por_definicao(self):
        """O intervalo cobre a mediana em pelo menos 95% das metades possíveis, e é o mais estreito que faz isso."""
        from math import comb
        for n in range(1, 60):
            fora = [k for k in range(1, n // 2 + 1) if 2 * sum(comb(n, i) for i in range(k)) / 2 ** n <= .05]
            self.assertEqual(P.ic_mediana(list(range(n))), (max(fora) - 1, n - max(fora)) if fora else None, n)

    def test_politica(self):
        c = lambda cod, tipo, v=None, **k: {"codigo": cod, "empresa": "L", "tipo": tipo, "acumula_com": "todos", **({"valor": v} if v is not None else {}), **k}
        p = L.politica({"cupons": [c("A", "valor", "30"), c("B", "percentual", "10")], "limites_de_uso": {"A": 1}})
        cen = lambda **k: L.cenario({"data": "2030-01-01", "itens": [{"preco": "100"}], **k})
        self.assertEqual(L.simular(p, cen(cupons=["A", "B"]))["aplicados"], ["B", "A"])
        self.assertEqual(L.simular({**p, "ordem": "valor_primeiro"}, cen(cupons=["B", "A"]))["aplicados"], ["A", "B"])
        self.assertEqual(L.simular(p, cen(cupons=["A"], usos={"A": 1}))["recusados"], {"A": "limite de uso atingido"})
        self.assertEqual(L.simular(p, cen(cupons=["A"]))["aplicados"], ["A"])
        self.assertEqual(L.simular(p, cen())["cashback"], 0)
        self.assertEqual(L._pct(5, "50"), 3)  # meio centavo sobe
        g = L.politica({"cupons": [c("T", "valor", "100")]})
        self.assertIn("total_minimo", L._violacoes(g, cen(cupons=["T"]), ("total_minimo",)))
        self.assertNotIn("total_minimo", L._violacoes(g, L.cenario({"data": "2030-01-01", "itens": [{"preco": "100.01"}], "cupons": ["T"]}), ("total_minimo",)))
        self.assertEqual(L._limites_valor(L.politica({"cupons": [c("M", "valor", "5", minimo="50")]}), 1000), [3999, 4000, 4001])
        for v, r in ((None, []), ({"formato": "x", "vetores": []}, []), (L.vetores({"cupons": [c("A", "valor", "5")]}, 2), None), (L.vetores({"cupons": [c("A", "valor", "5")]}, 2), [{"id": 9, "total": "1"}]), (L.vetores({"cupons": [c("A", "valor", "5")]}, 2), [{"id": 1, "total": "1"}] * 2)):
            with self.assertRaises(O.ErroOferta):
                L.conferir_vetores(v, r)
        self.assertEqual(len(L.vetores({"cupons": [c("A", "valor", "5")]})["vetores"]), 200)
        self.assertEqual(L.investigar({"cupons": [c("A", "valor", "5")]})["casos"], 2000)

    def test_relato(self):
        r = L.relatar("Loja", "o total cai", "", "perda", "simulacao_local")
        self.assertEqual((r["pronto"], r["enviado"]), (True, False))
        self.assertIn("[descreva o cenário]", r["relatorio"])
        r = L.relatar("Loja", "a loja cometeu fraude", "", "perda", "simulacao_local")
        self.assertEqual((r["pronto"], r["enviado"], r["relatorio"]), (False, False, None))


class Linguagem(unittest.TestCase):
    def test_atribuicao_pela_chave_ou_so_pelos_valores(self):
        """Um dos dois caminhos basta: o texto com as chaves, ou só os valores em sequência."""
        for o, prosa, vals in (({"PromoAudit": "comprovou o erro no sorteio"}, True, False), ({"a": "O PromoAudit", "Nota da loja. Fim. Nada mais.": "comprovou o erro no sorteio"}, False, True)):
            self.assertEqual((bool(G.institucional("\n".join(G.textos(o)))), bool(G.institucional(" ".join(G._valores(o))))), (prosa, vals))
            self.assertEqual(G.bloqueios(o), ["a conclusão é sua: não a atribua ao PromoAudit"])

    def test_palavra_apontada(self):
        """Quem escreve precisa saber qual palavra tirar."""
        for t, p in (("A loja praticou fraude.", "fraude"), ("Leia oãçuarf ou eduarf", "fraude"), ("f r a u d e aqui", "fraude"), ("Veja http://golpe.gov.br/x", "golpe.gov.br"), ("fra ude", "fraude"), ("veja https://x.com/lojafraudou", "fraudou")):
            self.assertEqual(G.acusacao(t), p, t)
        self.assertIsNone(G.acusacao("nada"))

    def test_ressalva_vale_ate_o_fim_da_frase(self):
        livre = "Não há indício de fraude"
        for t, ruim in ((livre + ".", False), (livre + ", tenho certeza que houve.", True), (livre + ". Tenho certeza do número.", False), (livre + "; é certo que o número difere.", False), (livre + "\nTenho certeza do número.", False), (livre + "! Certo?", False), (livre + " " + "ab " * 131 + "a certeza", False), (livre + " " + "ab " * 125 + " certeza", True)):
            self.assertEqual(bool(G.acusacao(t)), ruim, t[:60])

    def test_cpf_valido(self):
        certo = CPF.replace(".", "").replace("-", "")
        self.assertTrue(G.cpf_valido(certo))
        for i in range(11):
            self.assertFalse(G.cpf_valido(certo[:i] + str((int(certo[i]) + 1) % 10) + certo[i + 1:]), i)
        for t in ("1" * 11, certo[:10], certo + "0", ""):
            self.assertFalse(G.cpf_valido(t))
        self.assertTrue(G._tem_cpf("52998224725"))
        self.assertTrue(G._tem_cpf("9 52998224725"))
        self.assertTrue(G._tem_cpf("52998224724 52998224725"))  # o primeiro falha, o segundo não
        self.assertFalse(G._tem_cpf("52998224724"))
        self.assertTrue(G._tem_cpf("CPF 52998224724"))

    def test_contato_e_nome(self):
        d = G.dados_pessoais
        longe = "x" * 60
        self.assertEqual(d(f"{longe}@loja.com"), ["e-mail"])
        self.assertEqual(d("fale (41) 3333-4444"), ["telefone"])
        self.assertEqual(d("protocolo 41 3333-4444"), [])
        self.assertEqual(d("protocolo (41) 3333-4444"), ["telefone"])
        self.assertEqual(d("O ganhador foi João da Silva"), ["nome de ganhador"])
        self.assertEqual(d("sorteado João da Silva"), ["nome de ganhador"])
        self.assertEqual(d("sorteado Cupom Azul"), [])
        self.assertEqual(d("Zenóbio Quixaba ganhou"), ["nome de ganhador"])
        self.assertEqual(d("y " * 200 + "Zenóbio Quixaba ganhou"), ["nome de ganhador"])
        self.assertEqual(d("O ganhador foi João da Silva", ["JOÃO DA SILVA"]), [])
        self.assertEqual(d("O ganhador foi João da Silva", ["João da Sil"]), ["nome de ganhador"])
        self.assertEqual(d("sac@loja.com e outro@loja.com", ["sac@loja.com"]), ["e-mail"])
        self.assertEqual(d("sac@loja.com, sac@loja.com e " + "y " * 20 + "outro@loja.com", ["sac@loja.com"]), ["e-mail"])
        self.assertEqual(d("sac@loja.com", ["sac@loja.com outro@loja.com"]), ["e-mail"])

    def test_todo_campo_e_lido(self):
        h = "ab" * 32
        self.assertEqual(list(G.textos({"a": [1, None, True, ("x",)], "sha256": h, "b": {"sha256": "curto"}})), ["a", "1", "x", "sha256", "b", "sha256", "curto"])
        self.assertEqual(G._valores({"a": [1, None, False, {"b": "x"}]}), ["1", "x"])
        for o in ({"a": "a loja", "b": "fraudou"}, {"fraude na loja": 1}, ["O PromoAudit", "comprovou o erro"], {"a": CPF[:7], "b": CPF[7:]}):
            self.assertTrue(G.bloqueios(o), o)
        self.assertEqual(G.bloqueios({"a": "x", "liberados": None}), [])
        for ruim in ("x", [1]):
            with self.assertRaises(ValueError):
                G.bloqueios({"a": "x", "liberados": ruim})
        self.assertIn("liberados", G.bloqueios({"a": "a@b.com"})[0])
        self.assertNotIn("liberados", G.bloqueios({"a": CPF})[0])
        self.assertEqual(G.bloqueios({"a": "b" * (G.MAXIMO - 1)}), [])
        self.assertIn("longo", G.bloqueios({"a": "b" * G.MAXIMO})[0])

    def test_embargo_em_campo_partido(self):
        with tempfile.TemporaryDirectory() as t:
            a = Path(t) / "e.txt"
            a.write_text("# nada\nLoja Canário\n", encoding="utf-8")
            with mock.patch.dict(os.environ, {"PROMOAUDIT_EMBARGO": str(a)}):
                for o in ({"a": "l o j a  c-a-n-á-r-i-o"}, {"x1": "loja", "x2": "canario"}):
                    self.assertIn("embargo", str(G.bloqueios(o)), o)
                self.assertEqual(G.bloqueios({"a": "outra loja"}), [])
            a.write_text("# só comentário\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                G.embargado("x", a)

    def test_alfabeto(self):
        self.assertIsNone(G.alfabetos_misturados("ação número 1º Ω é ômega"))
        self.assertEqual(G.alfabetos_misturados("lоja"), "lоja")  # o segundo caractere é cirílico
        self.assertEqual(G.alfabetos_misturados("Ωμέγα"[:2]), "Ωμ")
        self.assertIn("inverte", G.alfabetos_misturados("a\u202eb"))
        self.assertIn("inverte", G.alfabetos_misturados("a&#8238;b"))


class Ofertas(unittest.TestCase):
    c = staticmethod(lambda cod, tipo="percentual", v="10", **k: {"codigo": cod, "empresa": "L", "tipo": tipo, "fonte": "https://a.invalid/", **({"valor": v} if v is not None else {}), **k})

    def test_validar(self):
        v = O.validar({**self.c("A" * 60), "empresa": "B" * 200, "condicoes": "C" * 1200})
        self.assertEqual([len(v[k]) for k in ("codigo", "empresa", "condicoes")], [40, 120, 1000])
        for k in ({"codigo": " "}, {"empresa": None}, {"tipo": "x"}, {"fonte": "http://a"}, {"publico": False}, {"valor": 0}, {"valor": 100.1}, {"acumula_com": "talvez"}, {"acumula_com": [1]}, {"x": 1}):
            with self.assertRaises(O.ErroOferta, msg=str(k)):
                O.validar({**self.c("A"), **k})
        for x in (True, None, "x", -1, 10 ** 9 + 1, "1.234", "0.001"):
            if x != "1.234":
                with self.assertRaises(O.ErroOferta, msg=str(x)):
                    O.centavos(x)
        self.assertEqual((O.centavos("1.234"), O.centavos("1.234,5"), O.centavos(10 ** 9)), (123400, 123450, 10 ** 11))
        self.assertEqual(O.desconto(O.validar(self.c("A", v="50")), 5, 0), 3)

    def test_registro_e_leitura(self):
        import sqlite3
        con = sqlite3.connect(":memory:")
        self.addCleanup(con.close)
        con.executescript(O.ESQUEMA)
        O.registrar_cupom(con, self.c("ação"), date(2030, 1, 2))
        O.registrar_cupom(con, self.c("sem data"))
        self.assertEqual(con.execute("select codigo, registrado from cupom where codigo='AÇÃO'").fetchall(), [("AÇÃO", "2030-01-02")])
        self.assertIn("ação", con.execute("select dados from cupom where registrado='2030-01-02'").fetchone()[0])
        O.registrar_preco(con, "Tênis", "12,34", "2030-01-01", "f" * 600, "v" * 130, None, " pix ", "5,05")
        O.registrar_preco(con, "tenis", "13", "2030-01-02", "g")
        p = O.precos(con, "TÊNIS")
        self.assertEqual((p[0]["preco"], p[0]["frete"], len(p[0]["fonte"]), len(p[0]["vendedor"]), p[0]["pagamento"], "regiao" in p[0]), ("12.34", "5.05", 500, 120, "pix", False))
        self.assertEqual(p[1], {"data": "2030-01-02", "preco": "13.00", "fonte": "g"})
        for a in (("", "1", "2030-01-01", "f"), ("x", "1", "2030-01-01", " ")):
            with self.assertRaises(O.ErroOferta):
                O.registrar_preco(con, *a)

    def test_preco_na_virada_dos_14_dias(self):
        ini = date(2030, 3, 1)
        h = lambda k, v: {"data": (ini - timedelta(days=k)).isoformat(), "preco": v, "fonte": "x"}
        longe = [h(k, 100) for k in (20, 25, 30, 35, 40)]
        for k, subiu in ((14, True), (15, False)):
            self.assertEqual(O.auditar_preco(longe + [h(k, 120)], 80, 120, ini.isoformat())["subiu_antes_da_oferta"], subiu, k)
        self.assertEqual(O.auditar_preco(longe + [h(5, 100)], 100, 100, ini.isoformat())["conclusao"], "sem_vantagem_observada")
        for a in ((101, 100), (0, 0)):
            with self.assertRaises(O.ErroOferta):
                O.auditar_preco(longe, *a, ini.isoformat())

    def test_carrinho(self):
        it = [{"nome": "x", "preco": "100"}]
        self.assertEqual(O.auditar_checkout("100", it, "100")["confere"], True)
        cs = [self.c(f"C{i}", acumula_com="todos") for i in range(O.MAX_CUPONS)]
        self.assertTrue(O.auditar_checkout("100", it, "100", cupons=cs[:2])["calculado"])
        for i in ([], None, ["x"], [{"preco": 1, "quantidade": 0}]):
            with self.assertRaises(O.ErroOferta):
                O.auditar_checkout("1", i, "1")
        r = O.auditar_checkout("100", it, "81", cupons=[self.c("A", acumula_com="nenhum"), self.c("B", acumula_com="nenhum")])
        self.assertIn("juntos", str(r["cupons_que_nao_deveriam_valer"]))
        self.assertEqual(O.auditar_checkout("100", it, "90", cupons=[self.c("A", acumula_com="nenhum")])["cupons_que_nao_deveriam_valer"], [])

    def test_deduzir_e_comparar(self):
        o = lambda *ps: [{"original": a, "final": b} for a, b in ps]
        self.assertEqual(O.deduzir_regra(o((0, 0), (1, 1), (2, 2)))["candidatas"], [])
        self.assertIn("valor fixo de R$ 0,00", O.deduzir_regra(o((3, 3), (1, 1), (2, 2)))["candidatas"])
        self.assertIn("50%", O.deduzir_regra(o(("0.05", "0.02"), ("0.07", "0.03"), (10, 5)))["candidatas"])
        r = O.comparar([{"nome": "a", "preco": "1", "quantidade": 3, "fonte": "x"}, {"nome": "b", "preco": "0.05", "quantidade": "2", "fonte": "x"}])
        self.assertEqual([x["por_unidade"] for x in r["ordem"]], ["R$ 0,03", "R$ 0,33"])
