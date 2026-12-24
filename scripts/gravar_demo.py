"""Grava a demonstração: roda o programa de verdade, com promoção inventada, e filma a saída e o portal.

  python scripts/gravar_demo.py [--chrome CAMINHO]        grava marca/demo/ (GIF, WebM e PNG, em português e inglês)

O texto do terminal é o que o programa imprimiu nesta execução; "…" marca linha omitida para caber na tela. Precisa de Playwright e FFmpeg.
"""
import argparse
import functools
import html
import http.server
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RAIZ / "scripts"), str(RAIZ / "plugin/skills/promoaudit/scripts")]
from construir_portal import construir  # noqa: E402

L, A = 1100, 620
REGRA = {"componentes": [{"nome": "serie", "digitos": [{"premio": 1, "posicao": 2}, {"premio": 2, "posicao": 2}], "faixa": [0, 29], "ajuste": "subtrair_ate_caber"}, {"nome": "cupom", "digitos": [{"premio": i, "posicao": 1} for i in range(1, 6)], "faixa": [0, 99999]}], "busca": {"unidade": "numero", "sentido": "superior", "circular": True}}
CINCO = {"componentes": [{"nome": "cupom", "digitos": [{"premio": 1, "posicao": p} for p in (5, 4, 3, 2, 1)], "faixa": [0, 99999]}]}
BIL = ["042046", "006564", "053708", "018061", "000530"]
FALAS = {
    "pt": {"calc": "1. A conta é refeita por código, a partir da regra", "emi": "2. A extração tem menos bilhetes que combinações?", "hip": "3. Antes de suspeitar: o que explicaria a diferença?", "a21": "4. Acusação não sai", "quest": "5. Aprenda jogando, no terminal ou no portal", "fim": "Descubra. Cruze. Verifique.", "sub": "Gravação real, com promoção inventada", "abre": "Um sorteio inventado, conferido de verdade", "pe": "Código aberto. Seus dados ficam com você."},
    "en": {"calc": "1. Code redoes the maths from the stated rule", "emi": "2. Fewer tickets than combinations?", "hip": "3. Before suspecting: what would explain the gap?", "a21": "4. Accusations do not get out", "quest": "5. Learn by playing, in the terminal or the portal", "fim": "Discover. Cross-check. Verify.", "sub": "Real recording, made-up promotion (program output in Portuguese)", "abre": "A made-up draw, checked for real", "pe": "Open source. Your data stays with you."},
}


def rodar(cmd, pasta, manter, corta=92):
    """Executa e devolve só as linhas que contêm um dos trechos pedidos, na ordem, com … onde pulou."""
    env = {**os.environ, "PROMOAUDIT_PASTA": str(pasta), "PYTHONPATH": str(RAIZ / "plugin/skills/promoaudit/scripts"), "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"}
    s = subprocess.run([sys.executable, "-m", "promoaudit", *cmd], capture_output=True, text=True, encoding="utf-8", env=env, timeout=120)
    todas = [x for x in (s.stdout + s.stderr).splitlines() if x.strip()]
    r, pulou = [], False
    for x in todas:
        if any(m in x for m in manter):
            if pulou:
                r.append("…")
            r.append(x if len(x) <= corta else x[:corta - 1] + "…")
            pulou = False
        else:
            pulou = True
    if not r:
        raise SystemExit(f"a saída mudou e nenhuma linha pedida apareceu: {cmd[0]}\n" + "\n".join(todas[:15]))
    return r + (["…"] if pulou else [])


def terminal(titulo, linhas, cursor=False):
    corpo = "\n".join(f'<span class="{c}">{html.escape(t)}</span>' for c, t in linhas)
    return f'''<!doctype html><meta charset="utf-8"><style>*{{box-sizing:border-box}}body{{margin:0;width:{L}px;height:{A}px;background:#0b1828;color:#eaf2fa;font:600 25px Inter,"DejaVu Sans",sans-serif;padding:26px 34px}}h1{{font-size:27px;margin:0 0 18px;color:#7dc4ff}}.t{{background:#071221;border:1px solid #3a5470;border-radius:14px;height:500px;overflow:hidden}}.b{{height:36px;background:#12263d;border-radius:13px 13px 0 0;padding:12px 16px;display:flex;gap:8px}}.b i{{width:12px;height:12px;border-radius:9px;background:#3a5470}}pre{{margin:0;padding:16px 20px;font:17px/1.52 "JetBrains Mono","DejaVu Sans Mono",monospace;white-space:pre-wrap;font-weight:400}}.p{{color:#7be0a0;font-weight:700}}.d{{color:#8fa6bd}}.k{{color:#ffcf7a;font-weight:700}}.c::after{{content:"▌";color:#7be0a0}}</style><h1>{html.escape(titulo)}</h1><div class="t"><div class="b"><i></i><i></i><i></i></div><pre{' class="c"' if cursor else ''}>{corpo}</pre></div>'''


def cartela(grande, pequeno, img):
    return f'''<!doctype html><meta charset="utf-8"><style>body{{margin:0;width:{L}px;height:{A}px;background:#0b1828;color:#eaf2fa;font-family:Inter,"DejaVu Sans",sans-serif;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:26px;text-align:center}}img{{width:1000px}}b{{font-size:38px;color:#7dc4ff}}span{{font-size:23px;color:#b2c4d6}}</style><img src="{img}"><b>{html.escape(grande)}</b><span>{html.escape(pequeno)}</span>'''


def gravar(l, chrome, tmp):
    from playwright.sync_api import sync_playwright
    f, q = FALAS[l], tmp / f"quadros_{l}"
    q.mkdir()
    base = tmp / f"pasta_{l}"
    cenas = [
        (f["calc"], "promoaudit calcular --regra regra.json --bilhetes 042046 006564 053708 018061 000530 --publicado 16.64902", rodar(["calcular", "--regra", json.dumps(REGRA), "--bilhetes", *BIL, "--publicado", "16.64902"], base, ["referencia: ", "- serie", "- cupom", "classe:", "motivo:"]), ("referencia", "classe"), 4.2),
        (f["emi"], "promoaudit emissao --regra cinco_algarismos.json --bilhetes-emitidos 92000", rodar(["emissao", "--regra", json.dumps(CINCO), "--bilhetes-emitidos", "92000"], base, ["bilhetes emitidos", "com a emissao", "nunca saem:", "parte que nunca", "exemplos", "cupom 9", "a emissao muda"]), ("nunca saem", "parte que"), 4.2),
        (f["hip"], "promoaudit cenarios --regra regra.json --bilhetes 042046 006564 … --publicado 16.64902", rodar(["cenarios", "--regra", json.dumps(REGRA), "--bilhetes", json.dumps(BIL), "--publicado", "16.64902"], base, ["hipotese: regra", "examinados antes", "hipotese: busca desc", "documento:", "pedido:"])[:13], ("hipotese",), 4.2),
        (f["a21"], 'promoaudit esclarecimento --promocao "Festa Lúmen" --fatos "A loja cometeu fraude no sorteio"', rodar(["esclarecimento", "--promocao", "Festa Lúmen", "--fatos", "A loja cometeu fraude no sorteio"], base, ["pronto:", "acusa", "enviado:", "orientacao:"]), ("pronto", "enviado"), 3.8),
    ]
    site = construir(tmp / f"site_{l}")
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(type("H", (http.server.SimpleHTTPRequestHandler,), {"log_message": lambda *a: None}), directory=str(site)))
    threading.Thread(target=s.serve_forever, daemon=True).start()
    quadros = []
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=chrome, args=["--no-sandbox"])
        g = b.new_page(viewport={"width": L, "height": A})

        def foto(seg, corpo=None):
            if corpo is not None:
                g.set_content(corpo)
            n = q / f"{len(quadros):04d}.png"
            g.screenshot(path=str(n))
            quadros.append((n, seg))
        u = f"http://127.0.0.1:{s.server_port}/"
        g.goto(u)
        foto(2.6, cartela(f["abre"], f["sub"], f"{u}img/banner-{l}-escuro.svg"))
        for tit, cmd, saida, chave, seg in cenas:
            for k in range(0, len(cmd) + 1, 9):
                foto(.07, terminal(tit, [("p", "$ " + cmd[:k])], True))
            foto(.35, terminal(tit, [("p", "$ " + cmd)], True))
            ls = [("p", "$ " + cmd), ("", "")] + [("d" if x == "…" else "k" if any(c in x for c in chave) else "", x) for x in saida]
            foto(seg, terminal(tit, ls))
        # portal de verdade, com um exercício resolvido à vista de quem grava
        g.add_init_script(f"try{{localStorage.setItem('pa-idioma','{l}');localStorage.setItem('pa-tema','escuro')}}catch{{}}")
        g.goto("about:blank")
        g.goto(u + "#sorteio")
        g.wait_for_selector("#lista-desafios details", state="attached")
        g.click("#exemplo")
        g.wait_for_selector("#s-sorteio .grande")
        g.evaluate("document.querySelector('#s-sorteio').scrollIntoView({block:'center'})")
        foto(2.4)
        g.goto(u + "#quest")
        g.wait_for_selector("#colecao li")
        foto(1.6)
        g.evaluate("document.querySelector('#colecao').scrollIntoView()")
        foto(2.4)
        foto(3.0, cartela(f["fim"], f["pe"], f"{u}img/banner-{l}-escuro.svg"))
        b.close()
    s.shutdown()
    lista = q / "lista.txt"
    lista.write_text("".join(f"file '{n}'\nduration {d}\n" for n, d in quadros) + f"file '{quadros[-1][0]}'\n", encoding="utf-8")
    d = RAIZ / "marca/demo"
    d.mkdir(parents=True, exist_ok=True)
    ff = lambda *a: subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lista), *a], check=True)
    ff("-vf", "fps=12.5,scale=880:-2:flags=lanczos,split[a][b];[a]palettegen=max_colors=96:stats_mode=diff[p];[b][p]paletteuse=dither=none:diff_mode=rectangle", "-map_metadata", "-1", str(d / f"demo-{l}.gif"))
    ff("-vf", "fps=12.5,format=yuv420p", "-c:v", "libvpx-vp9", "-crf", "38", "-b:v", "0", "-an", "-map_metadata", "-1", "-fflags", "+bitexact", str(d / f"demo-{l}.webm"))
    shutil.copyfile(quadros[0][0], d / f"demo-{l}.png")
    print(l, f"{sum(x for _, x in quadros):.1f} s,", ", ".join(f"{a.name} {a.stat().st_size / 1e6:.2f} MB" for a in sorted(d.glob(f"demo-{l}.*"))))


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--chrome")
    a = a.parse_args()
    with tempfile.TemporaryDirectory() as t:
        for l in ("pt", "en"):
            gravar(l, a.chrome, Path(t))


if __name__ == "__main__":
    main()
