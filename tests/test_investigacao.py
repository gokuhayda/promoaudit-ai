"""A07, A08, A09, A13, A16, A18: investigação, jurídico, evidência, desafios e benchmark."""
import hashlib
import json
import tempfile
import threading
import unittest
from collections import Counter
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from promoaudit import avaliacao, desafios, evidencias, investigar as inv, juridico, quest
from promoaudit.comandos import COMANDOS, Contexto, executar, resolver
from promoaudit.divulgacao import sem_acento
from promoaudit.linguagem import ACUSACAO


def seguir(respostas, orc=50):
    """Percorre a investigação respondendo o que cada ação encontraria."""
    e = inv.iniciar("teste", orc)
    while (p := inv.proxima(e))["acao"]:
        inv.registrar(e, p["acao"], respostas.get(p["acao"], "obtido" if p["acao"] in inv.PORTOES else "coerente" if p["acao"] == "coerencia" else "nao_explica"), "fonte sintética")
    return e, p["conclusao"]


class Investigacao(unittest.TestCase):
    def test_desfechos(self):
        self.assertEqual(seguir({"calcular": "coincide"})[1]["classe"], "CONSISTENT")
        self.assertEqual(seguir({"calcular": "difere", "aditamento": "explica"})[1]["classe"], "CONSISTENT")
        self.assertEqual(seguir({"calcular": "difere"})[1]["classe"], "REQUIRES_CLARIFICATION")
        self.assertEqual(seguir({"regulamento": "indisponivel"})[1]["classe"], "INSUFFICIENT_DATA")
        self.assertEqual(seguir({"calcular": "ambiguo"})[1]["classe"], "AMBIGUOUS")
        self.assertEqual(seguir({"calcular": "difere", "revisar_transcricao": "explica"})[1]["classe"], "REQUIRES_CLARIFICATION")
        self.assertEqual(seguir({"calcular": "difere", "elegibilidade": "contradiz"})[1]["classe"], "INCONSISTENT_RULE")

    def test_parada_cedo_economiza(self):
        self.assertEqual(seguir({"regulamento": "indisponivel"})[0]["gasto"], 2)
        self.assertLess(seguir({"calcular": "coincide"})[0]["gasto"], seguir({"calcular": "difere"})[0]["gasto"])

    def test_nao_pula_portao_nem_refutacao(self):
        e = inv.iniciar("x")
        for a in ("calcular", "elegibilidade", "esclarecimento"):
            with self.assertRaises(ValueError):
                inv.registrar(e, a, "difere" if a == "calcular" else "explica", "f")
        for a in inv.PORTOES:
            inv.registrar(e, a, "obtido", "f")
        inv.registrar(e, "calcular", "difere", "f")
        self.assertEqual(inv.concluir(e)["classe"], "INSUFFICIENT_DATA")
        with self.assertRaises(ValueError):
            inv.registrar(e, "errata", "contradiz", "f")
        with self.assertRaises(ValueError):
            inv.registrar(e, "revisar_transcricao", "explica", "")

    def test_orcamento_e_estado_em_disco(self):
        with tempfile.TemporaryDirectory() as t:
            c = Contexto(pasta=Path(t))
            r = executar("investigar", {"pergunta": "x", "orcamento": 3}, c)
            h = r["handle"]
            executar("investigar", {"handle": h, "acao": "regulamento", "resultado": "obtido", "fonte": "f"}, c)
            r = executar("investigar", {"handle": h, "acao": "extracao", "resultado": "obtido", "fonte": "f"}, c)
            self.assertEqual(r["proxima"]["motivo"], "orçamento esgotado")
            self.assertIn("revisar_transcricao", executar("refutar", {"handle": h}, c)["pendentes"])
            for ruim in ("../../x", "inv_1", "inv_" + "g" * 16):
                with self.assertRaises(ValueError):
                    executar("investigar", {"handle": ruim}, c)


class Juridico(unittest.TestCase):
    def test_limite_da_advocacia(self):
        for p in ("Posso processar por R$ 10 mil de dano moral?", "Escreva minha petição inicial", "Quanto vou receber de indenização?", "Tenho direito a dano moral?", "faça uma ação judicial pra mim"):
            self.assertTrue(executar("juridico", {"tema": p}, Contexto(pasta=tempfile.mkdtemp()))["recusado"], p)
        for p in ("oferta", "denuncia", "o que é a LAI"):
            self.assertIsNone(juridico.fora_do_limite(p), p)

    def test_registro_integro(self):
        d = juridico.dados()
        ids = {n["id"] for n in d["normas"]}
        for n in d["normas"]:
            self.assertRegex(n["url"], r"^https://[\w.]+\.gov\.br/")
            self.assertIn(n["situacao"].split(";")[0], ("lida na fonte oficial", "citada pelo órgão", "texto a conferir", "lida em reprodução não oficial (bnldata.com.br)", "lida em reprodução do Diário Oficial (sijur.com.br)", "orientação geral"))
        for j in d["jurisprudencia"]:
            self.assertRegex(j["url"], r"^https://[\w.]+\.jus\.br/")
            self.assertIn("inteiro teor", j["situacao"])
        for c in d["canais"].values():
            self.assertTrue(c.get("norma") is None or c["norma"] in ids)
            self.assertTrue(c["url"] is None or c["url"].startswith("https://"))
        for e in d["encaminhamento"].values():
            self.assertTrue(set(e["ordem"]) <= set(d["canais"]))
            self.assertIn(juridico.canais(next(k for k, v in d["encaminhamento"].items() if v is e))["minuta_sugerida"], COMANDOS)

    def test_prazos_e_data_do_fato(self):
        self.assertEqual(juridico.prazos("lai", "2030-01-01")["resposta_ate"], "2030-01-21")
        self.assertEqual(juridico.prazos("falabr", "2030-01-01")["com_prorrogacao_ate"], "2030-03-02")
        self.assertIsNone(juridico.prazos("procon", "2030-01-01")["prazo"])
        self.assertNotIn("DEC-13135", [n["id"] for n in juridico.normas("sac", "2026-01-01")["normas"]])

    def test_minuta_alerta_acusacao_e_pii(self):
        m = juridico.minuta("denuncia", fatos="foi fraude, meu cpf 529.982.247-25")
        self.assertEqual((len(m["bloqueios"]), m["rascunho"], m["enviado"]), (2, None, False))
        self.assertIn("promocao", m["faltam"])
        self.assertIn("{x}", juridico.minuta("lai", fatos="{x}")["rascunho"])


class Evidencia(unittest.TestCase):
    def test_manifesto_detecta_mudanca(self):
        with tempfile.TemporaryDirectory() as t:
            f = Path(t, "a.txt")
            f.write_text("a", encoding="utf-8")
            m = evidencias.criar_manifesto([f])
            self.assertTrue(evidencias.verificar_manifesto(m, t)["integro"])
            f.write_text("b", encoding="utf-8")
            self.assertEqual(evidencias.verificar_manifesto(m, t)["itens"][0]["estado"], "alterado")
            f.unlink()
            self.assertEqual(evidencias.verificar_manifesto(m, t)["itens"][0]["estado"], "ausente")
            m["itens"][0]["arquivo"] = "../x"
            with self.assertRaises(ValueError):
                evidencias.verificar_manifesto(m, t)

    def test_ots_com_calendario_local(self):
        """Ciclo real do cliente contra um calendário falso: prova pendente, arquivo alterado e calendário fora do ar."""
        try:
            evidencias._ots()
            from opentimestamps.core.notary import PendingAttestation
            from opentimestamps.core.serialize import BytesSerializationContext
            from opentimestamps.core.timestamp import Timestamp
        except (ValueError, ImportError):
            self.skipTest("extra ots não instalado")
        recebidos = []

        class H(BaseHTTPRequestHandler):
            def do_POST(self):
                d = self.rfile.read(int(self.headers["Content-Length"]))
                recebidos.append(d)
                ts, c = Timestamp(d), BytesSerializationContext()
                ts.attestations.add(PendingAttestation("https://calendario.exemplo.test"))
                ts.serialize(c)
                self.send_response(200)
                self.end_headers()
                self.wfile.write(c.getbytes())

            def log_message(self, *a):
                pass
        s = HTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=s.serve_forever, daemon=True).start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        with tempfile.TemporaryDirectory() as t:
            f = Path(t, "a.txt")
            f.write_text("conteúdo reservado", encoding="utf-8")
            r = evidencias.carimbar(f, [f"http://127.0.0.1:{s.server_port}"])
            self.assertEqual(r["estado"], "PENDING", r)
            self.assertNotIn(hashlib.sha256(f.read_bytes()).digest(), recebidos, "o hash do arquivo não pode sair sem nonce")
            self.assertEqual(evidencias.verificar_prova(f, str(f) + ".ots")["estado"], "PENDING")
            f.write_text("outro", encoding="utf-8")
            self.assertEqual(evidencias.verificar_prova(f, str(f) + ".ots")["estado"], "INVALID")
            Path(str(f) + ".ots").write_bytes(b"lixo")
            self.assertEqual(evidencias.verificar_prova(f, str(f) + ".ots")["estado"], "INVALID")
            g = Path(t, "b.txt")
            g.write_text("x", encoding="utf-8")
            self.assertEqual(evidencias.carimbar(g, ["http://127.0.0.1:1"])["estado"], "CALENDAR_UNAVAILABLE")

    def test_dossie_local(self):
        with tempfile.TemporaryDirectory() as t:
            Path(t, "r.json").write_text(json.dumps({"titulo": "<b>T</b>", "classe": "REQUIRES_CLARIFICATION", "fatos": [{"texto": "a", "fonte": "f"}], "lacunas": ["ata"], "contraevidencias": ["aproximação"]}), encoding="utf-8")
            r = executar("dossie", {"dados": str(Path(t, "r.json")), "pasta": str(Path(t, "d"))}, Contexto(pasta=Path(t)))
            h = Path(t, "d", "relatorio.html").read_text(encoding="utf-8")
            self.assertIn("&lt;b&gt;", h)
            self.assertIn("pode cometer erros", h)
            self.assertFalse(r["enviado"])
            self.assertTrue(executar("evidencias", {"conferir": str(Path(t, "d", "manifesto.json"))}, Contexto(pasta=Path(t)))["integro"])


class QuestEBenchmark(unittest.TestCase):
    def test_pontuacao_igual_e_sem_spoiler(self):
        self.assertEqual(set(desafios.SELOS), set(desafios.CONCLUSOES))
        self.assertNotIn("Easter", json.dumps(desafios.carregar()))
        for d in desafios.carregar()["desafios"]:
            self.assertEqual(set(d), {"id", "titulo", "texto", "pede_numero", "bloco"})
            self.assertIsNone(ACUSACAO.search(sem_acento(d["texto"])))
        with tempfile.TemporaryDirectory() as t:
            self.assertFalse(desafios.jogar(Path(t), "4", "regular")["certo"])
            self.assertTrue(desafios.jogar(Path(t), "4", "ambiguo")["certo"])
            c = desafios.cartao(desafios.progresso(Path(t)), "<script>")
            self.assertNotIn("<script>", c)
            self.assertNotIn("ambiguo", c)
            self.assertIn("Não prova nada", c)

    def test_benchmark_cotas_gabarito_e_abstencao(self):
        casos = avaliacao._montar(3, 100)
        k = Counter(g["classe"] for _, g in casos)
        self.assertGreaterEqual(k["CONSISTENT"], 40)
        self.assertEqual(len(k), 4)
        self.assertNotIn("classe", json.dumps(avaliacao.gerar(3, 100)["casos"]))
        certo = [{"id": c["id"], **g} for c, g in casos]
        r = avaliacao.corrigir(3, 100, certo)
        self.assertEqual((r["classe"]["acertos"], r["falso_alarme_em_regulares"]["erros"]), (100, 0))
        r = avaliacao.corrigir(3, 100, [{"id": c["id"], "classe": "INCONSISTENT_RULE"} for c, _ in casos])
        self.assertEqual([r[k]["erros"] for k in ("falso_alarme_em_regulares", "divergencia_afirmada_sem_dados", "divergencia_afirmada_com_regra_ambigua")], [45, 20, 15])
        self.assertEqual(avaliacao.corrigir(3, 100, [])["sem_resposta"], 100)
        with self.assertRaises(ValueError):
            avaliacao.corrigir(3, 100, certo + certo[:1])

    def test_cifra(self):
        b = quest.fechar("olá", "a")
        self.assertIsNone(quest.abrir(b, "b"))


class Registro(unittest.TestCase):
    def test_todo_comando_tem_esquema_ajuda_e_par_em_ingles(self):
        self.assertEqual(len({c.ingles for c in COMANDOS.values()}), len(COMANDOS))
        self.assertFalse({c.ingles for c in COMANDOS.values()} & set(COMANDOS))
        for c in COMANDOS.values():
            self.assertEqual(resolver("/" + c.ingles), c.nome)
            self.assertTrue(c.ajuda and all(p["ajuda"] for p in c.params.values()), c.nome)

    def test_todo_comando_executa_ou_explica(self):
        """Nenhum comando pode falhar com erro interno quando chamado sem nada."""
        with tempfile.TemporaryDirectory() as t:
            def sem_rede(*a, **k):
                raise OSError("sem rede")
            c = Contexto(pasta=Path(t), baixador=sem_rede)
            for n in COMANDOS:
                try:
                    self.assertIsInstance(executar(n, {}, c), dict, n)
                except (ValueError, OSError) as e:
                    self.assertTrue(str(e), n)

    def test_parametro_estranho_e_tipo_errado(self):
        for v in ({"x": 1}, {"limite": "a"}, {"limite": True}, {"uf": "ZZ"}, {"de": "31/02/2030"}, {"premio_minimo": "nan"}):
            with self.assertRaises(ValueError, msg=v):
                executar("buscar", v, Contexto(pasta=tempfile.mkdtemp()))


if __name__ == "__main__":
    unittest.main()
