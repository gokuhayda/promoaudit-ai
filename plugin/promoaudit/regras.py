"""Executa uma regra declarada em JSON. Não interpreta regulamento: isso é trabalho de quem responde."""
import re


CHAVES_REGRA = {"versao", "componentes", "busca", "busca_desclassificado", "lacunas", "conflitos"}
CHAVES_COMPONENTE = {"nome", "digitos", "faixa", "ajuste", "largura", "clausula"}
CHAVES_BUSCA = {"unidade", "sentido", "primeiro", "circular", "clausula"}
AJUSTES = ("nenhum", "subtrair_ate_caber", "somar_ou_subtrair_ate_caber")
SENTIDOS = ("alternado", "inferior", "superior", "superior_depois_inferior", "inferior_depois_superior")
MAX_DIGITOS, MAX_COMPONENTES = 12, 6


class ErroRegra(ValueError):
    pass


def _chaves(obj, aceitas, onde):
    if not isinstance(obj, dict):
        raise ErroRegra(f"{onde} deve ser um objeto")
    extras = sorted(str(k) for k in set(obj) - aceitas)
    if extras:
        raise ErroRegra(f"{onde}: campos não previstos {extras}")


def _int(v, nome):
    if isinstance(v, bool) or not isinstance(v, int):
        raise ErroRegra(f"{nome} deve ser inteiro")
    return v


def validar_regra(regra):
    _chaves(regra, CHAVES_REGRA, "regra")
    if str(regra.get("versao", "1")) != "1":
        raise ErroRegra("versão da regra não suportada")
    comps = regra.get("componentes")
    if not isinstance(comps, list) or not 0 < len(comps) <= MAX_COMPONENTES:
        raise ErroRegra(f"regra.componentes deve ter de 1 a {MAX_COMPONENTES} itens")
    nomes = set()
    for c in comps:
        _chaves(c, CHAVES_COMPONENTE, "componente")
        nome = c.get("nome")
        if not isinstance(nome, str) or not nome or nome in nomes or nome == "numero":
            raise ErroRegra("cada componente precisa de um nome único")
        nomes.add(nome)
        if not isinstance(c.get("digitos"), list) or not 0 < len(c["digitos"]) <= MAX_DIGITOS:
            raise ErroRegra(f"{nome}: digitos deve ter de 1 a {MAX_DIGITOS} itens")
        for d in c["digitos"]:
            _chaves(d, {"premio", "posicao"}, f"{nome}.digitos")
            if _int(d.get("premio"), "premio") < 1 or _int(d.get("posicao"), "posicao") < 1:
                raise ErroRegra(f"{nome}: premio e posicao começam em 1")
        faixa = c.get("faixa")
        if not isinstance(faixa, list) or len(faixa) != 2:
            raise ErroRegra(f"{nome}: faixa deve ser [mínimo, máximo]")
        lo, hi = _int(faixa[0], "faixa"), _int(faixa[1], "faixa")
        if lo < 0 or hi < lo or hi >= 10 ** MAX_DIGITOS:
            raise ErroRegra(f"{nome}: faixa inválida")
        if c.get("ajuste", "nenhum") not in AJUSTES:
            raise ErroRegra(f"{nome}: ajuste desconhecido")
        if _int(c.get("largura", len(c["digitos"])), "largura") < len(str(hi)):
            raise ErroRegra(f"{nome}: largura menor que o maior valor da faixa")
    for campo in ("busca", "busca_desclassificado"):
        if regra.get(campo) is not None:
            validar_busca(regra[campo], nomes, campo)
    for campo in ("lacunas", "conflitos"):
        v = regra.get(campo, [])
        if not isinstance(v, list) or any(not isinstance(x, str) or not x.strip() for x in v):
            raise ErroRegra(f"{campo} deve ser uma lista de textos")


def validar_busca(b, nomes, campo="busca"):
    _chaves(b, CHAVES_BUSCA, campo)
    if b.get("sentido") not in SENTIDOS:
        raise ErroRegra(f"{campo}.sentido inválido")
    if b.get("primeiro", "inferior") not in ("inferior", "superior"):
        raise ErroRegra(f"{campo}.primeiro inválido")
    if b.get("unidade") != "numero" and b.get("unidade") not in nomes:
        raise ErroRegra(f"{campo}.unidade deve ser 'numero' ou o nome de um componente")
    if not isinstance(b.get("circular", False), bool):
        raise ErroRegra(f"{campo}.circular deve ser true ou false")
    if b.get("circular") and "_depois_" in b["sentido"]:
        raise ErroRegra(f"{campo}: sentido em duas etapas não admite circular; as duas regras se contradizem")
    if b["sentido"] == "alternado" and "primeiro" not in b:
        raise ErroRegra(f"{campo}: busca alternada exige 'primeiro'; se o regulamento não diz, registre em lacunas")


def _bilhetes(bilhetes):
    if not isinstance(bilhetes, list) or not bilhetes:
        raise ErroRegra("bilhetes ausentes")
    for b in bilhetes:
        if not isinstance(b, str) or not re.fullmatch(r"[0-9]{5,6}", b):
            raise ErroRegra("bilhete deve ser texto com 5 ou 6 dígitos (zeros à esquerda contam)")
    return bilhetes


def ilegiveis(regra, bilhetes):
    """Bilhetes com '?' no algarismo que não se lê. Devolve {referência: exemplo de bilhetes} e quantas leituras não cabem na regra.

    Às vezes o algarismo ilegível não entra na conta, ou todos os valores dão o mesmo número: aí ele não faz falta.
    """
    from itertools import product
    if not isinstance(bilhetes, list) or any(not isinstance(b, str) or not re.fullmatch(r"[0-9?]{5,6}", b) for b in bilhetes):
        raise ErroRegra("bilhete deve ser texto com 5 ou 6 dígitos; use ? no lugar do algarismo ilegível")
    ps = [(i, j) for i, b in enumerate(bilhetes) for j, x in enumerate(b) if x == "?"]
    if not 1 <= len(ps) <= 4:
        raise ErroRegra("são aceitos de 1 a 4 algarismos ilegíveis")
    r, fora = {}, 0
    for v in product("0123456789", repeat=len(ps)):
        bs = [list(b) for b in bilhetes]
        for (i, j), x in zip(ps, v):
            bs[i][j] = x
        bs = ["".join(b) for b in bs]
        try:
            r.setdefault(apurar(regra, bs)["numero"], bs)
        except ErroRegra as e:
            if "fora da faixa" not in str(e):
                raise
            fora += 1
    return r, fora


def _largura(c):
    return c.get("largura", len(c["digitos"]))


def apurar(regra, bilhetes):
    """Devolve {'valores', 'numero', 'passos'}. 'posicao' conta da direita: 1 é o último dígito."""
    validar_regra(regra)
    _bilhetes(bilhetes)
    valores, passos = {}, []
    for c in regra["componentes"]:
        bruto = ""
        for d in c["digitos"]:
            if d["premio"] > len(bilhetes):
                raise ErroRegra(f"não há {d['premio']}º prêmio na extração")
            b = bilhetes[d["premio"] - 1]
            if d["posicao"] > len(b):
                raise ErroRegra("posicao além do tamanho do bilhete")
            bruto += b[-d["posicao"]]
        v, (lo, hi) = int(bruto), c["faixa"]
        voltas = 0
        n = hi - lo + 1
        if c.get("ajuste", "nenhum") != "nenhum" and v > hi:
            voltas = -(-(v - hi) // n)
            v -= voltas * n
        elif c.get("ajuste") == "somar_ou_subtrair_ate_caber" and v < lo:
            voltas = (v - lo) // n
            v -= voltas * n
        if not lo <= v <= hi:
            raise ErroRegra(f"{c['nome']}={v} fora da faixa [{lo}, {hi}]; a regra declarada não resolve este caso")
        valores[c["nome"]] = v
        passos.append(f"{c['nome']}: bruto {bruto}, ajustes {voltas}, final {v:0{_largura(c)}d}")
    return {"valores": valores, "numero": formatar(regra, valores), "passos": passos}


def formatar(regra, valores):
    return ".".join(f"{valores[c['nome']]:0{_largura(c)}d}" for c in regra["componentes"])


def ler_numero(regra, texto):
    """Lê um número publicado no formato da regra; pontuação é ignorada."""
    dig = re.sub(r"[.\-/ ]", "", str(texto))
    total = sum(_largura(c) for c in regra["componentes"])
    if not re.fullmatch(r"[0-9]+", dig) or len(dig) != total:
        raise ErroRegra(f"número deve ter {total} dígitos")
    valores, i = {}, 0
    for c in regra["componentes"]:
        v = int(dig[i:i + _largura(c)])
        i += _largura(c)
        lo, hi = c["faixa"]
        if not lo <= v <= hi:
            raise ErroRegra(f"{c['nome']}={v} fora da faixa declarada")
        valores[c["nome"]] = v
    return valores


def tamanho_universo(regra):
    t = 1
    for c in regra["componentes"]:
        t *= c["faixa"][1] - c["faixa"][0] + 1
    return t


def indice(regra, valores):
    i = 0
    for c in regra["componentes"]:
        lo, hi = c["faixa"]
        i = i * (hi - lo + 1) + valores[c["nome"]] - lo
    return i
