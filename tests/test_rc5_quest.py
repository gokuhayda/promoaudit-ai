"""Quest: critérios, percurso guardado, certificado, cópia, mural e ativos visuais."""
import json
import re
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path
from unittest import mock

from promoaudit import certificado as C, desafios, jogo as J, quest
from promoaudit.comandos import Contexto, ErroUso, executar

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
HOJE = date(2030, 1, 2)


class ComPasta(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name)
        self.x = Contexto(self.d, hoje=HOJE)


class Colecao(ComPasta):
    def test_quantidades_aprovadas(self):
        d = J.dados()
        self.assertEqual({k: len(d[k]) for k in ("niveis", "medalhas", "figurinhas", "trofeus", "ovos", "academia")}, {"niveis": 5, "medalhas": 12, "figurinhas": 15, "trofeus": 5, "ovos": 12, "academia": 5})
        self.assertEqual(len({o["superficie"] for o in d["ovos"]}), 12)
        self.assertTrue(all(len(o["dicas"]) == 3 for o in d["ovos"]))
        self.assertEqual([n["de"] for n in d["niveis"]], sorted({n["de"] for n in d["niveis"]}))
        for c in ("medalhas", "figurinhas", "trofeus", "ocultas"):
            self.assertEqual(len({x["id"] for x in d[c]}), len(d[c]))
            self.assertTrue(all(x["nome"] and x["en"] for x in d[c]))

    def test_tudo_pode_ser_conquistado_e_nada_vem_de_graca(self):
        d, ds = J.dados(), desafios.carregar()["desafios"]
        vazio = J.resumo([])
        self.assertFalse(any(vazio[c] for c in ("medalhas", "figurinhas", "trofeus", "ocultas")))
        concl = json.dumps(d)
        self.assertNotIn("irregular", concl.lower().replace("irregularidade", ""))  # nenhum prêmio por achar irregularidade
        ev = [{"tipo": "ovo", "id": o["id"]} for o in d["ovos"]] + [{"tipo": "academia", "id": a["nivel"]} for a in d["academia"]] + [{"tipo": "trilha", "id": e["id"]} for e in quest.carregar()["etapas"]]
        ev += [{"tipo": "desafio", "id": x["id"], "conclusao": c} for x, c in zip(ds, ["regular", "divergente", "ambiguo", "sem_dados"] * 9)] + [{"tipo": "erro", "id": ds[0]["id"]}, {"tipo": "descoberta", "id": "x"}]
        r = J.resumo(ev)
        self.assertEqual(r["pontos"], 12 * 50 + 500 + 250 + 100 * len(ds))
        self.assertEqual((r["nivel"]["numero"], r["faltam_para_o_proximo"]), (5, 0))
        for c in ("medalhas", "figurinhas", "trofeus", "ocultas"):
            self.assertEqual({x["id"] for x in r[c]}, {x["id"] for x in d[c]}, c)

    def test_desfecho_certo_vale_o_mesmo(self):
        for c in ("regular", "divergente", "ambiguo", "sem_dados"):
            self.assertEqual(J.resumo([{"tipo": "desafio", "id": "01", "conclusao": c}])["pontos"], 100)
        self.assertEqual(J.resumo([{"tipo": "descoberta", "id": "a"}, {"tipo": "erro", "id": "01"}])["pontos"], 0)

    def test_criterios(self):
        ev = [{"tipo": "desafio", "id": "01", "conclusao": "regular"}, {"tipo": "erro", "id": "02"}]
        self.assertTrue(J._cumpre({"tipo": "desafio", "minimo": 1, "conclusao": ["regular"]}, ev))
        self.assertFalse(J._cumpre({"tipo": "desafio", "minimo": 1, "conclusao": ["ambiguo"]}, ev))
        self.assertFalse(J._cumpre({"tipo": "corrigiu"}, ev))
        self.assertTrue(J._cumpre({"tipo": "corrigiu"}, ev + [{"tipo": "desafio", "id": "02"}]))
        self.assertFalse(J._cumpre({"tipo": "desafio", "ids": ["01", "02"]}, ev))
        self.assertFalse(J._cumpre([{"tipo": "desafio", "minimo": 1}, {"tipo": "ovo", "minimo": 1}], ev))

    def test_id_do_ovo_nao_e_resposta(self):
        for o in J.dados()["ovos"]:
            self.assertIsNone(quest.abrir(o["bloco"], o["id"]))


class Percurso(ComPasta):
    def test_reabre_e_nao_repete(self):
        r = J.marcar(self.d, "desafio", "01", HOJE, conclusao="regular")
        self.assertEqual((r["novo"], r["pontos"]), (True, 100))
        self.assertIn("primeira_conferencia", [g["id"] for g in r["ganhou"] if "id" in g])
        self.assertEqual(J.marcar(self.d, "desafio", "01"), {"novo": False, "ganhou": []})
        J.errou(self.d, "02"), J.errou(self.d, "02")
        self.assertEqual([len(J.carregar(self.d)[0]), J.painel(self.d)["pontos"]], [2, 100])
        for i in range(2, 4):
            r = J.marcar(self.d, "academia", str(i))
        self.assertIn("nivel", [g["tipo"] for g in r["ganhou"]])  # 300 pontos: passa ao nível 2

    def test_arquivo_mexido_nao_conta_e_fica_guardado(self):
        J.marcar(self.d, "ovo", "OVO-01")
        a = self.d / "quest.json"
        for troca in (lambda d: d["eventos"].append({"tipo": "ovo", "id": "OVO-02"}), lambda d: d.update(selo="0" * 64), lambda d: d.pop("selo")):
            J.marcar(self.d, "ovo", "OVO-01")
            d = json.loads(a.read_text(encoding="utf-8"))
            troca(d)
            a.write_text(json.dumps(d), encoding="utf-8")
            self.assertEqual(J.painel(self.d)["pontos"], 0)
            self.assertIn("fora do programa", J.painel(self.d)["atencao"])
            with self.assertRaises(J.ErroJogo):
                J.exportar(self.d)
            with self.assertRaises(ErroUso):
                executar("quest", {"acao": "certificado", "participante": "Ana"}, self.x)
        J.marcar(self.d, "ovo", "OVO-03")
        self.assertTrue((self.d / "quest.rejeitado.json").is_file())
        self.assertEqual(J.painel(self.d)["pontos"], 50)
        a.write_text("não é json", encoding="utf-8")
        self.assertEqual(J.carregar(self.d)[0], [])

    def test_ovo_e_academia(self):
        o = J.dados()["ovos"][0]["id"]
        self.assertFalse(J.ovo(self.d, o, "errado")["certo"])
        with mock.patch.object(quest, "abrir", return_value="texto"):
            self.assertEqual(J.ovo(self.d, o.lower(), "x")["pontos"], 50)
            self.assertTrue(J.aula(self.d, 1, "x")["certo"])
        self.assertEqual([a["feito"] for a in J.aula(self.d)["academia"]], [True] + [False] * 4)
        self.assertFalse(J.aula(self.d, 2, "errado")["certo"])
        self.assertNotIn("bloco", J.aula(self.d, 2))
        for f in (lambda: J.ovo(self.d, "OVO-13", "x"), lambda: J.dica("OVO-01", 4), lambda: J.dica("x"), lambda: J.aula(self.d, 6)):
            with self.assertRaises(J.ErroJogo):
                f()

    def test_dicas_e_entradas(self):
        for o in J.dados()["ovos"]:
            self.assertEqual([J.dica(o["id"].lower(), n)["dica"] for n in (1, "2", 3)], o["dicas"])
            self.assertEqual(J.dica(o["id"])["dica"], o["dicas"][0])
        for i, n in (("OVO-01", 0), ("OVO-01", 4), ("OVO-13", 1)):
            with self.assertRaises(J.ErroJogo):
                J.dica(i, n)
        with self.assertRaisesRegex(J.ErroJogo, "OVO-12"):
            J.ovo(self.d, "OVO-99", "x")

    def test_um_evento_de_cada_vez(self):
        for i in ("a", "b", "a"):
            J.errou(self.d, i)
        self.assertEqual(J.carregar(self.d)[0], [{"tipo": "erro", "id": "a"}, {"tipo": "erro", "id": "b"}])
        r = J.marcar(self.d, "descoberta", "a")  # mesmo nome, outro tipo: é outro evento
        self.assertEqual((r["novo"], r["pontos"]), (True, 0))
        self.assertNotIn("nivel", [g["tipo"] for g in r["ganhou"]])
        self.assertEqual(J.marcar(self.d, "inventado", "a")["pontos"], 0)
        self.assertEqual(json.loads((self.d / "quest.json").read_text(encoding="utf-8"))["versao"], 1)

    def test_selo_nao_depende_da_ordem_dos_campos(self):
        self.assertEqual(J._selo(b"k", [{"a": 1, "b": "é"}]), J._selo(b"k", [{"b": "é", "a": 1}]))
        import hashlib
        import hmac
        self.assertEqual(J._selo(b"k", [{"b": "é"}]), hmac.new(b"k", '[{"b": "é"}]'.encode(), hashlib.sha256).hexdigest())

    def test_importar_nas_bordas(self):
        k = C.chave(self.d)

        def copia(ev):
            d = {"formato": "promoaudit-quest-1", "eventos": ev, "chave": C._did(C.publica(k))}
            return {**d, "assinatura": C._b58(C.assinar(k, C.jcs(d).encode()))}
        ev = [{"tipo": "descoberta", "id": "x" * 1000, "em": "2" * 150, "conclusao": "c" * 150, "outro": "z"}, {"tipo": "descoberta", "id": "x" * 1001}, {"tipo": "descoberta", "id": "x" * 1000}, "lixo", None, {"tipo": "ovo", "id": "OVO-13"}, {"tipo": "erro", "id": "não existe"}]
        self.assertEqual(J.importar(self.d, copia(ev)), {"importados": 1, "total": 1})
        self.assertEqual(J.carregar(self.d)[0], [{"em": "2" * 100, "conclusao": "c" * 100, "tipo": "descoberta", "id": "x" * 1000}])
        self.assertEqual(J.importar(self.d, copia("texto")), {"importados": 0, "total": 1})
        for ruim in ({}, {**copia([]), "formato": "x"}, {**copia([]), "chave": "z"}, None):
            with self.assertRaises(J.ErroJogo):
                J.importar(self.d, ruim)

    def test_mural_corta_e_exige_apelido(self):
        h = J.hall(self.d, " " + "ab " * 20, "@" + "c" * 60)["conteudo"]
        self.assertEqual((h["apelido"], h["github"]), (("ab " * 20)[:40], "c" * 39))
        with self.assertRaisesRegex(J.ErroJogo, "apelido"):
            J.hall(self.d, "  ")

    def test_copia_assinada(self):
        J.marcar(self.d, "ovo", "OVO-01")
        J.marcar(self.d, "desafio", "01", conclusao="regular")
        c = J.exportar(self.d)
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual(J.importar(t, c), {"importados": 2, "total": 2})
            self.assertEqual(J.importar(t, c)["importados"], 0)
            self.assertEqual(J.painel(t)["pontos"], 150)
            for ruim in ({**c, "eventos": c["eventos"] + [{"tipo": "ovo", "id": "OVO-02"}]}, {**c, "formato": "x"}, {}, {**c, "assinatura": "1"}, {**c, "chave": "did:key:z1"}):
                with self.assertRaises(J.ErroJogo):
                    J.importar(t, ruim)

    def test_copia_assinada_com_etapa_inexistente(self):
        """Quem tem a própria chave assina o que quiser: só entra o que existe."""
        k = C.chave(self.d)
        d = {"formato": "promoaudit-quest-1", "chave": C._did(C.publica(k)), "eventos": [{"tipo": "desafio", "id": str(i)} for i in range(900, 950)] + [{"tipo": "trilha", "id": "77"}, 5, {"tipo": "ovo"}, {"tipo": "ovo", "id": "OVO-02", "lixo": "a" * 999}]}
        self.assertEqual(J.importar(self.d, {**d, "assinatura": C._b58(C.assinar(k, C.jcs(d).encode()))})["importados"], 1)
        self.assertEqual(J.carregar(self.d)[0], [{"tipo": "ovo", "id": "OVO-02"}])


class Certificado(ComPasta):
    P = {"nivel": {"numero": 2, "titulo": "Investigador <Digital>"}, "pontos": 350, "desafios": 3, "academia": 1, "ovos": 0, "medalhas": ["Refutador"]}

    def test_vetor_da_rfc_8032(self):
        k = bytes.fromhex("4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb")
        self.assertEqual(C.publica(k).hex(), "3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c")
        s = C.assinar(k, b"\x72")
        self.assertEqual(s.hex(), "92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223ebdb69da085ac1e43e15996e458f3613d0f11d8c387b2eaeb4302aeeb00d291612bb0c00")
        self.assertTrue(C.assinatura_vale(C.publica(k), b"\x72", s))
        for m, z in ((b"\x73", s), (b"\x72", s[:-1]), (b"\x72", s[:32] + (int.from_bytes(s[32:], "little") + 2 ** 252 + 27742317777372353535851937790883648493).to_bytes(32, "little"))):
            self.assertFalse(C.assinatura_vale(C.publica(k), m, z))

    def test_ida_e_volta(self):
        d = C.emitir(C.chave(self.d), "  Ana <b>  Lima ", self.P, "2030-01-02")
        for t in (json.dumps(d), C.svg(d)):
            r = C.conferir(t)
            self.assertTrue(r["integro"])
            self.assertEqual((r["participante"], r["nivel"]), ("Ana <b> Lima", "Investigador <Digital>"))
        ET.fromstring(C.svg(d))
        self.assertNotIn("<b>", C.svg(d))
        self.assertIn("não é avaliação de terceiro", d["credentialSubject"]["achievement"]["description"])

    def test_qualquer_mudanca_derruba(self):
        d = C.emitir(C.chave(self.d), "Ana", self.P, "2030-01-02")

        def folhas(o, c=()):
            if isinstance(o, dict):
                for k in o:
                    yield from folhas(o[k], (*c, k))
            elif isinstance(o, list):
                for i in range(len(o)):
                    yield from folhas(o[i], (*c, i))
            else:
                yield c
        n = 0
        for c in folhas(d):
            m = json.loads(json.dumps(d))
            a = m
            for k in c[:-1]:
                a = a[k]
            a[c[-1]] = str(a[c[-1]]) + "1"
            try:
                r = C.conferir(json.dumps(m))
            except C.ErroCertificado:
                r = {"integro": False}
            self.assertFalse(r["integro"], c)
            self.assertFalse(r.get("palavra") or r.get("participante"))
            n += 1
        self.assertGreater(n, 20)

    def test_assinatura_valida_com_forma_errada_nao_passa(self):
        """Quem tem a chave assina o que quiser, mas a credencial só vale se disser quem assinou, com que método e para quê."""
        k = C.chave(self.d)

        def refeita(**muda):
            d = C.emitir(k, "Ana", self.P, "2030-01-02")
            p = {x: v for x, v in {**d["proof"], **muda}.items() if x != "proofValue"}
            return {**d, "proof": {**p, "proofValue": "z" + C._b58(C.assinar(k, C._resumo({x: v for x, v in d.items() if x != "proof"}, p)))}}
        outra = C._did(C.publica(b"9" * 32))
        self.assertTrue(C.conferir(json.dumps(refeita()))["integro"])
        for m in ({"cryptosuite": "eddsa-rdfc-2022"}, {"proofPurpose": "authentication"}, {"verificationMethod": outra + "#x"}):
            self.assertFalse(C.conferir(json.dumps(refeita(**m)))["integro"], m)
        r = refeita()
        r["proof"]["proofValue"] = "u" + r["proof"]["proofValue"][1:]
        self.assertFalse(C.conferir(json.dumps(r))["integro"])

    def test_recusas(self):
        for t in ("x", "[]", "{}", "<svg></svg>"):
            with self.assertRaises(C.ErroCertificado):
                C.conferir(t)
        with self.assertRaises(C.ErroCertificado):
            C.emitir(C.chave(self.d), " ", self.P, "2030-01-02")
        with self.assertRaises(ValueError):
            C.emitir(C.chave(self.d), "a loja Acme fraudou", self.P, "2030-01-02")
        (self.d / ".selo/quest").write_bytes(b"curta")
        with self.assertRaises(C.ErroCertificado):
            C.chave(self.d)

    def test_forma_da_credencial(self):
        import os
        import stat
        import uuid
        k = C.chave(self.d)
        for _ in range(40):
            u = C._uuid()
            self.assertEqual((str(uuid.UUID(u)), uuid.UUID(u).version, uuid.UUID(u).variant), (u, 4, uuid.RFC_4122))
        d = C.emitir(k, "n" * 90, {**self.P, "medalhas": []}, "2030-01-02")
        self.assertEqual(len(d["credentialSubject"]["name"]), 60)
        self.assertEqual(d["evidence"][0]["narrative"], "nenhuma ainda")
        i = d["issuer"]["id"]
        self.assertEqual(d["proof"]["verificationMethod"], f"{i}#{i.removeprefix('did:key:')}")
        self.assertEqual(C.conferir(json.dumps({**d, "credentialSubject": None}))["integro"], False)
        self.assertEqual(C.chave(self.d), k)
        if os.name == "posix":
            self.assertEqual(stat.S_IMODE((self.d / ".selo/quest").stat().st_mode), 0o600)
        self.assertIn("Refutador", C.emitir(k, "a", self.P, "2030-01-02")["evidence"][0]["narrative"])

    def test_jcs(self):
        self.assertEqual(C.jcs({"b": [1, True, None], "a": "é\n", "\U0001f600": 1, "\ufb33": 2}), '{"a":"é\\n","b":[1,true,null],"\U0001f600":1,"\ufb33":2}')
        with self.assertRaises(C.ErroCertificado):
            C.jcs({"a": 1.5})

    def test_pelo_comando(self):
        r = executar("quest", {"acao": "certificado", "participante": "Ana", "saida": str(self.d / "c.svg")}, self.x)
        self.assertTrue(executar("quest", {"acao": "conferir", "valor": str(self.d / "c.svg")}, self.x)["integro"], r)
        self.assertIn("percurso", executar("quest", {}, self.x))
        with self.assertRaises(ErroUso):
            executar("quest", {"acao": "xyz"}, self.x)


class Mural(ComPasta):
    def test_arquivo_gerado_passa_e_adulterado_nao(self):
        import validar_mural as V
        J.marcar(self.d, "desafio", "01", conclusao="regular")
        r = J.hall(self.d, "Ana Lima", "@ana")
        self.assertFalse(r["enviado"])
        self.assertEqual(V.conferir(r["arquivo"], r["conteudo"]), [])
        for troca in ({"pontos": 5000}, {"pontos": 150}, {"nivel": 5}, {"medalhas": ["x"]}, {"apelido": "Outro"}, {"github": "a b"}, {"extra": 1}):
            self.assertTrue(V.conferir(r["arquivo"], {**r["conteudo"], **troca}), troca)
        self.assertTrue(V.conferir("outro.json", r["conteudo"]))
        with self.assertRaises(ValueError):
            J.hall(self.d, "a Acme fraudou o sorteio")
        with self.assertRaises(J.ErroJogo):
            J.hall(self.d, " ")


class Ativos(unittest.TestCase):
    def test_svg_igual_ao_que_o_gerador_faz(self):
        r = subprocess.run([sys.executable, str(RAIZ / "scripts/gerar_marca.py"), "conferir"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_todo_svg_e_limpo(self):
        fs = [p for d in ("marca", "portal", "docs", "plugin") for p in (RAIZ / d).rglob("*.svg")]
        self.assertGreater(len(fs), 40)
        for p in fs:
            t = p.read_text(encoding="utf-8")
            self.assertNotRegex(t, r"(?i)<!DOCTYPE|<!ENTITY|<\?xml-stylesheet|<script|<foreignObject|<iframe|<image|<use\b|\son\w+\s*=|javascript:|@import|url\(\s*['\"]?(?!#)", p)
            for u in re.findall(r"https?://[^\s\"'<]+", t):
                self.assertEqual(u, "http://www.w3.org/2000/svg", p)
            ET.fromstring(t)

    def test_um_desenho_por_item(self):
        d = J.dados()
        for c, n in (("medalhas", "medalha"), ("figurinhas", "figurinha"), ("trofeus", "trofeu")):
            for x in d[c]:
                self.assertTrue((RAIZ / "marca/quest" / f"{n}-{x['id'].replace('fig_', '')}.svg").is_file(), x)

    def test_demo_e_guias(self):
        for i in ("pt", "en"):
            g = (RAIZ / f"marca/demo/demo-{i}.gif").read_bytes()
            self.assertEqual(g[:6], b"GIF89a")
            self.assertLess(len(g), 5_000_000)
        gs = sorted(p.name for p in (RAIZ / "docs/guias").glob("[1-6]-*.md"))
        self.assertEqual(len(gs), 12)
        for p in (RAIZ / "docs/guias").glob("*.md"):
            for alt, u in re.findall(r"!\[([^\]]*)\]\(([^)]+)\)", p.read_text(encoding="utf-8")):
                self.assertTrue(alt and (p.parent / u).is_file(), (p.name, u))


class Academia(ComPasta):
    def test_comandos_das_paginas_rodam(self):
        import shlex
        from promoaudit import cli
        import contextlib
        import io
        for a in J.dados()["academia"]:
            for c in a["comandos"]:
                p = shlex.split(c)
                self.assertEqual(p[0], "promoaudit")
                s = io.StringIO()
                with mock.patch.dict("os.environ", {"PROMOAUDIT_PASTA": str(self.d)}), contextlib.redirect_stdout(s), contextlib.redirect_stderr(s):
                    try:
                        r = cli.main(p[1:])
                    except SystemExit as x:
                        r = x.code
                self.assertIn(r, (0, None), f"{c}: {s.getvalue()[-400:]}")
