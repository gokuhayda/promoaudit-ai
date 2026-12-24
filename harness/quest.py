"""Gera e valida a trilha do Quest.

  python harness/quest.py gerar FONTE_PRIVADA.json      grava promoaudit/dados/trilha.json
  python harness/quest.py validar                       confere a estrutura (roda no CI)
  python harness/quest.py jogar FONTE_PRIVADA.json      joga do começo ao fim e procura respostas vazadas
  python harness/quest.py cego PASTA_OU_ZIP TERMOS.txt  procura, no que será entregue a quem joga, o que não pode aparecer

A fonte tem as respostas: nunca a coloque no repositório.
"""
import io
import json
import re
import sys
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RAIZ), str(RAIZ / "plugin/skills/promoaudit/scripts")]

from promoaudit import metodo, quest  # noqa: E402


def jogar(trilha, fonte):
    erros = []
    if [e["id"] for e in trilha["etapas"]] != [e["id"] for e in fonte["etapas"]]:
        return ["etapas da trilha e da fonte não coincidem"]
    for t, f in zip(trilha["etapas"], fonte["etapas"]):
        if quest.abrir(t["bloco"], f["resposta"]) != f["abre"]:
            erros.append(f"{t['id']}: a resposta não abre o texto")
        for errada in f.get("erradas", []):
            if quest.abrir(t["bloco"], errada) is not None:
                erros.append(f"{t['id']}: aceita {errada}")
    return erros


def vazamentos(fonte):
    achados = []
    textos = [p for p in RAIZ.rglob("*") if p.is_file() and not any(x in ("dist", "build", "node_modules", "venv") or x.startswith(".") and x != ".github" for x in p.relative_to(RAIZ).parts)
              and p.suffix in {".md", ".py", ".json", ".yml", ""}]
    for e in fonte["etapas"]:
        alvo = str(e["resposta"])
        if e.get("publica") or len(alvo) < 3:
            continue
        achados += [f"{e['id']}: resposta em {p.relative_to(RAIZ)}" for p in textos
                    if re.search(rf"(?<![0-9A-Za-z.]){re.escape(alvo)}(?![0-9A-Za-z])", p.read_text(encoding="utf-8", errors="ignore"))]
    return achados


def cego(alvo, termos):
    """Nome e conteúdo de cada arquivo, inclusive dentro de zip. Não imprime o termo: só a linha dele na lista."""
    alvo, ts = Path(alvo), {}

    def por(nome, corpo, fundo=0):
        ts[nome] = nome + "\n" + corpo.decode("utf-8", "ignore") + ("\n" + corpo.decode("utf-16-le", "ignore") if corpo[:2] == b"\xff\xfe" else "")
        if corpo[:4] == b"PK\x03\x04" and fundo < 3:
            with zipfile.ZipFile(io.BytesIO(corpo)) as z:
                for i in z.infolist():
                    if not i.is_dir() and i.file_size < 50 << 20:
                        por(f"{nome}!{i.filename}", z.read(i), fundo + 1)
    for p in sorted(alvo.rglob("*")) if alvo.is_dir() else [alvo]:
        if p.is_file():
            por(str(p.relative_to(alvo)) if alvo.is_dir() else p.name, p.read_bytes())
    ls = [x.strip() for x in Path(termos).read_text(encoding="utf-8").splitlines()]
    v = metodo.vazamentos(ts, ls)
    return [f"{x['arquivo']}: termo da linha {x['termo_da_lista']}" for x in v]


def main(a):
    if a[:1] == ["gerar"] and len(a) == 2:
        fonte = json.loads(Path(a[1]).read_text(encoding="utf-8"))
        destino = RAIZ / "plugin/skills/promoaudit/scripts" / "promoaudit" / "dados" / "trilha.json"
        destino.write_text(json.dumps(quest.gerar(fonte), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        erros = quest.validar(quest.carregar())
    elif a == ["validar"]:
        erros = quest.validar(quest.carregar())
    elif a[:1] == ["jogar"] and len(a) == 2:
        fonte = json.loads(Path(a[1]).read_text(encoding="utf-8"))
        erros = jogar(quest.carregar(), fonte) + vazamentos(fonte)
    elif a[:1] == ["cego"] and len(a) == 3:
        erros = cego(a[1], a[2])
    else:
        print(__doc__)
        return 1
    print("\n".join(f"ERRO: {e}" for e in erros) or "OK")
    return 1 if erros else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
