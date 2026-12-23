"""Achados da reauditoria da rc.3 no motor, no radar, nos prazos e nas normas. Cada teste falha na rc.3."""
import http.client
import tempfile
import unittest
from datetime import date
from itertools import product
from unittest import mock

from promoaudit import acompanhamento, juridico, mecanismo, radar, rede, regras
from promoaudit.comandos import Contexto, executar

REGRA = {"componentes": [{"nome": "serie", "digitos": [{"premio": 1, "posicao": 1}, {"premio": 2, "posicao": 1}], "faixa": [0, 24], "ajuste": "subtrair_ate_caber"},
                         {"nome": "bilhete", "digitos": [{"premio": i, "posicao": 2} for i in range(1, 6)], "faixa": [0, 99999]}]}
B = ["012345", "067890", "011111", "022222", "033333"]


class Ilegivel(unittest.TestCase):
    def test_algarismo_fora_da_conta_nao_faz_falta(self):
        r = executar("calcular", {"regra": REGRA, "bilhetes": ["?12345", *B[1:]], "publicado": regras.apurar(REGRA, B)["numero"]}, Contexto())
        self.assertEqual((r["referencia"], r["classe"]), (regras.apurar(REGRA, B)["numero"], "CONSISTENT"))
        self.assertIn("não muda", r["ilegivel"])

    def test_ajuste_pode_anular_a_duvida(self):
        g = {"componentes": [{"nome": "n", "digitos": [{"premio": 1, "posicao": 1}, {"premio": 2, "posicao": 1}], "faixa": [0, 9], "ajuste": "subtrair_ate_caber"}]}
        self.assertEqual(len(regras.ilegiveis(g, ["01234?", *B[1:]])[0]), 1)  # a dezena some no ajuste
        self.assertEqual(len(regras.ilegiveis(g, [B[0], "06789?", *B[2:]])[0]), 10)

    def test_duvida_que_importa_nao_vira_resultado(self):
        r = executar("calcular", {"regra": REGRA, "bilhetes": ["0123?5", *B[1:]], "publicado": "05.12345"}, Contexto())
        self.assertEqual((r["referencia"], r["quantas_possiveis"], len(r["referencias_possiveis"])), (None, 10, 10))
        self.assertIn("alguma_leitura_da_o_divulgado", r)

    def test_confere_com_forca_bruta(self):
        for i, j in product(range(5), range(6)):
            bs = list(B)
            bs[i] = bs[i][:j] + "?" + bs[i][j + 1:]
            esperado = {regras.apurar(REGRA, [b.replace("?", x) for b in bs])["numero"] for x in "0123456789"}
            self.assertEqual(set(regras.ilegiveis(REGRA, bs)[0]), esperado)

    def test_limites(self):
        for ruim in (["?????" + "?", *B[1:]], ["01234x", *B[1:]], B, "x"):
            with self.assertRaises(regras.ErroRegra):
                regras.ilegiveis(REGRA, ruim)
        self.assertGreater(regras.ilegiveis({"componentes": [{"nome": "n", "digitos": [{"premio": 1, "posicao": 1}], "faixa": [0, 4]}]}, ["01234?"])[1], 0)


class Desclassificado(unittest.TestCase):
    G = {"componentes": [{"nome": "n", "digitos": [{"premio": i, "posicao": 1} for i in range(1, 6)], "faixa": [0, 99999]}],
         "busca": {"unidade": "numero", "sentido": "inferior_depois_superior", "circular": False}, "busca_desclassificado": {"unidade": "numero", "sentido": "superior_depois_inferior", "circular": False}}

    def test_as_duas_regras_declaradas_aparecem(self):
        hs = mecanismo._hipoteses_de_busca(self.G)
        self.assertEqual([h[0] for h in hs[:2]], ["regra declarada", "regra declarada para desclassificado"])
        self.assertEqual(sum(h[1].startswith("declarada") for h in hs), 2)
        c = mecanismo.cenarios(self.G, B, "60123")
        x = next(x for x in c["cenarios"] if "desclassificado" in x["hipotese"])
        self.assertIn("foi distribuído e depois desclassificado", x["necessarias"][0])
        self.assertIn("qualquer das regras declaradas exige", str(c["vale_para_toda_extracao_informada"]))

    def test_so_a_de_desclassificado(self):
        g = {k: v for k, v in self.G.items() if k != "busca"}
        self.assertEqual(mecanismo._hipoteses_de_busca(g)[0][0], "regra declarada para desclassificado")


class Radar(unittest.TestCase):
    def test_certificado_com_e_sem_pontuacao(self):
        for c in ("01.000001/2030", "010000012030", " 01 000001-2030 "):
            self.assertIn("numeroCertificado=010000012030", radar.consulta_url(2030, certificado=c))
            self.assertEqual(len(radar.filtrar([{"certificado": "01.000001/2030"}, {"certificado": "010000012030"}, {"certificado": None}, {"certificado": "02.000001/2030"}], certificado=c)), 2)
        for ruim in ("abc", "01.0?1", "1", "0" * 21):
            with self.assertRaises(radar.ErroRadar):
                radar.consulta_url(2030, certificado=ruim)

    def test_aderentes_nao_se_perdem(self):
        self.assertEqual(radar.normalizar_json({"numeroPromocao": "1", "aderentes": [{"cnpj": "1", "razaoSocial": "X"}, "lixo"]})["aderentes"], [{"cnpj": "1", "nome": "X", "uf": None}])
        self.assertNotIn("aderentes", radar.normalizar_json({"numeroPromocao": "1"}))  # sem mudar o hash do que já está guardado


class Redirecionamento(unittest.TestCase):
    def ir(self, destinos):
        vistos = []

        class R:
            def __init__(s, d):
                s.status, s.d = (302, d) if d else (200, None)

            def getheader(s, n):
                return s.d if n == "Location" else None

            def getheaders(s):
                return []

            def read(s, n):
                return b""

        class C:
            def __init__(s, host, ip, prazo):
                s.host = host

            def request(s, m, alvo, headers):
                vistos.append(s.host + alvo)

            def getresponse(s):
                return R(destinos.pop(0))

            def close(s):
                pass
        with mock.patch.object(rede, "resolver", lambda h, p: ["203.0.113.1"]):
            return rede.baixar("https://falabr.cgu.gov.br/", conexao=C)["url"], vistos

    def test_http_do_mesmo_orgao_segue_em_https(self):
        self.assertEqual(self.ir(["http://falabr.cgu.gov.br/web/home", None]), ("https://falabr.cgu.gov.br/web/home", ["falabr.cgu.gov.br/", "falabr.cgu.gov.br/web/home"]))

    def test_o_resto_continua_recusado(self):
        for d in ("http://evil.com/", "http://falabr.cgu.gov.br:8080/", "http://u:p@falabr.cgu.gov.br/", "http://169.254.169.254/", "ftp://falabr.cgu.gov.br/", "http://falabr.cgu.gov.br.evil.com/"):
            with self.assertRaises(rede.ErroRede, msg=d):
                self.ir([d, None])


class Prazos(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.c = Contexto(pasta=t.name, hoje=date(2030, 10, 20))
        self.id = executar("caso-administrativo", {"acao": "abrir", "assunto": "a", "canal": "falabr", "pedidos": [{"id": "1", "texto": "ata"}, {"id": "2", "texto": "total"}]}, self.c)["id"]
        self.ev(tipo="protocolo", data="2030-10-01", protocolo="1")

    def ev(self, **e):
        return executar("caso-administrativo", {"acao": "registrar", "caso": self.id, "evento": e}, self.c)

    def test_exigencias(self):
        """(início, fim) de cada exigência e os dias de suspensão que a união dá."""
        for per, dias in (([(5, 15), (7, 15)], 10), ([(5, 10), (10, 12)], 7), ([(5, 8), (10, 12)], 5), ([(5, 15), (7, 9)], 10), ([(5, 5)], 0)):
            self.setUp()
            for a, _ in per:
                self.ev(tipo="exigencia", data=f"2030-10-{a:02d}", texto="x")
            for i, (_, z) in enumerate(per):
                s = self.ev(tipo="cumprimento", data=f"2030-10-{z:02d}", exigencia=i + 2)
            self.assertEqual(s["prazos"][0]["ate"], date.fromordinal(date(2030, 10, 31).toordinal() + dias).isoformat(), per)

    def test_resposta_parcial_mantem_o_prazo(self):
        s = self.ev(tipo="resposta", data="2030-10-10", respondido=[{"id": "1", "situacao": "respondido", "trecho": "x"}])
        self.assertEqual((s["situacao"], s["prazos"][0]["ate"], s["prazos"][0]["o_que"]), ("respondido em parte", "2030-10-31", "resposta do órgão ao que falta (2)"))
        s = self.ev(tipo="resposta", data="2030-10-12", respondido=[{"id": "2", "situacao": "negado", "trecho": "sigilo"}])
        self.assertEqual(s["prazos"], [])
        self.assertIn("9.784", " ".join(s["proximo_passo"]))


class Leitura(unittest.TestCase):
    T = "Informamos que a ata foi enviada ao setor. O total de números elegíveis foi de 900 mil. Solicitamos o envio de documentos em 20 dias. Ok."

    def test_pistas_apontam_a_frase(self):
        r = acompanhamento.pistas(self.T, [{"id": 1, "texto": "Cópia da ata"}, {"id": 2, "texto": "Total de números elegíveis"}, {"id": 3, "texto": "Valor da multa aplicada"}])
        self.assertEqual({k: [x["frase"] for x in v] for k, v in r["pistas"].items()}, {"exigencia": [3], "prazo": [3]})
        self.assertEqual(r["onde_ler_cada_pedido"]["2"], [{"frase": 2, "trecho": "O total de números elegíveis foi de 900 mil."}])
        self.assertEqual(r["sem_trecho_parecido"], ["1", "3"])
        muitas = acompanhamento.pistas("Prazo de 10 dias corridos. " * 12, [{"id": 1, "texto": "prazo corrido"}])
        self.assertEqual((len(muitas["pistas"]["prazo"]), len(muitas["onde_ler_cada_pedido"]["1"])), (8, 3))

    def test_complemento(self):
        c = {"protocolo": "9", "assunto": "Ata", "canal": "falabr", "pedidos": [{"id": "1", "texto": "ata"}, {"id": "2", "texto": "total"}], "id": "adm_0", "respostas": {}, "eventos": [{"tipo": "protocolo", "data": "2030-01-02", "n": 1}]}
        r = acompanhamento.complementar(c, None, hoje="2030-01-05")
        self.assertEqual((r["pronto"], "[o que há de novo" in r["rascunho"], "Promoção:" in r["rascunho"], "sem resposta" in r["rascunho"], "Documentos juntados" in r["rascunho"]), (False, True, False, False, False))
        c["respostas"], c["promocao"] = {"1": {"id": "1", "situacao": "parcial", "trecho": "x", "evento": 1}}, "Festa"
        r = acompanhamento.complementar(c, "Achei a ata.", ["a.pdf"], hoje="2030-01-05")
        self.assertIs(r["pronto"], True)
        for x in ("Promoção: Festa.", "- a.pdf", "1. ata (respondido em parte)", "2. total"):
            self.assertIn(x, r["rascunho"])
        self.assertIs(acompanhamento.complementar(c, "a loja fraudou", hoje="2030-01-05")["pronto"], False)

    def test_prazo_vencido_e_encerramento(self):
        c = {"protocolo": "9", "assunto": "Ata", "canal": "falabr", "pedidos": [{"id": "1", "texto": "ata"}], "id": "adm_0", "respostas": {}, "eventos": [{"tipo": "protocolo", "data": "2030-01-01", "n": 1}]}
        for hoje, venceu in (("2030-01-31", False), ("2030-02-01", True)):
            s = acompanhamento.situacao(c, hoje)
            self.assertEqual((s["prazos"][0]["vencido"], "passou" in " ".join(s["proximo_passo"])), (venceu, venceu), hoje)
        c["eventos"].append({"tipo": "encerramento", "data": "2030-01-20", "n": 2})
        s = acompanhamento.situacao(c, "2030-02-05")
        self.assertEqual((s["situacao"], s["prazos"]), ("encerrado", []))
        self.assertIn("encerrada com pedidos em aberto", " ".join(s["proximo_passo"]))
        self.assertIn("9.784", " ".join(s["proximo_passo"]))
        self.assertNotIn("9.784", " ".join(acompanhamento.situacao({**c, "canal": "promotora"}, "2030-02-05")["proximo_passo"]))


class Normas(unittest.TestCase):
    def ids(self, *a, **k):
        return [n["id"] for n in juridico.normas(*a, **k)["normas"]]

    def test_sac_na_data_do_fato(self):
        for d, x in (("2022-10-02", []), ("2022-10-03", ["DEC-11034"]), ("2026-11-01", ["DEC-11034"]), ("2026-11-02", ["DEC-13135"])):
            self.assertEqual(self.ids("sac", d), x, d)
        self.assertEqual(self.ids("sac"), ["DEC-13135"])

    def test_prazo_da_lai_e_do_falabr(self):
        self.assertEqual([juridico.prazos(c, "2030-01-01")["com_prorrogacao_ate"] for c in ("lai", "falabr")], ["2030-01-31", "2030-03-02"])

    def test_minuta_recusa_campo_estranho(self):
        with self.assertRaisesRegex(ValueError, r"\['cpf'\]"):
            juridico.minuta("lai", cpf="1")

    def test_normas_centrais_foram_lidas(self):
        n = {x["id"]: x for x in juridico.dados()["normas"]}
        for i in ("LEI-5768", "DEC-70951", "LGPD", "CDC", "LAI", "DEC-9492", "LEI-9784", "CC", "DEC-11034", "DEC-13135"):
            self.assertEqual(n[i]["situacao"], "lida na fonte oficial", i)
        for x in n.values():
            self.assertLess(x["vigencia_inicio"], x.get("vigencia_fim", "9999"))


if __name__ == "__main__":
    unittest.main()
