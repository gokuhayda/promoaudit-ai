"""Gera docs/COMANDOS.md e docs/academia/ a partir do registro e dos dados. O teste reprova se estiverem velhos."""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "plugin/skills/promoaudit/scripts"))
from promoaudit import jogo  # noqa: E402
from promoaudit.comandos import COMANDOS  # noqa: E402

GRUPOS = {"radar": "Cadastro de promoções", "auditoria": "Auditoria e investigação", "evidencia": "Evidências", "juridico": "Direitos e canais", "ofertas": "Cupons e ofertas", "precos": "Preços",
          "logica": "Lógica de descontos", "divulgacao": "Divulgação responsável", "prevencao": "Para quem organiza", "comunidade": "Comunidade", "geral": "Geral"}


def texto():
    s = ["# Comandos", "", f"São {len(COMANDOS)}, em português e inglês. No agente, você não precisa deles: peça com as suas palavras. No terminal: `python3 -m promoaudit COMANDO --help`.", "",
         "Este arquivo é gerado por `scripts/gerar_docs.py`."]
    for g, t in GRUPOS.items():
        s += ["", f"## {t}", "", "| Comando | Em inglês | O que faz |", "|---|---|---|"]
        s += [f"| `{n}` | `{c.ingles}` | {c.ajuda} |" for n, c in COMANDOS.items() if c.grupo == g]
    return "\n".join(s) + "\n"


def academia():
    """Uma página por nível e idioma, da mesma fonte que o terminal e o portal usam."""
    d, r = jogo.dados()["academia"], {}
    for en in (False, True):
        s = ["# Academy: five levels" if en else "# Academia: cinco níveis", "", "Same exercises in the terminal, on the portal and inside your AI. Every company is made up." if en else "Os mesmos exercícios no terminal, no portal e dentro da sua IA. Toda empresa é inventada.", "",
             "[Português](LEIA.md)" if en else "[English](README.en.md)", "", "| Level | You will be able to | Trophy |\n|---|---|---|" if en else "| Nível | Você vai saber | Troféu |\n|---|---|---|"]
        for a in d:
            n, x = a["nivel"], ".en" if en else ""
            s.append(f"| [{n}. {a['en' if en else 'titulo']}]({n}{x}.md) | {a['objetivo_en' if en else 'objetivo']} | <img src=\"../../marca/quest/trofeu-nivel_{n}.svg\" width=\"44\" alt=\"\"> |")
            t = [f"# {'Level' if en else 'Nível'} {n}: {a['en' if en else 'titulo']}", "", a["objetivo_en" if en else "objetivo"], "", "## Ideas" if en else "## Ideias", ""]
            t += [f"- **{k}.** {v}" for k, v in a["conceitos_en" if en else "conceitos"]]
            t += ["", "## Try the commands" if en else "## Experimente", "", "```bash", *a["comandos"], "```", "", "## Exercise" if en else "## Exercício", "", a["exercicio_en" if en else "exercicio"], "",
                  "```bash", f"promoaudit {'learn' if en else 'aprender'} {n} {'YOUR_ANSWER' if en else 'SUA_RESPOSTA'}", "```", "", "<details><summary>" + ("Hint" if en else "Dica") + "</summary>", "", a["dica_en" if en else "dica"], "", "</details>", "", "## Think about it" if en else "## Para pensar", "", a["reflita_en" if en else "reflita"], ""]
            nav = [f"[{'Previous' if en else 'Anterior'}]({int(n) - 1}{x}.md)"] * (n != "1") + [f"[{'All levels' if en else 'Todos os níveis'}]({'README.en' if en else 'LEIA'}.md)"] + [f"[{'Next' if en else 'Próximo'}]({int(n) + 1}{x}.md)"] * (n != "5") + [f"[Português]({n}.md)" if en else f"[English]({n}.en.md)"]
            r[f"{n}{x}.md"] = "\n".join([*t, " · ".join(nav)]) + "\n"
        r["README.en.md" if en else "LEIA.md"] = "\n".join(s) + "\n"
    return r


if __name__ == "__main__":
    for n, t in academia().items():
        (RAIZ / "docs/academia" / n).write_text(t, encoding="utf-8")
    (RAIZ / "docs/COMANDOS.md").write_text(texto(), encoding="utf-8")
