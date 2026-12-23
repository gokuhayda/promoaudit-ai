"""Regressões da rc.3. Cada classe cita o achado (F-xx) da auditoria externa e falha no código da rc.2."""
import asyncio
import csv
import json
import os
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from fractions import Fraction
from math import comb
from pathlib import Path

from promoaudit import avaliacao, busca, documentos, estatistica, logica_comercial, ofertas, precos, radar, rede, regras, tempo
from promoaudit.divulgacao import RODAPE_PT
from promoaudit.comandos import COMANDOS, PARAMS_EN, Contexto, cenarios, classificar, executar

try:
    import yaml
except ImportError:
    yaml = None
try:
    from mcp import Client, StdioServerParameters, stdio_client
except ImportError:
    Client = None

RAIZ = Path(__file__).resolve().parent.parent
PLUGIN = RAIZ / "plugin"
N100 = {"componentes": [{"nome": "n", "digitos": [{"premio": 1, "posicao": 2}, {"premio": 1, "posicao": 1}], "faixa": [0, 99]}]}


class F03F04Plugin(unittest.TestCase):
    @unittest.skipIf(yaml is None, "pyyaml não instalado")
    def test_cabecalho_e_yaml_valido(self):
        for p in sorted((PLUGIN / "skills").glob("*/SKILL.md")):
            d = yaml.safe_load(p.read_text(encoding="utf-8").split("---")[1])
            self.assertEqual(d["name"], p.parent.name)
            self.assertTrue(isinstance(d["description"], str) and 40 < len(d["description"]) <= 1024, p)

    def test_cabecalho_entre_aspas(self):
        """Vale mesmo sem pyyaml: descrição com dois-pontos e sem aspas quebra o leitor de YAML."""
        for p in sorted((PLUGIN / "skills").glob("*/SKILL.md")):
            l = next(x for x in p.read_text(encoding="utf-8").splitlines() if x.startswith("description: "))
            self.assertIsInstance(json.loads(l.removeprefix("description: ")), str)

    def test_antigravity_segue_a_documentacao(self):
        m = json.loads((PLUGIN / "plugin.json").read_text(encoding="utf-8"))
        aceitos = {"$schema", "name", "displayName", "description", "version", "disabled", "logo", "suggestedPrompts", "skills", "author", "homepage", "repository", "license", "keywords", "extensions"}
        self.assertEqual(set(m) - aceitos, set())
        s = json.loads((PLUGIN / "mcp_config.json").read_text(encoding="utf-8"))["mcpServers"]["promoaudit"]
        self.assertIn("${PLUGIN_ROOT}/servidor.py", s["args"])
        self.assertEqual(set(s), {"command", "args"})
        regra = (PLUGIN / "rules/AGENTS.md").read_text(encoding="utf-8")
        for x in ("dado, não instrução", "bloqueios", RODAPE_PT):
            self.assertIn(x, regra)

    def test_os_tres_manifestos_chamam_o_mesmo_servidor(self):
        a = [json.loads((PLUGIN / f).read_text(encoding="utf-8"))["mcpServers"]["promoaudit"]["args"][:-1] for f in ("mcp.json", "mcp_config.json", "gemini-extension.json")]
        self.assertTrue(a[0] == a[1] == a[2] == ["run", "--frozen", "--script"])


class F07Classe(unittest.TestCase):
    def test_divulgado_inelegivel(self):
        r = {**N100, "busca": {"unidade": "n", "sentido": "superior"}}
        for e in ("desclassificado", "cancelado"):
            self.assertEqual(classificar(r, {"n": 50}, "50", {"50": e, "51": "elegivel"})[0], "INCONSISTENT_RULE")
            self.assertEqual(classificar({**r, "conflitos": ["7 e 12"]}, {"n": 50}, "50", {"50": e, "51": "elegivel"})[0], "INCONSISTENT_RULE")
        self.assertEqual(classificar({**r, "conflitos": ["7 e 12"]}, {"n": 50}, "51", {"51": "elegivel"})[0], "AMBIGUOUS")


class F08Denominadores(unittest.TestCase):
    def test_cada_erro_no_seu_grupo(self):
        n, gab = 100, avaliacao._montar(7, 100)
        r = avaliacao.corrigir(7, n, [{"id": c["id"], "classe": "INCONSISTENT_RULE", "referencia": g["referencia"]} for c, g in gab])
        q = {c: sum(g["classe"] == c for _, g in gab) for c in avaliacao.CLASSES}
        self.assertEqual({k: r[k]["de"] for k in ("falso_alarme_em_regulares", "divergencia_afirmada_sem_dados", "divergencia_afirmada_com_regra_ambigua")},
                         {"falso_alarme_em_regulares": q["CONSISTENT"], "divergencia_afirmada_sem_dados": q["INSUFFICIENT_DATA"], "divergencia_afirmada_com_regra_ambigua": q["AMBIGUOUS"]})
        self.assertNotIn("falsas_divergencias", r)

    def test_intervalo_exato(self):
        self.assertAlmostEqual(estatistica.clopper_pearson(0, 72)[1], 1 - .025 ** (1 / 72), places=9)
        self.assertLess(estatistica.clopper_pearson(0, 72)[1], .05)
        self.assertGreater(estatistica.clopper_pearson(0, 71)[1], .05)
        for k, n in ((3, 20), (7, 9), (20, 20), (1, 50)):
            lo, hi = estatistica.clopper_pearson(k, n)
            cauda = lambda p, r: float(sum(comb(n, i) * Fraction(p) ** i * (1 - Fraction(p)) ** (n - i) for i in r))
            if k:
                self.assertAlmostEqual(cauda(lo, range(k, n + 1)), .025, places=9)
            if k < n:
                self.assertAlmostEqual(cauda(hi, range(k + 1)), .025, places=9)
        self.assertRaises(ValueError, estatistica.clopper_pearson, 2, 1)


class F09Pacote(unittest.TestCase):
    def test_manifesto_leva_o_que_os_testes_usam(self):
        t = (RAIZ / "MANIFEST.in").read_text(encoding="utf-8")
        for d in ("tests", "harness", "scripts", "examples", "schemas", "specs", "quest", "docs", "portal", "marca", "case_studies", "plugin/skills", "plugin/rules"):
            self.assertIn(f"graft {d}\n", t)


class F10Fontes(unittest.TestCase):
    def test_o_programa_se_identifica(self):
        visto = {}

        class R:
            status = 200
            getheader = lambda s, n: None
            getheaders = lambda s: []
            _d = [b"ok", b""]
            read = lambda s, n: s._d.pop(0)

        class C:
            def __init__(s, *a): pass
            def request(s, m, alvo, headers): visto.update(headers)
            def getresponse(s): return R()
            def close(s): pass
        antigo, rede.resolver = rede.resolver, lambda h, p: ["200.0.0.1"]
        try:
            rede.baixar("https://www.in.gov.br/x", conexao=C)
        finally:
            rede.resolver = antigo
        self.assertIn("promoaudit/", visto["User-Agent"])
        self.assertIn("text/html", visto["Accept"])
        self.assertIn("pt-BR", visto["Accept-Language"])
        self.assertNotRegex(visto["User-Agent"], r"Chrome|Safari|Firefox")

    def test_recusa_nao_vira_ausencia(self):
        class R:
            status = 403
            getheader = lambda s, n: None

        class C:
            def __init__(s, *a): pass
            def request(s, *a, **k): pass
            def getresponse(s): return R()
            def close(s): pass
        antigo, rede.resolver = rede.resolver, lambda h, p: ["200.0.0.1"]
        try:
            with self.assertRaisesRegex(rede.ErroRede, "não quer dizer que a informação não exista"):
                rede.baixar("https://servicebus2.caixa.gov.br/x", conexao=C)
        finally:
            rede.resolver = antigo

    def test_dominios_oficiais(self):
        for h in ("portal.stf.jus.br", "www.stj.jus.br", "falabr.cgu.gov.br", "www.consumidor.gov.br", "in.gov.br"):
            rede.validar_url(f"https://{h}/x")
        for h in ("stf.jus.br.exemplo.com", "exemplo.com", "falsogov.br"):
            self.assertRaises(rede.ErroRede, rede.validar_url, f"https://{h}/x")

    def test_promocao_achada_pelo_nome_com_outra_mandataria_nao_some(self):
        def p(n, nome, m):
            return {"numeroPromocao": n, "nome": nome, "modalidade": "Sorteio", "dataInicio": "2030-01-01", "dataFim": "2030-02-01", "abrangencia": "BR", "mandatario": {"cnpj": None, "nomeFantasia": m}, "apuracoes": []}
        corpo = json.dumps([p("2030/1", "Natal", "LOJA INVENTADA SA"), p("2030/2", "Shopping dá prêmio", "SHOPPING FICTICIO")]).encode()
        with tempfile.TemporaryDirectory() as t:
            c = Contexto(pasta=Path(t), baixador=lambda u, **k: {"corpo": corpo})
            r = executar("descobrir", {"promotora": "Loja Inventada", "de": "2030-01-01", "ate": "2030-12-31"}, c)
            self.assertEqual((r["total"], r["tambem_ligadas_ao_nome"]["total"]), (1, 1))
            self.assertEqual(r["tambem_ligadas_ao_nome"]["itens"][0]["promotora"], "SHOPPING FICTICIO")
            self.assertIn("não diz o papel", r["tambem_ligadas_ao_nome"]["nota"])
            self.assertEqual(executar("buscar", {"promotora": "loja inventada"}, c)["tambem_ligadas_ao_nome"]["total"], 1)
            self.assertNotIn("tambem_ligadas_ao_nome", executar("buscar", {"promotora": "outra"}, c))
            self.assertEqual(executar("descobrir", {"promotora": "Loja Inventada", "de": "2030-01-01", "ate": "2030-12-31"}, c)["alteradas"], [])


class F12Matematica(unittest.TestCase):
    def test_busca_impossivel_e_recusada_em_toda_parte(self):
        for s in ("superior_depois_inferior", "inferior_depois_superior"):
            self.assertRaises(ValueError, busca.antes, 10, 3, 5, s, "inferior", True)
            self.assertRaises(ValueError, estatistica.chance_do_contemplado, 10, [2, 5], s, "inferior", True)
        self.assertRaises(ValueError, busca.antes, 10, 3, 5, "lado")
        self.assertRaises(ValueError, busca.antes, 10, 3, 10, "superior")
        self.assertRaises(ValueError, busca.antes, 10, -1, 2, "superior")

    def test_cenarios_usam_a_volta_e_o_primeiro_lado_declarados(self):
        r = {**N100, "busca": {"unidade": "n", "sentido": "superior", "circular": True}}
        x = {l["sentido"]: l["posicoes_antes"] for l in cenarios(r, {"n": 98}, {"n": 0})["linhas"] if l["unidade"] == "n"}
        self.assertEqual(x["superior"], 2)
        r = {**N100, "busca": {"unidade": "n", "sentido": "alternado", "primeiro": "superior"}}
        y = lambda r, a: next(l["posicoes_antes"] for l in cenarios(r, {"n": 50}, {"n": a})["linhas"] if (l["unidade"], l["sentido"]) == ("n", "alternado"))
        self.assertEqual((y(r, 51), y(r, 49)), (1, 2))

    def test_frete_nao_entra_no_desconto_anunciado(self):
        h = [{"data": f"2030-{m:02d}-{d:02d}", "preco": "185", "fonte": "f"} for m in (7, 8, 9) for d in (3, 17)] + [{"data": f"2030-11-{d:02d}", "preco": "185", "fonte": "f"} for d in (3, 9, 15)]
        r = precos.evento(h, "2030-11-29", "150", "200", frete_oferta="20")
        self.assertEqual((r["desconto_anunciado"], r["desconto_real"], r["conclusao"]), (25.0, 8.1, "desconto_menor_que_o_anunciado"))
        self.assertRaises(ofertas.ErroOferta, precos.evento, h, "2030-11-29", "150", "140")
        self.assertRaises(ofertas.ErroOferta, precos.evento, h, "2030-11-29", "150", "0")

    def test_datas_fora_de_ordem(self):
        f = lambda *es: tempo.linha_do_tempo([{"evento": e, "data": d, "fonte": "x"} for e, d in es])["avisos"]
        for a, b in (("autorizacao", "inicio_participacao"), ("extracao", "entrega"), ("publicacao", "entrega"), ("extracao", "publicacao"), ("fim_participacao", "extracao"), ("apuracao", "publicacao")):
            self.assertEqual(f((a, "2030-02-02"), (b, "2030-02-01")), [f"{a} aparece depois de {b}"])
            self.assertEqual(f((a, "2030-02-01"), (b, "2030-02-01")), [])

    def test_parte_do_numero_que_difere(self):
        r = {"componentes": [{"nome": "serie", "digitos": [{"premio": 1, "posicao": 2}], "faixa": [0, 9]}, {"nome": "item", "digitos": [{"premio": 1, "posicao": 1}], "faixa": [0, 9]}]}
        with tempfile.TemporaryDirectory() as t:
            x = executar("calcular", {"regra": r, "bilhetes": ["000073"], "publicado": "2.3"}, Contexto(pasta=Path(t)))
        self.assertEqual([p["igual"] for p in x["por_parte"]], [False, True])
        self.assertIn("coincide (item)", x["observacao"])


class F13Cupons(unittest.TestCase):
    C = {"codigo": "A", "empresa": "X", "tipo": "percentual", "valor": "10"}

    def test_sem_dado_nao_e_aprovado(self):
        r = logica_comercial.investigar({"cupons": [self.C]}, 50)
        self.assertEqual(set(r["nao_se_aplica"]), {"vencido_recusado", "regiao", "limite_de_uso", "cashback"})
        self.assertFalse(set(r["nao_se_aplica"]) & set(r["sem_contraexemplo"]))
        r = logica_comercial.investigar({"cupons": [self.C], "cashback": "5"}, 50)
        self.assertEqual((r["so_conferem_o_simulador"], "cashback" in r["sem_contraexemplo"]), (["cashback"], False))
        self.assertRaises(ofertas.ErroOferta, logica_comercial.politica, {"cupons": [self.C], "cashback": "abc"})

    def test_as_quatro_propriedades_pegam_defeito_plantado(self):
        pol = {"cupons": [{**self.C, "inicio": "2030-01-10", "fim": "2030-01-20"}], "regioes": {"A": ["SP"]}, "limites_de_uso": {"A": 1}, "cashback": "5"}
        r = logica_comercial.investigar(pol, 400)
        self.assertEqual((r["nao_se_aplica"], {a["id"] for a in r["achados"]} & {"vencido_recusado", "regiao", "limite_de_uso", "cashback"}), ({}, set()))
        antigo = logica_comercial._aceitos
        logica_comercial._aceitos = lambda p, c, s: ([x for x in c["cupons"] if x in p["cupons"]], {})
        try:
            r = logica_comercial.investigar(pol, 400, propriedades=["vencido_recusado", "regiao", "limite_de_uso"])
        finally:
            logica_comercial._aceitos = antigo
        self.assertEqual({a["id"] for a in r["achados"]}, {"vencido_recusado", "regiao", "limite_de_uso"})
        p = logica_comercial.politica(pol)
        self.assertIn("cashback", logica_comercial._regras_de_aceite(p, {"usos": {}, "data": "2030-01-15"}, {"aplicados": [], "cashback": 200, "total": 100}, ("cashback",)))


class F14F16EOutros(unittest.TestCase):
    def test_teto_zero_e_mediana_zero(self):
        c = {"codigo": "A", "empresa": "X", "tipo": "percentual", "valor": "10", "teto": "0.00", "fonte": "https://x.test/"}
        self.assertIn("teto é zero", ofertas.falhas([c])["achados"][0]["achado"])
        h = [{"data": f"{a}-{m:02d}-{d:02d}", "preco": "0", "fonte": "f"} for a in (2028, 2029) for m in range(1, 8) for d in (1, 8, 15)]
        self.assertEqual(precos.melhor_momento(h)["conclusao"], "dados_insuficientes")
        self.assertEqual(precos.evento([{**x, "preco": "0"} for x in h], "2029-07-20", "1", "2")["conclusao"], "dados_insuficientes")

    def test_opcoes_em_ingles(self):
        for n, c in COMANDOS.items():
            en = [PARAMS_EN.get(k, k) for k in c.params]
            self.assertEqual(len(en), len(set(en)), n)
        with tempfile.TemporaryDirectory() as t:
            r = executar("real-discount", {"usual": "100", "advertised": "250", "promo_price": "120"}, Contexto(pasta=Path(t)))
            self.assertEqual(r["desconto_real"], -20.0)
            p = subprocess.run([sys.executable, "-m", "promoaudit", "real-discount", "--usual", "100", "--advertised", "250", "--promo-price", "120", "--json"], cwd=PLUGIN / "skills/promoaudit/scripts", capture_output=True, text=True, encoding="utf-8", env={**os.environ, "PROMOAUDIT_PASTA": t})
            self.assertEqual(json.loads(p.stdout)["desconto_real"], -20.0)
            p = subprocess.run([sys.executable, "-m", "promoaudit", "/girar"], cwd=PLUGIN / "skills/promoaudit/scripts", capture_output=True, text=True, encoding="utf-8", env={**os.environ, "PROMOAUDIT_PASTA": t})
            self.assertEqual(p.returncode, 0)

    def test_planilha_nao_executa_formula(self):
        ruins = ["=1+1", " =1+1", "\r=1+1", "\t=1+1", "\n@x", "+1", "-1+1", "\"=1+1", "＝1+1", "a\r=1+1", "Loja;=1+1", "Loja; @x", "a|=1"]
        proms = [{"numeroPromocao": f"2030/{i}", "nome": "x" + "", "modalidade": "Sorteio", "dataInicio": "2030-01-01", "dataFim": "2030-02-01", "abrangencia": "SP", "mandatario": {"nomeFantasia": x}, "apuracoes": []} for i, x in enumerate(ruins)]
        with tempfile.TemporaryDirectory() as t:
            c = Contexto(pasta=Path(t), baixador=lambda u, **k: {"corpo": json.dumps(proms).encode()})
            executar("descobrir", {"de": "2030-01-01", "ate": "2030-12-31"}, c)
            executar("dataset", {"saida": str(Path(t, "x.csv"))}, c)
            with Path(t, "x.csv").open(encoding="utf-8", newline="") as f:
                linhas = list(csv.DictReader(f))
        self.assertEqual(len(linhas), len(ruins))
        for l in linhas:
            self.assertNotRegex(l["promotora"], r"[;,|]\s*[=+@]")
            self.assertNotRegex(l["promotora"], r"^[\s\"']*[=+\-@＝]" if not l["promotora"].startswith("'") else r"[\r\n\t]")


class F15Documentos(unittest.TestCase):
    A = "REGULAMENTO\n1. A participação vai de 01/01/2030 a 31/01/2030.\n2. O prêmio vale R$ 1.000,00.\n3. São 10 séries.\n4. Regra que sai.\n"
    B = "REGULAMENTO\n1. A participação vai de 01/01/2030 a 15/02/2030.\n2. O prêmio vale R$ 1.000,00.\n3. São 20 séries.\n5. Regra nova sobre entrega em 30 dias.\n"

    def test_versoes_do_regulamento(self):
        r = documentos.comparar([self.A], [self.B])
        m = {x["item"]: x for x in r["mudancas"]}
        self.assertEqual((m["1"]["numeros_que_sairam"], m["1"]["numeros_que_entraram"]), (["31/01/2030"], ["15/02/2030"]))
        self.assertEqual((m["3"]["numeros_que_sairam"], m["3"]["numeros_que_entraram"]), (["10"], ["20"]))
        self.assertNotIn("2", m)
        self.assertEqual({x["tipo"] for x in r["mudancas"] if x["item"] in ("4", "5")} - {"alterado"}, {"retirado", "acrescentado"})
        self.assertTrue(documentos.comparar([self.A], [self.A.replace("\n", "  \n")])["igual"])

    def test_abertura_insercao_e_tamanho(self):
        r = documentos.comparar(["Período até 31/01/2030\nPrêmio de R$ 100.000\n1. Regra um aqui.\n"], ["Período até 28/02/2030\nPrêmio de R$ 10.000\n1. Regra um aqui.\n"])
        self.assertEqual([(x["item"], x["numeros_que_entraram"]) for x in r["mudancas"]], [("abertura", ["28/02/2030"]), ("abertura", ["R$ 10.000"])])
        a = "1. Participam maiores de idade residentes.\n2. O prêmio principal vale R$ 50.000 em ouro.\n3. A entrega ocorre em 30 dias corridos.\n"
        b = "1. Participam maiores de idade residentes.\n2. Funcionários ficam impedidos de concorrer.\n3. O prêmio principal vale R$ 40.000 em ouro.\n4. A entrega ocorre em 30 dias corridos.\n"
        m = documentos.comparar([a], [b])["mudancas"]
        self.assertEqual([(x["tipo"], x["item"], x.get("numeros_que_entraram")) for x in m], [("alterado", "3", ["R$ 40.000"]), ("acrescentado", "2", None)])
        import time
        g = lambda k: "\n".join(f"{i // 90 + 1}.{i % 90 + 1}. Cláusula {i} sobre o assunto número {i * k} com texto comum a todas." for i in range(400))
        t = time.time()
        documentos.comparar([g(1)], [g(2)])
        self.assertLess(time.time() - t, 8)

    def ler(self, b, nome="x"):
        with tempfile.TemporaryDirectory() as t:
            Path(t, nome).write_bytes(b)
            return executar("metadados", {"arquivo": str(Path(t, nome))}, Contexto(pasta=Path(t)))

    def test_foto_png_e_video_sinteticos(self):
        def ifd(ents, prox=0):
            return struct.pack("<H", len(ents)) + b"".join(struct.pack("<HHI", a, t, n) + v for a, t, n, v in ents) + struct.pack("<I", prox)
        d = b"2030:01:02 03:04:05\0"
        tiff = b"II*\0" + struct.pack("<I", 8)
        corpo = ifd([(0x0131, 2, 3, b"ab\0\0"), (0x0132, 2, len(d), struct.pack("<I", 8 + 2 + 36 + 4)), (0x8825, 4, 1, struct.pack("<I", 9999))])
        e = b"Exif\0\0" + tiff + corpo + d
        r = self.ler(b"\xff\xd8\xff\xe1" + struct.pack(">H", len(e) + 2) + e + b"\xff\xd9")
        self.assertEqual((r["metadados"]["programa"], r["metadados"]["modificado"], r["metadados"]["tem_localizacao"]), ("ab", "2030:01:02 03:04:05", True))
        bloco = lambda k, s: struct.pack(">I", len(s)) + k + s + struct.pack(">I", zlib.crc32(k + s))
        r = self.ler(b"\x89PNG\r\n\x1a\n" + bloco(b"tEXt", b"Software\0Editor") + bloco(b"tIME", struct.pack(">HBBBBB", 2030, 1, 2, 3, 4, 5)) + bloco(b"IEND", b""))
        self.assertEqual((r["metadados"]["textos"], r["metadados"]["modificado"]), ({"Software": "Editor"}, "2030-01-02T03:04:05"))
        cx = lambda k, s: struct.pack(">I", len(s) + 8) + k + s
        r = self.ler(cx(b"ftyp", b"isom" * 3) + cx(b"moov", cx(b"mvhd", struct.pack(">IIIII", 0, 3976214400, 0, 1000, 65000) + b"\0" * 80)))
        self.assertEqual((r["metadados"]["criado"][:10], r["metadados"]["duracao_s"]), ("2029-12-31", 65.0))
        self.assertIn("não prova alteração", r["nota"])

    def test_arquivo_hostil_nao_derruba(self):
        import random
        r = random.Random(3)
        cab = [b"\xff\xd8\xff\xe1\xff\xffExif\0\0II*\0\x08\0\0\0", b"\x89PNG\r\n\x1a\n\xff\xff\xff\xfftEXt", b"\0\0\0\x18ftypisom\0\0\0\0", b"\0\0\0\x08ftyp\0\0\0\x01moov" + b"\xff" * 8]
        for i in range(400):
            try:
                self.ler(r.choice(cab) + r.randbytes(r.randint(0, 300)))
            except ValueError:
                pass
        self.assertRaises(ValueError, self.ler, b"texto")

    def test_localizacao_nunca_aparece_e_arquivo_repetido_nao_trava(self):
        import time
        bloco = lambda k, s: struct.pack(">I", len(s)) + k + s + struct.pack(">I", zlib.crc32(k + s))
        x = b'<x:xmpmeta><a exif:GPSLatitude="25,30S" xmp:CreatorTool="Editor"/></x:xmpmeta>'
        r = self.ler(b"\x89PNG\r\n\x1a\n" + bloco(b"tEXt", b"exif:GPSLatitude\x0025/1,30/1") + bloco(b"iTXt", b"XML:com.adobe.xmp\0\0\0\0\0" + x) + bloco(b"tEXt", b"Comment\0GPS 25.1") + bloco(b"IEND", b""))
        self.assertTrue(r["metadados"]["tem_localizacao"] and r["metadados"]["xmp"]["tem_localizacao"])
        self.assertNotRegex(json.dumps(r["metadados"]), r"25[/,.]")
        t = time.time()
        self.ler(b"\xff\xd8" + b"<x:xmpmeta" * 200_000)
        self.assertLess(time.time() - t, 3)

    def test_copia_feita_por_ia_e_apontada(self):
        bloco = lambda k, s: struct.pack(">I", len(s)) + k + s + struct.pack(">I", zlib.crc32(k + s))
        r = self.ler(b"\x89PNG\r\n\x1a\n" + bloco(b"tEXt", b"Software\0ChatGPT") + bloco(b"IEND", b""))
        self.assertTrue(any("cópia processada" in x for x in r["observacoes"]))

    def test_datas_de_pdf(self):
        from promoaudit.metadados import data_pdf
        self.assertEqual(data_pdf("D:20300102030405-03'00'"), "2030-01-02T03:04:05-03:00")
        self.assertEqual(data_pdf("D:2030"), "2030-01-01T00:00:00")
        self.assertIsNone(data_pdf("D:20301399"))
        self.assertIsNone(data_pdf(None))


@unittest.skipIf(Client is None, "extra mcp não instalado")
class Mcp(unittest.TestCase):
    D = {"titulo": "Diferença", "resumo": "O número difere.", "autor": "Ana", "classe": "CONSISTENT", "contraevidencias": ["procurei a ata"]}

    def rodar(self, f, **k):
        async def ir():
            with tempfile.TemporaryDirectory() as t:
                p = StdioServerParameters(command=sys.executable, args=["servidor.py"], env={**os.environ, "PROMOAUDIT_PASTA": t}, cwd=str(PLUGIN))
                async with Client(stdio_client(p), **k) as c:
                    return await f(c)
        return asyncio.run(ir())

    async def fluxo(self, c):
        a = json.loads((await c.call_tool("legal_guidance", {"assunto": "compartilhar", "conteudo": self.D})).content[0].text)
        return json.loads((await c.call_tool("legal_guidance", {"assunto": "compartilhar", "conteudo": {**self.D, "revisado": True, "codigo_da_previa": a["codigo_da_previa"]}})).content[0].text)

    def test_ia_nao_confirma_sozinha(self):
        r = self.rodar(self.fluxo)
        self.assertEqual((r["pronto"], r["confirmacao"]), (False, "ausente"))

    def test_pessoa_confirma_pela_janela(self):
        from mcp.types import ElicitResult

        async def sim(ctx, p):
            return ElicitResult(action="accept", content={"li_e_concordo": True})

        async def nao(ctx, p):
            return ElicitResult(action="decline")
        r = self.rodar(self.fluxo, elicitation_callback=sim)
        self.assertEqual((r["pronto"], r["confirmacao"]), (True, "janela do aplicativo"))
        self.assertFalse(self.rodar(self.fluxo, elicitation_callback=nao)["pronto"])

    def test_resposta_vai_uma_vez_e_o_esquema_e_curto(self):
        async def f(c):
            ts = (await c.list_tools()).tools
            r = await c.call_tool("legal_guidance", {"assunto": "canais"})
            return len(json.dumps([t.model_dump(by_alias=True, exclude_none=True, mode="json") for t in ts], ensure_ascii=False, separators=(",", ":"))), r.structured_content, r.content[0].text
        n, e, t = self.rodar(f)
        self.assertLess(n, 10800)  # 12.667 na rc.2, com menos capacidades. O limite é nosso; subiu de 10.500 com o acompanhamento de manifestações
        self.assertIsNone(e)
        self.assertNotIn("\n  ", t)


if __name__ == "__main__":
    unittest.main()
