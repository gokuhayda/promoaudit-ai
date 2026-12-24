"""Lógica comercial: onze categorias de falha, contraexemplo mínimo, vetores e fronteira de uso."""
import ast
import json
import tempfile
import unittest
from pathlib import Path

from promoaudit import logica_comercial as lc
from promoaudit.comandos import Contexto, executar


def cup(cod, tipo="percentual", valor="10", **k):
    return {"codigo": cod, "empresa": "Loja Fictícia", "tipo": tipo, "valor": valor, **k}


def sim(pol, **c):
    return lc.simular(lc.politica(pol), lc.cenario({"data": "2030-06-15", "itens": [{"preco": "100"}], **c}))


class Simulador(unittest.TestCase):
    def test_validade_limite_regiao_e_acumulo(self):
        pol = {"cupons": [cup("A", inicio="2030-06-01", fim="2030-06-15", acumula_com="todos"), cup("B", valor="20", acumula_com="nenhum"), cup("C", "valor", "5", acumula_com="todos")],
               "limites_de_uso": {"A": 2}, "regioes": {"C": ["PR"]}}
        self.assertEqual(sim(pol, cupons=["A"])["total"], 9000)
        self.assertEqual(sim(pol, cupons=["A"], data="2030-06-16")["recusados"], {"A": "fora da validade"})
        self.assertEqual(sim(pol, cupons=["A"], data="2030-05-31")["recusados"], {"A": "fora da validade"})
        self.assertEqual(sim(pol, cupons=["A"], usos={"A": 2})["recusados"], {"A": "limite de uso atingido"})
        self.assertEqual(sim(pol, cupons=["A"], usos={"A": 1})["aplicados"], ["A"])
        self.assertEqual(sim(pol, cupons=["C"], regiao="SP")["recusados"], {"C": "fora da região"})
        self.assertEqual(sim(pol, cupons=["A", "B"])["recusados"], {"B": "não acumula"})
        self.assertEqual(sim(pol, cupons=["A", "A"])["total"], 9000)
        self.assertEqual(sim(pol, cupons=["A", "C"], regiao="PR")["total"], 8500)
        self.assertEqual(sim(pol, cupons=["X"])["total"], 10000)

    def test_frete_cashback_teto_e_minimo(self):
        self.assertEqual(sim({"cupons": [cup("F", "frete_gratis", None)]}, cupons=["F"], frete="15")["total"], 10000)
        r = sim({"cupons": [cup("A")], "cashback": 10}, cupons=["A"], frete="15")
        self.assertEqual((r["total"], r["cashback"]), (10500, 900))
        self.assertEqual(sim({"cupons": [cup("A", valor="80")], "desconto_maximo": 30}, cupons=["A"])["total"], 7000)
        self.assertEqual(sim({"cupons": [cup("A", "valor", "500")], "pagamento_minimo": "1"}, cupons=["A"])["total"], 100)
        pol = {"cupons": [cup("P", valor="50", acumula_com="todos"), cup("V", "valor", "10", minimo="80", acumula_com="todos")]}
        self.assertEqual(sim(pol, cupons=["P", "V"])["total"], 4000)
        self.assertEqual(sim({**pol, "minimo_calculado": "depois"}, cupons=["P", "V"])["total"], 5000)

    def test_arredondamento_por_item(self):
        k = dict(cupons=["A"], itens=[{"preco": "0.99", "quantidade": 10}])
        self.assertNotEqual(sim({"cupons": [cup("A", valor="7")]}, **k)["total"], sim({"cupons": [cup("A", valor="7")], "arredondamento": "item"}, **k)["total"])


class Investigacao(unittest.TestCase):
    def achar(self, pol, **k):
        return {a["id"]: a for a in lc.investigar(pol, 1500, 3, **k)["achados"]}

    def test_falhas_plantadas_sao_achadas(self):
        a = self.achar({"cupons": [cup("M", "valor", "50", minimo="100")]})
        self.assertIn("mais_itens_nao_barateia", a)
        a = self.achar({"cupons": [cup("P", valor="50", acumula_com="todos"), cup("V", "valor", "30", acumula_com="todos")]})
        self.assertIn("ordem_indiferente", a)
        self.assertIn("total_minimo", a)
        self.assertIn("desconto_maximo", a)
        self.assertIn("dividir_nao_compensa", a)
        self.assertIn("arredondamento", self.achar({"cupons": [cup("P", valor="7")]}, propriedades=["arredondamento"]))

    def test_controle_politica_robusta_nao_gera_alarme(self):
        a = self.achar({"cupons": [cup("P", valor="10", acumula_com="nenhum")], "pagamento_minimo": "1"}, propriedades=["total_minimo", "desconto_maximo", "mais_itens_nao_barateia", "ordem_indiferente"])
        self.assertEqual(a, {})

    def test_contraexemplo_e_minimo_e_reproduzivel(self):
        pol = {"cupons": [cup("P", valor="50", acumula_com="todos"), cup("V", "valor", "30", acumula_com="todos"), cup("X", valor="5", acumula_com="todos")]}
        x, y = (lc.investigar(pol, 800, 9, ["ordem_indiferente"]) for _ in range(2))
        self.assertEqual(x, y)
        c = x["achados"][0]["contraexemplo"]
        self.assertEqual((len(c["cupons"]), len(c["itens"]), c["frete"]), (2, 1, "0.00"))
        self.assertIn("ordem_indiferente", lc._violacoes(lc.politica(pol), lc.cenario(c), ("ordem_indiferente",)))

    def test_vetores_detectam_sistema_com_erro(self):
        pol = {"cupons": [cup("A", fim="2030-06-15", minimo="50"), cup("B", "valor", "20", minimo="100")]}
        with tempfile.TemporaryDirectory() as t:
            c = Contexto(pasta=Path(t))
            f, g = Path(t, "v.json"), Path(t, "r.json")
            executar("fuzz-cupons", {"politica": pol, "saida": str(f), "casos": 300}, c)
            v = json.loads(f.read_text(encoding="utf-8"))
            certo = [{"id": x["id"], "total": x["esperado"]["total"], "aplicados": x["esperado"]["aplicados"]} for x in v["vetores"]]
            g.write_text(json.dumps(certo), encoding="utf-8")
            self.assertEqual(executar("fuzz-cupons", {"vetores": str(f), "resultados": str(g)}, c)["divergentes"], 0)
            sem_validade = lc.politica({"cupons": [cup("A", minimo="50"), cup("B", "valor", "20", minimo="100")]})
            g.write_text(json.dumps([{"id": x["id"], "total": f"{(r := lc.simular(sem_validade, lc.cenario(x['entrada'])))['total'] / 100:.2f}", "aplicados": r["aplicados"]} for x in v["vetores"]]))
            self.assertGreater(executar("fuzz-cupons", {"vetores": str(f), "resultados": str(g)}, c)["divergentes"], 0)


class Fronteira(unittest.TestCase):
    def test_modulo_nao_tem_como_usar_rede(self):
        for m in ("logica_comercial", "ofertas"):
            arv = ast.parse(Path(lc.__file__).with_name(f"{m}.py").read_text(encoding="utf-8"))
            nomes = {a.name.split(".")[0] for n in ast.walk(arv) if isinstance(n, ast.Import) for a in n.names} | {(n.module or a.name) for n in ast.walk(arv) if isinstance(n, ast.ImportFrom) for a in n.names}
            self.assertFalse(nomes & {"socket", "http", "urllib", "requests", "rede", "subprocess", "ssl", "asyncio"}, m)

    def test_relato_exige_origem_legitima(self):
        k = dict(empresa="Loja", descricao="d", cenario_="c", impacto="i")
        for o in ("producao_sem_autorizacao", "invasao", ""):
            with self.assertRaises(ValueError):
                lc.relatar(origem=o, **k)
        with self.assertRaises(ValueError):
            lc.relatar(origem="ambiente_autorizado", **k)
        r = lc.relatar(origem="uso_normal", **k)
        self.assertFalse(r["enviado"])
        self.assertIn("em particular", r["relatorio"])

    def test_entradas_invalidas(self):
        for p in ({}, {"cupons": []}, {"cupons": [cup("A"), cup("a")]}, {"cupons": [cup("A")], "url": "https://x"}, {"cupons": [cup("A")], "limites_de_uso": {"A": 0}}, {"cupons": [cup("A")], "cashback": 500}):
            with self.assertRaises(ValueError):
                lc.politica(p)
        with self.assertRaises(ValueError):
            lc.investigar({"cupons": [cup("A")]}, 10 ** 6)


if __name__ == "__main__":
    unittest.main()
