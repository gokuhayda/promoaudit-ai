"""A02: esquema, paginação, deduplicação, cobertura, versões e falha explícita."""
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from promoaudit import radar
from promoaudit.comandos import Contexto, executar
from tests.fabrica import como_csv, promo, servidor


class Radar(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)

    def ctx(self, por_ano=None, falhas=()):
        return Contexto(pasta=Path(self.t.name), baixador=servidor(por_ano or {}, falhas), hoje=date(2030, 6, 15))

    def test_json_e_csv_dao_a_mesma_promocao(self):
        ps = [promo(1), promo(2)]
        a = [radar.normalizar_json(p) for p in ps]
        for sep in ";,":
            b = radar.ler_csv(como_csv(ps, sep))
            self.assertEqual(len(b), 2, "uma linha por prêmio não pode virar várias promoções")
            for x, y in zip(a, b):
                for k in ("numero", "modalidade", "certificado", "valor_total", "quantidade_premios", "series", "ufs"):
                    self.assertEqual(x[k], y[k], k)
                self.assertEqual(len(y["apuracoes"][0]["premios"]), 2)

    def test_grafias_da_modalidade(self):
        self.assertEqual(radar.modalidade("Assemelhada a Sorteio"), "Assemelhado a Sorteio")

    def test_formato_mudou_e_erro_e_nao_vazio(self):
        with self.assertRaises(radar.ErroRadar):
            radar.normalizar_json({"id": 1})
        with self.assertRaises(radar.ErroRadar):
            radar.ler_csv("a;b\n1;2\n")
        r = radar.buscar_scpc([2030], baixador=lambda *a, **k: {"corpo": b'{"erro": "x"}'})
        self.assertEqual(r["cobertura"][0]["estado"], "falhou")

    def test_falha_parcial_fica_declarada(self):
        r = executar("descobrir", {"de": "2029-01-01", "ate": "2030-12-31"}, self.ctx({2030: [promo(1)]}, falhas=[2029]))
        self.assertFalse(r["completo"])
        self.assertEqual([c["estado"] for c in r["cobertura"]], ["falhou", "ok"])
        self.assertIn("incompleto", r["aviso"])

    def test_deduplica_e_aponta_certificado_repetido(self):
        a, b = promo(1), promo(2, numeroCA="04.000001/2030")
        r = radar.buscar_scpc([2029, 2030], baixador=servidor({2029: [a], 2030: [a, b]}), pausa=0)
        self.assertEqual(len(r["promocoes"]), 2)
        self.assertEqual(list(r["certificados_repetidos"].values()), [["2030/00001", "2030/00002"]])

    def test_paginacao(self):
        c = self.ctx({2030: [promo(i) for i in range(1, 46)]})
        executar("descobrir", {"de": "2030-01-01"}, c)
        vistos = [x["numero"] for p in (1, 2, 3) for x in executar("buscar", {"limite": 20, "pagina": p}, c)["itens"]]
        self.assertEqual((len(vistos), len(set(vistos))), (45, 45))
        self.assertEqual(executar("buscar", {"limite": 20, "pagina": 4}, c)["itens"], [])
        with self.assertRaises(ValueError):
            executar("buscar", {"limite": 0}, c)

    def test_versoes_e_monitoramento(self):
        executar("descobrir", {"de": "2030-01-01"}, self.ctx({2030: [promo(1)]}))
        r = executar("monitorar", {}, self.ctx({2030: [promo(1, situacao="HOMOLOGADA"), promo(2)]}))
        self.assertEqual(r["novas"], ["2030/00002"])
        self.assertEqual(r["alteradas"]["2030/00001"], [{"campo": "situacao", "antes": "AUTORIZADA", "depois": "HOMOLOGADA"}])
        self.assertEqual(len(executar("aditamentos", {"numero": "2030/00001"}, self.ctx())["versoes"]), 2)
        self.assertEqual(executar("monitorar", {}, self.ctx({2030: [promo(1, situacao="HOMOLOGADA"), promo(2)]}))["alteradas"], {})

    def test_inconsistencias_e_controle_regular(self):
        self.assertEqual(radar.inconsistencias(radar.normalizar_json(promo(1))), [])
        ruim = promo(2, valorTotal=9.0, quantidadePremios="7", quantidadeSeries="0", dataFim="2029-01-01T03:00:00Z")
        ruim["mandatario"]["cnpj"] = "11111111111111"
        ruim["apuracoes"][0]["fimApuracao"] = "2030-04-01T12:00:00Z"
        self.assertEqual(len(radar.inconsistencias(radar.normalizar_json(ruim))), 6)

    def test_auditabilidade_nunca_e_plena_sem_elegiveis(self):
        p = radar.normalizar_json(promo(1))
        self.assertEqual(radar.auditabilidade(p)[0], "DISCOVERED")
        self.assertEqual(radar.auditabilidade(p, ["regulamento", "extracao", "resultado"])[0], "PARTIAL_AUDITABLE")
        self.assertEqual(radar.auditabilidade(p, ["regulamento", "extracao", "resultado", "elegiveis"])[0], "FULL_MATH_AUDITABLE")
        self.assertEqual(radar.auditabilidade(radar.normalizar_json(promo(1, modalidade="Vale-Brinde")))[0], "INSUFFICIENT_DATA")

    def test_consultas_e_exportacao(self):
        c = self.ctx({2030: [promo(1, nome="=cmd()"), promo(2, abrangencia="BR", modalidade="Concurso")]})
        executar("descobrir", {"de": "2030-01-01"}, c)
        self.assertEqual(executar("mapa", {}, c)["por_uf"]["SP"], 1)
        self.assertEqual(executar("mercado", {}, c)["valor_planejado"], "5000.00")
        self.assertEqual(executar("historico", {"promotora": "ficticia 1"}, c)["total"], 1)
        self.assertEqual(len(executar("comparar", {"promotoras": ["ficticia 1", "ficticia 2"]}, c)["comparacao"]), 2)
        self.assertEqual(executar("anomalias", {}, c)["total"], 0)
        self.assertIn(2030, executar("tendencias", {}, c)["serie"])
        s = Path(self.t.name) / "x.csv"
        executar("dataset", {"saida": str(s)}, c)
        self.assertIn("'=cmd()", s.read_text(encoding="utf-8"), "planilha não pode executar fórmula vinda da fonte")

    def test_importa_arquivo_sem_rede(self):
        a = Path(self.t.name) / "scpc.csv"
        a.write_text(como_csv([promo(1)]), encoding="utf-8")
        def sem_rede(*x, **k):
            raise AssertionError("usou a rede")
        c = Contexto(pasta=Path(self.t.name), baixador=sem_rede, hoje=date(2030, 6, 15))
        self.assertEqual(executar("descobrir", {"arquivo": str(a)}, c)["novas"], 1)

    def test_urls_e_extracao(self):
        u = radar.consulta_url(2030, uf="ac", modalidade="sorteio", promotora="a&b=c")
        self.assertIn("uf=AC", u)
        self.assertIn("a%26b%3Dc", u)
        for ruim in (dict(uf="XX"), dict(cnpj="1"), dict(modalidade="bingo")):
            with self.assertRaises(ValueError):
                radar.consulta_url(2030, **ruim)
        e = radar.ler_extracao(json.dumps({"numero": 90001, "dataApuracao": "06/01/2030", "listaDezenas": ["42046", "006564", "053708", "018061", "000530"]}))
        self.assertEqual((e["bilhetes"][0], e["data"]), ("042046", "2030-01-06"))
        with self.assertRaises(radar.ErroRadar):
            radar.ler_extracao('{"numero":1,"dataApuracao":"06/01/2030","listaDezenas":["1"]}')


if __name__ == "__main__":
    unittest.main()
