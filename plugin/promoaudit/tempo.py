"""Filtros de tempo: datas distintas, limites inclusivos e fuso de Brasília."""
import re
from datetime import date, datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo
    BRASILIA = ZoneInfo("America/Sao_Paulo")
except Exception:  # Windows sem tzdata; sem horário de verão desde 2019
    BRASILIA = timezone(timedelta(hours=-3))

TIPOS = {
    "participacao": "período de participação (interseção)", "vigencia": "início ao fim da promoção (interseção)",
    "inicio": "início da promoção", "fim": "fim da promoção", "apuracao": "data de cada apuração",
    "entrega": "entrega do prêmio", "autorizacao": "não informada pelo SCPC", "extracao": "não informada pelo SCPC",
    "publicacao": "não informada pelo SCPC",
}


def ler_data(texto):
    t = str(texto).strip()
    m = re.fullmatch(r"(\d{2})/(\d{2})/(\d{4})", t)
    return date(int(m[3]), int(m[2]), int(m[1])) if m else date.fromisoformat(t)


def dia_brasilia(instante):
    """Converte instante ISO com fuso no dia civil de Brasília. Data sem hora é mantida."""
    if not instante:
        return None
    t = str(instante).strip()
    if re.fullmatch(r"\d{2}/\d{2}/\d{4}|\d{4}-\d{2}-\d{2}", t):
        return ler_data(t)
    m = re.fullmatch(r"(\d{2})/(\d{2})/(\d{4})[ T](.+)", t)
    if m:
        t = f"{m[3]}-{m[2]}-{m[1]}T{m[4]}"
    d = datetime.fromisoformat(t.replace("Z", "+00:00"))
    return d.date() if d.tzinfo is None else d.astimezone(BRASILIA).date()


def intervalo(de=None, ate=None, ultimos=None, hoje=None):
    """Limites inclusivos. `ultimos` aceita 30d, 6m ou 2a e inclui hoje."""
    hoje = hoje or datetime.now(BRASILIA).date()
    if ultimos:
        if de or ate:
            raise ValueError("use 'ultimos' ou 'de/ate', não os dois")
        m = re.fullmatch(r"(\d{1,4})([dma])", str(ultimos))
        if not m or int(m[1]) == 0:
            raise ValueError("use, por exemplo, 30d, 6m ou 2a")
        n = int(m[1])
        if m[2] == "d":
            return hoje - timedelta(days=n - 1), hoje
        meses = hoje.year * 12 + hoje.month - 1 - n * (12 if m[2] == "a" else 1)
        ano, mes = divmod(meses, 12)
        fim_mes = (date(ano + (mes == 11), (mes + 1) % 12 + 1, 1) - timedelta(days=1)).day
        return date(ano, mes + 1, min(hoje.day, fim_mes)) + timedelta(days=1), hoje
    a, b = (ler_data(x) if x else None for x in (de, ate))
    if a and b and a > b:
        raise ValueError("a data inicial é posterior à final")
    return a, b


def _periodos(p, tipo):
    if tipo == "vigencia":
        return [(p.get("inicio"), p.get("fim"))]
    if tipo in ("inicio", "fim"):
        return [(p.get(tipo), p.get(tipo))]
    if tipo == "participacao":
        return [(a.get("participacao_inicio"), a.get("participacao_fim")) for a in p.get("apuracoes", [])]
    if tipo == "apuracao":
        return [(a.get("data"), a.get("data")) for a in p.get("apuracoes", [])]
    if tipo == "entrega":
        return [(x.get("entrega"), x.get("entrega")) for a in p.get("apuracoes", []) for x in a.get("premios", [])]
    if tipo in TIPOS:
        raise ValueError(f"o SCPC não informa a data de {tipo}; ela depende de documento anexado")
    raise ValueError(f"tipo de data desconhecido; use {sorted(TIPOS)}")


def filtrar(promocoes, tipo, de=None, ate=None):
    """Devolve (dentro, sem_data). Quem não tem a data pedida nunca some em silêncio."""
    dentro, sem_data = [], []
    for p in promocoes:
        ps = [(dia_brasilia(a), dia_brasilia(b)) for a, b in _periodos(p, tipo)]
        ps = [(a or b, b or a) for a, b in ps if a or b]
        if not ps:
            sem_data.append(p)
        elif any((de is None or b >= de) and (ate is None or a <= ate) for a, b in ps):
            dentro.append(p)
    return dentro, sem_data


def linha_do_tempo(eventos):
    """Ordena eventos {'evento','data','fonte'} e aponta ordens incompatíveis e datas repetidas em conflito."""
    ordem = ["autorizacao", "inicio_participacao", "fim_participacao", "envio_lista", "extracao", "apuracao",
             "publicacao", "entrega"]
    datas, avisos = {}, []
    for e in eventos:
        if e.get("evento") not in ordem:
            raise ValueError(f"evento deve ser um de {ordem}")
        d = dia_brasilia(e.get("data"))
        if d:
            datas.setdefault(e["evento"], []).append((d, e.get("fonte", "")))
        else:
            avisos.append(f"{e['evento']}: sem data")
    for ev, ds in datas.items():
        if len({d for d, _ in ds}) > 1:
            avisos.append(f"{ev}: fontes divergem ({'; '.join(f'{d.isoformat()} em {f}' for d, f in ds)})")
    for a, b in (("autorizacao", "inicio_participacao"), ("extracao", "publicacao"), ("extracao", "entrega"), ("apuracao", "entrega"), ("publicacao", "entrega"), ("fim_participacao", "envio_lista"),
                 ("fim_participacao", "apuracao"), ("inicio_participacao", "fim_participacao"), ("fim_participacao", "extracao"),
                 ("envio_lista", "extracao"), ("extracao", "apuracao"), ("apuracao", "publicacao")):
        if a in datas and b in datas and min(d for d, _ in datas[a]) > max(d for d, _ in datas[b]):
            avisos.append(f"{a} aparece depois de {b}")
    linhas = sorted(((d.isoformat(), ev, f) for ev, ds in datas.items() for d, f in ds))
    return {"linha": [{"data": d, "evento": e, "fonte": f} for d, e, f in linhas], "avisos": avisos}
