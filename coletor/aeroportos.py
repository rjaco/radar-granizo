"""Granizo observado por aeroportos (boletins METAR/SPECI), via Iowa Environmental Mesonet.

GR = granizo; GS = granizo pequeno. É observação de verdade, feita no aeródromo, mas só cobre quem tem aeroporto.
"""
import csv, io, json, re, urllib.parse
from datetime import datetime, timedelta, timezone
from .lugares import CONFIG, FUSO, mais_proximo
from .rede import baixar

URL = "https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?"


def boletins(inicio, fim):
    """Linhas (estacao, hora_utc, fenomeno, metar) entre duas datas UTC; `fim` não entra."""
    est = [a[0] for a in json.loads((CONFIG / "aeroportos.json").read_text("utf-8"))]
    for i in range(0, len(est), 28):
        p = [("station", e) for e in est[i:i + 28]] + [("data", "wxcodes"), ("data", "metar"), ("year1", inicio.year), ("month1", inicio.month),
             ("day1", inicio.day), ("year2", fim.year), ("month2", fim.month), ("day2", fim.day), ("tz", "Etc/UTC"), ("format", "onlycomma"),
             ("missing", "M"), ("report_type", 3), ("report_type", 4)]
        corpo = baixar(URL + urllib.parse.urlencode(p), limite=180)
        if not corpo.startswith("station,"):
            raise RuntimeError("resposta inesperada do IEM: " + corpo[:80])
        yield from list(csv.reader(io.StringIO(corpo)))[1:]


def rajada(metar):
    m = re.search(r"\b(?:\d{3}|VRB)\d{2,3}G(\d{2,3})KT\b", metar)
    return round(int(m.group(1)) * 1.852) if m else None


def interpretar(linhas):
    """Agrupa boletins por aeroporto e dia local. Devolve (granizo, tempestades fortes)."""
    aero = {a[0]: a for a in json.loads((CONFIG / "aeroportos.json").read_text("utf-8"))}
    cidade, granizo, tempestade = {}, {}, {}
    for est, quando, fen, metar in (l[:4] for l in linhas):
        tem = bool(re.search(r"G[RS]", fen))
        vento = rajada(metar)
        forte = "TS" in fen and ("+TS" in fen or (vento or 0) >= 74)
        if est not in aero or not (tem or forte):
            continue
        _, nome, lat, lon = aero[est]
        if est not in cidade:
            cidade[est] = mais_proximo(lat, lon)
        c = cidade[est]
        local = datetime.strptime(quando, "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc).astimezone(timezone(timedelta(hours=FUSO.get(c["uf"], -3))))
        dia = local.date().isoformat()
        alvo = granizo if tem else tempestade
        e = alvo.setdefault((est, dia), {
            "id": f"{'aeroporto' if tem else 'tempestade'}-{est}-{dia}", "data": dia, "hora": local.strftime("%H:%M"), "ibge": c["ibge"],
            "local": "Aeroporto " + re.sub(r" (?:Intl|Arpt|Airport)\b.*", "", nome), "lat": lat, "lon": lon, "fonte": "aeroporto", "pedra": None,
            "carros_citados": False, "rajada_kmh": None, "links": [], "boletim": metar[:160]})
        e["hora"] = min(e["hora"], local.strftime("%H:%M"))
        e["rajada_kmh"] = max(filter(None, (e["rajada_kmh"], vento)), default=None)
        if tem and "GS" in fen and "GR" not in fen:
            e["pedra"] = "granizo pequeno"
    return list(granizo.values()), [t for k, t in tempestade.items() if k not in granizo]
