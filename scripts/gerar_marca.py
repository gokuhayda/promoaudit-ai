"""Desenha a marca e a coleção da Quest em SVG, em português e inglês, com tema claro e escuro. Tudo original, sem script nem fonte externa.

  python scripts/gerar_marca.py            grava em marca/
  python scripts/gerar_marca.py conferir   falha se o que está gravado não é o que este programa gera
"""
import html
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DADOS = RAIZ / "plugin/skills/promoaudit/scripts/promoaudit/dados/quest.json"
FONTE = "Inter, 'Segoe UI', 'DejaVu Sans', system-ui, sans-serif"
CLARO = {"fundo": "#ffffff", "papel": "#f1f6fb", "linha": "#c9d6e3", "tinta": "#102238", "suave": "#4a5f75", "azul": "#0b5cad", "verde": "#146c3a", "ambar": "#8a5a00", "caixa": "#e6f1fb", "caixa_v": "#dff5e6", "caixa_a": "#fdf1dc", "brilho": "#dbeafe"}
ESCURO = {"fundo": "#0b1828", "papel": "#12263d", "linha": "#3a5470", "tinta": "#eaf2fa", "suave": "#b2c4d6", "azul": "#7dc4ff", "verde": "#7be0a0", "ambar": "#ffcf7a", "caixa": "#16324f", "caixa_v": "#12382a", "caixa_a": "#3b2c10", "brilho": "#16324f"}
LUPA = '<g fill="none" stroke-linecap="round" stroke-linejoin="round" transform="{t}"><circle cx="53" cy="53" r="30" stroke="{a}" stroke-width="8"/><path d="M75 75l28 28" stroke="{a}" stroke-width="10"/><path d="M37 53l11 11 22-25" stroke="{v}" stroke-width="7"/></g>'

# Traços numa grade de 64, com 3,2 de espessura. Cada um conta uma ideia da medalha.
ICONES = {
    "primeira_conferencia": '<circle cx="28" cy="28" r="14"/><path d="M39 39l13 13M22 28l5 5 8-10"/>',
    "guardiao_da_regularidade": '<path d="M32 8l20 8v14c0 13-8 21-20 26-12-5-20-13-20-26V16z"/><path d="M22 31l7 7 13-14"/>',
    "refutador": '<path d="M12 18h26a6 6 0 016 6v8a6 6 0 01-6 6H26l-9 9v-9h-5"/><path d="M50 26v14a6 6 0 01-6 6h-4M22 24l10 10M32 24L22 34"/>',
    "cacador_de_vies": '<path d="M10 52h44M14 52V36h8v16M28 52V18h8v34M42 52V36h8v16"/><path d="M32 6v6M26 9l6-3 6 3"/>',
    "cartografo_de_atracoes": '<circle cx="32" cy="32" r="22"/><circle cx="32" cy="10" r="3.4" fill="currentColor"/><circle cx="52" cy="40" r="3.4" fill="currentColor"/><path d="M32 32L32 14M32 32l17 7M22 46a18 18 0 01-7-20"/>',
    "sentinela_da_emissao": '<path d="M10 20h44v8a5 5 0 000 9v8H10v-8a5 5 0 000-9z"/><path d="M40 20v4M40 30v5M40 41v4M18 28h13M18 37h9"/>',
    "contrafactual": '<path d="M12 32h14c8 0 8-16 16-16h8M26 32c8 0 8 16 16 16h8"/><path d="M45 11l6 5-6 5M45 43l6 5-6 5"/>',
    "detector_de_maquiagem": '<path d="M12 14h18l22 22-18 18-22-22z"/><circle cx="21" cy="23" r="3.4"/><path d="M29 39l10-10"/>',
    "arquiteto_da_barreira": '<path d="M12 54V22M52 54V22M12 28h40M8 54h48"/><path d="M20 28l-6 8M30 28l-6 8M40 28l-6 8M50 28l-6 8"/><circle cx="32" cy="14" r="5"/>',
    "perito_documental": '<path d="M16 8h22l10 10v38H16z"/><path d="M38 8v10h10M23 28h18M23 36h18M23 44h10"/>',
    "construtor_de_metodos": '<path d="M12 46l20 10 20-10M12 34l20 10 20-10M32 10L12 21l20 11 20-11z"/>',
    "olho_de_aguia": '<path d="M6 32c8-13 17-18 26-18s18 5 26 18c-8 13-17 18-26 18S14 45 6 32z"/><circle cx="32" cy="32" r="8"/><path d="M32 6v4M14 11l3 4M50 11l-3 4"/>',
    "fig_01": '<path d="M12 16h40M12 26h16M36 26h16M12 36h40M12 46h24"/><circle cx="32" cy="26" r="2.4" fill="currentColor"/>',
    "fig_02": '<path d="M50 32a18 18 0 11-6-13"/><path d="M46 8v12H34"/><path d="M32 24v9l6 4"/>',
    "fig_03": '<path d="M8 50c10 0 12-32 24-32s14 32 24 32"/><path d="M22 50V34M42 50V34M8 50h48"/>',
    "fig_04": '<path d="M14 12v40M14 20h22M14 32h30M14 44h16"/><path d="M46 14l4 4-4 4M50 38l4 4-4 4"/>',
    "fig_05": '<rect x="10" y="22" width="12" height="22" rx="2"/><rect x="26" y="22" width="12" height="22" rx="2"/><rect x="42" y="22" width="12" height="22" rx="2"/><path d="M16 14v4M32 14v4M48 14v4M12 52h40"/>',
    "fig_06": '<path d="M26 10v16L12 50a4 4 0 004 6h32a4 4 0 004-6L38 26V10M22 10h20M19 40h26"/><circle cx="30" cy="48" r="1.8" fill="currentColor"/>',
    "fig_07": '<circle cx="16" cy="14" r="5"/><circle cx="16" cy="50" r="5"/><circle cx="48" cy="26" r="5"/><path d="M16 19v26M48 31c0 10-32 4-32 14"/>',
    "fig_08": '<path d="M10 14h44v36H10z"/><path d="M18 24l8 8-8 8M32 42h14"/>',
    "fig_09": '<rect x="8" y="24" width="24" height="16" rx="8"/><rect x="32" y="24" width="24" height="16" rx="8"/><path d="M24 32h16"/>',
    "fig_10": '<circle cx="22" cy="24" r="12"/><path d="M31 33l21 21M44 46l6-6M38 40l5-5"/>',
    "fig_11": '<rect x="8" y="24" width="14" height="16" rx="3"/><rect x="42" y="8" width="14" height="16" rx="3"/><rect x="42" y="40" width="14" height="16" rx="3"/><path d="M22 32h10M32 16v32M32 16h10M32 48h10"/>',
    "fig_12": '<path d="M32 8L56 52H8z"/><circle cx="32" cy="39" r="4" fill="currentColor"/><path d="M32 8v20M8 52l20-11M56 52L36 41"/>',
    "fig_13": '<circle cx="32" cy="32" r="22"/><path d="M26 22v20M38 22v20"/>',
    "fig_14": '<path d="M32 10v44M20 54h24M12 20h40"/><path d="M12 20L6 36h12zM52 20l-6 16h12z"/>',
    "fig_15": '<path d="M32 30c-4-8-14-10-16-4s6 10 16 4c10 6 18 2 16-4s-12-4-16 4z"/><path d="M32 30c-8 4-10 14-4 16s8-8 4-16c6 8 10 18 16 14s-6-14-16-14"/><path d="M34 44l4 12"/>',
}
NIVEL = {"nivel_1": '<path d="M14 12h15a4 4 0 013 2 4 4 0 013-2h15v36H35a4 4 0 00-3 2 4 4 0 00-3-2H14z"/><path d="M32 14v36"/>', "nivel_2": ICONES["primeira_conferencia"], "nivel_3": ICONES["fig_03"], "nivel_4": ICONES["fig_14"], "nivel_5": ICONES["construtor_de_metodos"]}
TOM = [("#1d4ed8", "#0c2a6b"), ("#0f766e", "#083a38"), ("#7c3aed", "#3b1a80"), ("#b45309", "#5a2906"), ("#be185d", "#5f0c2f"), ("#15803d", "#0a3f1e")]


def e(t):
    return html.escape(str(t), quote=True)


def medalha(x, i):
    a, b = TOM[i % 6]
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 220" role="img" aria-labelledby="t d"><title id="t">Medalha {e(x["nome"])}</title><desc id="d">{e(x["en"])}. {e(x["como"])}.</desc><defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{a}"/><stop offset="1" stop-color="{b}"/></linearGradient><linearGradient id="o" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fde68a"/><stop offset="1" stop-color="#b7791f"/></linearGradient></defs><path d="M62 128l-18 78 26-10 14 22 16-72zM138 128l18 78-26-10-14 22-16-72z" fill="{b}"/><path d="M100 8l78 45v90l-78 45-78-45V53z" fill="url(#o)"/><path d="M100 22l66 38v76l-66 38-66-38V60z" fill="url(#g)" stroke="#fff" stroke-opacity=".35" stroke-width="2"/><g transform="translate(100 98) scale(1.5) translate(-32 -32)" fill="none" stroke="#fff" color="#fff" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round">{ICONES[x["id"]]}</g></svg>\n'''


def figurinha(x, i):
    a, b = TOM[i % 6]
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200" role="img" aria-labelledby="t d"><title id="t">Figurinha {e(x["nome"])}</title><desc id="d">{e(x["en"])}</desc><rect x="10" y="12" width="180" height="180" rx="44" fill="#0b1828" fill-opacity=".18"/><rect x="8" y="6" width="184" height="184" rx="46" fill="#fff"/><rect x="18" y="16" width="164" height="164" rx="37" fill="{a}"/><path d="M18 126c40-22 84 26 164-14v31a37 37 0 01-37 37H55a37 37 0 01-37-37z" fill="{b}" fill-opacity=".55"/><g transform="translate(100 84) scale(1.35) translate(-32 -32)" fill="none" stroke="#fff" color="#fff" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round">{ICONES[x["id"]]}</g><text x="100" y="160" text-anchor="middle" font-family="{FONTE}" font-size="{11.5 if len(x["nome"]) > 23 else 13 if len(x["nome"]) > 20 else 15}" font-weight="700" fill="#fff">{e(x["nome"])}</text></svg>\n'''


def trofeu(x, i):
    c = [("#f0b27a", "#935116"), ("#d5dbe3", "#6b7785"), ("#fde68a", "#b7791f"), ("#a5f3fc", "#0e7490"), ("#f5d0fe", "#86198f")][i]
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 220" role="img" aria-labelledby="t d"><title id="t">{e(x["nome"])}</title><desc id="d">{e(x["en"])}. Conclua o nível {i + 1} da academia.</desc><defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{c[0]}"/><stop offset="1" stop-color="{c[1]}"/></linearGradient></defs><path d="M52 40H22c0 38 16 56 42 58M148 40h30c0 38-16 56-42 58" fill="none" stroke="{c[1]}" stroke-width="10" stroke-linecap="round"/><path d="M48 20h104v52c0 32-20 54-52 54S48 104 48 72z" fill="url(#g)"/><path d="M90 124h20l6 32H84z" fill="{c[1]}"/><rect x="62" y="156" width="76" height="16" rx="5" fill="url(#g)"/><rect x="50" y="172" width="100" height="30" rx="7" fill="#102238"/><text x="100" y="193" text-anchor="middle" font-family="{FONTE}" font-size="17" font-weight="700" fill="#fff">nível {i + 1}</text><g transform="translate(100 70) scale(1.12) translate(-32 -32)" fill="none" stroke="#102238" color="#102238" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round">{NIVEL[x["id"]]}</g></svg>\n'''


TX = {"pt": {"lema": "Descubra. Cruze. Verifique.", "sub": "Sorteios, cupons, descontos e preços", "pe": "Código aberto. Seus dados ficam com você.", "ref": "referência", "desc": "Descubra, cruze, verifique. Sorteios, cupons, descontos e preços."},
      "en": {"lema": "Discover. Cross-check. Verify.", "sub": "Prize draws, coupons, discounts and prices", "pe": "Open source. Your data stays with you.", "ref": "reference", "desc": "Discover, cross-check, verify. Prize draws, coupons, discounts and prices."}}


def banner(l, c):
    """Cinco bilhetes viram um número: é o que o programa faz, em uma figura."""
    x = TX[l]
    bil, y = ["04204|6", "00656|4", "05370|8", "01806|1", "00053|0"], 62
    ls, saida = [], []
    for i, b in enumerate(bil):
        a, d = b.split("|")
        yy = y + i * 56
        ls.append(f'<g transform="translate(1010 {yy})"><rect width="196" height="42" rx="9" fill="{c["papel"]}" stroke="{c["linha"]}" stroke-width="1.6"/><text x="18" y="28" font-size="15" fill="{c["suave"]}">{i + 1}º</text><text x="66" y="29" font-family="ui-monospace, \'DejaVu Sans Mono\', monospace" font-size="21" fill="{c["suave"]}">{a}<tspan fill="{c["azul"]}" font-weight="700">{d}</tspan></text></g><path d="M1210 {yy + 21}C1262 {yy + 21} 1262 {y + 133} 1306 {y + 133}" fill="none" stroke="{c["azul"]}" stroke-width="2" stroke-opacity=".55"/>')
        saida.append(d)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1600 420" role="img" aria-labelledby="t d"><title id="t">PromoAudit AI</title><desc id="d">{e(x["desc"])}</desc><rect width="1600" height="420" rx="22" fill="{c["fundo"]}"/><rect x="1" y="1" width="1598" height="418" rx="21" fill="none" stroke="{c["linha"]}" stroke-width="2"/><circle cx="1230" cy="200" r="330" fill="{c["brilho"]}" fill-opacity=".45"/>{LUPA.format(t="translate(64 72) scale(1.05)", a=c["azul"], v=c["verde"])}<g font-family="{FONTE}"><text x="200" y="150" font-size="76" font-weight="800" fill="{c["tinta"]}" letter-spacing="-1.5">PromoAudit AI</text><text x="72" y="248" font-size="42" font-weight="600" fill="{c["azul"]}">{e(x["lema"])}</text><text x="72" y="300" font-size="28" fill="{c["tinta"]}">{e(x["sub"])}</text><text x="72" y="362" font-size="21" fill="{c["suave"]}">{e(x["pe"])}</text>{"".join(ls)}<rect x="1308" y="{y + 88}" width="230" height="92" rx="14" fill="{c["caixa_v"]}" stroke="{c["verde"]}" stroke-width="2"/><text x="1423" y="{y + 118}" text-anchor="middle" font-size="16" fill="{c["suave"]}">{x["ref"]}</text><text x="1423" y="{y + 160}" text-anchor="middle" font-family="ui-monospace, 'DejaVu Sans Mono', monospace" font-size="38" font-weight="700" fill="{c["verde"]}">{"".join(saida)}</text></g></svg>\n'''


FLUXO = {"pt": ("Como uma auditoria acontece", "Fontes públicas, leitura, cálculo, refutação, relatório e, por último, a etapa em que a IA para e só a pessoa age. A refutação pode devolver à leitura. O nome da última caixa, com duas palavras, abre o OVO-11.",
                [("Fontes públicas", "SCPC, CAIXA,", "regulamento", "caixa"), ("Leitura", "IA ou pessoa", "declara a regra", "caixa"), ("Cálculo", "código exato,", "sem IA", "caixa_v"), ("Refutação", "aditamento, ata,", "erro próprio", "caixa_a"), ("Relatório", "fatos, lacunas,", "outro lado", "caixa"), ("Você decide", "ler, aprovar,", "enviar ou não", "caixa_v")], "achou erro na leitura? volta e refaz"),
         "en": ("How an audit works", "Public sources, reading, maths, refutation, report and, last, the step where the AI stops and only the person acts. Refutation may send you back to the reading. The name of the last box opens OVO-11 (answer in Portuguese: você decide).",
                [("Public sources", "SCPC, CAIXA,", "promotion rules", "caixa"), ("Reading", "AI or person", "states the rule", "caixa"), ("Maths", "exact code,", "no AI", "caixa_v"), ("Refutation", "amendments, records,", "own mistakes", "caixa_a"), ("Report", "facts, gaps,", "other side", "caixa"), ("You decide", "read, approve,", "send or not", "caixa_v")], "found a reading mistake? go back and redo")}


def fluxo(l, c):
    t, d, cx, volta = FLUXO[l]
    s, w, p = [], 176, 200
    for i, (a, b, f, cor) in enumerate(cx):
        x = 16 + i * p
        bd = c["verde"] if i == 5 else c["tinta"]
        s.append(f'<rect x="{x}" y="56" width="{w}" height="118" rx="13" fill="{c[cor]}" stroke="{bd}" stroke-width="{2.6 if i == 5 else 1.5}"/><text x="{x + w // 2}" y="100" font-size="19" font-weight="700">{e(a)}</text><text x="{x + w // 2}" y="128" font-size="14.5">{e(b)}</text><text x="{x + w // 2}" y="149" font-size="14.5">{e(f)}</text>')
        if i < 5:
            s.append(f'<path d="M{x + w + 2} 115h17m-6-5l6 5-6 5" fill="none" stroke="{c["tinta"]}" stroke-width="2"/>')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1208 270" role="img" aria-labelledby="t d"><title id="t">{e(t)}</title><desc id="d">{e(d)}</desc><rect width="1208" height="270" rx="16" fill="{c["fundo"]}"/><g font-family="{FONTE}" fill="{c["tinta"]}" text-anchor="middle">{"".join(s)}<path d="M704 176v40H304v-34m-6 8l6-8 6 8" fill="none" stroke="{c["ambar"]}" stroke-width="2" stroke-dasharray="6 5"/><text x="504" y="241" font-size="15" fill="{c["ambar"]}">{e(volta)}</text></g></svg>\n'''


def tudo():
    q = json.loads(DADOS.read_text(encoding="utf-8"))
    r = {}
    for l in ("pt", "en"):
        for nome, c in (("claro", CLARO), ("escuro", ESCURO)):
            r[f"banner-{l}-{nome}.svg"], r[f"fluxo-{l}-{nome}.svg"] = banner(l, c), fluxo(l, c)
    r["banner.svg"], r["fluxo.svg"] = r["banner-pt-escuro.svg"], r["fluxo-pt-claro.svg"]
    for f, grupo, pre in ((medalha, "medalhas", "medalha"), (figurinha, "figurinhas", "figurinha"), (trofeu, "trofeus", "trofeu")):
        for i, x in enumerate(q[grupo]):
            r[f"quest/{pre}-{x['id'].replace('fig_', '')}.svg"] = f(x, i)
    return r


def main(a):
    errado = []
    for n, t in tudo().items():
        p = RAIZ / "marca" / n
        if a == ["conferir"]:
            if not p.is_file() or p.read_text(encoding="utf-8") != t:
                errado.append(n)
        else:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(t, encoding="utf-8", newline="\n")
    print("\n".join(f"desatualizado: {n}" for n in errado) or f"{len(tudo())} arquivos")
    return 1 if errado else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
