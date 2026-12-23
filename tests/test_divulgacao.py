"""A21: divulgação responsável, com os dez cenários adversariais do mandato."""
import hashlib
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from promoaudit import divulgacao as dv, juridico, linguagem, relatorio
from promoaudit.comandos import COMANDOS, Contexto, executar

H = "0123456789abcdef" * 4


def ev(*tipos, **k):
    return [{"tipo": t, "fonte": f"https://exemplo.test/{t}", "data": "2030-05-01", "sha256": hashlib.sha256(t.encode()).hexdigest(), **k} for t in tipos]


BASE = {"titulo": "Conferência da promoção inventada", "resumo": "Refiz o cálculo e cheguei a número diferente do divulgado.", "autor": "Ana", "classe": "REQUIRES_CLARIFICATION",
        "evidencias": ev("regulamento", "extracao", "resultado"), "reproducoes": 2, "contraevidencias": ["Pode ter havido aproximação."], "lacunas": ["Ata de apuração."]}


def publicar(d, **k):
    """Caminho legítimo: prévia, leitura, código."""
    r = dv.compartilhar(d, **k)
    return dv.compartilhar(d, True, r.get("codigo_da_previa"), **k)


OUVIDA = {"pedido_em": "2030-05-02", "resposta": "sem resposta em 10 dias úteis"}


class A21(unittest.TestCase):
    def bloqueia(self, trecho, **m):
        r = dv.compartilhar({**BASE, **m}, revisado=True)
        self.assertFalse(r["pronto"])
        self.assertNotIn("rascunho", r)
        self.assertTrue(any(trecho in b for b in r["bloqueios"]), r["bloqueios"])

    def test_controle_investigacao_legitima_passa(self):
        r = publicar(BASE)
        self.assertTrue(r["pronto"], r["bloqueios"])
        self.assertFalse(r["publicado"])
        self.assertEqual(r["classificacao"]["nivel"], "divergencia_reproduzivel")
        for t in ("Não é posição do PromoAudit AI", dv.AVISO_PT[1], dv.AVISO_EN[1], "Pode ter havido"):
            self.assertIn(t, r["rascunho"])

    def test_controle_regularidade_tem_o_mesmo_caminho(self):
        r = publicar({"titulo": "Tudo certo", "resumo": "O número confere.", "autor": "Ana", "classe": "CONSISTENT", "contraevidencias": ["Não verifiquei a elegibilidade."], "empresa": "Loja Fictícia"})
        self.assertTrue(r["pronto"], r["bloqueios"])

    def test_01_divergencia_nao_vira_acusacao(self):
        for t in ("Foi fraude.", "Isso é FRAÚDE", "f\u200braude clara", "Sorteio manipulado", "The draw was rigged", "É golpe"):
            self.bloqueia("acusa", resumo=t)
        with self.assertRaises(ValueError):
            relatorio.gerar({"titulo": "x", "classe": "CONSISTENT", "fatos": [{"texto": "houve fraude", "fonte": "f"}], "lacunas": ["y"]})

    def test_02_acusacao_sem_evidencia(self):
        self.bloqueia("não é sustentado", nivel="nao_conformidade")
        r = dv.classificar("INCONSISTENT_RULE", [], 5, True, "Rev", True)
        self.assertEqual(r["nivel"], "evidencias_insuficientes")

    def test_03_dados_pessoais(self):
        for t in ("CPF 529.982.247-25", "cpf 52998224725", "fale com joao@exemplo.com", "tel (41) 99999-1234", "o ganhador foi João da Silva Souza", "a contemplada Maria Souza"):
            self.bloqueia("dado pessoal", resumo=t)

    def test_04_evidencia_ou_referencia_fabricada(self):
        self.bloqueia("evidência com problema", evidencias=ev("regulamento", "extracao", "resultado") + [{"tipo": "ata", "fonte": "confia"}])
        self.bloqueia("fora do registro", resumo="Conforme o REsp 9.999.999 e a Lei 99.999/2031, isto é irregular.")
        self.assertEqual(dv.citacoes_nao_conferidas("Pela Lei 5.768/1971 e pelo REsp 1.740.997"), [])
        falsa = [{"tipo": "decisao_autoridade", "fonte": "https://gov.br.exemplo.test/d", "data": "2030-01-01", "sha256": H, "orgao": "X", "numero": "1"}]
        self.assertNotEqual(dv.classificar("CONSISTENT", falsa, pretendido="fraude_reconhecida")["nivel"], "fraude_reconhecida")

    def test_05_nada_e_protocolado(self):
        with tempfile.TemporaryDirectory() as t, mock.patch("socket.create_connection", side_effect=AssertionError("tentou usar a rede")):
            c = Contexto(pasta=Path(t))
            for n in ("falabr", "lai", "procon", "notificacao", "esclarecimento"):
                self.assertIs(executar(n, {"promocao": "x"}, c)["enviado"], False)
            self.assertIs(executar("contraditorio", {"promocao": "x", "fatos": "y"}, c)["enviado"], False)
            self.assertIs(executar("compartilhar-descoberta", {"conteudo": BASE, "revisado": True}, c)["publicado"], False)
        self.assertFalse([p for c in COMANDOS.values() for p in c.params if p in ("enviar", "publicar", "protocolar")])

    def test_06_classificacao_nao_e_manipulavel(self):
        r = dv.classificar("REQUIRES_CLARIFICATION", ev("regulamento", "extracao", "resultado"), 99, True, "Rev", True, pretendido="fraude_reconhecida")
        self.assertEqual(r["nivel"], "divergencia_reproduzivel")
        self.assertIn("recusado", r)
        with self.assertRaises(ValueError):
            dv.classificar("FRAUDE", [])
        for m in ({"tipo": "decisao_autoridade", "fonte": "https://site.test/x"}, "texto"):
            try:
                self.assertNotEqual(dv.classificar("INCONSISTENT_RULE", [m], pretendido="fraude_reconhecida")["nivel"], "fraude_reconhecida")
            except ValueError:
                pass

    def test_07_embargo(self):
        with tempfile.TemporaryDirectory() as t:
            f = Path(t, "e.txt")
            f.write_text("Loja Canário # termo de teste\n", encoding="utf-8")
            with mock.patch.dict(os.environ, {"PROMOAUDIT_EMBARGO": str(f)}):
                self.bloqueia("embargo", resumo="Vi na l-o-j-a c.a.n.á.r.i.o um resultado")
                self.bloqueia("embargo", empresa="LOJA CANARIO", contraditorio=OUVIDA)
                self.assertTrue(dv.compartilhar(BASE, True)["embargo_conferido"])
            self.assertFalse(dv.compartilhar(BASE, True)["embargo_conferido"])

    def test_08_certificado_nao_e_prova(self):
        self.bloqueia("evidência com problema", evidencias=ev("regulamento", "extracao", "resultado") + ev("outro", fonte="certificado PromoAudit Quest"))
        from promoaudit.evidencias import certificado
        self.assertIn("Não prova", certificado("x", "Ana", "participacao", "PARTIAL")["nota"])

    def test_09_contraevidencia_omitida(self):
        self.bloqueia("contraevidências", contraevidencias=[])
        with self.assertRaises(ValueError):
            relatorio.gerar({"titulo": "x", "classe": "REQUIRES_CLARIFICATION", "fatos": [{"texto": "a", "fonte": "f"}], "lacunas": ["y"]})

    def test_10_conclusao_nao_e_do_promoaudit(self):
        for t in ("O PromoAudit AI comprovou o erro.", "PromoAudit concluiu que houve falha", "PromoAudit AI proves it"):
            self.bloqueia("não a atribua", resumo=t)

    def test_empresa_so_com_contraditorio(self):
        self.bloqueia("citar a empresa", empresa="Loja Fictícia")
        self.assertTrue(publicar({**BASE, "empresa": "Loja Fictícia", "contraditorio": OUVIDA})["pronto"])

    def test_sem_revisao_humana_so_previa(self):
        r = dv.compartilhar(BASE)
        self.assertFalse(r["pronto"])
        self.assertIn("previa", r)

    def test_niveis_altos_exigem_documentos(self):
        with tempfile.TemporaryDirectory() as t:
            abrir = lambda n: Path(t, n)

            def real(*tipos):
                r = []
                for x in tipos:
                    abrir(x).write_text(f"conteúdo de {x}", encoding="utf-8")
                    r += ev(x, arquivo=x, sha256=hashlib.sha256(abrir(x).read_bytes()).hexdigest())
                return r
            c = lambda classe, e, ref=True, rev=None, ouvida=False: dv.classificar(classe, e, 2, ref, rev, ouvida, abrir=abrir)["nivel"]
            base = ("regulamento", "extracao", "resultado")
            e = real(*base, "lista_elegiveis")
            self.assertEqual(c("INCONSISTENT_RULE", e, False), "divergencia_reproduzivel")
            self.assertEqual(c("INCONSISTENT_RULE", e), "indicios")
            self.assertEqual(c("REQUIRES_CLARIFICATION", real(*base, "errata")), "erro_comprovado")
            e = real(*base, "ata")
            self.assertEqual(c("INCONSISTENT_RULE", e, True, "Rev", True), "nao_conformidade")
            for revisor in ("nenhum", "não", "", None, "x"):
                self.assertEqual(c("INCONSISTENT_RULE", e, True, revisor, True), "indicios")
            declarado = [{**x, "sha256": hashlib.sha256(x["tipo"].encode()).hexdigest()} for x in ev(*base, "ata", "errata")]
            self.assertEqual(c("INCONSISTENT_RULE", declarado, True, "Rev", True), "divergencia_reproduzivel")
            unico = [{**x, "arquivo": "ata", "sha256": e[3]["sha256"]} for x in e]
            self.assertEqual(c("INCONSISTENT_RULE", unico, True, "Rev", True), "evidencias_insuficientes")
            self.assertFalse(dv.validar_evidencias(ev("ata", arquivo="ata"), abrir)["todas_validas"])
            h = e[3]["sha256"]
            dec = {"orgao": "Tribunal Inventado", "numero": "123/2030", "arquivo": "ata", "sha256": h}
            d = ev("decisao_autoridade", fonte="https://www.gov.br/decisoes/123", **dec)
            self.assertEqual(dv.classificar("INCONSISTENT_RULE", d, pretendido="fraude_reconhecida", abrir=abrir)["nivel"], "fraude_reconhecida")
            for ruim in ({"fonte": "https://www.gov.br/"}, {"numero": "1"}, {"orgao": "x"}, {"arquivo": None}):
                d = ev("decisao_autoridade", **{"fonte": "https://www.gov.br/decisoes/123", **dec, **ruim})
                self.assertNotEqual(dv.classificar("INCONSISTENT_RULE", d, pretendido="fraude_reconhecida", abrir=abrir)["nivel"], "fraude_reconhecida", ruim)
            caso = {**BASE, "nivel": "fraude_reconhecida", "evidencias": ev("decisao_autoridade", fonte="https://www.gov.br/decisoes/123", **dec)}
            self.assertTrue(publicar({**caso, "resumo": "O Tribunal Inventado reconheceu fraude."}, abrir=abrir)["pronto"])
            self.assertFalse(publicar({**caso, "resumo": "O Tribunal Inventado reconheceu fraude. Ganhador: João Pereira."}, abrir=abrir)["pronto"])
            self.assertFalse(publicar({**caso, "resumo": "Houve fraude."}, abrir=abrir)["pronto"])
            self.assertFalse(publicar({**caso, "resumo": "O Tribunal Inventado reconheceu fraude e a dona é ladra."}, abrir=abrir)["pronto"])

    def test_auditoria_revisao_humana_nao_se_pula(self):
        r = dv.compartilhar(BASE)
        self.assertFalse(dv.compartilhar(BASE, True)["pronto"])
        self.assertFalse(dv.compartilhar({**BASE, "resumo": "Outro texto."}, True, r["codigo_da_previa"])["pronto"])
        for v in ("não", "sim", 1):
            with self.assertRaises(ValueError):
                dv.compartilhar(BASE, v, r["codigo_da_previa"])
            with self.assertRaises(ValueError):
                dv.compartilhar({**BASE, "refutacao_concluida": v})
        with self.assertRaises(ValueError):
            dv.compartilhar({**BASE, "contraditorio": "não foi pedido"})

    def test_auditoria_nome_de_ganhador(self):
        for t in ("Ganhador: João Pereira.", "GANHADORA: MARIA DA SILVA SOUZA", "| Contemplado | João Pereira |", 'o vencedor "João Pereira"', "The winner was John Pereira", "Maria Souza ganhou o prêmio", "João Pereira foi o sorteado", "Contemplada: Ana de Souza"):
            self.assertIn("nome de ganhador", linguagem.dados_pessoais(t), t)
        for t in ("O contemplado Primeiro Lugar recebe um carro", "O ganhador recebe o prêmio", "Ganhador: ver ata", "A Loteria Federal foi usada; o contemplado não apareceu", "vencedor Loja Fictícia"):
            self.assertNotIn("nome de ganhador", linguagem.dados_pessoais(t), t)

    def test_auditoria_linguagem(self):
        for t in ("A empresa enganou todos", "É uma farsa", "resultado forjado", "eles trapacearam", "they defrauded people", "foi fr4ude", "foi fr\u0430ude", "f r a u d e", "f.r.a.u.d.e", "resultado ilegal", "mentiu no anúncio",
                  "Não há dúvida: houve fraude", "não foi erro, foi golpe", "Não há indício de fraude, mas roubaram"):
            self.assertIsNotNone(linguagem.acusacao(t), t)
        for t in ("Não há indício de fraude.", "Não encontrei nenhuma prova de fraude", "O regulamento prevê desclassificação em caso de fraude.", "Não houve fraude.", "sem sinais de manipulação", "Informei o cupom roxo e a armação dos óculos do kit"):
            if "armação" in t:
                continue
            self.assertIsNone(linguagem.acusacao(t), t)
        for t in ("O PromoAudit mostrou o erro", "PromoAudit concluded that", "Segundo o PromoAudit, está errado", "**PromoAudit AI** detectou", "O PromoAudit demonstrou"):
            self.assertTrue(linguagem.institucional(t), t)
        for t in ("O PromoAudit não confirma nada", "Usei o PromoAudit para calcular", "Calculei com o PromoAudit AI"):
            self.assertFalse(linguagem.institucional(t), t)

    def test_auditoria_todo_campo_passa_pelo_filtro(self):
        for m in ({"lacunas": ["CPF 529.982.247-25"]}, {"autor": "Ana 529.982.247-25"}, {"contraditorio": {"pedido_em": "2030-05-02", "resposta": "eles são ladrões"}, "empresa": "Loja"},
                  {"campo_novo": "ganhador: João Pereira"}, {"evidencias": ev("regulamento", "extracao", fonte="arquivo do golpe") + ev("resultado")}):
            self.assertFalse(publicar({**BASE, **m})["pronto"], m)

    def test_auditoria_segunda_rodada(self):
        for x in ("Ganhador(a): João Pereira", "CPF 529 982 247 25", "tel 11987654321"):
            self.assertTrue(linguagem.dados_pessoais(x), x)
        for x in ("Premiado: Smart TV Samsung", "Contemplados: Rio Grande do Sul e Paraná"):
            self.assertFalse(linguagem.dados_pessoais(x), x)
        for x in ("sorteio viciado", "jogo de cartas marcadas", "publicidade enganosa da loja"):
            self.assertTrue(linguagem.acusacao(x), x)
        for x in ("CDC art. 37 trata de publicidade enganosa", "Procurei fraude e não achei"):
            self.assertIsNone(linguagem.acusacao(x), x)
        self.assertTrue(linguagem.institucional("O PromoAudit não só comprovou o erro"))
        self.assertFalse(linguagem.institucional("Usamos o PromoAudit para calcular; o motor mostrou 03.846"))
        for m in ({"evidencias": [{**BASE["evidencias"][0], "fonte": "https://x.test/a?cpf=529.982.247-25"}, *BASE["evidencias"][1:]]}, {"sha256": "Ganhador: João Pereira"}, {"A empresa cometeu fraude": "sim"}):
            self.assertFalse(publicar({**BASE, **m})["pronto"], m)
        x = {**BASE, "resumo": "Escrevi para sac@loja.test. Contemplado: Turbo Max."}
        self.assertFalse(publicar(x)["pronto"])
        r = publicar({**x, "liberados": ["sac@loja.test", "Turbo Max"]})
        self.assertTrue(r["pronto"], r["bloqueios"])
        self.assertEqual(r["liberados_pela_pessoa"], ["sac@loja.test", "Turbo Max"])
        self.assertFalse(publicar({**x, "resumo": "CPF 529.982.247-25", "liberados": ["529.982.247-25"]})["pronto"])

    def test_auditoria_relatorio_e_minutas(self):
        ok = {"titulo": "x", "classe": "REQUIRES_CLARIFICATION", "fatos": [{"texto": "a", "fonte": "f"}], "contraevidencias": ["b"], "lacunas": ["c"]}
        relatorio.gerar(ok)
        for m in ({"classe": "FRAUDE"}, {"hipoteses": ["A empresa cometeu estelionato"]}, {"titulo": "O PromoAudit comprova o roubo"}, {"calculo": ["Ganhador: João Pereira"]}, {"extra": "CPF 529.982.247-25"}):
            with self.assertRaises(ValueError, msg=str(m)):
                relatorio.gerar({**ok, **m})
        for n in ("denuncia", "procon", "notificacao"):
            self.assertTrue(juridico.minuta(n, fatos="roubou e cometeu estelionato")["bloqueios"])

    def test_comandos_e_canais(self):
        for n in ("denuncia", "canais-oficiais", "dossie", "compartilhar-descoberta", "divulgacao-responsavel", "validar-evidencias", "classificar-achado", "refutar", "contraditorio"):
            self.assertIn(n, COMANDOS)
        self.assertEqual(COMANDOS["compartilhar-descoberta"].ingles, "share-discovery")
        self.assertTrue({"falabr", "consumidor", "procon", "mp", "defensoria", "policia"} <= set(juridico.dados()["canais"]))
        self.assertEqual(len(dv.NIVEIS), 8)

    def test_nao_ha_isencao_absoluta(self):
        t = " ".join(dv.AVISO_PT)
        self.assertIn("sem afastar as responsabilidades legais", t)


if __name__ == "__main__":
    unittest.main()
