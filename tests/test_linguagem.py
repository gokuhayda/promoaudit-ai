"""P0: a barreira única. Corpus adversarial, paridade com o portal e prova de que nenhuma saída a contorna."""
import ast
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from promoaudit import acompanhamento, correspondencia, desafios, divulgacao, evidencias, juridico, linguagem, logica_comercial, relatorio
from promoaudit.comandos import COMANDOS, NAO_SAI, SAIDAS, Contexto, executar
from tests.corpus_a21 import ACUSA, ATRIBUI, C1, C2, LIVRE, PESSOAL

RAIZ = Path(__file__).resolve().parent.parent
RUINS = ACUSA + ATRIBUI + PESSOAL
TIPO = lambda b: sorted({"acusa" if "acusa" in x else "institucional" if "conclusão é sua" in x else "alfabeto" if "alfabeto" in x else "pii:" + x.split(": ")[1].split(".")[0] for x in b})


class Barreira(unittest.TestCase):
    def test_corpus(self):
        self.assertEqual([x for x in RUINS if not linguagem.bloqueios({"campo": x})], [])
        self.assertEqual([(x, linguagem.bloqueios({"campo": x})) for x in LIVRE if linguagem.bloqueios({"campo": x})], [])

    def test_liberados_nao_escondem_cpf_nem_acusacao(self):
        for lib in (["529."], ["529.9", "82.247"], [C1], ["982"], [".247-25"], ["CPF"], ["529.982.247"], [" ", "  -  "]):
            for t in (f"CPF {C1}", C1, "529%2E982%2E247%2D25"):
                self.assertTrue(any("CPF" in x for x in linguagem.bloqueios({"x": t, "liberados": lib})), (lib, t))
        self.assertTrue(linguagem.bloqueios({"x": "ok", "liberados": ["a loja fraudou"]}))
        self.assertTrue(linguagem.bloqueios({"x": "a loja fraudou", "liberados": ["fraudou"]}))
        self.assertEqual(linguagem.bloqueios({"x": "SAC sac@empresa.test", "liberados": ["sac@empresa.test"]}), [])
        for ruim in ("texto", [1], {"a": 1}):
            self.assertRaises(ValueError, linguagem.bloqueios, {"x": "a", "liberados": ruim})

    def test_palavra_comum_nao_libera(self):
        for lib in (["ganhador"], ["ganhador", "9999"], ["Maria"], ["João"], ["41"]):
            self.assertTrue(linguagem.bloqueios({"x": "O ganhador João Silva, (41) 99999-0000", "liberados": lib}), lib)
        self.assertEqual(juridico.minuta("lai", ["(41) 3333-4444"], fatos="SAC (41) 3333-4444")["liberados_pela_pessoa"], ["(41) 3333-4444"])

    def test_texto_grande_nao_trava(self):
        import time
        for c in ("é", "|", "a", "Aa ", "a.", "1", "a@", "ganhador ", "João ", "( ", "<a ", "&a", "promoaudit ", "%41", "a-\n", "não prova "):
            t = time.time()
            linguagem.bloqueios({"x": (c * 20000)[:20000]})
            self.assertLess(time.time() - t, 4, repr(c))
        self.assertIn("longo", linguagem.bloqueios({"x": "a " * 150_000})[0])

    def test_partido_entre_campos_e_aninhado(self):
        for o in ({"a": "529.982", "b": ".247-25"}, {"a": ["529.", "982.", "247-25"]}, {"a": {"b": [{"c": C2}]}}, {C1: "x"}, {"a": "a loja frau", "b": "dou todos"}, {"a": 52998224725}, {"a": {"liberados": "a loja fraudou"}}):
            self.assertTrue(linguagem.bloqueios(o), o)

    def test_metamorfico(self):
        """Mudar caixa, espaço em volta ou acrescentar texto neutro não pode soltar o que estava bloqueado."""
        for x in RUINS:
            for f in (lambda s: "Ontem, " + s, lambda s: s + ". Peço esclarecimento.", lambda s: "\n\n" + s + "\n", lambda s: "“" + s + "”", lambda s: "Texto neutro. " * 40 + s):
                self.assertTrue(linguagem.bloqueios({"campo": f(x)}), f(x)[-80:])
        for x in ACUSA:
            if "&" not in x:  # entidade HTML em maiúsculas não é decodificada por ninguém
                if x != "ZnJhdWRlIGRhIGxvamE=":  # base64 em maiúsculas é outro conteúdo
                    self.assertTrue(linguagem.bloqueios({"campo": x.upper()}), x)

    def test_todo_comando_que_gera_texto_passa_pela_barreira(self):
        base = {"promocao": "P", "certificado": "C", "empresa": "Loja", "fatos": "Vi o anúncio.", "nome": "Ana", "descricao": "d", "impacto": "i", "origem": "uso_normal", "cenario": "c", "autorizacao": "a", "participante": "Ana", "acao": "redigir"}
        with tempfile.TemporaryDirectory() as t:
            ctx = Contexto(pasta=t)
            for n in SAIDAS:
                c = COMANDOS[n]
                campos = [k for k, p in c.params.items() if k not in NAO_SAI and p["tipo"] == "texto" and not p["opcoes"]]
                for k in campos:
                    for x in RUINS:
                        v = {a: b for a, b in base.items() if a in c.params} | {k: x} | ({"acao": "complementar"} if n == "caso-administrativo" else {})
                        r = executar(n, v, ctx)
                        self.assertTrue(r.get("bloqueios") and not r.get("pronto"), (n, k, x))
                        self.assertFalse(any(r.get(s) for s in ("rascunho", "mensagem", "relatorio", "cartao", "arquivo")), (n, k))
            d = {"titulo": "T", "classe": "CONSISTENT", "fatos": [{"texto": "a", "fonte": "f"}], "lacunas": ["b"]}
            for x in RUINS:
                for alvo in ({"titulo": x}, {"lacunas": [x]}, {"fatos": [{"texto": x, "fonte": "f"}]}, {"fatos": [{"texto": "a", "fonte": x}]}, {"resposta_da_promotora": x}):
                    for f in ("md", "html", "json"):
                        self.assertRaises(ValueError, relatorio.gerar, {**d, **alvo}, f)

    def test_funcoes_chamadas_direto_tambem_recusam(self):
        for x in RUINS:
            for k in juridico.CAMPOS:
                for tipo in ("esclarecimento", "lai", "denuncia", "procon", "notificacao"):
                    r = juridico.minuta(tipo, **{k: x})
                    self.assertTrue(r["bloqueios"] and r["rascunho"] is None, (tipo, k, x))
            self.assertIsNone(divulgacao.contraditorio(x, "f")["mensagem"])
            self.assertRaises(ValueError, desafios.cartao, {"resolvidos": 1, "total": 10}, x)
            self.assertRaises(ValueError, evidencias.certificado, x, "Ana", "participacao", "PARTIAL")
            with tempfile.TemporaryDirectory() as t:
                i = acompanhamento.abrir(t, "a", "promotora", [{"id": "1", "texto": "ata"}])["id"]
                for k in ("fatos", "corpo", "assunto", "nome", "empresa"):
                    r = correspondencia.redigir(t, i, "notificacao", "sac@x.com.br", "2030-01-01", **{"fatos": "f", "empresa": "E", k: x})
                    self.assertTrue(r["bloqueios"] and r["previa"] is None, (k, x))
                acompanhamento.registrar(t, i, {"tipo": "protocolo", "data": "2030-01-01", "protocolo": "1"})
                self.assertIsNone(acompanhamento.complementar(acompanhamento.carregar(t, i), x)["rascunho"], x)
            self.assertIsNone(logica_comercial.relatar("L", x, None, "i", "uso_normal")["relatorio"])

    def test_saida_nova_precisa_ser_declarada(self):
        """Função que devolve texto pronto para terceiros e não está em SAIDAS reprova aqui."""
        chaves, achados = {"rascunho", "mensagem", "cartao", "relatorio", "previa"}, set()
        for p in (RAIZ / "plugin/skills/promoaudit/scripts/promoaudit").glob("*.py"):
            for f in [n for n in ast.walk(ast.parse(p.read_text(encoding="utf-8"))) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]:
                ks = {k.value for d in ast.walk(f) if isinstance(d, ast.Dict) for k in d.keys if isinstance(k, ast.Constant)}
                ks |= {n.slice.value for n in ast.walk(f) if isinstance(n, ast.Subscript) and isinstance(n.ctx, ast.Store) and isinstance(n.slice, ast.Constant)}
                if ks & chaves:
                    achados.add(f"{p.stem}.{f.name}")
        self.assertEqual(achados, {"comandos.executar", "comandos.conquistas", "divulgacao.compartilhar", "divulgacao.contraditorio", "juridico.minuta", "logica_comercial.relatar",
                                   "acompanhamento.complementar", "correspondencia.redigir", "correspondencia.aprovar"})
        self.assertFalse([n for n in SAIDAS if n not in ("correspondencia", "caso-administrativo") and set(COMANDOS[n].params) & {"para", "fonte", "evento", "motivo", "codigo"}])

    def test_versao_final_depende_de_pessoa(self):
        d = {"titulo": "Diferença", "resumo": "O número difere.", "autor": "Ana", "classe": "CONSISTENT", "contraevidencias": ["procurei a ata"]}
        with tempfile.TemporaryDirectory() as t:
            r = executar("compartilhar-descoberta", {"conteudo": d}, Contexto(pasta=t))
            self.assertTrue(r["previa"].startswith(divulgacao.MARCA_PREVIA))
            v = {"conteudo": d, "revisado": True, "codigo_da_previa": r["codigo_da_previa"]}
            x = executar("compartilhar-descoberta", v, Contexto(pasta=t))
            self.assertEqual((x["pronto"], x["confirmacao"], x.get("rascunho")), (False, "ausente", None))
            self.assertFalse(executar("compartilhar-descoberta", v, Contexto(pasta=t, confirmar=lambda p, c: None))["pronto"])
            x = executar("compartilhar-descoberta", v, Contexto(pasta=t, confirmar=lambda p, c: "terminal"))
            self.assertEqual((x["pronto"], x["confirmacao"], x["publicado"]), (True, "terminal", False))
            self.assertNotIn("PRÉVIA", x["rascunho"])

    @unittest.skipUnless(shutil.which("node"), "node não instalado")
    def test_portal_decide_igual(self):
        casos = RUINS + LIVRE + ["\n".join((a, b)) for a, b in zip(RUINS, LIVRE * 3)]
        js = "const L=require(process.argv[1]);const e=JSON.parse(require('fs').readFileSync(0,'utf8'));L.carregar(e.p);console.log(JSON.stringify(e.c.map(x=>[...new Set(L.bloqueios({campo:x}).map(([k,v])=>k==='pii'?'pii:'+v:k))].sort())))"
        r = subprocess.run(["node", "-e", js, str(RAIZ / "portal/js/linguagem.js")], input=json.dumps({"p": linguagem.padroes_js(), "c": casos}), capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        py = [TIPO(linguagem.bloqueios({"campo": x})) for x in casos]
        self.assertEqual([(c, a, b) for c, a, b in zip(casos, py, json.loads(r.stdout)) if a != b], [])


if __name__ == "__main__":
    unittest.main()
