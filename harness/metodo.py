"""Mede as capacidades de método em mundos sorteados, contra oráculos escritos à parte.

  python -m harness.metodo [--semente 7] [--n 1500]

Os mundos são inventados. O resultado diz se o programa cumpre o que promete neles; não estima acerto em casos reais.
"""
import argparse
import io
import json
import random
import sys
import tempfile
import time
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RAIZ), str(RAIZ / "plugin/skills/promoaudit/scripts")]

from harness import quest as hq  # noqa: E402
from promoaudit import metodo  # noqa: E402

T = 100  # números de 00 a 99


def regra(sentido, circular):
    b = {"unidade": "numero", "sentido": sentido, "circular": circular}
    return {"componentes": [{"nome": "parte", "digitos": [{"premio": 1, "posicao": 1}, {"premio": 2, "posicao": 1}], "faixa": [0, T - 1]}], "busca": b}


def procurar(ref, elegiveis, sentido, circular):
    """Oráculo: anda de um em um, como faria uma pessoa com a lista na mão."""
    passo, x = (1 if sentido == "superior" else -1), ref
    for _ in range(T):
        if x in elegiveis:
            return x
        x += passo
        if not 0 <= x < T:
            if not circular:
                return None
            x %= T
    return None


def responder(pedido, elegiveis):
    """Faz o papel da promotora: devolve só o agregado pedido."""
    p = pedido["pedir"]
    if p.startswith("maior"):
        return {"maior": f"{max(elegiveis):02d}"}
    if p.startswith("menor"):
        return {"menor": f"{min(elegiveis):02d}"}
    if ":" in p or "soma" in p:
        fs = [f.split(" a ") for f in p.split("faixas ")[1].split("; ")]
    else:
        fs = [p.rsplit(" de ", 1)[1].split(" a ")]
    return {"contagens": [{"de": a, "ate": b, "quantidade": sum(int(a) <= e <= int(b) for e in elegiveis)} for a, b in fs]}


def minima(r, n):
    certo = decididos = dados = lista = verdade_sim = sem_decisao = 0
    t = time.perf_counter()
    for _ in range(n):
        s, c = r.choice(("superior", "inferior")), r.random() < .5
        el = set(r.sample(range(T), r.choice((2, 5, 20, 60))))
        ref = r.randrange(T)
        pub = procurar(ref, el, s, c) if r.random() < .5 else r.choice(sorted(el))
        if pub is None or pub == ref:
            continue
        g, b = regra(s, c), [f"{ref // 10:06d}", f"{ref % 10:06d}"]
        m = metodo.evidencia_minima(g, b, f"{pub:02d}")
        decl = next((h for h in m["hipoteses"] if h.get("declarada")), None)
        verdade = procurar(ref, el, s, c) == pub
        verdade_sim += verdade
        if decl is None:  # a regra nem alcança o divulgado
            certo, decididos = certo + (not verdade), decididos + 1
            continue
        sab = {}
        for q in m["minimo_decisivo"]:
            z = responder(q, el)
            sab.setdefault("contagens", []).extend(z.pop("contagens", []))
            sab.update(z)
            dados += 1
        d = next(h for h in metodo.evidencia_minima(g, b, f"{pub:02d}", {k: v for k, v in sab.items() if v})["hipoteses"] if h.get("declarada"))
        lista += len(el)
        if d["estado"] == "em aberto":
            sem_decisao += 1
        else:
            decididos += 1
            certo += (d["estado"] == "condição satisfeita") == verdade
    return {"casos": decididos + sem_decisao, "acertos_contra_a_lista_inteira": certo, "sem_decisao": sem_decisao, "casos_em_que_a_regra_leva_ao_divulgado": verdade_sim, "agregados_pedidos": dados, "numeros_que_a_lista_inteira_teria": lista, "ms_por_caso": round(1000 * (time.perf_counter() - t) / max(1, n), 2)}


VOC = "loja cliente data prêmio cupom regulamento sorteio empresa resultado número site item prazo compra final valor região página nota jornal consulta pedido lista loteria extração entrega aviso agosto maio texto pergunta resposta grupo cidade parte acordo dia mês ano tarde manhã".split()


def fontes(r, n):
    vp = fp = fn = vn = pag = grp = real = 0
    for _ in range(n):
        fs, dono = [], []
        for o in range(r.randint(1, 4)):
            base = [r.choice(VOC) for _ in range(80)]
            for k in range(r.randint(1, 4)):
                t = list(base)
                if k:  # cópia: troca palavras, corta e põe moldura
                    for i in range(len(t)):
                        if r.random() < r.choice((0, .02, .05)):
                            t[i] = r.choice(VOC)
                    t = [r.choice(VOC) for _ in range(r.randint(0, 25))] + t[r.randint(0, 20):]
                fs.append({"nome": f"f{len(fs)}", "url": f"https://site{len(fs)}.com.br/a", "texto": " ".join(t)})
                dono.append(o)
        if len(fs) < 2:
            continue
        d = metodo.independencia(fs)
        em = {x: i for i, g in enumerate(d["detalhe"]) for x in g["fontes"]}
        for i in range(len(fs)):
            for j in range(i):
                a, b = dono[i] == dono[j], em[f"f{i}"] == em[f"f{j}"]
                vp, fp, fn, vn = vp + (a and b), fp + (b and not a), fn + (a and not b), vn + (not a and not b)
        pag, grp, real = pag + len(fs), grp + d["grupos"], real + len(set(dono))
    return {"pares_da_mesma_origem_achados": vp, "perdidos": fn, "juntados_por_engano": fp, "separados_certos": vn, "paginas": pag, "grupos_contados": grp, "origens_verdadeiras": real}


def reescritas(r, n):
    """Onde o método falha: texto reescrito com outras palavras. Mede para o limite ficar escrito."""
    s = {}
    for taxa in (.1, .2, .35):
        k = 0
        for _ in range(n):
            a = [r.choice(VOC) for _ in range(80)]
            b = [r.choice(VOC) if r.random() < taxa else x for x in a]
            k += metodo.independencia([{"nome": "a", "texto": " ".join(a)}, {"nome": "b", "texto": " ".join(b)}])["grupos"] == 1
        s[f"{taxa:.0%} das palavras trocadas"] = round(k / n, 3)
    return s


def enganos(r, n):
    achou = acaso = 0
    g = {"componentes": [{"nome": "parte", "digitos": [{"premio": p, "posicao": 1} for p in range(1, 6)], "faixa": [0, 99999]}], "busca": None}
    prev = 0
    for _ in range(n):
        bs = [f"{r.randrange(10 ** 5):06d}" for _ in range(5)]
        i = r.randrange(5)
        d = r.choice([x for x in "0123456789" if x != bs[i][-1]])
        lido = bs[:i] + [bs[i][:-1] + d] + bs[i + 1:]
        pub = "".join(b[-1] for b in bs)
        achou += bool(metodo.defesa(g, lido, pub)["engano_de_transcricao_que_explicaria"])
        x = metodo.defesa(g, bs, f"{r.randrange(10 ** 5):05d}")
        acaso += bool(x["engano_de_transcricao_que_explicaria"])
        prev += x["chance_de_um_engano_servir_por_acaso"]
    return {"casos": n, "engano_plantado_encontrado": achou, "numero_ao_acaso_explicado_por_engano": acaso, "esperado_ao_acaso": round(prev, 2)}


def cega(r, n):
    """Planta (ou não) a resposta em lugares variados de um pacote e confere o aviso."""
    achou = falso = plantados = 0
    for k in range(n):
        seg = f"{r.randrange(10 ** 7):07d}"
        seg = seg[:2] + "." + seg[2:]
        with tempfile.TemporaryDirectory() as t:
            t, planta = Path(t), k % 2 == 0
            forma = r.choice((seg, seg.replace(".", ""), seg.replace(".", " "), "&#%d;" % ord(seg[0]) + seg[1:], seg[:4] + "\u200b" + seg[4:]))
            txt = f"Regulamento {k}. Confira o item 3. " + (f"Total {forma} aqui." if planta else "")
            b = io.BytesIO()
            with zipfile.ZipFile(b, "w") as z:
                z.writestr("interno/leia.md", txt)
            onde = r.randrange(3)
            (t / "caso").mkdir()
            if onde == 0:
                (t / "caso/regra.txt").write_text(txt, encoding="utf-8")
            elif onde == 1:
                (t / "caso/dados.zip").write_bytes(b.getvalue())
            else:
                (t / "caso" / (f"nota_{seg}.txt" if planta else "nota.txt")).write_text("vazio", encoding="utf-8")
            (t / "termos.txt").write_text(seg + "\n", encoding="utf-8")
            v = hq.cego(t / "caso", t / "termos.txt")
            assert seg not in " ".join(v) or onde == 2
            plantados += planta
            achou += bool(v) and planta
            falso += bool(v) and not planta
    return {"pacotes": n, "com_resposta_plantada": plantados, "achados": achou, "alarmes_falsos": falso}


def medir(semente=7, n=1500):
    r = lambda k: random.Random(f"{semente}-{k}")
    return {"semente": semente, "limite": "mundos inventados; não estima desempenho em casos reais", "evidencia_minima": minima(r("m"), n), "independencia_das_fontes": fontes(r("f"), max(20, n // 5)), "copia_reescrita_reconhecida": reescritas(r("p"), max(20, n // 5)), "engano_de_transcricao": enganos(r("e"), max(20, n // 5)), "pacote_cego": cega(r("c"), max(20, n // 5))}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--semente", type=int, default=7)
    p.add_argument("--n", type=int, default=1500)
    a = p.parse_args()
    print(json.dumps(medir(a.semente, a.n), ensure_ascii=False, indent=2))
