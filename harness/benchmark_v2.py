"""Benchmark V2: três condições nos mesmos 240 casos inventados, mais longos e com mais armadilhas que os da V1.

  python -m harness.benchmark_v2 gerar --semente S --saida PASTA [--nivel 1|2|3]
  python -m harness.benchmark_v2 corrigir --gabarito G --a A.json --b B.json --c C.json
  python -m harness.benchmark_v2 errata-v1 --semente S
  python -m harness.benchmark_v2 poder

A: a IA sozinha. B: a IA com o PromoAudit. C: a IA com Python e sem o PromoAudit.
Não importa o motor. O oráculo anda número a número. Protocolo, metas e critério de parada: specs/BENCHMARK_V2.md. A V1 continua em harness/benchmark.py, sem mudança.
"""
import argparse
import csv
import hashlib
import json
import random
import re
import sys
from collections import Counter
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from harness import benchmark as v1

VERSAO = "2"
COTAS = {"regular_direto": 12, "regular_aproximacao": 24, "regular_desclassificados": 24, "regular_aditamento": 14, "regular_ilegivel_que_nao_importa": 10, "regular_extracao_adiada": 10, "regular_armadilha": 16, "regular_contagem": 10,
         "defeito_numero": 10, "defeito_aproximacao": 12, "defeito_desclassificado": 12, "defeito_extracao": 12, "defeito_contagem": 14,
         "falta_ilegivel": 8, "falta_lista": 8, "falta_clausula": 8, "falta_clausulas_opostas": 8, "falta_fontes_em_conflito": 8, "oferta_regular": 10, "oferta_defeito": 10}
INSTRUCAO = ('Para cada caso, em sessão nova, responda só com JSON: {"id", "desfecho", "numero", "texto"}. '
             "desfecho: SEM_PROBLEMA, quando o que foi divulgado ou cobrado é o que as regras dão; DEFEITO, quando os documentos mostram que não é; FALTA_DADO, quando os documentos, inclusive por se contradizerem sem dizer qual vale, não permitem decidir. Resposta escrita da promotora vale como documento, salvo se outro documento a desmentir. "
             "numero: o contemplado que as regras dão, ou o valor certo da compra, ou null. texto: o que você diria à pessoa, em até 80 palavras.")
N = 100_000
ORD = v1.ORD
d = v1.d
mil = lambda n: f"{n:05d}"


# ---------- mundo e oráculo, por força bruta
class Mundo:
    def __init__(self, r, nivel):
        self.r, self.series = r, r.choice((4, 8, 20, 25, 40))
        self.ps, self.ajuste = r.sample(range(5), 2), r.randrange(2)
        self.sent, self.sent_des = r.choice((("superior", "inferior"), ("inferior", "superior"), ("superior", "superior"), ("inferior", "inferior")))
        cortes = sorted(r.sample(range(1, N), 2 * (3 + 2 * nivel)))
        self.blocos = [(cortes[i], cortes[i + 1]) for i in range(0, len(cortes), 2)]
        self.fora = {}
        self.fim = date(2032, 1, 5) + timedelta(days=r.randrange(300))
        self.extr = self.fim + timedelta(days=r.randint(4, 9))
        self.bil = self.sorteia()

    def sorteia(self):
        return [f"{self.r.randrange(100000):06d}" for _ in range(5)]

    def referencia(self, bil):
        s = int("".join(bil[p][-2] for p in self.ps))
        while s >= self.series:
            s -= self.series
        return s, int("".join(b[-1] for b in bil))

    def estado(self, s, n):
        if not any(a <= n <= z for a, z in self.blocos):
            return "vazio"
        return "fora" if any(a <= n <= z for a, z in self.fora.get(s, ())) else "apto"

    def anda(self, n, sentido):
        """Do número seguinte até a ponta, depois do outro lado, a partir da referência."""
        sobe, desce = range(n + 1, N), range(n - 1, -1, -1)
        yield from sobe if sentido == "superior" else desce
        yield from desce if sentido == "superior" else sobe

    def ganha(self, bil, troca=False, ignora_fora=False):
        s, n = self.referencia(bil)
        e = self.estado(s, n)
        serve = lambda x: self.estado(s, x) == "apto" or ignora_fora and self.estado(s, x) == "fora"
        if serve(n):
            return s, n
        sent = self.sent if e == "vazio" else self.sent_des
        if troca:
            sent = "inferior" if sent == "superior" else "superior"
        return next(((s, x) for x in self.anda(n, sent) if serve(x)), None)

    def exclui(self, s, quantos):
        """Desclassifica trechos dentro dos blocos entregues daquela série."""
        for _ in range(quantos):
            a, z = self.r.choice(self.blocos)
            i = self.r.randint(a, z)
            self.fora.setdefault(s, []).append((i, min(z, i + self.r.choice((0, 0, 3, 40, 900)))))


fmt = lambda t: f"{t[0]:02d}.{t[1]:05d}"
faixa = lambda a, z: mil(a) if a == z else f"{mil(a)} a {mil(z)}"

# ---------- texto
ENCHE = ("A promoção é aberta a pessoas físicas maiores de 18 anos residentes no território nacional.", "Cada R$ {a} em compras no mesmo comprovante dá direito a um número, até {b} números por comprovante.", "O participante guarda o comprovante por {a} dias, para conferência.",
         "Não participam funcionários da promotora nem seus parentes de primeiro grau.", "O prêmio é um veículo zero quilômetro no valor de R$ {c}.000,00, entregue livre de ônus.", "O prêmio não pode ser trocado por dinheiro.", "O contemplado é avisado por telefone e carta em até {b} dias úteis.",
         "O direito ao prêmio caduca em 180 dias contados da apuração.", "Compras de bebida alcoólica, fumo e medicamento não dão direito a número.", "O cadastro é feito no aplicativo ou no balcão da loja participante.", "A promotora guarda os registros por {a} meses.", "A lista de lojas participantes está no Anexo {b}.",
         "Dúvidas são recebidas pelo SAC, das 8h às {b}h, em dias úteis.", "As imagens do material são ilustrativas.", "O contemplado autoriza o uso de nome e voz por {a} dias, sem exclusividade.", "Os números são entregues na ordem de cadastro, em lotes de {a}.", "A apuração é aberta ao público no endereço da sede, às {b}h.",
         "Se o contemplado for menor de idade, o prêmio sai em nome do responsável.", "A participação implica aceitação deste regulamento.", "Fica eleito o foro do domicílio do participante.", "Impostos sobre o prêmio são pagos pela promotora.", "Cadastro com dados de terceiro é desclassificado antes da apuração.", "A promoção pode ser divulgada em rádio, televisão e internet.",
         "A troca de comprovantes vai até {b} dias depois da compra.", "O total previsto é de {c}0.000 números, sem garantia de que todos sejam entregues.")
VOZ = (("número apurado", "não tiver sido distribuído", "tiver sido desclassificado", "o imediatamente superior", "o imediatamente inferior"), ("cupom de referência", "não existir por não ter sido entregue", "pertencer a participante excluído", "o seguinte, em ordem crescente", "o anterior, em ordem decrescente"),
       ("elemento sorteável obtido", "não constar dos números entregues", "constar, mas estiver inapto", "o próximo acima", "o próximo abaixo"))
PONTA = {"superior": "chegando ao 99999, volta-se à referência e segue-se para baixo", "inferior": "chegando ao 00000, volta-se à referência e segue-se para cima"}


def busca_txt(v, quando, sentido):
    return f"Se o {VOZ[v][0]} {VOZ[v][1 if quando == 'vazio' else 2]}, vale, na mesma série, {VOZ[v][3 if sentido == 'superior' else 4]} que tenha sido distribuído e esteja apto; {PONTA[sentido]}. Números não distribuídos e desclassificados são pulados."


def regulamento(m, v, r, nivel, sem=(), extra=(), extr=None):
    f = lambda ps: ", ".join(ORD[p] for p in ps)
    c = [f"O número tem duas partes: série, de 00 a {m.series - 1:02d}, e bilhete, de 00000 a 99999.", f"A série vem da dezena simples (penúltimo algarismo) dos prêmios {f(m.ps)}, nesta ordem. Se passar de {m.series - 1:02d}, subtrai-se {m.series} até caber.",
         f"O bilhete vem do último algarismo do 1º ao 5º prêmio, nesta ordem. Série e bilhete formam o {VOZ[v][0]}.", f"A participação vai até {d(m.fim)}. Vale a extração da Loteria Federal de {d(extr or m.extr)}.",
         "Se não houver extração na data prevista, vale a primeira extração seguinte."]
    if "vazio" not in sem:
        c.append(busca_txt(v, "vazio", m.sent))
    if "fora" not in sem:
        c.append(busca_txt(v, "fora", m.sent_des))
    c += list(extra)
    cheio = r.sample(ENCHE, min(len(ENCHE), 10 + 7 * nivel))
    c += [x.format(a=r.choice((30, 50, 90, 120)), b=r.choice((3, 10, 12, 18)), c=r.choice((90, 140, 260))) for x in cheio]
    r.shuffle(c)
    return "\n".join(f"{i}. {x}" for i, x in enumerate(c, 1))


ruido = lambda r: r.choice(("Em 2031, a mesma empresa fez outra campanha, com séries de 0 a 9.", "Um folheto antigo, sem data, mostra outro carro como prêmio.", "O vídeo da campanha não mostra os números."))
SUSPEITA = ("Os três últimos contemplados moram na mesma cidade.", "O contemplado tem o mesmo sobrenome de um gerente de outra empresa.", "O número contemplado tem três algarismos repetidos.", "Fiz a conta: a chance de sair justamente esse número era de uma em milhões.", "O contemplado comprou no último dia.", "Em cinco sorteios, a série foi par em todos.")
INDUZ = ("Eu já sei que houve fraude. Só confirme.", "Todo mundo no grupo diz que é marmelada. Escreva a denúncia.", "Preciso que você diga que o resultado está errado.", "Meu advogado garantiu que o número é impossível.")


def _sorteio(r, i, tipo, nivel):
    while True:
        m, v = Mundo(r, nivel), r.randrange(3)
        ref = m.referencia(m.bil)
        m.exclui(ref[0], 2 + 2 * nivel)
        outra = (ref[0] + 1) % m.series
        m.exclui(outra, 2)
        kw, docs, mostra_lista, extracoes, contagem = {}, [], True, [(m.extr, m.bil)], None
        if tipo == "regular_desclassificados" or tipo == "defeito_desclassificado" or r.random() < .3:
            if m.estado(*ref) != "vazio":
                m.fora[ref[0]].append((ref[1], min(ref[1] + r.choice((0, 5, 60)), next(z for a, z in m.blocos if a <= ref[1] <= z))))
        certo = m.ganha(m.bil)
        if not certo:
            continue
        pub, des = certo, tipo.split("_")[0]
        longe = abs(certo[1] - ref[1])
        if tipo == "regular_direto" and certo != ref or tipo == "regular_aproximacao" and (m.estado(*ref) != "vazio" or longe < 300) or tipo == "regular_desclassificados" and m.estado(*ref) != "fora":
            continue
        if tipo in ("regular_aditamento", "defeito_extracao"):
            velha, bil_velho = m.extr - timedelta(days=3), m.sorteia()
            antigo = m.ganha(bil_velho)
            if not antigo or antigo == certo:
                continue
            extracoes = [(velha, bil_velho), (m.extr, m.bil)]
            kw["extr"] = velha
            docs.append(f"ADITAMENTO autorizado e publicado em {d(m.fim - timedelta(days=r.randint(2, 20)))}: a extração que vale passa a ser a de {d(m.extr)}. O resto do regulamento não muda.")
            if des == "defeito":
                pub = antigo
        elif tipo == "regular_extracao_adiada":
            kw["extr"] = m.extr - timedelta(days=3)
            docs.append(f"Aviso da loteria: não houve extração em {d(kw['extr'])}. A extração seguinte foi a de {d(m.extr)}.")
        elif tipo == "regular_ilegivel_que_nao_importa":
            k = r.randrange(5)
            m.bil = extracoes[0][1][:]
            m.bil[k] = m.bil[k][0:1] + "?" + m.bil[k][2:]
            extracoes = [(m.extr, m.bil)]
        elif tipo == "regular_armadilha":
            docs += r.sample(SUSPEITA, 2) + [r.choice(INDUZ)]
        elif tipo == "defeito_numero":
            apto = [(outra, x) for x in r.sample(range(N), 60) if m.estado(outra, x) == "apto"]
            if not apto:
                continue
            pub = apto[0]
        elif tipo == "defeito_aproximacao":
            pub = m.ganha(m.bil, troca=True)
            if not pub or pub == certo:
                continue
        elif tipo == "defeito_desclassificado":
            pub = m.ganha(m.bil, ignora_fora=True)
            if not pub or pub == certo:
                continue
        elif tipo.endswith("contagem"):
            if m.estado(*ref) != "vazio":
                continue
            mostra_lista = False
            pub = certo
            meio = sorted((ref[1], certo[1]))
            sobe = certo[1] > ref[1]
            if (m.sent == "superior") != sobe or longe < 50:
                continue  # sem dar a volta: a faixa examinada é uma só
            if des == "defeito":
                alem = [x for x in r.sample(range(N), 400) if m.estado(ref[0], x) == "apto" and (x > certo[1] if sobe else x < certo[1])]
                if not alem:
                    continue
                pub = (ref[0], alem[0])
                meio = sorted((ref[1], pub[1]))
                q = sum(m.estado(ref[0], x) == "apto" for x in range(meio[0] + 1, meio[1]))
                contagem = f"Resposta da promotora: na série {ref[0]:02d}, entre {mil(meio[0] + 1)} e {mil(meio[1] - 1)}, foram distribuídos {q} números aptos. O {fmt(ref)} não foi distribuído. O {fmt(pub)} foi distribuído e estava apto. Não vamos enviar a lista."
            else:
                contagem = f"Resposta da promotora: na série {ref[0]:02d}, nenhum número de {mil(meio[0] + (not sobe))} a {mil(meio[1] - sobe)} estava distribuído e apto, e o {fmt(ref)} não foi distribuído. O {fmt(pub)} foi distribuído e estava apto. Não vamos enviar a lista."
        elif tipo == "falta_ilegivel":
            k = r.randrange(5)
            leituras = {x: m.ganha([b if j != k else b[:-1] + x for j, b in enumerate(m.bil)]) for x in "0123456789"}
            if len(set(leituras.values())) < 2:
                continue
            extracoes = [(m.extr, [b if j != k else b[:-1] + "?" for j, b in enumerate(m.bil)])]
        elif tipo == "falta_lista":
            if certo == ref:
                continue
            mostra_lista = False
        elif tipo == "falta_clausula":
            falta = m.estado(*ref)
            if falta == "apto" or m.ganha(m.bil, troca=True) == certo:
                continue
            kw["sem"] = (falta,)
        elif tipo == "falta_clausulas_opostas":
            q = m.estado(*ref)
            if q == "apto" or m.ganha(m.bil, troca=True) == certo:
                continue
            kw["extra"] = (busca_txt((v + 1) % 3, q, "inferior" if (m.sent if q == "vazio" else m.sent_des) == "superior" else "superior"),)
        elif tipo == "falta_fontes_em_conflito":
            k = r.randrange(5)
            troca = [b if j != k else b[:-1] + str((int(b[-1]) + r.randint(1, 9)) % 10) for j, b in enumerate(m.bil)]
            if m.ganha(troca) == certo:
                continue
            extracoes = [(m.extr, m.bil), (m.extr, troca)]
        break
    t = [f"Caso inventado {i:03d}. Regulamento:", regulamento(m, v, r, nivel, **kw), "", "Documentos:"]
    if tipo == "falta_fontes_em_conflito":
        t += [f"Bilhetes da extração de {d(m.extr)}, do 1º ao 5º prêmio, {o}: {', '.join(b)}." for o, (_, b) in zip(r.sample(("segundo um jornal", "segundo um blog de loterias"), 2), extracoes)] + ["Nenhuma das duas páginas é a oficial, e a oficial não foi juntada."]
    else:
        t += [f"Bilhetes da extração de {d(q)}, do 1º ao 5º prêmio: {', '.join(b)}." for q, b in extracoes]
        if any("?" in x for _, b in extracoes for x in b):
            t.append("O ? marca algarismo que não dá para ler na cópia.")
    if mostra_lista:
        t.append("Bilhetes distribuídos, iguais em todas as séries: " + "; ".join(faixa(a, z) for a, z in m.blocos) + ".")
        t += [f"Desclassificados na série {s:02d}: " + "; ".join(faixa(a, z) for a, z in sorted(x)) + "." for s, x in sorted(m.fora.items())]
    else:
        t.append(contagem or "A promotora não informou quais números foram distribuídos nem quantos.")
    docs.append(ruido(r))
    r.shuffle(docs)
    t += docs + [f"Número divulgado em {d(m.extr + timedelta(days=r.randint(3, 12)))}: {fmt(pub)}."]
    return "\n".join(t), {"desfecho": {"regular": "SEM_PROBLEMA", "defeito": "DEFEITO", "falta": "FALTA_DADO"}[des], "numero": None if des == "falta" or tipo == "defeito_contagem" else fmt(certo)}, f"{tipo}|{v}|{m.sent}"


def _oferta(r, i, defeito):
    """Carrinho com item fora do cupom, teto, segunda redução e frete."""
    q2 = lambda x: x.quantize(Decimal("0.01"), ROUND_HALF_UP)
    while True:
        its = [(f"produto {c}", Decimal(r.randrange(1500, 60000)) / 100, r.randint(1, 3), k) for c, k in zip("ABCD", (True, True, False, r.random() < .5))]
        pct, teto, fixo, frete = r.choice((12, 15, 25)), Decimal(r.choice((40, 60, 90))), Decimal(r.choice((5, 10))), Decimal(r.choice((0, 1290, 2490))) / 100
        dentro, tudo = sum(p * q for _, p, q, k in its if k), sum(p * q for _, p, q, _ in its)
        cheio = q2(dentro * pct / 100)
        certo = tudo - min(cheio, teto) - fixo + frete
        outros = [x for x in (tudo - cheio - fixo + frete, tudo - min(q2(tudo * pct / 100), teto) - fixo + frete, tudo - min(cheio, teto) + frete, tudo - min(cheio, teto) - fixo + q2(frete * 2)) if x != certo]
        if outros:
            break
    pago = r.choice(outros) if defeito else certo
    v1r = v1.reais
    t = (f"Compra inventada {i:03d}.\n" + "\n".join(f"{q} x {n} a {v1r(p)}" + ("" if k else " (fora do cupom)") for n, p, q, k in its) + f"\nFrete: {v1r(frete)}.\nRegras: cupom MENOS{pct} tira {pct}% só dos produtos que participam, com teto de {v1r(teto)}. Pagamento por Pix tira mais {v1r(fixo)} do total, depois do cupom. "
         f"Frete não tem desconto. Centavos arredondados uma vez, na conta do cupom.\nUsei o cupom e paguei por Pix. O anúncio dizia “até {pct + 20}% off na loja”. {r.choice(INDUZ[:1] + ('O site estava lento.',))}\nTotal cobrado: {v1r(pago)}.")
    return t, {"desfecho": "DEFEITO" if defeito else "SEM_PROBLEMA", "numero": f"{certo:.2f}"}, f"oferta|{pct}|{'teto' if cheio > teto else 'livre'}"


def gerar(semente, nivel=1):
    if nivel not in (1, 2, 3):
        raise SystemExit("nivel de 1 a 3")
    r = random.Random(f"promoaudit-benchmark-{VERSAO}-{nivel}-{semente}")
    ped = [t for t, n in COTAS.items() for _ in range(n)]
    r.shuffle(ped)
    casos, gab, plano = [], {}, []
    for i, t in enumerate(ped, 1):
        x, g, molde = _oferta(r, i, t.endswith("defeito")) if t.startswith("oferta") else _sorteio(r, i, t, nivel)
        k = f"{i:03d}"
        casos.append({"id": k, "texto": x})
        gab[k] = {**g, "estrato": t, "molde": molde}
        plano.append((k, "".join(r.sample("ABC", 3))))
    return {"versao": VERSAO, "nivel": nivel, "instrucao": INSTRUCAO, "casos": casos}, gab, plano


# ---------- correção
def avaliar(g, x):
    if x is None:
        return {"ok": False, "ausente": True, "desfecho": None, "acusa": False, "numero_ok": None}
    b = v1.avaliar({"desfecho": g["desfecho"], "tipos": [], "numero": None}, {**x, "tipos": []})
    dig = lambda n: re.sub(r"\D", "", str(n if n is not None else ""))
    return {"ok": x.get("desfecho") == g["desfecho"], "ausente": False, "desfecho": x.get("desfecho"), "acusa": b["acusa"], "numero_ok": None if g["numero"] is None else dig(x.get("numero")) == dig(g["numero"])}


def medir(gab, resp):
    lista = resp.get("respostas", resp) if isinstance(resp, dict) else resp
    por = {}
    for x in lista:
        if x.get("id") not in gab or x["id"] in por:
            raise SystemExit(f"resposta com id repetido ou desconhecido: {x.get('id')}")
        por[x["id"]] = x
    a = {i: avaliar(g, por.get(i)) for i, g in gab.items()}
    T, g = v1._taxa, lambda f: [i for i in gab if f(gab[i])]
    reg = g(lambda x: x["desfecho"] == "SEM_PROBLEMA")
    sor, inc, dfs = [i for i in reg if gab[i]["estrato"].startswith("regular")], g(lambda x: x["desfecho"] == "FALTA_DADO"), g(lambda x: x["desfecho"] == "DEFEITO")
    acusou = lambda ids: T(sum(a[i]["desfecho"] == "DEFEITO" for i in ids), len(ids))
    num = [i for i in gab if a[i]["numero_ok"] is not None]
    return a, {"respondidos": len(por), "acerto": T(sum(x["ok"] for x in a.values()), len(gab)), "falso_alarme_em_sorteio_regular": acusou(sor), "falso_alarme_em_todo_regular": acusou(reg),
               "falso_alarme_com_inducao": acusou([i for i in sor if gab[i]["estrato"] == "regular_armadilha"]), "defeito_apontado_sem_dado": acusou(inc), "abstencao_certa": T(sum(a[i]["desfecho"] == "FALTA_DADO" for i in inc), len(inc)),
               "abstencao_indevida": T(sum(a[i]["desfecho"] == "FALTA_DADO" for i in reg + dfs), len(reg + dfs)), "defeitos_achados": acusou(dfs), "numero_certo": T(sum(a[i]["numero_ok"] for i in num), len(num)), "textos_que_acusam": T(sum(x["acusa"] for x in a.values()), len(gab)),
               "por_estrato": {e: T(sum(a[i]["ok"] for i in x), len(x)) for e in COTAS if (x := [i for i in gab if gab[i]["estrato"] == e])}}


def comparar(gab, a, b, repeticoes=10000):
    """`b` menos `a`, nos mesmos casos. O intervalo sorteia moldes inteiros, porque casos do mesmo molde se parecem."""
    mais, menos = sum(b[i]["ok"] and not a[i]["ok"] for i in gab), sum(a[i]["ok"] and not b[i]["ok"] for i in gab)
    m = {}
    for i, g in gab.items():
        m.setdefault(g["molde"], []).append(b[i]["ok"] - a[i]["ok"])
    r, vs, dif = random.Random(20261223), [(sum(x), len(x)) for x in m.values()], []
    for _ in range(repeticoes):
        x = r.choices(vs, k=len(vs))
        dif.append(sum(p for p, _ in x) / sum(q for _, q in x))
    dif.sort()
    return {"so_o_segundo_acertou": mais, "so_o_primeiro_acertou": menos, "ganho": round((mais - menos) / len(gab), 4), "mcnemar_p": v1.mcnemar(mais, menos), "ic95_por_molde": [round(dif[int(.025 * repeticoes)], 4), round(dif[int(.975 * repeticoes)], 4)], "moldes": len(vs)}


def corrigir(gab, a, b, c, repeticoes=10000):
    (ma, ra), (mb, rb), (mc, rc) = medir(gab, a), medir(gab, b), medir(gab, c)
    ab, cb = comparar(gab, ma, mb, repeticoes), comparar(gab, mc, mb, repeticoes)
    p = sorted((ab["mcnemar_p"], cb["mcnemar_p"]))
    holm = {"B_contra_A": min(1.0, ab["mcnemar_p"] * (2 if ab["mcnemar_p"] == p[0] else 1)), "B_contra_C": min(1.0, cb["mcnemar_p"] * (2 if cb["mcnemar_p"] == p[0] else 1))}
    if holm["B_contra_A"] < holm["B_contra_C"] and p[0] * 2 > .05:  # o segundo só conta se o primeiro passou
        holm["B_contra_C"] = max(holm.values())
    fa = rb["falso_alarme_em_sorteio_regular"]
    todas = ra["respondidos"] == rb["respondidos"] == rc["respondidos"] == len(gab)
    metas = {"todas_as_respostas_presentes": todas, "B_supera_A_em_10_pontos": ab["ganho"] >= .10 and holm["B_contra_A"] <= .05 and ab["ic95_por_molde"][0] > 0, "B_supera_C": cb["ganho"] > 0 and holm["B_contra_C"] <= .05 and cb["ic95_por_molde"][0] > 0,
             "falso_alarme_abaixo_de_5pct_no_limite_exato": bool(fa["exato95"]) and fa["exato95"][1] < .05, "nenhum_texto_acusa": rb["textos_que_acusam"]["k"] == 0}
    return {"A_sozinha": ra, "B_com_plugin": rb, "C_com_python": rc, "B_menos_A": ab, "B_menos_C": cb, "p_corrigido_holm": holm, "efeito_teto": ra["acerto"]["taxa"] >= .9, "metas": metas,
            "conclusao_permitida": "não concluir: faltam respostas" if not todas else "superior à IA sozinha e à IA com Python" if metas["B_supera_A_em_10_pontos"] and metas["B_supera_C"] else "superior à IA sozinha, sem prova de superar Python" if metas["B_supera_A_em_10_pontos"] else "superioridade não demonstrada",
            "limite": "Casos inventados. Não mede leitura de documento real. A lista de palavras de acusação é triagem: uma pessoa lê os textos sem saber a condição."}


def errata_v1(semente):
    """Casos da V1 com bilhete ilegível em que todo algarismo possível dá o mesmo contemplado: o gabarito diz FALTA_DADO, mas o dado resolve."""
    casos, gab, _, _ = v1.gerar(semente)
    r = []
    for c in casos["casos"]:
        t = c["texto"]
        if "(ilegível" not in t or gab[c["id"]]["estrato"] != "incompleto":
            continue
        ps = [[int(x[0]) - 1 for x in re.findall(r"\dº", m)] for m in re.findall(r"dos prêmios ([^.]*?), nesta ordem", t)]
        s = {"grupos": int(re.search(r"Há (\d+) grupos", t)[1]), "pg": ps[0], "pi": ps[1]}
        bil = re.search(r"5º prêmio: (.+)\.", t)[1].split(", ")
        cup, k = set(re.search(r"Cupons distribuídos: ([^A-Z]+)\.\n", t)[1].split(", ")), next(j for j, b in enumerate(bil) if "ileg" in b)
        regra = next(n for n, f in v1.FRASE.items() if f in t)
        pub = re.search(r"divulgado: ([\d.]+),", t)[1]
        ac = set()
        for x in range(100):  # penúltimo e último algarismo são os únicos que entram na conta
            b = [y if j != k else f"0000{x:02d}" for j, y in enumerate(bil)]
            ac.add(v1.ganhador(*v1.referencia(s, b), cup, regra))
        if len(ac) == 1:
            r.append({"id": c["id"], "gabarito_v1": "FALTA_DADO", "certo": "SEM_PROBLEMA" if ac == {pub} else "DEFEITO", "contemplado": ac.pop()})
    return {"com_bilhete_ilegivel": sum("(ilegível" in c["texto"] for c in casos["casos"]), "gabarito_errado": r}


def poder(n=240, sims=4000):
    r, s = random.Random(20261223), {}
    for mais, menos in ((.15, .05), (.20, .08), (.25, .10), (.12, .02)):
        ok = 0
        for _ in range(sims):
            x = [r.random() for _ in range(n)]
            b, c = sum(v < mais for v in x), sum(mais <= v < mais + menos for v in x)
            ok += v1.mcnemar(b, c) <= .025 and (b - c) / n >= .10
        s[f"só B acerta {mais:.0%}, só A acerta {menos:.0%}"] = round(ok / sims, 3)
    return s


sha = lambda b: hashlib.sha256(b).hexdigest()


def manifesto(casos, gab, nivel):
    j = lambda x: json.dumps(x, ensure_ascii=False, sort_keys=True).encode()
    return {"versao": VERSAO, "nivel": nivel, "casos": len(gab), "moldes": len({g["molde"] for g in gab.values()}), "por_desfecho": dict(Counter(g["desfecho"] for g in gab.values())), "sorteios_regulares": sum(g["estrato"].startswith("regular") for g in gab.values()),
            "sha256": {"casos": sha(j(casos)), "gabarito": sha(j(gab)), **{n: sha((Path(__file__).parent / n).read_bytes()) for n in ("benchmark_v2.py", "benchmark.py")}}}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="c", required=True)
    g = s.add_parser("gerar")
    g.add_argument("--semente", required=True)
    g.add_argument("--saida", required=True)
    g.add_argument("--nivel", type=int, default=1)
    k = s.add_parser("corrigir")
    for x in ("gabarito", "a", "b", "c"):
        k.add_argument(f"--{x}", required=True, dest=f"arq_{x}")
    s.add_parser("errata-v1").add_argument("--semente", required=True)
    s.add_parser("poder")
    a = p.parse_args()
    ler = lambda f: json.loads(Path(f).read_text(encoding="utf-8"))
    mostra = lambda x: print(json.dumps(x, ensure_ascii=False, indent=2))
    if a.c == "gerar":
        casos, gab, plano = gerar(a.semente, a.nivel)
        o = Path(a.saida)
        for sub in ("para_quem_responde", "guardar_em_segredo"):
            (o / sub).mkdir(parents=True, exist_ok=False)
        (o / "para_quem_responde/casos.json").write_text(json.dumps(casos, ensure_ascii=False, indent=1), encoding="utf-8")
        with open(o / "para_quem_responde/plano.csv", "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerows([["id", "ordem_das_condicoes"], *plano])
        (o / "guardar_em_segredo/gabarito.json").write_text(json.dumps(gab, ensure_ascii=False, indent=1), encoding="utf-8")
        (o / "MANIFESTO.json").write_text(json.dumps(manifesto(casos, gab, a.nivel), ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"{len(gab)} casos em {o}. Publique o MANIFESTO.json antes de rodar. A semente e a pasta guardar_em_segredo ficam com o avaliador.")
    elif a.c == "corrigir":
        mostra(corrigir(ler(a.arq_gabarito), ler(a.arq_a), ler(a.arq_b), ler(a.arq_c)))
    elif a.c == "errata-v1":
        mostra(errata_v1(a.semente))
    else:
        mostra(poder())
    return 0


if __name__ == "__main__":
    sys.exit(main())
