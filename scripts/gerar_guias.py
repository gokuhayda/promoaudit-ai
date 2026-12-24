"""Faz as imagens dos guias e a folha da coleção: telas do portal e saídas reais do programa, com dados inventados.

  python scripts/gerar_guias.py [--chrome CAMINHO] [--clientes registro.json]

Tela de aplicativo que ninguém abriu não é desenhada aqui: o guia diz que falta testar.
"""
import argparse
import functools
import html
import http.server
import json
import sys
import tempfile
import threading
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RAIZ / "scripts"), str(RAIZ / "plugin/skills/promoaudit/scripts")]
from construir_portal import construir  # noqa: E402
from gravar_demo import BIL, REGRA, rodar  # noqa: E402

CSS = 'body{margin:0;background:#0b1828;padding:22px;width:1000px;box-sizing:border-box}pre{margin:0;color:#eaf2fa;font:16px/1.55 "JetBrains Mono","DejaVu Sans Mono",monospace;white-space:pre-wrap}.p{color:#7be0a0;font-weight:700}'


def main():
    from playwright.sync_api import sync_playwright
    a = argparse.ArgumentParser()
    a.add_argument("--chrome")
    a = a.parse_args()
    im = RAIZ / "docs/guias/img"
    im.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as t, sync_playwright() as p:
        t = Path(t)
        site = construir(t / "site")
        s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(type("H", (http.server.SimpleHTTPRequestHandler,), {"log_message": lambda *a: None}), directory=str(site)))
        threading.Thread(target=s.serve_forever, daemon=True).start()
        u, b = f"http://127.0.0.1:{s.server_port}/", p.chromium.launch(executable_path=a.chrome, args=["--no-sandbox"])

        def terminal(nome, partes):
            g = b.new_page(viewport={"width": 1000, "height": 200})
            c = "\n\n".join(f'<span class="p">$ {html.escape(x)}</span>\n{html.escape(chr(10).join(y))}' for x, y in partes)
            g.set_content(f"<meta charset=utf-8><style>{CSS}</style><pre>{c}</pre>")
            g.screenshot(path=str(im / f"{nome}.png"), full_page=True)
            g.close()

        def portal(nome, aba, l, f=None, alvo="main", tema="light"):
            g = b.new_context(viewport={"width": 1000, "height": 760}, color_scheme=tema, reduced_motion="reduce").new_page()
            g.add_init_script(f"localStorage.setItem('pa-idioma','{l}')")
            g.goto(u + "#" + aba)
            g.wait_for_selector("#ovos details", state="attached")
            if f:
                f(g)
            g.locator(alvo).screenshot(path=str(im / f"{nome}-{l}.png"))
            g.close()

        def exemplo(g):
            g.click("#exemplo")
            g.wait_for_selector("#s-sorteio table")

        for l in ("pt", "en"):
            portal("portal-sorteio", "sorteio", l, exemplo)
            portal("portal-quest", "quest", l, alvo="#painel")
            portal("portal-academia", "academia", l, lambda g: g.locator("#academia-niveis summary").first.click(), alvo="#academia")
        ex = t / "e"
        ex.mkdir()
        (ex / "meus.txt").write_text("16.64801-16.64820\n16.70010\n", encoding="utf-8")
        r = json.dumps(REGRA)
        terminal("terminal-auditoria", [("promoaudit calcular --regra regra.json --bilhetes 042046 006564 053708 018061 000530 --publicado 16.64902", rodar(["calcular", "--regra", r, "--bilhetes", *BIL, "--publicado", "16.64902"], ex, ["referencia: 16.", "classe:", "motivo:"])),
                                        ("promoaudit emissao --regra regra.json --bilhetes-emitidos 92000", rodar(["emissao", "--regra", r, "--bilhetes-emitidos", "92000"], ex, ["bilhetes emitidos", "nunca saem:", "maior sobre menor exato", "a emissao muda"]))])
        terminal("terminal-numeros", [('promoaudit meus-numeros guardar --promocao "Festa" --arquivo meus.txt', rodar(["meus-numeros", "guardar", "--promocao", "Festa", "--arquivo", str(ex / "meus.txt")], ex, ["promocao", "novos", "total", "onde"])),
                                      ('promoaudit meus-numeros conferir --promocao "Festa" --regra regra.json --bilhetes 042046 … --publicado 16.64902', rodar(["meus-numeros", "conferir", "--promocao", "Festa", "--regra", r, "--bilhetes", *BIL, "--publicado", "16.64902"], ex, ["referencia", "conferidos", "tem a referencia", "tem o divulgado", "posicoes antes", "atencao", "nota"], 110)),
                                      ('promoaudit meus-numeros chance --promocao "Festa" --regra regra.json --distribuidos 1000 5000', rodar(["meus-numeros", "chance", "--promocao", "Festa", "--regra", r, "--distribuidos", "1000", "5000"], ex, ["seus numeros", "se uniforme", "minima", "maxima", "leitura"], 110))])
        terminal("terminal-quest", [("promoaudit quest", rodar(["quest"], ex, ["pontos", "titulo", "medalhas:", "figurinhas:", "trofeus:", "ovos:", "00:", "04:", "- promoaudit"])), ("promoaudit quest dica OVO-01", rodar(["quest", "dica", "OVO-01"], ex, ["ovo", "superficie", "dica"]))])
        g = b.new_page(viewport={"width": 1240, "height": 400})
        fs = [f"img/quest/{x.name}" for pre in ("medalha", "trofeu", "figurinha") for x in sorted((RAIZ / "marca/quest").glob(f"{pre}-*.svg"))]
        g.goto(u)
        g.set_content('<style>body{margin:0;padding:18px;background:#0b1828;display:grid;grid-template-columns:repeat(11,1fr);gap:12px;width:1204px}img{width:100%;height:104px;object-fit:contain}</style>' + "".join(f'<img src="{u}{f}">' for f in fs))
        g.wait_for_load_state("networkidle")
        g.screenshot(path=str(RAIZ / "marca/quest/colecao.png"), full_page=True)
        b.close()
        s.shutdown()
    print(sorted(x.name for x in im.iterdir()))


if __name__ == "__main__":
    main()
