"""Correspondência formal, do endereço à prova. O envio é real, por SMTP, mas para um servidor deste próprio computador."""
import asyncio
import email
import email.policy
import json
import os
import smtplib
import socketserver
import sys
import tempfile
import threading
import unittest
from datetime import date
from email.message import EmailMessage
from pathlib import Path

from promoaudit import correspondencia as C
from promoaudit.comandos import ATALHOS, COMANDOS, Contexto, executar

PLUGIN = Path(__file__).resolve().parent.parent / "plugin"
P = [{"id": "1", "texto": "Quantidade de números elegíveis na data da apuração", "decide": "regra declarada"}, {"id": "2", "texto": "Cópia da ata de apuração, com tarja"}]
SAC = "sac@lojainventada.com.br"
FATOS = "O número divulgado em 01/03/2030 difere do que calculei pelo item 4."


class Caixa(socketserver.StreamRequestHandler):
    """SMTP mínimo: recebe e guarda. Só escuta em 127.0.0.1."""

    def handle(self):
        d = lambda t: self.wfile.write((t + "\r\n").encode())
        d("220 teste")
        corpo = None
        for l in self.rfile:
            t = l.decode("utf-8", "replace").rstrip("\r\n")
            if corpo is not None:
                if t == ".":
                    self.server.recebidas.append("\r\n".join(corpo))
                    corpo = None
                    d("250 guardada id=abc123")
                else:
                    corpo.append(t[1:] if t.startswith("..") else t)
            elif t.upper() == "DATA":
                corpo = []
                d("354 pode mandar")
            elif t.upper() == "QUIT":
                return d("221 tchau")
            else:
                d("250 ok")


class Fluxo(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.t, self.vistas = Path(t.name), []

        def pessoa(previa, codigo):
            self.vistas.append(previa)
            return "teste"
        self.c = Contexto(pasta=t.name, hoje=date(2030, 3, 10), confirmar=pessoa)
        self.id = executar("caso-administrativo", {"acao": "abrir", "assunto": "Apuração da Festa do Inverno", "canal": "promotora", "promocao": "Festa do Inverno", "pedidos": P}, self.c)["id"]

    def r(self, acao, **v):
        return executar("correspondencia", {"acao": acao, "caso": self.id, **v}, self.c)

    def redigir(self, **v):
        return self.r("redigir", **{"para": SAC, "fatos": FATOS, "nome": "Ana Lima", "empresa": "Loja Inventada", "certificado": "00.000000/2030", "prazo_dias": 10, "canal_conferido": "conferido", **v})

    def enviar(self, env, porta):
        m = EmailMessage(policy=email.policy.SMTP)
        m["From"], m["To"], m["Subject"] = "ana@teste.invalid", env["para"], env["assunto"]
        m.set_content(env["corpo"])
        with smtplib.SMTP("127.0.0.1", porta, timeout=5) as s:
            s.send_message(m)

    def test_do_rascunho_ao_dossie(self):
        r = self.redigir()
        self.assertTrue(r["pronto"], r)
        for x in (SAC, "Assunto: Esclarecimento", FATOS, "Anexos: nenhum"):
            self.assertIn(x, r["previa"])
        with self.assertRaises(C.ErroCorrespondencia):  # sem aprovação não há registro
            self.r("registrar-envio", codigo=r["codigo"], id_mensagem="x")
        a = self.r("aprovar", codigo=r["codigo"])
        self.assertEqual((a["aprovada"], self.vistas), (True, [r["previa"]]))
        with socketserver.TCPServer(("127.0.0.1", 0), Caixa) as s:
            s.recebidas = []
            threading.Thread(target=s.serve_forever, daemon=True).start()
            self.enviar(a["envio"], s.server_address[1])
            s.shutdown()
        self.assertEqual(len(s.recebidas), 1)
        m = email.message_from_string(s.recebidas[0], policy=email.policy.default)
        lido = {"para": m["To"], "cc": m["Cc"], "cco": m["Bcc"], "assunto": m["Subject"], "corpo": m.get_content(), "anexos": [p.get_filename() for p in m.iter_attachments()]}
        e = self.r("registrar-envio", codigo=r["codigo"], servico="SMTP local", id_mensagem="abc123", lido=lido)
        self.assertEqual(e["envio"]["estado"], "conferido")
        self.assertTrue(self.r("registrar-envio", codigo=r["codigo"], id_mensagem="abc123")["ja_estava"])
        s = executar("caso-administrativo", {"acao": "ver", "caso": self.id}, self.c)
        self.assertEqual((s["situacao"], s["prazos"][0]["ate"]), ("aguardando resposta", "2030-03-20"))
        self.assertEqual(s["comprovantes_que_faltam"], [])
        # resposta parcial, reiteração só do que falta
        self.assertIn("vai até 2030-03-20", str(self.r("reiterar", nome="Ana Lima")["bloqueios"]))
        executar("caso-administrativo", {"acao": "registrar", "caso": self.id, "evento": {"tipo": "resposta", "data": "2030-03-18", "respondido": [{"id": "1", "situacao": "respondido", "trecho": "eram 900 mil"}]}}, self.c)
        self.c.hoje = date(2030, 3, 25)
        r2 = self.r("reiterar", nome="Ana Lima")
        self.assertTrue(r2["pronto"], r2)
        self.assertIn("2. Cópia da ata", r2["previa"])
        self.assertNotIn("1. Quantidade", r2["previa"])
        self.assertIn("Reiteração: Esclarecimento", r2["previa"])
        k = self.r("comprovante")
        self.assertEqual((k["tentativas"], k["conferidas"]), (1, 1))
        self.assertIn("abc123", k["texto"])
        d = executar("dossie", {"caso": self.id, "pasta": str(self.t / "d"), "conteudo": {"titulo": "Conferência", "classe": "REQUIRES_CLARIFICATION", "promocao": {"nome": "Festa do Inverno"}, "fatos": [{"texto": "O número difere", "fonte": "cálculo"}],
                                "pedidos": ["Esclarecer a diferença"], "contraevidencias": ["pode ter havido desclassificação"], "lacunas": ["falta a ata"], "hipoteses": []}}, self.c)
        t = next(Path(d["pasta"]).glob("03_RELATORIO.*")).read_text(encoding="utf-8")
        self.assertIn("Tentativas de resolu", t)
        self.assertIn("eram 900 mil", t)
        self.assertNotIn(SAC, t)

    def test_ia_nao_aprova(self):
        self.c.confirmar = None
        r = self.redigir()
        a = self.r("aprovar", codigo=r["codigo"])
        self.assertEqual((a["aprovada"], "envio" in a), (False, False))

    def test_mudou_o_texto_mudou_o_codigo(self):
        a = self.redigir()["codigo"]
        b = self.redigir(fatos=FATOS + " Veja o item 5.")["codigo"]
        self.assertNotEqual(a, b)
        with self.assertRaises(C.ErroCorrespondencia):
            self.r("aprovar", codigo=a)

    def test_o_que_saiu_diferente_e_dito(self):
        r = self.redigir()
        env = self.r("aprovar", codigo=r["codigo"])["envio"]
        e = self.r("registrar-envio", codigo=r["codigo"], id_mensagem="1", lido={"para": f"Loja <{SAC}>, outro@x.com", "assunto": env["assunto"], "corpo": env["corpo"] + " Vocês erraram."})
        self.assertEqual(e["envio"]["difere_em"], ["destinatário", "corpo"])
        self.assertEqual(e["envio"]["nao_lido"], ["cópia", "cópia oculta", "anexos"])

    def aprovada(self, **v):
        r = self.redigir(**v)
        self.assertTrue(r["pronto"], r)
        return r, self.r("aprovar", codigo=r["codigo"])["envio"]

    def arq(self, nome, dado):
        a = self.t / nome
        a.write_bytes(dado if isinstance(dado, bytes) else dado.encode())
        return str(a)

    def test_cada_campo_trocado_depois_do_sim_e_dito(self):
        """rc.3: só para, assunto e corpo eram comparados."""
        reg = self.arq("regulamento.txt", "regra")
        trocas = {"para": "x@evil.com", "cc": ["x@evil.com"], "cco": "x@evil.com", "assunto": "outro", "corpo": "outro", "anexos": ["outro.pdf"]}
        nomes = {"para": "destinatário", "cc": "cópia", "cco": "cópia oculta", "assunto": "assunto", "corpo": "corpo", "anexos": "anexos"}
        for i, (k, v) in enumerate([("nada", None), *trocas.items(), ("bcc", "x@evil.com"), ("sha", None)]):
            self.c.pasta = self.t / f"p{i}"
            self.id = executar("caso-administrativo", {"acao": "abrir", "assunto": "A", "canal": "promotora", "pedidos": P}, self.c)["id"]
            r, env = self.aprovada(para=f"sac@campo{i}.com.br", cc=["juridico@campo.com.br"], anexos=[reg], fatos=f"{i} " * 60)
            lido = {**{c: env[c] for c in trocas}, "anexos": [{c: x[c] for c in ("arquivo", "sha256")} for x in env["anexos"]]}
            if k == "sha":
                lido["anexos"][0]["sha256"] = "0" * 64
            elif k == "bcc":
                lido.pop("cco")
                lido["bcc"] = v
            elif k != "nada":
                lido[k] = v
            e = self.r("registrar-envio", codigo=r["codigo"], id_mensagem="1", lido=lido)["envio"]
            self.assertEqual((e["estado"], e.get("difere_em")), ("conferido", None) if k == "nada" else ("diferente do aprovado", [{**nomes, "bcc": "cópia oculta", "sha": "anexos"}[k]]), k)

    def test_o_que_nao_foi_lido_e_dito(self):
        r, env = self.aprovada()
        e = self.r("registrar-envio", codigo=r["codigo"], id_mensagem="1", lido={k: env[k] for k in ("para", "assunto", "corpo")})
        self.assertEqual((e["envio"]["estado"], e["envio"]["nao_lido"]), ("conferido em parte", ["cópia", "cópia oculta", "anexos"]))
        self.assertIn("não foi lido", e["atencao"])

    def test_arquivo_do_caso_mexido(self):
        r, _ = self.aprovada()
        a = next((self.t / "manifestacoes").glob("adm_*.json"))
        bom = a.read_text(encoding="utf-8")
        for k, v in (("para", "x@evil.com"), ("cc", ["x@evil.com"]), ("assunto", "y"), ("corpo", "y"), ("nonce", "0"), ("tipo", "lai"), ("anexos", [{"arquivo": "a", "sha256": "0", "bytes": 1, "caminho": "a"}])):
            c = json.loads(bom)
            c["mensagens"][-1][k] = v
            a.write_text(json.dumps(c), encoding="utf-8")
            for acao in ("aprovar", "exportar", "registrar-envio"):
                with self.assertRaises(C.ErroCorrespondencia, msg=(k, acao)):
                    self.r(acao, codigo=r["codigo"], id_mensagem="1")

    def test_aprovacao_vale_uma_vez_e_por_um_dia(self):
        r, _ = self.aprovada()
        self.c.confirmar, pessoa = None, self.c.confirmar
        self.assertNotIn("envio", self.r("aprovar", codigo=r["codigo"]))
        self.c.confirmar = pessoa
        a = self.r("aprovar", codigo=r["codigo"])
        self.assertIn("já tinha sido aprovada", a["atencao"])
        self.assertEqual(a["valida_ate"], "2030-03-11")
        self.c.hoje = date(2030, 3, 11)
        self.assertTrue(self.r("exportar", codigo=r["codigo"])["arquivo"])
        self.c.hoje = date(2030, 3, 12)
        with self.assertRaises(C.ErroCorrespondencia):
            self.r("exportar", codigo=r["codigo"])
        with self.assertRaises(C.ErroCorrespondencia):
            self.r("registrar-envio", codigo=r["codigo"], id_mensagem="1", enviado_em="2030-03-09")
        self.assertEqual(self.r("registrar-envio", codigo=r["codigo"], id_mensagem="1")["envio"]["difere_em"], ["prazo da aprovação"])

    def test_anexo_trocado_entre_a_previa_e_o_sim(self):
        reg = self.arq("regulamento.txt", "regra")
        r = self.redigir(anexos=[reg])

        def troca(p, c):
            self.arq("regulamento.txt", "outra coisa")
            return "teste"
        self.c.confirmar = troca
        with self.assertRaises(C.ErroCorrespondencia):
            self.r("aprovar", codigo=r["codigo"])

    def test_exportar_eml(self):
        r, env = self.aprovada(cc=["juridico@lojainventada.com.br"], anexos=[self.arq("regulamento.txt", "regra")])
        x = self.r("exportar", codigo=r["codigo"])
        m = email.message_from_bytes(Path(x["arquivo"]).read_bytes(), policy=email.policy.default)
        self.assertEqual((m["To"], m["Cc"], m["Bcc"], m["Subject"], m["X-Unsent"], x["enviado"]), (SAC, "juridico@lojainventada.com.br", None, env["assunto"], "1", False))
        self.assertEqual([p.get_content().strip() for p in m.iter_attachments()], ["regra"])
        self.assertEqual(m.get_body().get_content().replace("\r\n", "\n"), env["corpo"])

    def test_segunda_via_quase_igual(self):
        r, env = self.aprovada()
        q = lambda **v: self.r("redigir", para=SAC, corpo=env["corpo"] + "\nObrigado.", **v)
        self.assertIn("quase igual", str(q()["bloqueios"]))
        self.assertTrue(q(motivo="faltou o anexo")["pronto"])

    def test_duplicada_massa_e_acusacao(self):
        r = self.redigir()
        self.r("aprovar", codigo=r["codigo"])
        self.assertIn("já foi aprovada", str(self.redigir()["bloqueios"]))
        for i in range(2):
            self.r("aprovar", codigo=self.redigir(para=f"sac@outra{i}.com.br")["codigo"])
        self.assertIn("disparo em massa", str(self.redigir(para="sac@quarta.com.br")["bloqueios"]))
        for f in ("A empresa cometeu fraude no sorteio.", "Meu CPF é 529.982." + "247-25"):
            self.assertFalse(self.redigir(para="sac@nova.com.br", fatos=f)["pronto"])
        self.assertIn("por preencher", str(self.redigir(para="sac@nova.com.br", certificado=None)["bloqueios"]))
        for cc in (["a@b.com", "c@b.com", "d@b.com"], [SAC]):
            with self.assertRaises(C.ErroCorrespondencia):
                self.redigir(cc=cc)

    def test_embargo(self):
        a = self.t / "emb.txt"
        a.write_text("Festa do Inverno\n", encoding="utf-8")
        os.environ["PROMOAUDIT_EMBARGO"] = str(a)
        self.addCleanup(os.environ.pop, "PROMOAUDIT_EMBARGO")
        self.assertIn("embargo", str(self.redigir()["bloqueios"]))

    def test_anexos(self):
        n = lambda nome, t: ((self.t / nome).write_text(t, encoding="utf-8"), str(self.t / nome))[1]
        fs = [n("regulamento.txt", "regra do item 4"), n("resultado.txt", "saiu 12.34567"), n("copia_regulamento.txt", "regra do item 4"), n("ORDEM_DE_ENVIO.md", "x"), n("lista.txt", "CPF 529.982." + "247-25"), n("receita.txt", "bolo")]
        s = self.r("anexos", anexos=fs)
        self.assertEqual([x["arquivo"] for x in s["levar"]], ["regulamento.txt", "resultado.txt"])
        self.assertEqual(len(s["deixar"]), 4)
        self.assertIn("tarja", str(self.redigir(anexos=[fs[4]])["bloqueios"]))
        r = self.redigir(anexos=fs[:1])
        self.assertIn("regulamento.txt", r["previa"])

    def test_limites(self):
        self.assertTrue(self.redigir(cc=["a@b.com", "c@b.com"])["pronto"])
        a = self.t / "grande.png"  # foto: não é aberta como texto
        a.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\0" * ((C.MAX_MB << 20) - 8))
        self.assertTrue(self.redigir(anexos=[str(a)])["pronto"])
        a.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\0" * ((C.MAX_MB << 20) - 7))
        self.assertIn(f"somam {C.MAX_MB} MB", str(self.redigir(anexos=[str(a)])["bloqueios"]))
        fs = []
        for i in range(6):
            fs.append(self.t / f"regulamento_{i}.txt")
            fs[-1].write_text(f"v{i}", encoding="utf-8")
        s = self.r("anexos", anexos=[str(f) for f in fs])
        self.assertEqual((len(s["levar"]), len(s["deixar"])), (5, 1))

    def test_prazo_pedido(self):
        r = self.redigir()
        self.assertIn("em 10 dias", r["previa"])
        self.r("aprovar", codigo=r["codigo"])
        e = self.r("registrar-envio", codigo=r["codigo"], id_mensagem="1", enviado_em="2030-03-10")
        self.assertEqual(e["envio"]["estado"], "informado")
        for dia, preso in ((20, True), (21, False)):
            self.c.hoje = date(2030, 3, dia)
            self.assertEqual("vai até" in str(self.r("reiterar", nome="Ana Lima")["bloqueios"]), preso)
        self.assertIn("prazo que você pediu passou", " ".join(executar("caso-administrativo", {"acao": "ver", "caso": self.id}, self.c)["proximo_passo"]))
        self.c.hoje = date(2030, 3, 15)
        self.assertTrue(self.r("reiterar", nome="Ana Lima", motivo="achei a ata")["pronto"])
        self.assertIn("Pedidos sem resposta completa em 2030-03-15: 1, 2.", self.r("comprovante")["texto"])

    def test_avisos(self):
        r = self.redigir(canal_conferido=None, tipo="notificacao")
        self.assertIn("ainda não foi conferido", str(r["conferir"]))
        self.assertIn("advogado", str(r["conferir"]))
        self.assertIn("lista de embargo", str(r["conferir"]))
        self.assertNotIn("ainda não foi conferido", str(self.redigir()["conferir"]))
        with self.assertRaises(C.ErroCorrespondencia):
            self.r("reiterar")
        self.assertIn("Quem assina", self.r("redigir", para=SAC, corpo="Texto meu. Quem assina: Ana", tipo="esclarecimento")["previa"])

    def test_atalhos(self):
        for a, (c, acao) in ATALHOS.items():
            self.assertIn(acao, COMANDOS[c].params["acao"]["opcoes"], a)
        self.assertEqual(executar("/contact-company", {"para": SAC, "site": "https://lojainventada.com.br"}, self.c)["estado"], "provável")
        self.assertEqual(executar("/acompanhar-resposta", {"caso": self.id}, self.c)["situacao"], "preparando")


class Canal(unittest.TestCase):
    S = "https://www.lojainventada.com.br/contato"

    def e(self, mail, **k):
        return C.conferir_canal(mail, self.S, **k)["estado"]

    def test_estados(self):
        self.assertEqual(self.e(SAC, fonte=self.S, texto_da_fonte=f"Fale com {SAC}."), "conferido")
        self.assertEqual(self.e("lojainventada@gmail.com", fonte=self.S, texto_da_fonte="lojainventada@gmail.com"), "conferido, com domínio de terceiro")
        self.assertEqual(self.e(SAC), "provável")
        self.assertEqual(self.e("lojainventada@gmail.com"), "não confirmado")
        self.assertEqual(self.e(SAC, fonte="https://blog.com/x", texto_da_fonte=SAC), "provável")

    def test_suspeitos(self):
        for m in ("sac@lojainventda.com.br", "sac@1ojainventada.com.br", "sac@xn--lojainventad-nbb.com.br"):
            self.assertEqual(self.e(m), "suspeito", m)
        self.assertEqual(self.e(SAC, fonte=self.S, texto_da_fonte="outro@lojainventada.com.br"), "suspeito")

    def test_orgao_falso_dominio_curto_e_endereco_dentro_de_outro(self):
        f = lambda m, site, fonte=None, t=None: C.conferir_canal(m, site, fonte, t)
        self.assertFalse(f("sac@terceiro.com", "https://empresa.com.br", "https://phishinggov.br/x", "sac@terceiro.com")["pode_usar"])
        self.assertTrue(f("sac@terceiro.com", "https://empresa.com.br", "https://www.gov.br/x", "sac@terceiro.com")["pode_usar"])
        self.assertEqual(f("sac@1tau.com.br", "https://itau.com.br")["estado"], "suspeito")
        self.assertIn("parecido", str(f("sac@itai.com.br", "https://itau.com.br", "https://itau.com.br/c", "sac@itai.com.br")["alertas"]))
        for t in ("falso_sac@empresa.com.br", "x.sac@empresa.com.br", "sac@empresa.com.br.evil.com", "sac@empresa.com.brx"):
            self.assertEqual(f("sac@empresa.com.br", "https://empresa.com.br", "https://empresa.com.br/c", t)["estado"], "suspeito", t)
        for t in ("(sac@empresa.com.br)", "sac @ empresa.com.br", "escreva para sac@empresa.com.br.", "SAC@EMPRESA.COM.BR"):
            self.assertEqual(f("sac@empresa.com.br", "https://empresa.com.br", "https://empresa.com.br/c", t)["estado"], "conferido", t)

    def test_endereco_de_pessoa_e_invalidos(self):
        self.assertTrue(any("pessoa" in a for a in C.conferir_canal("joana.lima@lojainventada.com.br", self.S)["alertas"]))
        self.assertFalse(any("pessoa" in a for a in C.conferir_canal(SAC, self.S)["alertas"]))
        for m in ("a@b", "a b@c.com", "a@c.com,b@c.com", "s\u0430c@c.com", "Loja <a@c.com>"):
            with self.assertRaises(C.ErroCorrespondencia):
                C.conferir_canal(m, self.S)


class PeloAgente(unittest.TestCase):
    """O caminho de verdade: cliente MCP, servidor MCP e janela de confirmação."""

    def rodar(self, resposta):
        try:
            from mcp import StdioServerParameters, stdio_client
            from mcp.client import Client
            from mcp.types import ElicitResult
        except ImportError:
            self.skipTest("extra mcp não instalado")
        janelas = []

        async def janela(ctx, p):
            janelas.append(p.message)
            return ElicitResult(action=resposta, content={"li_e_concordo": True} if resposta == "accept" else None)

        async def ir():
            with tempfile.TemporaryDirectory() as t:
                p = StdioServerParameters(command=sys.executable, args=["servidor.py"], env={**os.environ, "PROMOAUDIT_PASTA": t}, cwd=str(PLUGIN))
                async with Client(stdio_client(p), elicitation_callback=janela) as c:
                    async def f(**m):
                        r = await c.call_tool("investigate_gap", {"manifestacao": m})
                        return json.loads(r.content[0].text)
                    i = (await f(acao="abrir", assunto="Apuração", canal="promotora", promocao="Festa", pedidos=P))["id"]
                    d = await f(acao="redigir", caso=i, para=SAC, fatos=FATOS, nome="Ana Lima", empresa="Loja", certificado="0")
                    return await f(acao="aprovar", caso=i, codigo=d["codigo"])
        return asyncio.run(ir()), janelas

    def test_aceita(self):
        r, j = self.rodar("accept")
        self.assertEqual((r["aprovada"], r["confirmacao"], len(j)), (True, "janela do aplicativo", 1))
        self.assertIn(SAC, j[0])
        self.assertIn(FATOS, j[0])

    def test_recusa(self):
        r, _ = self.rodar("decline")
        self.assertEqual((r["aprovada"], "envio" in r), (False, False))


if __name__ == "__main__":
    unittest.main()
