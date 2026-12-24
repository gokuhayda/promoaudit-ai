"""Confere os arquivos do mural voluntário: forma, contas, linguagem e assinatura. Não acessa a rede."""
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "plugin/skills/promoaudit/scripts"))

from promoaudit import certificado as C, jogo, linguagem  # noqa: E402

CAMPOS = {"apelido", "nivel", "pontos", "medalhas", "chave", "assinatura"}


def conferir(nome, d):
    if not isinstance(d, dict) or set(d) - {"github"} != CAMPOS:
        return ["campos diferentes do esperado"]
    r, q = [], jogo.dados()
    if not isinstance(d["apelido"], str) or not 1 <= len(d["apelido"]) <= 40 or nome != d["apelido"].lower().replace(" ", "-") + ".json":
        r.append("o nome do arquivo deve ser o apelido, em minúsculas")
    if "github" in d and not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})", str(d["github"])):
        r.append("conta do GitHub inválida")
    maximo = 100 * len(__import__("promoaudit.desafios", fromlist=["x"]).carregar()["desafios"]) + 250 + 500 + 50 * len(q["ovos"])
    if type(d["pontos"]) is not int or not 0 <= d["pontos"] <= maximo or d["pontos"] % 50:
        r.append("pontos impossíveis")
    elif d["nivel"] != [n["numero"] for n in q["niveis"] if d["pontos"] >= n["de"]][-1]:
        r.append("nível não combina com os pontos")
    if not isinstance(d["medalhas"], list) or len(set(map(str, d["medalhas"]))) != len(d["medalhas"]) or set(d["medalhas"]) - {m["id"] for m in q["medalhas"]}:
        r.append("medalha desconhecida ou repetida")
    r += linguagem.bloqueios({"apelido": d["apelido"], "github": d.get("github")})
    try:
        ok = C.assinatura_vale(C._de58(d["chave"][9:])[2:], C.jcs({k: v for k, v in d.items() if k != "assinatura"}).encode(), C._de58(d["assinatura"]))
    except (ValueError, TypeError):
        ok = False
    return r + ([] if ok else ["assinatura não confere"])


def main():
    ruim, n = [], 0
    for a in sorted((RAIZ / "submissions/hall").glob("*.json")):
        n += 1
        try:
            ruim += [f"{a.name}: {x}" for x in conferir(a.name, json.loads(a.read_text(encoding="utf-8")))]
        except ValueError:
            ruim.append(f"{a.name}: não é JSON")
    print("\n".join(ruim) or f"mural: {n} participante(s), tudo certo")
    return 1 if ruim else 0


if __name__ == "__main__":
    sys.exit(main())
