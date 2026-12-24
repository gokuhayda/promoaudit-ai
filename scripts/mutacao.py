"""Teste de mutação: planta um erro por vez no motor e vê se a bateria percebe.

  python scripts/mutacao.py [--amostra 400] [--semente 1] [--json saida.json]
Mutante que sobrevive é erro que ninguém veria, ou mudança que não altera o resultado. Os dois aparecem na saída, sem desconto.
"""
import argparse
import ast
import copy
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
MODULOS = {"regras": ("tests.test_rc5_fronteiras.Regra", "tests.test_nucleo", "tests.test_promoaudit", "tests.test_rc2.Matematica", "tests.test_rc4_motor.Ilegivel"), "busca": ("tests.test_congelado.FaixaQueNaoComecaEmZero", "tests.test_nucleo", "tests.test_rc2.Matematica", "tests.test_rc3.F12Matematica"),
           "estatistica": ("tests.test_congelado.Guardado.test_estatistica", "tests.test_rc5_motor.Inferencia.test_chance_de_cada_um_contada_passo_a_passo", "tests.test_nucleo", "tests.test_rc2.Matematica", "tests.test_rc3.F08Denominadores", "tests.test_investigacao"), "precos": ("tests.test_rc5_fronteiras.Comercio", "tests.test_congelado.Guardado.test_comercio", "tests.test_precos", "tests.test_rc3.F12Matematica", "tests.test_rc3.F14F16EOutros"),
           "ofertas": ("tests.test_rc5_fronteiras.Ofertas", "tests.test_congelado.Guardado.test_cupons", "tests.test_rc4_contas", "tests.test_ofertas", "tests.test_rc3.F14F16EOutros"), "logica_comercial": ("tests.test_rc5_fronteiras.Comercio", "tests.test_congelado.Guardado.test_cupons", "tests.test_rc4_contas.Carrinho", "tests.test_logica_comercial", "tests.test_rc3.F13Cupons"), "tempo": ("tests.test_rc5_fronteiras.Tempo", "tests.test_radar", "tests.test_nucleo", "tests.test_rc3.F12Matematica"),
           "mecanismo": ("tests.test_congelado.FaixaQueNaoComecaEmZero", "tests.test_congelado.Definicao", "tests.test_congelado.Guardado.test_mecanismo", "tests.test_mecanismo.Condicoes", "tests.test_mecanismo.Cenarios", "tests.test_mecanismo.Equidade", "tests.test_rc4_motor.Desclassificado"), "dossie": ("tests.test_rc5_seguranca", "tests.test_nunca_envia", "tests.test_dossie", "tests.test_dossie_detalhe", "tests.test_anexos.OndeVale"), "metodo": ("tests.test_congelado.FaixaQueNaoComecaEmZero", "tests.test_congelado.Guardado.test_mecanismo", "tests.test_congelado.Guardado.test_fontes", "tests.test_metodo",), "acompanhamento": ("tests.test_nunca_envia", "tests.test_acompanhamento", "tests.test_correspondencia.Fluxo", "tests.test_rc4_motor.Prazos", "tests.test_rc4_motor.Leitura"), "correspondencia": ("tests.test_rc5_seguranca", "tests.test_nunca_envia", "tests.test_correspondencia.Fluxo", "tests.test_correspondencia.Canal", "tests.test_correspondencia_detalhe"),
           "anexos": ("tests.test_rc5_fronteiras.Anexos", "tests.test_rc5_seguranca", "tests.test_anexos", "tests.test_correspondencia_detalhe.LeitorDeAnexos"), "juridico": ("tests.test_nunca_envia", "tests.test_rc4_motor.Normas", "tests.test_investigacao", "tests.test_divulgacao"),
           "linguagem": ("tests.test_rc5_fronteiras.Linguagem", "tests.test_rc5_seguranca.A21.test_python", "tests.test_rc4_contas.Dados", "tests.test_linguagem.Barreira.test_corpus", "tests.test_linguagem.Barreira.test_liberados_nao_escondem_cpf_nem_acusacao", "tests.test_linguagem.Barreira.test_partido_entre_campos_e_aninhado", "tests.test_linguagem.Barreira.test_metamorfico", "tests.test_divulgacao")}
# Módulos que nasceram na rc.5: contados à parte, para a taxa dos anteriores continuar comparável.
NOVOS = {"federal": ("tests.test_rc5_motor.Federal", "tests.test_rc5_motor.PelosComandos"), "inferencia": ("tests.test_congelado.Guardado.test_inferencia", "tests.test_inferencia_direta", "tests.test_rc5_motor.Inferencia", "tests.test_rc5_motor.PelosComandos"), "laboratorio": ("tests.test_congelado.Guardado.test_laboratorio", "tests.test_laboratorio_direto", "tests.test_rc5_motor.Laboratorio",), "pessoal": ("tests.test_rc5_pessoal_midia.Cofre", "tests.test_rc5_pessoal_midia.Carteira"),
         "padroes": ("tests.test_congelado.Guardado.test_telas", "tests.test_rc5_pessoal_midia.Padroes",), "midia": ("tests.test_rc5_pessoal_midia.MidiaFina", "tests.test_rc5_pessoal_midia.Midia",), "jogo": ("tests.test_congelado.Guardado.test_percurso", "tests.test_rc5_quest.Colecao", "tests.test_rc5_quest.Percurso", "tests.test_rc5_quest.Mural"), "certificado": ("tests.test_rc5_quest.Certificado", "tests.test_rc5_quest.Percurso.test_copia_assinada")}
ANTIGOS = list(MODULOS)
MODULOS |= NOVOS
COMP = {ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt, ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.In: ast.NotIn, ast.NotIn: ast.In, ast.Is: ast.IsNot, ast.IsNot: ast.Is}
OPER = {ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.FloorDiv, ast.FloorDiv: ast.Mult, ast.Div: ast.Mult, ast.Mod: ast.FloorDiv}


def pontos(arvore):
    """Lista (posição do nó, qual troca, descrição). Textos e mensagens ficam de fora."""
    r = []
    for i, n in enumerate(ast.walk(arvore)):
        if isinstance(n, ast.Compare):
            r += [(i, k, f"{type(o).__name__}->{COMP[type(o)].__name__}") for k, o in enumerate(n.ops)]
        elif isinstance(n, ast.BinOp) and type(n.op) in OPER and not any(isinstance(x, (ast.JoinedStr, ast.List, ast.ListComp)) or (isinstance(x, ast.Constant) and isinstance(x.value, str)) for x in (n.left, n.right)):
            r.append((i, 0, f"{type(n.op).__name__}->{OPER[type(n.op)].__name__}"))
        elif isinstance(n, ast.BoolOp):
            r.append((i, 0, "and<->or"))
        elif isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.Not):
            r.append((i, 0, "tira not"))
        elif isinstance(n, ast.Constant) and type(n.value) is int and abs(n.value) < 10 ** 6:
            r.append((i, 0, f"{n.value}->{n.value + 1}"))
        elif isinstance(n, ast.Constant) and type(n.value) is bool:
            r.append((i, 0, f"{n.value}->{not n.value}"))
    return r


def mutar(arvore, ponto):
    a = copy.deepcopy(arvore)
    n = next(x for i, x in enumerate(ast.walk(a)) if i == ponto[0])
    if isinstance(n, ast.Compare):
        n.ops[ponto[1]] = COMP[type(n.ops[ponto[1]])]()
    elif isinstance(n, ast.BinOp):
        n.op = OPER[type(n.op)]()
    elif isinstance(n, ast.BoolOp):
        n.op = ast.Or() if isinstance(n.op, ast.And) else ast.And()
    elif isinstance(n, ast.UnaryOp):
        n.operand = ast.UnaryOp(ast.Not(), n.operand)
    elif isinstance(n, ast.Constant):
        n.value = (not n.value) if isinstance(n.value, bool) else n.value + 1
    return ast.unparse(ast.fix_missing_locations(a)), getattr(n, "lineno", 0)


def _teto():
    """Mutante que cresce sem fim morre sozinho, em vez de derrubar os outros."""
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (4 << 30, 4 << 30))
    except (ImportError, ValueError, OSError):
        pass


def avaliar(pasta, mod, fonte):
    alvo = pasta / f"plugin/skills/promoaudit/scripts/promoaudit/{mod}.py"
    original = alvo.read_bytes()
    alvo.write_text(fonte, encoding="utf-8")
    amb = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    try:
        for cmd in (([sys.executable, "scripts/validar_matematica.py", "--n", "600"],) if mod not in ("tempo", "linguagem", "dossie", "metodo", "acompanhamento", "correspondencia", "anexos", "juridico", *NOVOS) else ()) + ([sys.executable, "-m", "unittest", "-f", *MODULOS[mod], *(["tests.test_limites"] if mod in ("regras", "busca", "estatistica", "mecanismo", "precos", "ofertas", "logica_comercial", "tempo") else [])],):
            try:
                if subprocess.run(cmd, cwd=pasta, env=amb, capture_output=True, timeout=45, preexec_fn=_teto).returncode:
                    return "morto"
            except subprocess.TimeoutExpired:
                return "morto (tempo)"
        return "vivo"
    finally:
        alvo.write_bytes(original)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--amostra", type=int, default=400)
    p.add_argument("--semente", type=int, default=1)
    p.add_argument("--json")
    p.add_argument("--modulos", nargs="*", choices=list(MODULOS), default=ANTIGOS)
    p.add_argument("--sem-guardados", action="store_true", help="tira as respostas guardadas (tests/dados/congelado.json): elas acusam qualquer mudança, mas não dizem se a resposta era certa")
    a = p.parse_args()
    if a.sem_guardados:
        for m in MODULOS:
            MODULOS[m] = tuple(x for x in MODULOS[m] if "Guardado" not in x)
    arv = {m: ast.parse((RAIZ / f"plugin/skills/promoaudit/scripts/promoaudit/{m}.py").read_text(encoding="utf-8")) for m in a.modulos}
    todos = [(m, x) for m in a.modulos for x in pontos(arv[m])]
    sorte = random.Random(a.semente).sample(todos, min(a.amostra, len(todos)))
    n = os.cpu_count() or 1
    with tempfile.TemporaryDirectory() as t:
        pastas = []
        for i in range(n):
            d = Path(t, str(i))
            shutil.copytree(RAIZ, d, ignore=shutil.ignore_patterns(".git", "dist", "__pycache__"))
            pastas.append(d)
        for m in a.modulos:  # sem mutação, tudo tem de passar
            assert avaliar(pastas[0], m, ast.unparse(arv[m])) == "vivo", f"a bateria já falha sem mutação em {m}"

        def lote(i):
            r = []
            for m, x in sorte[i::n]:
                f, l = mutar(arv[m], x)
                r.append({"modulo": m, "linha": l, "troca": x[2], "resultado": avaliar(pastas[i], m, f)})
            return r
        with ThreadPoolExecutor(n) as ex:
            res = [y for r in ex.map(lote, range(n)) for y in r]
    por = {}
    for x in res:
        d = por.setdefault(x["modulo"], {"mutantes": 0, "mortos": 0})
        d["mutantes"] += 1
        d["mortos"] += x["resultado"] != "vivo"
    s = {"pontos_possiveis": len(todos), "amostra": len(res), "semente": a.semente, "sem_guardados": a.sem_guardados, "mortos": sum(d["mortos"] for d in por.values()), "por_modulo": por, "vivos": sorted((x for x in res if x["resultado"] == "vivo"), key=lambda x: (x["modulo"], x["linha"]))}
    s["taxa"] = round(s["mortos"] / s["amostra"], 3)
    if a.json:
        Path(a.json).write_text(json.dumps(s, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in s.items() if k != "vivos"}, ensure_ascii=False, indent=1))
    for x in s["vivos"]:
        print(f"vivo: {x['modulo']}:{x['linha']} {x['troca']}")


if __name__ == "__main__":
    main()
