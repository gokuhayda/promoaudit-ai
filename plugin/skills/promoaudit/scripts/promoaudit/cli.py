"""Linha de comando. Os comandos vêm de comandos.py; aqui ficam os do repositório e do desafio cego."""
import argparse
import json
import os
import re
import shutil
import sys
from pathlib import Path

from . import __version__, quest
from .divulgacao import RODAPE_PT
from .busca import posicoes_antes, prob_nenhum_antes
from .comandos import APELIDOS, ATALHOS, COMANDOS, PARAMS_EN, Contexto, executar
from .casos import (carregar_extracoes, conferir_selo, criar_selo, ler_json, sha256_arquivo,
                    validar_caso, validar_extracoes, validar_resposta)
from .regras import ErroRegra, apurar, formatar, ler_numero, tamanho_universo

RAIZ = next((p for p in (Path.cwd(), *Path(__file__).resolve().parents) if (p / "case_studies").is_dir()), Path.cwd())  # só para manter estudos cegos
AVISO = "Classificação sobre documentos e cálculo. Não é acusação nem prova de fraude."


def _fim(erros, ok):
    for e in erros:
        print("ERRO:", e)
    if not erros:
        print("OK:", ok)
    return 1 if erros else 0


def _repo():
    if not (RAIZ / "case_studies").is_dir():
        raise ErroRegra("este comando só funciona dentro do repositório clonado")


def cmd_validar_repo(a):
    _repo()
    erros = validar_extracoes(RAIZ)
    for p in sorted((RAIZ / "case_studies").iterdir()):
        if p.is_dir() and not p.name.startswith("_"):
            erros += [f"{p.name}: {e}" for e in validar_caso(p, RAIZ)]
    return _fim(erros, "casos e extrações válidos")


def cmd_apurar(a):
    resp, ext = ler_json(a.resposta), carregar_extracoes(RAIZ)
    e = ext.get(str(resp.get("extracao")))
    if not e:
        raise ErroRegra("extração não cadastrada")
    r = apurar(resp["regra"], e["bilhetes"])
    print("\n".join(r["passos"]))
    print("número de referência:", r["numero"])
    return 0


def cmd_validar_resposta(a):
    erros = validar_resposta(ler_json(a.resposta), carregar_extracoes(RAIZ))
    return _fim(erros, "resposta completa e coerente consigo mesma (isto não diz se ela está certa)")


def cmd_selar(a):
    selo, sal = criar_selo(a.arquivo)
    print("SELO (publique):  ", selo)
    print("SAL (guarde, só revele na abertura):", sal)
    return 0


def cmd_conferir(a):
    ok = conferir_selo(a.arquivo, a.sal, a.selo)
    print("CONFERE" if ok else "NÃO CONFERE")
    return 0 if ok else 1


def cmd_hash(a):
    print(sha256_arquivo(a.arquivo))
    return 0


def cmd_interpretacoes(a):
    grupos, ext = {}, carregar_extracoes(RAIZ)
    for f in a.respostas:
        r = ler_json(f)
        erros = validar_resposta(r, ext)
        if erros:
            print(f"IGNORADA {f}: {'; '.join(erros)}")
            continue
        grupos.setdefault((r["caso"], r["numero_referencia"]), []).append(r["participante"])
    for (caso, num), quem in sorted(grupos.items()):
        print(f"{caso} | {num} | {len(quem)} resposta(s): {', '.join(quem)}")
    print("Concordância entre modelos não é prova: eles leem os mesmos documentos.")
    return 0 if grupos else 1


def classificar(regra, base, publicado, distribuidos=None):
    """Forma da 0.1: lista simples, em que todo número distribuído é elegível."""
    from .comandos import classificar as nova
    estados = None if distribuidos is None else {formatar(regra, d): "elegivel" for d in distribuidos}
    return nova(regra, base, publicado, estados)


def cmd_comparar(a):
    resp, ext = ler_json(a.resposta), carregar_extracoes(RAIZ)
    erros = validar_resposta(resp, ext)
    if erros:
        return _fim(erros, "")
    regra = resp["regra"]
    base = apurar(regra, ext[str(resp["extracao"])]["bilhetes"])["valores"]
    lista = None
    if a.elegiveis:
        linhas = Path(a.elegiveis).read_text(encoding="utf-8").split()
        lista = [ler_numero(regra, x) for x in linhas]
    classe, motivo = classificar(regra, base, a.publicado, lista)
    print(f"referência: {formatar(regra, base)}")
    print(f"publicado:  {a.publicado or '(não informado)'}")
    print(f"classe:     {classe}\nmotivo:     {motivo}")
    if a.publicado and classe == "REQUIRES_CLARIFICATION":
        try:
            _tabela(regra, base, ler_numero(regra, a.publicado), a.n)
        except ErroRegra:
            pass
    print(AVISO)
    return 0


def _tabela(regra, base, alvo, quantidades):
    """Compara todas as unidades de busca possíveis, para não depender de uma só leitura."""
    total = tamanho_universo(regra)
    ns = [n for n in quantidades if 1 <= n <= total]
    print("\nCenários (números distintos, distribuição uniforme, hipótese a verificar):")
    print("unidade | sentido | posições antes | " + " | ".join(f"n={n}" for n in ns))
    for u in ["numero"] + [c["nome"] for c in regra["componentes"]]:
        for s in ("alternado", "inferior", "superior"):
            p = posicoes_antes(regra, base, alvo, {"unidade": u, "sentido": s, "primeiro": "inferior"})
            if p is not None:
                print(f"{u} | {s} | {p} | " + " | ".join(f"{prob_nenhum_antes(total, p, n):.2g}" for n in ns))
    print("Probabilidade = chance de nenhuma posição anterior ter sido distribuída, dado que o publicado foi.")
    print("Não é a probabilidade de fraude.\n")


def cmd_novo_caso(a):
    _repo()
    if not re.fullmatch(r"[0-9]{3}-[a-z0-9-]+", a.id):
        print("ERRO: use um id como 002-nome-da-promocao")
        return 1
    destino = RAIZ / "case_studies" / a.id
    if destino.exists():
        print("ERRO: já existe")
        return 1
    shutil.copytree(RAIZ / "case_studies" / "_modelo", destino)
    c = ler_json(destino / "caso.json")
    c["id"] = a.id
    (destino / "caso.json").write_text(json.dumps(c, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("criado:", destino.relative_to(RAIZ), "- preencha e rode validar-repo")
    return 0


def cmd_quest(a):
    trilha = quest.carregar()
    if a.etapa is None:
        print("PromoAudit Quest: promoções inventadas, respostas verificáveis.\n")
        for e in trilha["etapas"]:
            print(f"  {e['id']}  {e['titulo']}")
        print("\nPara responder: python -m promoaudit quest ETAPA RESPOSTA")
        print("A porta de entrada está escondida. Comece pelo que o README não mostra.")
        return 0
    e = next((x for x in trilha["etapas"] if x["id"] == a.etapa), None)
    if e is None or a.resposta is None:
        print("ERRO: informe uma etapa existente e a resposta")
        return 1
    texto = quest.abrir(e["bloco"], a.resposta)
    if texto is None:
        print("Ainda não. Releia o documento, não o seu cálculo.")
        return 1
    print(texto)
    return 0


def confirmar_no_terminal(previa, codigo):
    """Só vale com pessoa num terminal de verdade: mostra a prévia e pede o código digitado."""
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        return None
    print(previa)
    try:
        return "terminal" if input(f"Leu tudo e assume o texto como seu? Digite {codigo} para confirmar: ").strip() == codigo else None
    except EOFError:
        return None


def cmd_girar(a):
    print("\u0287\u1d09pn\u2c6fo\u026fo\u0279\u0500\n")
    print(quest.carregar()["inicio"])
    return 0


LEGADO = {}


def _legado(p):
    s = p.add_subparsers(dest="cmd", required=True, metavar="COMANDO")

    def add(nome, func, ajuda, *args):
        q = s.add_parser(nome, help=ajuda)
        for x in args:
            q.add_argument(x)
        q.set_defaults(func=func)
        LEGADO[nome] = ajuda
        return q

    add("validar-repo", cmd_validar_repo, "confere casos, extrações e fase cega (dentro do repositório)")
    add("novo-caso", cmd_novo_caso, "cria um caso a partir do modelo (dentro do repositório)", "id")
    add("apurar", cmd_apurar, "executa a regra declarada numa resposta", "resposta")
    add("validar-resposta", cmd_validar_resposta, "confere forma e coerência interna", "resposta")
    add("selar", cmd_selar, "gera selo com sal", "arquivo")
    add("conferir-selo", cmd_conferir, "confere um selo aberto", "arquivo", "sal", "selo")
    add("hash", cmd_hash, "SHA-256 de um documento", "arquivo")
    add("interpretacoes", cmd_interpretacoes, "agrupa respostas por número").add_argument("respostas", nargs="+")
    q = add("comparar-resultado", cmd_comparar, "compara uma resposta com o número publicado", "resposta")
    q.add_argument("--publicado")
    q.add_argument("--elegiveis", help="arquivo com um número elegível por linha, sem dados pessoais")
    q.add_argument("--n", type=int, nargs="+", default=[1000, 10000, 100000, 1000000], help="quantidades distribuídas a simular")
    q = add("quest", cmd_quest, "trilha de enigmas com promoções inventadas")
    q.add_argument("etapa", nargs="?")
    q.add_argument("resposta", nargs="?")
    add("mcp", cmd_mcp, "inicia o servidor MCP local (stdio)")
    return s


def cmd_mcp(a):
    try:
        from .mcp_servidor import main as iniciar
        iniciar()
    except ImportError:
        print("ERRO: instale o extra: pip install 'promoaudit-ai[mcp]'", file=sys.stderr)
        return 1
    return 0


def _gerar(s):
    tipos = {"inteiro": int, "numero": float}
    for c in COMANDOS.values():
        q = s.add_parser(c.nome, aliases=[c.ingles, *(a for a, n in APELIDOS.items() if n == c.nome)], help=c.ajuda, description=c.ajuda)
        q.set_defaults(comando=c.nome)
        q.add_argument("--json", action="store_true", dest="_json", help="saída em JSON")
        for n, p in c.params.items():
            op = ["--" + n.replace("_", "-")] + ["--" + e.replace("_", "-") for e in (PARAMS_EN.get(n),) if e and e != n and e not in c.params]
            k = {"help": p["ajuda"] + (f" (padrão: {p['padrao']})" if p["padrao"] not in (None, False) else "")}
            if p["tipo"] == "sim_nao":
                q.add_argument(*op, action="store_true", default=None, help=k["help"], dest=n)
                continue
            if p["tipo"] in tipos:
                k["type"] = tipos[p["tipo"]]
            if p["opcoes"]:
                k["choices"] = p["opcoes"]
                k["metavar"] = n.upper() if len(p["opcoes"]) > 10 else None
            if p["posicional"]:
                q.add_argument(n, nargs=("+" if p["obrigatorio"] else "*") if p["tipo"] == "lista" else (None if p["obrigatorio"] else "?"), **k)
            else:
                q.add_argument(*op, dest=n, required=p["obrigatorio"], nargs="+" if p["tipo"] == "lista" else None, **k)


def mostrar(d, nivel=0):
    """Texto legível para pessoas; máquinas usam --json."""
    pad = "  " * nivel
    if isinstance(d, dict):
        for k, v in d.items():
            if v in (None, [], {}):
                continue
            rot = str(k) if str(k).isupper() else str(k).replace("_", " ")
            if isinstance(v, (dict, list)) and not (isinstance(v, list) and all(not isinstance(x, (dict, list)) for x in v) and len(str(v)) < 90):
                print(f"{pad}{rot}:")
                mostrar(v, nivel + 1)
            elif isinstance(v, str) and "\n" in v:
                print(f"{pad}{rot}:\n{v}")
            else:
                print(f"{pad}{rot}: {_valor(v)}")
    else:
        for x in d:
            if isinstance(x, (dict, list)):
                print(f"{pad}-")
                mostrar(x, nivel + 1)
            else:
                print(f"{pad}- {_valor(x)}")


def _valor(v):
    if isinstance(v, bool):
        return "sim" if v else "não"
    if isinstance(v, float):
        return f"{v:.4g}"
    return ", ".join(map(str, v)) if isinstance(v, list) else str(v)


def main(argv=None):
    for f in (sys.stdout, sys.stderr):
        if hasattr(f, "reconfigure"):
            f.reconfigure(encoding="utf-8")
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv in (["girar"], ["/girar"]):  # ovo de Páscoa: não aparece na ajuda, mas está declarado em quest/LEIA.md
        return cmd_girar(None)
    if argv and argv[0].startswith("/"):
        argv[0] = argv[0][1:]
    if argv and argv[0] in ATALHOS:
        argv[:1] = ATALHOS[argv[0]]
    if argv[:1] == ["comparar"] and ("--publicado" in argv or (len(argv) > 1 and argv[1].endswith(".json"))):
        argv[0] = "comparar-resultado"  # forma usada até a 0.1.1
    p = argparse.ArgumentParser(prog="promoaudit", description="Auditoria aberta de promoções com prêmios no Brasil. Comece por: promoaudit ajuda")
    p.add_argument("--version", action="version", version=__version__)
    s = _legado(p)
    _gerar(s)
    a = p.parse_args(argv)
    try:
        if not hasattr(a, "comando"):
            return a.func(a)
        c = COMANDOS[a.comando]
        r = executar(a.comando, {n: (v if v != [] else None) for n, v in vars(a).items() if n in c.params}, Contexto(confirmar=confirmar_no_terminal))
        print(json.dumps(r, ensure_ascii=False, indent=2)) if a._json else mostrar(r)
        if not a._json and c.grupo in ("auditoria", "ofertas", "precos", "logica", "juridico", "divulgacao", "evidencia"):
            print(f"\n{RODAPE_PT}")
        return 1 if r.get("coerente") is False or r.get("integro") is False or r.get("pronto") is False or r.get("completo") is False or r.get("estado") == "INVALID" else 0
    except BrokenPipeError:
        sys.stdout = open(os.devnull, "w")
        return 0
    except (ErroRegra, OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        print(f"ERRO: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
