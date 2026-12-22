"""Estados Unidos: relatos oficiais do serviço de meteorologia (NOAA/NWS), previsão do SPC, avisos em vigor e a rede de voluntários CoCoRaHS."""
import csv, io, json, re, urllib.parse
from datetime import datetime, timedelta
from .inmet import arredondar
from .lugares import simples
from .mundo import POLEGADA, UTC, local, relato
from .rede import baixar

LSR = "https://mesonet.agron.iastate.edu/cgi-bin/request/gis/lsr.py?"
COCO = "https://data.cocorahs.org/export/exportreports.aspx?ReportType=Hail&Format=csv&TimesInGMT=True&StartDate={}&EndDate={}"
SPC = "https://www.spc.noaa.gov/products/outlook/day{}otlk_hail.lyr.geojson"
NWS = "https://api.weather.gov/alerts/active?event=" + urllib.parse.quote("Severe Thunderstorm Warning,Severe Thunderstorm Watch,Tornado Warning", safe=",")
CARROS = re.compile(r"\b(?:car|cars|vehicles?|windshields?|trucks?|autos?|dents?|dented)\b", re.I)


def interpretar_lsr(corpo):
    saida = []
    for l in csv.DictReader(io.StringIO(corpo)):
        try:
            q = datetime.strptime(l["VALID"], "%Y%m%d%H%M").replace(tzinfo=UTC)
            lat, lon, pol = float(l["LAT"]), float(l["LON"]), float(l["MAG"] or 0)
        except (ValueError, TypeError, KeyError):
            continue
        if l.get("TYPETEXT", "HAIL").upper() != "HAIL" or not (abs(lat) > 1 and abs(lon) > 1):      # há relatos antigos com coordenada zerada
            continue
        # "3 N Amarillo" é "3 milhas ao norte de Amarillo": a cidade basta, o ponto já está no mapa
        cidade = re.sub(r"^\d+(?:\.\d+)? [NSEW]{1,3} ", "", l["CITY"].strip())
        dia, hora = local(q, lat, lon)
        saida.append(relato(f"nws-{l['VALID']}-{lat:.2f}-{lon:.2f}", dia, hora, {"PR": "PR", "GU": "GU"}.get(l["STATE"], "US"), l["STATE"], cidade.title() if cidade.isupper() else cidade,
                            lat, lon, pol * POLEGADA, "nws", condado=l["COUNTY"].strip().title(), carros=bool(CARROS.search(l.get("REMARK") or ""))))
    return saida


def relatos(inicio, fim):
    p = {"wfo": "ALL", "sts": inicio.strftime("%Y-%m-%dT%H:%MZ"), "ets": fim.strftime("%Y-%m-%dT%H:%MZ"), "fmt": "csv", "type": "HAIL"}
    corpo = baixar(LSR + urllib.parse.urlencode(p), limite=240)
    if not corpo.startswith("VALID,"):
        raise RuntimeError("resposta inesperada: " + corpo[:80])
    return interpretar_lsr(corpo)


def interpretar_cocorahs(corpo):
    saida = []
    for l in csv.DictReader(io.StringIO(corpo), skipinitialspace=True):
        try:
            q = datetime.strptime(f"{l['ObservationDate']} {l['ObservationTime']}", "%Y-%m-%d %I:%M %p").replace(tzinfo=UTC)
            lat, lon = round(float(l["Latitude"]), 2), round(float(l["Longitude"]), 2)
        except (ValueError, TypeError, KeyError):
            continue
        num = lambda c: float(l[c]) if re.fullmatch(r"\d*\.?\d+", l.get(c) or "") else 0
        sigla = l["StationNumber"].split("-")
        pais = "CA" if sigla[0] == "CAN" else "BS" if sigla[0] == "BHS" else "US"
        uf = sigla[1] if pais == "CA" else sigla[0]
        if abs(lat) < 1 or abs(lon) < 1:
            continue
        pol = num("LargestSize") or num("AverageSize")
        if pol and pol * POLEGADA < 9:          # os voluntários anotam até grão de arroz; abaixo de 1 cm não entra
            continue
        dia, hora = local(q, lat, lon)
        # nome da estação é "Cidade 4.9 N": fica só a cidade, e a coordenada vai com 1 km de folga
        saida.append(relato(f"cocorahs-{q:%Y%m%d%H%M}-{lat}-{lon}", dia, hora, pais, uf, re.sub(r"\s+\d.*$", "", l["StationName"]).strip(), lat, lon,
                            pol * POLEGADA, "cocorahs", carros=bool(CARROS.search(l.get("Damage") or ""))))
    return saida


def cocorahs(inicio, fim):
    corpo = baixar(COCO.format(f"{inicio:%m/%d/%Y}", f"{fim:%m/%d/%Y}"), limite=240)
    if not corpo.startswith("ObservationDate"):
        raise RuntimeError("resposta inesperada: " + corpo[:80])
    return interpretar_cocorahs(corpo)


def previsao_spc(corpos):
    """Áreas com risco de granizo do Storm Prediction Center, hoje e amanhã. LABEL é a chance a 40 km de um ponto."""
    saida = []
    for dia, corpo in enumerate(corpos, 1):
        for f in json.loads(corpo)["features"]:
            p, g = f["properties"], f.get("geometry") or {}
            if not g.get("coordinates") or not re.fullmatch(r"0?\.\d+", str(p.get("LABEL", ""))):
                continue
            h = lambda t: datetime.strptime(t, "%Y%m%d%H%M").replace(tzinfo=UTC).isoformat()
            chance = round(float(p["LABEL"]) * 100)
            saida.append({"id": f"spc-{dia}-{p['VALID']}-{chance}", "fonte": "spc", "pais": "US", "granizo": True, "nivel": 1 if chance < 15 else 2 if chance < 30 else 3, "chance": chance,
                          "inicio": h(p["VALID"]), "fim": h(p["EXPIRE"]), "area": "", "url": f"https://www.spc.noaa.gov/products/outlook/day{dia}otlk.html",
                          "geo": {"type": g["type"], "coordinates": arredondar(g["coordinates"])}})
    return saida


def avisos_nws(corpo):
    saida = []
    for f in json.loads(corpo)["features"]:
        p = f["properties"]
        texto = f"{p.get('description') or ''} {p.get('instruction') or ''}"
        medida = next(iter((p.get("parameters") or {}).get("maxHailSize") or []), "")
        n = re.search(r"\d*\.?\d+", medida)
        pol = float(n.group()) if n else 0
        granizo = pol > 0 or bool(re.search(r"\bhail\b", re.sub(r"no hail|hail\W+0?\.00", "", simples(texto))))
        if p.get("status") != "Actual" or p.get("messageType") == "Cancel" or (p["event"] == "Tornado Warning" and not pol):
            continue
        saida.append({"id": "nws-" + p["id"].split(".840.0.")[-1][:14], "fonte": "nws", "pais": "US", "granizo": granizo,
                      "nivel": 3 if "Watch" in p["event"] else 4, "evento": p["event"], "inicio": p.get("onset") or p["effective"], "fim": p.get("ends") or p["expires"],
                      "area": p["areaDesc"][:240], "mm": round(pol * POLEGADA) or None, "url": "https://www.weather.gov/", "geo": f.get("geometry") and
                      {"type": f["geometry"]["type"], "coordinates": arredondar(f["geometry"]["coordinates"])}})
    return saida


def avisos():
    return avisos_nws(baixar(NWS)) + previsao_spc([baixar(SPC.format(d)) for d in (1, 2)])
