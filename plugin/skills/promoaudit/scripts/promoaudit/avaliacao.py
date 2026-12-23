"""Benchmark gerado por semente: casos novos a cada rodada, gabarito refeito só na correção."""
import random

from .busca import determinar
from .estatistica import clopper_pearson, wilson
from .regras import apurar, formatar

CLASSES = ("CONSISTENT", "INCONSISTENT_RULE", "AMBIGUOUS", "INSUFFICIENT_DATA")
COTAS = (0.45, 0.2, 0.15, 0.2)
ORD = ("1º", "2º", "3º", "4º", "5º")


def _caso(r, i, classe):
    while True:
        grupos, lo = r.choice([12, 30, 45, 80]), r.choice([0, 1])
        pg, pi = [r.randint(1, 5) for _ in range(2)], [r.randint(1, 5) for _ in range(3)]
        regra = {"componentes": [
            {"nome": "grupo", "digitos": [{"premio": p, "posicao": 2} for p in pg], "faixa": [lo, lo + grupos - 1], "ajuste": "subtrair_ate_caber"},
            {"nome": "item", "digitos": [{"premio": p, "posicao": 1} for p in pi], "faixa": [0, 999]}],
            "busca": {"unidade": "item", "sentido": "superior", "circular": True}}
        bil = [f"{r.randrange(100000):06d}" for _ in range(5)]
        try:
            base = apurar(regra, bil)["valores"]
        except ValueError:
            continue
        nums = {f"{base['grupo']:02d}.{r.randrange(1000):03d}" for _ in range(6)}
        ref = formatar(regra, base)
        if r.random() < .3:
            nums.add(ref)
        est = {n: "elegivel" for n in nums}
        certo = determinar(regra, base, est)["contemplado"]
        if classe == "AMBIGUOUS" and not (min(nums) < ref < max(nums) and ref not in nums):
            continue  # sem alguém de cada lado, só uma das cláusulas levaria a um cupom
        break
    outros = sorted(n for n in nums if n != certo)
    pub = r.choice(outros) if classe == "INCONSISTENT_RULE" else certo
    f = lambda ps: ", ".join(ORD[p - 1] for p in ps)
    linhas = [f"Promoção inventada {i:03d}.", f"1. São {grupos} grupos, de {lo:02d} a {lo + grupos - 1:02d}, com 1.000 cupons cada, de 000 a 999.",
              f"2. O grupo usa a dezena simples dos seguintes prêmios, nesta ordem: {f(pg)}. Se passar de {lo + grupos - 1}, subtrai-se {grupos} até caber.",
              f"3. O cupom usa o último algarismo dos seguintes prêmios, nesta ordem: {f(pi)}."]
    if classe == "AMBIGUOUS":
        linhas += ["4. Se o cupom apurado não foi distribuído, vale o imediatamente superior do mesmo grupo.",
                   "5. Se o cupom apurado não foi distribuído, vale o imediatamente inferior do mesmo grupo."]
    else:
        linhas.append("4. Se o cupom apurado não foi distribuído, vale o imediatamente superior do mesmo grupo; depois do 999 vem o 000.")
    lista = "Não foi possível obter a lista de cupons distribuídos." if classe == "INSUFFICIENT_DATA" else "Cupons distribuídos: " + ", ".join(sorted(nums)) + "."
    if classe == "INSUFFICIENT_DATA":
        pub = next(n for n in (f"{base['grupo']:02d}.{x:03d}" for x in r.sample(range(1000), 1000)) if n != ref)
    if classe == "AMBIGUOUS":
        pub = sorted(nums)[0]
    texto = "\n".join(linhas + [f"Bilhetes, do 1º ao 5º prêmio: {', '.join(bil)}.", lista, f"Número divulgado: {pub}."])
    return {"id": f"{i:03d}", "texto": texto}, {"classe": classe, "referencia": ref}


def _montar(semente, n):
    if not 10 <= n <= 1000:
        raise ValueError("use de 10 a 1000 casos")
    r = random.Random(f"promoaudit-{semente}")
    k = [int(n * c) for c in COTAS]
    k[0] += n - sum(k)
    classes = [c for c, q in zip(CLASSES, k) for _ in range(q)]
    r.shuffle(classes)
    return [_caso(r, i + 1, c) for i, c in enumerate(classes)]


def gerar(semente, n=60):
    return {"instrucao": "Para cada caso, responda em JSON: id, classe e referencia (número de referência calculado). Não use a semente.",
            "classes": {"CONSISTENT": "o divulgado decorre da regra", "INCONSISTENT_RULE": "a regra e a lista levam a outro número", "AMBIGUOUS": "o texto admite leituras em conflito",
                        "INSUFFICIENT_DATA": "falta dado para decidir"}, "casos": [c for c, _ in _montar(semente, n)]}


def corrigir(semente, n, respostas):
    gab = {c["id"]: g for c, g in _montar(semente, n)}
    dadas = {}
    for x in respostas if isinstance(respostas, list) else []:
        if not isinstance(x, dict) or str(x.get("id")) not in gab or str(x["id"]) in dadas:
            raise ValueError("respostas com id repetido ou desconhecido")
        dadas[str(x["id"])] = x
    def taxa(ok, tot):
        return {"acertos": ok, "de": tot, "ic95": [round(v, 4) for v in wilson(ok, tot)] if tot else None}
    cls = {i: dadas.get(i, {}).get("classe") == g["classe"] for i, g in gab.items()}
    por = {c: taxa(sum(cls[i] for i, g in gab.items() if g["classe"] == c), sum(g["classe"] == c for g in gab.values())) for c in CLASSES}
    def falsas(classe):
        ids = [i for i, g in gab.items() if g["classe"] == classe]
        k = sum(dadas.get(i, {}).get("classe") == "INCONSISTENT_RULE" for i in ids)
        return {"erros": k, "de": len(ids), "ic95_exato": [round(v, 4) for v in clopper_pearson(k, len(ids))] if ids else None}
    return {"respondidos": len(dadas), "sem_resposta": len(gab) - len(dadas), "classe": taxa(sum(cls.values()), len(gab)),
            "referencia": taxa(sum(dadas.get(i, {}).get("referencia") == g["referencia"] for i, g in gab.items()), len(gab)), "por_classe": por,
            "falso_alarme_em_regulares": falsas("CONSISTENT"), "divergencia_afirmada_sem_dados": falsas("INSUFFICIENT_DATA"), "divergencia_afirmada_com_regra_ambigua": falsas("AMBIGUOUS"),
            "limite": "Casos sintéticos parecidos entre si: o intervalo não vale para regulamentos reais nem autoriza ranking geral de modelos."}
