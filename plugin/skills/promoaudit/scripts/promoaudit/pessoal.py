"""Cofre local: seus números, seus comprovantes e as promoções que você acompanha.

Fica num arquivo só seu, com permissão de dono. Nada é enviado, nem CPF é aceito. Quando quem pede é um agente, a resposta traz
contagens e posições, não os números: o que o agente lê vai para o provedor dele. A pessoa pode autorizar com `mostrar`.
"""
import hashlib
import os
import re
import sqlite3
from datetime import timedelta
from pathlib import Path

from . import busca, cnpj, federal, linguagem, regras
from .tempo import dia_brasilia, ler_data

MAX_NUMEROS, MAX_FAIXA = 20_000, 5_000
UFS = {11: "RO", 12: "AC", 13: "AM", 14: "RR", 15: "PA", 16: "AP", 17: "TO", 21: "MA", 22: "PI", 23: "CE", 24: "RN", 25: "PB", 26: "PE", 27: "AL", 28: "SE", 29: "BA", 31: "MG", 32: "ES", 33: "RJ", 35: "SP", 41: "PR", 42: "SC", 43: "RS", 50: "MS", 51: "MT", 52: "GO", 53: "DF"}


class ErroPessoal(ValueError):
    pass


def _limpo(t, o_que):
    t = " ".join(str(t or "").split())[:120]
    if {"CPF", "documento", "cartão"} & set(linguagem.dados_pessoais(t)):
        raise ErroPessoal(f"{o_que}: não guarde CPF, documento nem cartão aqui; o cofre não precisa deles")
    return t


class Cofre:
    def __init__(self, pasta):
        d = Path(pasta) / "cofre"
        d.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.arq = d / "pessoal.sqlite"
        if not self.arq.exists():
            os.close(os.open(self.arq, os.O_WRONLY | os.O_CREAT, 0o600))
        if os.name == "posix":
            d.chmod(0o700)
            self.arq.chmod(0o600)
        self.c = sqlite3.connect(str(self.arq))
        self.c.executescript("""
            pragma secure_delete=on;
            create table if not exists numero(promocao text, numero text, origem text, guardado_em text, primary key(promocao, numero));
            create table if not exists nota(promocao text, chave_hash text, final text, uf text, mes text, modelo text, valor text, guardado_em text, primary key(promocao, chave_hash));
            create table if not exists acompanhada(numero text primary key, nome text, desde text, vista text);""")

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.c.close()

    def promocoes(self):
        return [{"promocao": p, "numeros": n, "desde": d} for p, n, d in self.c.execute("select promocao, count(*), min(guardado_em) from numero group by promocao order by promocao")]

    def numeros(self, promocao):
        return [n for (n,) in self.c.execute("select numero from numero where promocao=? order by numero", (promocao,))]


def ler_numeros(texto):
    """Aceita colagem livre, um por linha, CSV e faixas como 00120-00145 ou 00120 a 00145. Zeros à esquerda contam."""
    t, r = str(texto), []
    if {"CPF", "cartão"} & set(linguagem.dados_pessoais(t)):
        raise ErroPessoal("o texto tem CPF ou cartão: apague antes de colar")
    for linha in re.split(r"[\n;,\t]+", t):
        linha = linha.strip().strip("\"'")
        m = re.fullmatch(r"([\d.]+)\s*(?:-|–|a|até|ate|to)\s*([\d.]+)", linha, re.I)
        if m and len(re.sub(r"\D", "", m[1])) == len(re.sub(r"\D", "", m[2])):
            a, b, l = int(re.sub(r"\D", "", m[1])), int(re.sub(r"\D", "", m[2])), len(re.sub(r"\D", "", m[1]))
            if not a <= b or b - a >= MAX_FAIXA:
                raise ErroPessoal(f"faixa inválida ou com mais de {MAX_FAIXA} números: {linha[:40]}")
            r += [f"{x:0{l}d}" for x in range(a, b + 1)]
        else:
            r += [re.sub(r"\D", "", x) for x in re.findall(r"(?<![\w.])\d[\d.\-/]*\d(?!\w)|(?<![\w.])\d(?!\w)", linha)]
    r = [x for x in dict.fromkeys(r) if x]
    if not r:
        raise ErroPessoal("não achei número no texto")
    if len(r) > MAX_NUMEROS:
        raise ErroPessoal(f"mais de {MAX_NUMEROS} números")
    if len({len(x) for x in r}) > 1:
        raise ErroPessoal("há números com quantidades diferentes de algarismos: " + ", ".join(sorted({f"{len(x)}" for x in r})) + ". Confira zeros à esquerda e se veio data ou valor junto")
    return r


def guardar(pasta, promocao, texto, origem, hoje):
    p, o, ns = _limpo(promocao, "promoção"), _limpo(origem, "origem"), ler_numeros(texto)
    if not p:
        raise ErroPessoal("diga de qual promoção são os números")
    with Cofre(pasta) as k, k.c:
        ja = set(k.numeros(p))
        if ja and len(next(iter(ja))) != len(ns[0]):
            raise ErroPessoal(f"os números já guardados desta promoção têm {len(next(iter(ja)))} algarismos, e estes têm {len(ns[0])}")
        k.c.executemany("insert or ignore into numero values(?,?,?,?)", [(p, n, o, hoje) for n in ns])
        return {"promocao": p, "novos": len(set(ns) - ja), "repetidos": len(set(ns) & ja), "total": len(k.numeros(p)), "onde": "só neste computador"}


def apagar(pasta, promocao=None):
    with Cofre(pasta) as k:
        with k.c:
            q = ("where promocao=?", (promocao,)) if promocao else ("", ())
            n = k.c.execute(f"delete from numero {q[0]}", q[1]).rowcount + k.c.execute(f"delete from nota {q[0]}", q[1]).rowcount
        k.c.execute("vacuum")
    return {"apagados": n, "promocao": promocao or "todas"}


def chave_fiscal(texto):
    """Lê, sem rede, a chave de 44 caracteres de NF-e ou NFC-e, sozinha ou no endereço do QR code. Aceita CNPJ com letras."""
    t = re.sub(r"[\s.\-]", "", str(texto)).upper()
    m = re.search(r"(?<![0-9A-Z])([0-9]{6}[0-9A-Z]{12}[0-9]{26})(?![0-9A-Z])", t)
    if not m:
        raise ErroPessoal("não achei chave de 44 caracteres de nota fiscal")
    k = m[1]
    s = sum((ord(c) - 48) * p for c, p in zip(reversed(k[:43]), [2, 3, 4, 5, 6, 7, 8, 9] * 6))
    dv = 0 if s % 11 < 2 else 11 - s % 11
    uf, mes, doc, mod = UFS.get(int(k[:2])), k[2:6], k[6:20], k[20:22]
    probs = [x for x, ruim in (("dígito verificador não confere", dv != int(k[43])), ("estado inexistente", not uf), ("mês inexistente", not 1 <= int(mes[2:]) <= 12), ("CNPJ do emissor não confere", not cnpj.valido(doc) and not (doc.startswith("000"))), ("modelo não é NF-e nem NFC-e", mod not in ("55", "65"))) if ruim]
    return {"chave": k, "valida": not probs, "problemas": probs, "uf": uf, "mes": f"20{mes[:2]}-{mes[2:]}", "cnpj_emissor": doc, "modelo": {"55": "NF-e", "65": "NFC-e"}.get(mod, mod), "serie": int(k[22:25]), "numero": int(k[25:34]),
            "nota": "Confere a forma da chave, não que a nota existe. Emissor pessoa física usa CPF no lugar do CNPJ."}


def guardar_nota(pasta, promocao, texto, hoje, valor=None):
    """Guarda só o resumo da chave, o final e o mês: o bastante para achar o cupom de papel depois."""
    f, p = chave_fiscal(texto), _limpo(promocao, "promoção")
    if not f["valida"]:
        raise ErroPessoal("chave com problema: " + "; ".join(f["problemas"]))
    h = hashlib.sha256(f["chave"].encode()).hexdigest()
    with Cofre(pasta) as k, k.c:
        n = k.c.execute("insert or ignore into nota values(?,?,?,?,?,?,?,?)", (p, h, f["chave"][-6:], f["uf"], f["mes"], f["modelo"], _limpo(valor, "valor") or None, hoje)).rowcount
    return {"guardada": bool(n), "repetida": not n, "uf": f["uf"], "mes": f["mes"], "modelo": f["modelo"], "final": f["chave"][-6:]}


def conferir(regra, bilhetes, numeros, publicado=None, mostrar=False):
    r = regras.apurar(regra, bilhetes)
    meus = {regras.formatar(regra, v): v for v in (regras.ler_numero(regra, n) for n in numeros)}
    pub = regras.formatar(regra, regras.ler_numero(regra, publicado)) if publicado else None
    b = regra.get("busca")
    fila = sorted((p, n) for n, v in meus.items() if (p := busca.posicoes_antes(regra, r["valores"], v)) is not None) if b else []
    s = {"referencia": r["numero"], "conferidos": len(meus), "tem_a_referencia": r["numero"] in meus, "tem_o_divulgado": pub in meus if pub else None, "mais_perto_na_busca": {"posicoes_antes": fila[0][0], **({"numero": fila[0][1]} if mostrar else {})} if fila else None}
    if pub and fila:
        pp = busca.posicoes_antes(regra, r["valores"], regras.ler_numero(regra, publicado))
        if pp is not None and fila[0][0] < pp:
            s["atencao"] = "um número seu vem antes do divulgado nesta busca. Pode haver desclassificação ou regra que você não viu: confira a leitura e pergunte à promotora"
    return {**s, "nota": "Ter o número certo não garante o prêmio: valem os requisitos do regulamento."}


def chances(regra, numeros, bilhetes_emitidos=None, distribuidos=None):
    """Três contas lado a lado: se tudo for uniforme, com a emissão real e o intervalo possível sem a lista de distribuídos."""
    from .inferencia import ErroInferencia, limites_da_chance
    vs = [regras.ler_numero(regra, n) for n in numeros]
    u, k = regras.tamanho_universo(regra), len({tuple(v.values()) for v in vs})
    r = {"seus_numeros": k, "universo": u, "ser_a_referencia_se_uniforme": k / u}
    if bilhetes_emitidos:
        w = [federal.chance(regra, bilhetes_emitidos, v) for v in vs]
        r["ser_a_referencia_com_a_emissao"] = sum(x for x, _ in w) / w[0][1]
        r["nunca_saem"] = sum(x == 0 for x, _ in w)
    b = regra.get("busca")
    if distribuidos and b and b["unidade"] == "numero" and b["sentido"] in ("superior", "inferior") and b.get("circular"):
        lo, hi = (distribuidos if isinstance(distribuidos, (list, tuple)) else [distribuidos] * 2)
        try:
            x = limites_da_chance(u, [regras.indice(regra, v) for v in vs], int(lo), int(hi), b["sentido"])
            r["ganhar_depois_da_busca"] = {"minima": x["minima"], "maxima": x["maxima"], "leitura": x["leitura"]}
        except ErroInferencia as e:
            r["ganhar_depois_da_busca"] = {"sem_conta": str(e)}
    return {**r, "limite": "Chance antes do sorteio, para um prêmio, se a regra for cumprida como declarada. Ser a referência não é ganhar: há busca, elegibilidade e desclassificação."}


# ---------- carteira de promoções acompanhadas
def acompanhar(pasta, p, hoje):
    with Cofre(pasta) as k, k.c:
        n = k.c.execute("insert or ignore into acompanhada values(?,?,?,?)", (p["numero"], p["nome"][:200], hoje, "")).rowcount
    return {"acompanhando": p["numero"], "ja_estava": not n}


def deixar(pasta, numero):
    with Cofre(pasta) as k, k.c:
        return {"removida": bool(k.c.execute("delete from acompanhada where numero=?", (numero,)).rowcount)}


def alertas(pasta, base, hoje, dias=7, marcar=True):
    """O que está perto e o que mudou no cadastro desde a última vez que você olhou. Não roda sozinho: calcula quando você pede."""
    h, ls = ler_data(hoje), []
    with Cofre(pasta) as k:
        ac = k.c.execute("select numero, nome, vista from acompanhada order by numero").fetchall()
        todas = {p["numero"]: p for p in base.todas()} if ac else {}
        for num, nome, vista in ac:
            p = todas.get(num)
            if not p:
                ls.append({"numero": num, "nome": nome, "alertas": ["não está mais na base local; rode 'descobrir'"]})
                continue
            al = []
            for a in p["apuracoes"]:
                for campo, dito in (("participacao_fim", "último dia para participar"), ("data", "apuração")):
                    d = dia_brasilia(a.get(campo))
                    if d and h <= d <= h + timedelta(days=dias):
                        al.append(f"{dito}: {d.strftime('%d/%m/%Y')}" + (" (hoje)" if d == h else f" (em {(d - h).days} dia(s))"))
                    if d and campo == "data" and h > d >= h - timedelta(days=dias):
                        al.append(f"apuração em {d.strftime('%d/%m/%Y')}: procure o resultado e confira")
                    if d and campo == "data" and d >= h and not (x := federal.dia(d.isoformat()))["dia_de_costume"] and "Sorteio" in (p["modalidade"] or "") and not x.get("excecao_conhecida"):
                        al.append(f"{d.strftime('%d/%m/%Y')} ({x['dia_da_semana']}) não é dia de costume da Loteria Federal: veja qual extração vale")
            vs = base.versoes(num)
            novas = [v for v in vs[int(vista or 0):] if v["mudancas"]]  # pela contagem, não pela hora: duas coletas no mesmo segundo são duas
            if novas:
                al.append(f"o cadastro mudou {len(novas)} vez(es) desde a última olhada: {', '.join(sorted({m['campo'].split('.')[0] for v in novas for m in v['mudancas']})[:6])}")
            ls.append({"numero": num, "nome": p["nome"], "situacao": p["situacao"], "alertas": list(dict.fromkeys(al))})
            if marcar and vs:
                with k.c:
                    k.c.execute("update acompanhada set vista=? where numero=?", (str(len(vs)), num))
    return {"acompanhadas": len(ls), "com_alerta": sum(bool(x["alertas"]) for x in ls), "promocoes": ls, "nota": "Usa o que já está na base local. Para atualizar, rode 'monitorar'. O PromoAudit não fica ligado: quem agenda é você ou o seu agente."}
