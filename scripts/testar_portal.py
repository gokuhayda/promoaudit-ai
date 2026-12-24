"""Teste do portal em navegador real: fluxos, teclado, celular, movimento reduzido e axe-core.

  python scripts/testar_portal.py --axe node_modules/axe-core/axe.min.js [--chrome CAMINHO] [--fotos PASTA]
"""
import argparse
import functools
import http.server
import json
import sys
import tempfile
import threading
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RAIZ), str(RAIZ / "plugin/skills/promoaudit/scripts"), str(RAIZ / "scripts")]
from construir_portal import construir  # noqa: E402
from promoaudit import certificado  # noqa: E402
from tests.fabrica import promo  # noqa: E402

ABAS = ["inicio", "instalar", "sorteio", "desconto", "radar", "direitos", "desafios", "quest", "academia", "arquivo", "sobre"]


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def main():
    from playwright.sync_api import sync_playwright
    a = argparse.ArgumentParser()
    a.add_argument("--axe", required=True)
    a.add_argument("--chrome")
    a.add_argument("--fotos")
    a = a.parse_args()
    falhas, ok = [], 0

    def confere(c, m):
        nonlocal ok
        if c:
            ok += 1
        else:
            falhas.append(m)
    with tempfile.TemporaryDirectory() as t, sync_playwright() as p:
        site = construir(Path(t) / "site")
        s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(H, directory=str(site)))
        threading.Thread(target=s.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{s.server_port}/"
        b = p.chromium.launch(executable_path=a.chrome, args=["--no-sandbox"])
        erros, fora = [], []
        for largura, tema in ((360, "light"), (1280, "dark")):
            c = b.new_context(viewport={"width": largura, "height": 800}, color_scheme=tema, bypass_csp=True, reduced_motion="reduce" if largura == 360 else "no-preference")
            g = c.new_page()
            g.on("pageerror", lambda e: erros.append(str(e)))
            g.on("console", lambda m: erros.append(m.text) if m.type == "error" else None)
            g.on("request", lambda r: fora.append(r.url) if not r.url.startswith((base, "data:")) else None)
            g.goto(base)
            g.wait_for_selector("#lista-desafios details", state="attached")
            g.add_script_tag(path=a.axe)
            for idioma in ("pt-BR", "en"):
                if g.evaluate("document.documentElement.lang") != idioma:
                    g.click("#idioma")
                for aba in ABAS:
                    g.click(f'nav [href="#{aba}"]')
                    g.wait_for_function("a => !document.getElementById(a).hidden", arg=aba)
                    confere(g.locator(f"#{aba}").is_visible() and g.locator("main>section:visible").count() == 1, f"{largura} {aba}: navegação")
                    if aba == "sorteio":
                        g.click("#exemplo")
                        confere("16.64810" in g.inner_text("#s-sorteio"), "exemplo do sorteio")
                    if aba == "desconto":
                        for k, v in (("h", "100"), ("a", "250"), ("p", "120")):
                            g.fill(f'#f-desconto [name="{k}"]', v)
                        g.click("#f-desconto button")
                        x = g.inner_text("#s-desconto")
                        confere(("20,0% a mais" in x and "52,0%" in x) if idioma == "pt-BR" else ("20.0% more" in x), f"desconto: {x}")
                    if aba == "radar":
                        g.set_input_files("#arq-radar", {"name": "x.json", "mimeType": "application/json", "buffer": json.dumps([promo(1, nome="<img src=x onerror=alert(1)>"), promo(2)]).encode()})
                        g.wait_for_selector("#s-radar table")
                        confere(g.locator("#s-radar tbody tr").count() == 2 and g.locator("#s-radar img").count() == 0, "radar e escape")
                    if aba == "direitos":
                        g.fill('#f-minuta [name="fatos"]', "foi fraude")
                        g.click("#f-minuta button")
                        confere(g.locator("#s-minuta .alerta").count() == 1, "alerta de acusação")
                        for campo, x in [(k, y) for k in ("promocao", "certificado", "empresa", "fatos") for y in ("a loja ludibriou", "CPF 529" + ".982.247-25", "O PromoAudit provou", "o ganhador foi joão da silva", "fr\u0251ude", "Veja https://www.gov.br/loja-cometeu-fraude", "apropriação indébita", "CPF ***.982.247-**")]:
                            for k in ("promocao", "certificado", "empresa", "fatos"):
                                g.fill(f'#f-minuta [name="{k}"]', x if k == campo else "")
                            g.click("#f-minuta button")
                            confere(g.locator("#s-minuta .alerta").count() == 1 and g.locator("#s-minuta pre, #s-minuta button").count() == 0, f"minuta bloqueada em {campo}: {x}")
                        for k in ("promocao", "certificado", "empresa"):
                            g.fill(f'#f-minuta [name="{k}"]', "")
                        g.fill('#f-minuta [name="fatos"]', "Não há indício de fraude. O número difere.")
                        g.click("#f-minuta button")
                        confere(g.locator("#s-minuta pre").count() == 1 and g.locator("#s-minuta button").count() == 1, "minuta liberada com texto honesto")
                        confere(("check draws" in g.title()) == (idioma == "en"), "título no idioma")
                    if aba == "desafios" and idioma == "pt-BR":
                        d = g.locator("#lista-desafios details").nth(3)
                        d.locator("summary").click()
                        d.locator("select").select_option("regular")
                        d.locator("button").click()
                        d.locator(".alerta").wait_for()
                        d.locator("select").select_option("ambiguo")
                        d.locator("button").click()
                        d.locator(".ok").wait_for()
                        confere("1" in g.inner_text("#placar"), "placar")
                        g.click("#idioma")
                        confere(g.locator("#lista-desafios details[open]").count() == 1 and d.locator("select").input_value() == "ambiguo", "desafio continua aberto na troca de idioma")
                        confere(g.evaluate("document.querySelector('#s-minuta button').textContent") == "Copy" and g.evaluate("document.querySelector('#s-minuta pre').textContent.includes('O número difere')"), "rascunho acompanha o idioma")
                        g.click("#idioma")
                    if aba == "quest" and idioma == "pt-BR":
                        g.locator("#colecao img").first.wait_for()
                        n = g.locator("#colecao img").count()
                        confere(n == 32, f"coleção: {n}")
                        g.fill('#f-certificado [name="nome"]', "Ana <b>")
                        with g.expect_download() as b1:
                            g.click("#f-certificado button")
                            g.locator("#s-certificado button, #s-certificado a").first.click()
                        svg = Path(b1.value.path()).read_text(encoding="utf-8")
                        confere(certificado.conferir(svg)["integro"], "certificado do portal confere no Python")
                        for t2, esperado in ((svg, True), (svg.replace("Observador", "Mestre"), False)):
                            g.evaluate("document.querySelector('#s-conferir').replaceChildren()")
                            g.set_input_files("#arq-certificado", {"name": "c.svg", "mimeType": "image/svg+xml", "buffer": t2.encode()})
                            g.wait_for_function("document.querySelector('#s-conferir').children.length>0")
                            confere((g.locator("#s-conferir .alerta, #s-conferir .erro").count() == 0) == esperado, f"conferência no portal: {esperado}")
                        g.reload()
                        g.wait_for_selector("#painel progress")
                        confere("100" in g.inner_text("#painel"), "percurso continua depois de recarregar")
                        g.evaluate("(()=>{const d=JSON.parse(localStorage['pa-percurso']);d.eventos.push({tipo:'ovo',id:'OVO-02'});localStorage['pa-percurso']=JSON.stringify(d)})()")
                        g.reload()
                        g.wait_for_selector("#painel progress")
                        confere("0 pontos" in g.inner_text("#painel"), "percurso adulterado não conta")
                        g.add_script_tag(path=a.axe)
                    if aba == "academia":
                        confere(g.locator("#academia details").count() == 5, "cinco níveis")
                        g.locator("#academia details summary").first.click()
                    if aba == "arquivo":
                        g.set_input_files("#arq", {"name": "a", "mimeType": "text/plain", "buffer": b"abc"})
                        g.wait_for_selector("#s-arquivo pre")
                        confere("ba7816bf" in g.inner_text("#s-arquivo"), "sha-256")
                    r = g.evaluate("axe.run(document,{runOnly:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa','best-practice']})")
                    for v in r["violations"]:
                        falhas.append(f"axe {largura} {idioma} {aba}: {v['id']} ({v['impact']}) {v['nodes'][0]['html'][:120]}")
                    ok += len(r["passes"])
                    confere(g.evaluate("document.documentElement.scrollWidth<=innerWidth"), f"{largura} {aba}: rolagem lateral")
                    if a.fotos and idioma == "pt-BR":
                        Path(a.fotos).mkdir(exist_ok=True)
                        g.screenshot(path=f"{a.fotos}/{largura}_{aba}.png", full_page=True)
            g.goto(base)
            g.keyboard.press("Tab")
            confere(g.evaluate("document.activeElement.className") == "pular", "atalho de teclado")
            c.close()
        # com a política de segurança valendo de verdade
        c = b.new_context()
        g = c.new_page()
        g.on("console", lambda m: erros.append("csp: " + m.text) if m.type == "error" else None)
        g.goto(base + "#desafios")
        g.wait_for_selector("#lista-desafios details")
        confere(g.evaluate("performance.getEntriesByType('navigation')[0].domContentLoadedEventEnd") < 3000, "carregamento")
        b.close()
        s.shutdown()
        confere(not erros, f"erros no console: {erros[:3]}")
        confere(not fora, f"pedidos externos: {fora[:3]}")
    print(json.dumps({"ok": ok, "falhas": falhas}, ensure_ascii=False, indent=2))
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
