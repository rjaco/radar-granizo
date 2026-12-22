"""Granizo observado por aeroportos do mundo todo (boletins METAR/SPECI), via Iowa Environmental Mesonet.

GR = granizo; GS = granizo miúdo ou neve granulada. GS só conta com trovoada (TS): sem ela costuma ser neve granulada,
que não amassa carro e encheria o mapa da Escandinávia no inverno.
"""
import csv, io, re, urllib.parse
from datetime import datetime, timedelta
from .lugares import mais_proximo
from .mundo import UTC, cadastro, local, relato
from .rede import baixar

URL = "https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?"
RAJADA_FORTE = 40      # nós: 74 km/h


def boletins(inicio, fim, estacoes=(), campos=("wxcodes", "gust")):
    """Linhas (estacao, hora_utc, *campos). Sem `estacoes` vem o mundo todo, e o IEM limita cada pedido a 24 horas."""
    passo = timedelta(days=370) if estacoes else timedelta(hours=24)
    while inicio < fim:
        ate = min(fim, inicio + passo)
        p = [("station", e) for e in estacoes] + [("data", c) for c in campos] + [
            ("sts", inicio.strftime("%Y-%m-%dT%H:%MZ")), ("ets", ate.strftime("%Y-%m-%dT%H:%MZ")), ("tz", "Etc/UTC"), ("format", "onlycomma"),
            ("missing", "empty"), ("trace", "empty"), ("report_type", 3), ("report_type", 4)]
        corpo = baixar(URL + urllib.parse.urlencode(p), limite=240)
        if not corpo.startswith("station,"):
            raise RuntimeError("resposta inesperada do IEM: " + corpo[:80])
        leitor = csv.reader(io.StringIO(corpo))
        next(leitor)
        yield from leitor
        inicio = ate


def _nome(nome, pais):
    nome = re.sub(r"\s+", " ", re.sub(r"\b(?:Intl|Int'l|International|Arpt|Airport|Municipal|Muni|Regional|Rgnl|AWOS|ASOS|County)\b.*", "", nome)).strip(" /-,(") or nome
    return nome.title() if nome.isupper() else nome


def interpretar(linhas):
    """Agrupa por aeroporto e dia local. Devolve (granizo, tempestades fortes sem granizo)."""
    aero, granizo, tempestade = cadastro(), {}, {}
    for l in linhas:
        est, quando, fen, rajada = (l + ["", ""])[:4]
        if "TS" not in fen and "GR" not in fen or est not in aero:
            continue
        rajada = float(rajada) if re.fullmatch(r"[\d.]+", rajada or "") else 0
        gr = bool(re.search(r"GR", fen))
        tem = gr or "GS" in fen
        nome, lat, lon, pais, uf, _ = aero[est]
        if not tem and not (rajada >= RAJADA_FORTE or (pais == "BR" and "+TS" in fen)):
            continue
        dia, hora = local(datetime.strptime(quando, "%Y-%m-%d %H:%M").replace(tzinfo=UTC), lat, lon)
        extra = {}
        if pais == "BR":
            m = mais_proximo(lat, lon)
            uf, extra["ibge"] = m["uf"], m["ibge"]
        alvo = granizo if tem else tempestade
        e = alvo.get((est, dia))
        if not e:
            e = alvo[(est, dia)] = relato(f"{'aeroporto' if tem else 'tempestade'}-{est}-{dia}", dia, hora, pais, uf, _nome(nome, pais), lat, lon, None, "aeroporto", **extra)
            e["_so_miudo"] = True
        e["hora"] = min(e["hora"], hora)
        if gr:
            e["_so_miudo"] = False
        if rajada:
            e["rajada"] = max(e.get("rajada", 0), round(rajada * 1.852))
    for e in list(granizo.values()) + list(tempestade.values()):
        if e.pop("_so_miudo") and e["id"].startswith("aeroporto"):
            e["mm"] = 4
    return list(granizo.values()), [t for k, t in tempestade.items() if k not in granizo]


def coletar(inicio, fim):
    gr, ts = interpretar(boletins(inicio, fim))
    # Guarda o boletim original de quem registrou granizo: é a prova.
    siglas = sorted({g["id"].split("-")[1] for g in gr})
    if siglas:
        provas = {}
        for est, quando, metar in (l[:3] for l in boletins(inicio, fim, siglas, ("metar",))):
            if re.search(r"(?<!\S)[+-]?(?:VC)?[A-Z]{0,6}G[RS][A-Z]{0,4}(?!\S)", metar.split(" RMK")[0]):
                provas.setdefault(est, metar[:160])
        for g in gr:
            if g["id"].split("-")[1] in provas:
                g["boletim"] = provas[g["id"].split("-")[1]]
    return gr, ts
