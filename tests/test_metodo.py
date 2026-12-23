"""Capacidades de método: evidência mínima, defesa, leituras, fontes, tempo, força da frase, resposta, novidade e investigação cega."""
import json
import random
import tempfile
import unittest
from pathlib import Path

from harness import metodo as medida
from harness import quest as hq
from promoaudit import investigar as inv
from promoaudit import metodo as M
from promoaudit.comandos import Contexto, executar

R = {"componentes": [{"nome": "serie", "digitos": [{"premio": 1, "posicao": 2}, {"premio": 2, "posicao": 2}], "faixa": [0, 99]}, {"nome": "cupom", "digitos": [{"premio": i, "posicao": 1} for i in range(1, 6)], "faixa": [0, 99999]}],
     "busca": {"unidade": "numero", "sentido": "superior", "circular": False}}
B = ["012345", "045678", "011111", "022222", "033333"]  # referência 47.58123


def declarada(r):
    return next(h for h in r["hipoteses"] if h.get("declarada"))


class Limites(unittest.TestCase):
    def test_contra_todos_os_conjuntos_possiveis(self):
        r = random.Random(11)
        for _ in range(500):
            n = r.randint(2, 8)
            alvo = r.randrange(n)
            verdade = set(r.sample(range(n), r.randint(1, n))) | {alvo}
            s = {}
            if r.random() < .5:
                s["maior"] = max(verdade)
            if r.random() < .5:
                s["menor"] = min(verdade)
            if r.random() < .6:
                s["total"] = len(verdade) if r.random() < .8 else r.randint(0, n)
            if r.random() < .6:
                a = r.randrange(n)
                b = r.randint(a, n - 1)
                s["contagens"] = [(a, b, sum(a <= x <= b for x in verdade))]
            a = r.randrange(n)
            f = [(a, r.randint(a, n - 1))]
            ok = []
            for m in range(1 << n):
                c = {i for i in range(n) if m >> i & 1}
                if (alvo in c and s.get("maior", max(c)) == max(c) and s.get("menor", min(c)) == min(c) and s.get("total", len(c)) == len(c)
                        and all(sum(x <= e <= y for e in c) == q for x, y, q in s.get("contagens", []))):
                    ok.append(sum(f[0][0] <= e <= f[0][1] for e in c))
            self.assertEqual(M.limites(n, alvo, f, s), (min(ok), max(ok)) if ok else None, (n, alvo, f, s))

    def test_faixas_sobrepostas(self):
        with self.assertRaises(M.ErroMetodo):
            M.limites(10, 5, [(0, 4)], {"contagens": [(0, 5, 2), (5, 9, 2)]})


class EvidenciaMinima(unittest.TestCase):
    def test_um_agregado_decide(self):
        r = M.evidencia_minima(R, B, "47.60000")
        self.assertEqual(len(r["minimo_decisivo"]), 1)
        self.assertIn("47.58123 a 47.59999", r["minimo_decisivo"][0]["pedir"])
        self.assertEqual(declarada(r)["estado"], "em aberto")
        z = lambda q: declarada(M.evidencia_minima(R, B, "47.60000", {"contagens": [{"de": "47.58123", "ate": "47.59999", "quantidade": q}]}))["estado"]
        self.assertEqual((z(0), z(1)), ("condição satisfeita", "refutada"))

    def test_total_sozinho_pode_refutar(self):
        # 10 milhões de números, 1.877 teriam de estar vagos: um total maior que o resto não deixa espaço
        self.assertEqual(declarada(M.evidencia_minima(R, B, "47.60000", {"total": 10 ** 7 - 1876}))["estado"], "refutada")
        self.assertEqual(declarada(M.evidencia_minima(R, B, "47.60000", {"total": 10 ** 7 - 1877}))["estado"], "em aberto")

    def test_maior_numero_decide_busca_para_baixo(self):
        g = {**R, "busca": {**R["busca"], "sentido": "inferior"}}
        r = M.evidencia_minima(g, ["99999"] * 5, "99.99000")
        self.assertEqual(r["minimo_decisivo"][0]["pedir"], "maior número elegível")
        self.assertEqual(declarada(M.evidencia_minima(g, ["99999"] * 5, "99.99000", {"maior": "99.99000"}))["estado"], "condição satisfeita")

    def test_dado_impossivel_e_dito(self):
        self.assertFalse(M.evidencia_minima(R, B, "47.60000", {"maior": "10.00000"})["coerente"])

    def test_extracao_usada_elimina_a_outra(self):
        r = M.evidencia_minima(R, {"a": B, "b": B[::-1]}, "47.60000", {"extracao": "a"})
        self.assertTrue(all(h["estado"] == "refutada" for h in r["hipoteses"] if h["hipotese"].endswith("(b)")))

    def test_numero_igual_nao_pede_nada(self):
        r = M.evidencia_minima(R, B, "47.58123")
        self.assertTrue(r["ja_decidido"])
        self.assertEqual(r["minimo_decisivo"], [])

    def test_mundos_sorteados_contra_a_lista(self):
        x = medida.minima(random.Random(3), 250)
        self.assertEqual((x["acertos_contra_a_lista_inteira"], x["sem_decisao"]), (x["casos"], 0))
        self.assertLessEqual(x["agregados_pedidos"], x["casos"])


    def test_busca_em_uma_parte_so(self):
        """Um número sabido elegível derruba a hipótese se, e só se, a busca passaria por ele antes do divulgado."""
        r = random.Random(8)
        for _ in range(40):
            un, sen, circ = r.choice("ab"), r.choice(("superior", "inferior")), r.random() < .5
            g = {"componentes": [{"nome": n, "digitos": [{"premio": p, "posicao": 1}], "faixa": [0, 9]} for p, n in ((1, "a"), (2, "b"))], "busca": {"unidade": un, "sentido": sen, "circular": circ}}
            ref = [r.randrange(10), r.randrange(10)]
            pub, i = list(ref), "ab".index(un)
            pub[i] = r.randrange(10)
            anda, x, passo = set(), ref[i], 1 if sen == "superior" else -1
            while x != pub[i] and 0 <= x <= 9 and len(anda) < 10:
                anda.add(x)
                x = (x + passo) % 10 if circ else x + passo
            alcanca = x == pub[i]
            for e in range(100):
                n = [e // 10, e % 10]
                if n == pub or ref == pub:
                    continue
                m = M.evidencia_minima(g, [f"{d:06d}" for d in ref], "{}.{}".format(*pub), {"contagens": [{"de": "{}.{}".format(*n), "ate": "{}.{}".format(*n), "quantidade": 1}]})
                d = next((h for h in m["hipoteses"] if h.get("declarada")), None)
                self.assertEqual(d is not None, alcanca)
                if d:
                    self.assertEqual(d["estado"] == "refutada", n[1 - i] == ref[1 - i] and n[i] in anda, (g["busca"], ref, pub, n))


class Defesa(unittest.TestCase):
    def test_acha_o_engano_de_quem_transcreve(self):
        d = M.defesa(R, B, "47.58124")
        self.assertIn("5º prêmio: 033333 seria 033334 (extração informada)", d["engano_de_transcricao_que_explicaria"])
        self.assertLess(d["chance_de_um_engano_servir_por_acaso"], .001)

    def test_ordem_trocada(self):
        t = [B[1], B[0], *B[2:]]
        self.assertTrue(any("ordem trocada" in x for x in M.defesa(R, t, "47.58123")["engano_de_transcricao_que_explicaria"]))

    def test_nao_inventa_explicacao(self):
        d = M.defesa(R, B, "47.60000", {"contagens": [{"de": "47.59000", "ate": "47.59100", "quantidade": 3}]})
        self.assertIsNone(d["melhor_explicacao_regular"])
        self.assertIn("aditamento", d["leitura"])

    def test_sem_regra_de_busca_a_hipotese_nao_declarada_nao_vira_defesa(self):
        self.assertIsNone(M.defesa({**R, "busca": None}, B, "47.60000")["melhor_explicacao_regular"])


class Leituras(unittest.TestCase):
    def test_diz_se_importa(self):
        g = json.loads(json.dumps(R))
        g["componentes"][0]["digitos"].reverse()
        r = M.leituras({"a": R, "b": g}, B, "47.60000")
        self.assertEqual(r["nesta_extracao"]["referencias"], {"a": "47.58123", "b": "74.58123"})
        self.assertEqual(r["para_chegar_ao_divulgado"], {"a": "exige 1877 números sem elegível", "b": "não chega ao divulgado"})
        # as dezenas dos dois prêmios coincidem 1 vez em 10
        self.assertAlmostEqual(r["divergem_em_bilhetes_sorteados"]["vezes"] / 2000, .9, delta=.03)

    def test_leituras_iguais(self):
        r = M.leituras({"a": R, "b": json.loads(json.dumps(R))}, B)
        self.assertFalse(r["nesta_extracao"]["a_ambiguidade_importa"])
        self.assertEqual(r["divergem_em_bilhetes_sorteados"]["vezes"], 0)


class Fontes(unittest.TestCase):
    T = "a apuração informou o número da série e o do cupom depois da extração de sábado conforme o item quatro do regulamento publicado no site"

    def test_copia_com_moldura(self):
        r = M.independencia([{"nome": "a", "url": "https://a.com.br", "texto": self.T, "data": "2026-01-02"}, {"nome": "b", "url": "https://b.com", "texto": "Leia: " + self.T + " Veja mais.", "data": "2026-01-01"}])
        self.assertEqual((r["grupos"], r["detalhe"][0]["origem_provavel"]), (1, "b"))

    def test_mesmo_site_e_dominio_com_dois_niveis(self):
        g = lambda a, b: M.independencia([{"nome": "a", "url": a}, {"nome": "b", "url": b}])["grupos"]
        self.assertEqual(g("https://x.loja.com.br/1", "https://www.loja.com.br/2"), 1)
        self.assertEqual(g("https://um.com.br", "https://dois.com.br"), 2)
        self.assertEqual(g("https://www.fazenda.gov.br", "https://www.caixa.gov.br"), 2)

    def test_erro_copiado(self):
        r = M.independencia([{"nome": n, "valor": v} for n, v in (("a", "10"), ("b", "10"), ("c", "10"), ("d", "70"), ("e", "70"))])
        self.assertEqual(r["apoio_por_valor"], {"10": {"fontes": 3, "grupos": 3}, "70": {"fontes": 2, "grupos": 1}})

    def test_citar_a_mesma_origem(self):
        self.assertEqual(M.independencia([{"nome": "a", "cita": ["x"]}, {"nome": "b", "cita": ["x"]}])["grupos"], 1)

    def test_medida(self):
        x = medida.fontes(random.Random(5), 60)
        self.assertEqual(x["juntados_por_engano"], 0)
        self.assertGreater(x["pares_da_mesma_origem_achados"] / (x["pares_da_mesma_origem_achados"] + x["perdidos"]), .97)


class Tempo(unittest.TestCase):
    def test_mudanca_e_recorrencia(self):
        g = {**R, "busca": {**R["busca"], "sentido": "inferior"}}
        it = [{"promocao": "b", "data": "2026-01-01", "achados": ["prazo"], "regra": g}, {"promocao": "a", "data": "2025-01-01", "achados": ["prazo", "prazo"], "regra": R}, {"promocao": "c", "data": "2026-06-01", "achados": [], "regra": g}]
        r = M.longitudinal(it, "todas")
        self.assertEqual([(m["de"], m["para"], sorted(m["mudou"] or {})) for m in r["mudancas_de_mecanismo"]], [("a", "b", ["busca"]), ("b", "c", [])])
        self.assertEqual((r["recorrencia"]["prazo"]["vezes"], r["recorrencia"]["prazo"]["de"], r["sem_achado"]), (2, 3, 1))
        self.assertIn("ic95_exato", r["recorrencia"]["prazo"])

    def test_escolha_por_suspeita_nao_da_taxa(self):
        r = M.longitudinal([{"promocao": p, "data": "2026-01-01", "achados": ["x"]} for p in "ab"], "suspeita")
        self.assertNotIn("ic95_exato", r["recorrencia"]["x"])
        self.assertIsNone(r["taxa"])


class Calibrar(unittest.TestCase):
    FORTES = ("Isso prova que houve erro", "É impossível que tenha saído esse número", "A empresa violou o item 5", "A promotora errou a conta", "A empresa sempre faz isso", "A chance disso é de 0,1%", "This clearly shows it", "Certamente trocaram o número")
    CERTAS = ("O cálculo mostra 47.58123", "O número divulgado difere do calculado", "Não prova irregularidade", "Se os números foram entregues em sequência, a chance é de 1%", "Isso pode ser prova de outra coisa", "Pergunto se a empresa descumpriu o item 5", "Guardei a prova da compra", "O item 4 prevê busca para cima", "Supondo sorteio uniforme, a probabilidade é de 1 em 100")

    def test_frases(self):
        for f in self.FORTES:
            self.assertTrue(M.calibrar(f, 3)["frases_fortes_demais"], f)
        for f in self.CERTAS:
            self.assertEqual(M.calibrar(f, 3)["frases_fortes_demais"], [], f)

    def test_nivel_alto_libera(self):
        self.assertEqual(M.calibrar("O documento comprova o erro.", 4)["frases_fortes_demais"], [])
        self.assertTrue(M.calibrar("A empresa violou o item 5.", 5)["frases_fortes_demais"])


class Resposta(unittest.TestCase):
    P = [{"id": "1", "texto": "total de elegíveis", "decide": "regra declarada"}, {"id": "2", "texto": "ata"}]

    def test_silencio_fica_em_aberto(self):
        r = M.acompanhar(self.P, [{"id": "1", "situacao": "respondido", "trecho": "foram 900 mil"}], "falabr", "2026-01-02", "2026-03-10")
        self.assertEqual((r["em_aberto"], r["itens"][1]["situacao"], r["prazo_vencido"]), (["2"], "sem_resposta", True))
        self.assertIn("evidencia-minima", r["proximo_passo"][0])

    def test_exige_trecho(self):
        with self.assertRaises(M.ErroMetodo):
            M.acompanhar(self.P, [{"id": "1", "situacao": "respondido"}])


class Novidade(unittest.TestCase):
    def a(self, **k):
        return {"promocao": "Natal 2030", "ponto": "número", "conclusao": "regular", "autor": "ana", "evidencia": "conta refeita", "viu_conclusoes_anteriores": False, **k}

    def t(self, a, *c):
        return M.novidade(a, c)["tipo"]

    def test_tipos(self):
        b = self.a()
        self.assertEqual(self.t(b), "inedito")
        self.assertEqual(self.t(b, b), "repetido")
        self.assertEqual(self.t(self.a(autor="bia"), b), "reproducao_independente")
        self.assertEqual(self.t(self.a(autor="bia", viu_conclusoes_anteriores=True), b), "confirmacao_nao_cega")
        self.assertEqual(self.t(self.a(autor="bia", conclusao="divergente"), b), "refutacao_fundamentada")
        self.assertEqual(self.t(self.a(conclusao="divergente"), b), "revisao_propria")
        self.assertEqual(self.t(self.a(ponto="prazo"), b), "refinamento")

    def test_regular_vale_igual_e_acusacao_nao_entra(self):
        self.assertEqual(M.novidade(self.a(), [])["reconhecimento"], M.novidade(self.a(conclusao="divergente"), [])["reconhecimento"])
        self.assertIsNone(M.novidade(self.a(evidencia="a empresa é golpista"), [])["reconhecimento"])
        with self.assertRaises(M.ErroMetodo):
            M.novidade(self.a(evidencia=""), [])

    def test_registro_local(self):
        with tempfile.TemporaryDirectory() as t:
            c = Contexto(pasta=t)
            for autor in ("ana", "bia", "bia"):
                executar("descoberta", {"achado": self.a(autor=autor), "registrar": True}, c)
            p = executar("conquistas", {}, c)
            self.assertEqual(p["descobertas"], {"Descoberta inédita neste registro": 1, "Reprodução independente": 1})
            self.assertEqual(p["pontos"], 0)


class Cega(unittest.TestCase):
    def test_so_mostra_o_divulgado_depois_do_selo(self):
        e = inv.iniciar("os números conferem?", cego=True)
        for a in ("regulamento", "extracao"):
            inv.registrar(e, a, "obtido", "arquivo")
        self.assertEqual(inv.proxima(e)["acao"], "selar")
        with self.assertRaises(inv.ErroInvestigacao):
            inv.registrar(e, "resultado", "obtido", "site")
        with self.assertRaises(inv.ErroInvestigacao):
            inv.registrar(e, "selar", "obtido", nota="calculei")
        inv.registrar(e, "selar", "obtido", nota="47.58123")
        self.assertEqual(inv.proxima(e)["acao"], "resultado")
        inv.registrar(e, "resultado", "obtido", "site")
        inv.registrar(e, "calcular", "coincide", "motor")
        c = inv.concluir(e)
        self.assertEqual((c["classe"], c["cega"]["selado_antes_do_resultado"], c["cega"]["nota_selada"]), ("CONSISTENT", True, "47.58123"))

    def test_modo_comum_nao_muda(self):
        e = inv.iniciar("x")
        self.assertNotIn("cega", inv.concluir(e))
        for a in ("regulamento", "extracao"):
            inv.registrar(e, a, "obtido", "arquivo")
        self.assertEqual(inv.proxima(e)["acao"], "resultado")

    def test_pacote(self):
        x = medida.cega(random.Random(9), 60)
        self.assertEqual((x["achados"], x["alarmes_falsos"]), (x["com_resposta_plantada"], 0))

    def test_aviso_nao_mostra_o_termo(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            (t / "caso.txt").write_text("sai 12.34567", encoding="utf-8")
            (t / "termos").write_text("nada\n12.34567\n", encoding="utf-8")
            self.assertEqual(hq.cego(t / "caso.txt", t / "termos"), ["caso.txt: termo da linha 2"])


class Beiradas(unittest.TestCase):
    """Limites e recusas que o teste de mutação mostrou sem cobertura."""

    def test_entradas_recusadas(self):
        f, p, a = {"nome": "a"}, {"promocao": "a", "data": "2026-01-01", "achados": []}, {"id": "1", "texto": "t"}
        for g in (lambda: M.independencia([f]), lambda: M.independencia([f, {"url": "https://x.com"}]), lambda: M.independencia([f, {"nome": "b", "x": 1}]), lambda: M.independencia([f, f]), lambda: M.independencia([{"nome": str(i)} for i in range(61)]),
                  lambda: M.longitudinal([p], "todas"), lambda: M.longitudinal([p, p], "sorte"), lambda: M.longitudinal([p, {**p, "achados": "x"}], "todas"), lambda: M.longitudinal([p, {**p, "data": ""}], "todas"), lambda: M.longitudinal([p, {**p, "z": 1}], "todas"), lambda: M.longitudinal([p, {**p, "promocao": ""}], "todas"),
                  lambda: M.acompanhar([], []), lambda: M.acompanhar([a], None), lambda: M.acompanhar([a, a], []), lambda: M.acompanhar([{"id": "1"}], []), lambda: M.acompanhar([{"texto": "1"}], []), lambda: M.acompanhar([a], [{"id": "9", "situacao": "negado", "trecho": "x"}]), lambda: M.acompanhar([a], [{"id": "1", "situacao": "sei lá"}]),
                  lambda: M.acompanhar([a], [{"id": "1", "situacao": "sem_resposta"}] * 2), lambda: M.leituras({"a": R}), lambda: M.vazamentos({"a": "b"}, ["ab"]), lambda: M.evidencia_minima(R, B, "47.60000", {"total": 0}), lambda: M.evidencia_minima(R, B, "47.60000", {"extracao": "z"}),
                  lambda: M.evidencia_minima(R, B, "47.60000", {"contagens": [{"de": "47.6", "ate": "47.7", "quantidade": -1}]}), lambda: M.evidencia_minima(R, B, "47.60000", {"contagens": [{"de": "50.00000", "ate": "40.00000", "quantidade": 1}]}), lambda: M.evidencia_minima(R, B, "47.60000", {"max": 1})):
            self.assertRaises(ValueError, g)
        self.assertEqual(M.independencia([{"nome": str(i)} for i in range(60)])["grupos"], 60)

    def test_pedidos_possiveis(self):
        r = M.evidencia_minima(R, {"a": B, "b": B[::-1]}, "47.60000")
        todos = [x["pedir"] for x in r["minimo_decisivo"] + r["outros_pedidos"]]
        self.assertEqual(len(todos), len(set(todos)))
        self.assertNotIn("nao_avaliadas", r)
        self.assertFalse(r["ja_decidido"])
        d = M.evidencia_minima(R, B, "47.60000", {"contagens": [{"de": "47.58123", "ate": "47.59999", "quantidade": 0}]})
        self.assertTrue(d["ja_decidido"])
        self.assertEqual(d["minimo_decisivo"], [])

    def test_uma_so_na_faixa_do_meio_derruba(self):
        for n in ("47.58123", "47.59999"):  # as duas pontas contam
            self.assertEqual(declarada(M.evidencia_minima(R, B, "47.60000", {"contagens": [{"de": n, "ate": n, "quantidade": 1}]}))["estado"], "refutada")
        for n in ("47.58122", "47.60001"):
            self.assertEqual(declarada(M.evidencia_minima(R, B, "47.60000", {"contagens": [{"de": n, "ate": n, "quantidade": 1}]}))["estado"], "em aberto")

    def test_leitura_sem_busca_e_sem_resultado(self):
        curta = json.loads(json.dumps(R))
        curta["componentes"][0]["faixa"] = [0, 9]
        r = M.leituras({"a": {**R, "busca": None}, "b": curta}, B, "47.60000")
        self.assertAlmostEqual(r["alguma_leitura_fica_sem_resultado"], .9, delta=.03)
        self.assertTrue(r["busca_diferente"])
        self.assertEqual(r["para_chegar_ao_divulgado"]["a"], "a leitura não prevê busca")
        self.assertIn("não se aplica", r["para_chegar_ao_divulgado"]["b"])
        r = M.leituras({"a": R, "b": {**R, "busca": None}}, B, "47.58123")
        self.assertTrue(r["nesta_extracao"]["a_ambiguidade_importa"])
        self.assertEqual(r["para_chegar_ao_divulgado"]["b"], "é a própria referência")

    def test_erro_copiado_nao_junta_a_fonte_oficial(self):
        r = M.independencia([{"nome": "a", "valor": "1"}, {"nome": "b", "valor": "1"}, {"nome": "c", "valor": "1"}, {"nome": "d", "valor": "2"}, {"nome": "e", "valor": "2", "oficial": True}])
        self.assertEqual((r["grupos"], r["tem_oficial"]), (5, True))
        # empate: não há maioria de quem discordar
        self.assertEqual(M.independencia([{"nome": n, "valor": v} for n, v in (("a", "1"), ("b", "1"), ("c", "2"), ("d", "2"))])["grupos"], 4)

    def test_mudanca_descrita(self):
        g = json.loads(json.dumps(R))
        g["componentes"][0]["faixa"] = [0, 49]
        g["componentes"][0]["ajuste"] = "subtrair_ate_caber"
        r = M.longitudinal([{"promocao": "a", "data": "2025-01-01", "achados": ["y"], "regra": R}, {"promocao": "b", "data": "2026-01-01", "achados": ["x", "y"], "regra": g}], "todas")
        self.assertEqual(r["mudancas_de_mecanismo"][0]["mudou"]["partes"][1][0], "2 algarismo(s), faixa 0 a 49, ajuste subtrair_ate_caber")
        self.assertEqual(list(r["recorrencia"]), ["y", "x"])
        self.assertEqual(r["recorrencia"]["y"]["ic95_exato"], [.158, 1.0])

    def test_proximo_passo_da_resposta(self):
        p = [{"id": "1", "texto": "t"}]
        f = lambda s: " ".join(M.acompanhar(p, [{"id": "1", "situacao": s, "trecho": "x"}])["proximo_passo"])
        self.assertIn("repita só", f("parcial"))
        self.assertIn("fundamento", f("negado"))
        self.assertNotIn("repita só", f("negado"))
        self.assertIn("nada em aberto", f("respondido"))

    def test_enganos_dizem_onde(self):
        d = lambda b, n: M.defesa({**R, "busca": None}, b, n)["engano_de_transcricao_que_explicaria"]
        self.assertIn("1º prêmio: 012345 seria 012346 (extração informada)", d(B, "47.68123"))
        self.assertIn("1º e 5º prêmios em ordem trocada (extração informada)", d([B[4], B[1], B[2], B[3], B[0]], "47.58123"))
        self.assertIn("prêmios lidos na ordem inversa (extração informada)", d(B[::-1], "47.58123"))
        # posição contada uma casa adiante ou atrás
        g = {"componentes": [{"nome": "n", "digitos": [{"premio": p, "posicao": 2} for p in range(1, 6)], "faixa": [0, 99999]}], "busca": None}
        bs = ["000123", "000456", "000789", "000147", "000258"]
        self.assertIn("algarismos lidos uma posição antes (extração informada)", M.defesa(g, bs, "14712")["engano_de_transcricao_que_explicaria"])
        self.assertIn("algarismos lidos uma posição depois (extração informada)", M.defesa(g, bs, "36978")["engano_de_transcricao_que_explicaria"])

    def test_defesa_conta_as_que_cairam(self):
        d = M.defesa(R, B, "47.60000", {"contagens": [{"de": "47.59000", "ate": "47.59100", "quantidade": 3}]})
        self.assertEqual(d["hipoteses_regulares_que_ja_cairam"], ["regra declarada (extração informada)"])
        self.assertEqual(M.defesa(R, B, "47.58123")["estado"], "condição satisfeita")


class Arquivo(unittest.TestCase):
    CDX = [["timestamp", "original", "statuscode", "digest"], ["20260101000000", "https://x.gov.br/a", "200", "A"], ["20260201000000", "https://x.gov.br/a", "200", "A"], ["20260301000000", "https://x.gov.br/a", "404", "Z"], ["20260401000000", "https://x.gov.br/a", "200", "B"], ["20260501000000", "https://x.gov.br/a", "200", "A"]]

    def test_versoes(self):
        r = M.capturas(json.dumps(self.CDX))
        self.assertEqual([(v["desde"], v["ate"], v["capturas"]) for v in r["versoes"]], [("2026-01-01", "2026-02-01", 2), ("2026-04-01", "2026-04-01", 1), ("2026-05-01", "2026-05-01", 1)])

    def test_comando_usa_so_o_arquivo(self):
        pedidos = []

        def baixar(url, **k):
            pedidos.append(url)
            return {"corpo": json.dumps(self.CDX).encode()}
        with tempfile.TemporaryDirectory() as t:
            r = executar("versoes-arquivadas", {"url": "https://x.gov.br/a?b=1&output=html"}, Contexto(pasta=t, baixador=baixar))
            self.assertEqual(r["total_de_capturas"], 4)
            self.assertTrue(pedidos[0].startswith("https://web.archive.org/cdx/search/cdx?url=https%3A%2F%2Fx.gov.br%2Fa%3Fb%3D1%26output%3Dhtml&output=json"))
            self.assertEqual(executar("versoes-arquivadas", {"url": "https://x.gov.br/a"}, Contexto(pasta=t, baixador=lambda u, **k: {"corpo": b"[]\n"}))["versoes"], [])
        with self.assertRaises(M.ErroMetodo):
            M.capturas("<html>")


if __name__ == "__main__":
    unittest.main()
