"""Gera docs/COMANDOS.md a partir do registro. O teste reprova se estiver velho."""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "plugin/skills/promoaudit/scripts"))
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


if __name__ == "__main__":
    (RAIZ / "docs/COMANDOS.md").write_text(texto(), encoding="utf-8")
