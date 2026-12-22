"""Europa: avisos oficiais da MeteoAlarm (38 países) e relatos de moradores da Alemanha publicados pelo DWD."""
import bz2, json, re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from functools import lru_cache
from .lugares import CONFIG, simples
from .mundo import UTC, local, relato
from .montar_mundo import simplificar
from .rede import baixar

URL = "https://feeds.meteoalarm.org/api/v1/warnings/feeds-"
LEVE = "https://feeds.meteoalarm.org/feeds/meteoalarm-legacy-atom-"      # mesma lista, sem os textos: 20 vezes menor
PAISES = dict(p.split(":") for p in """austria:AT belgium:BE bosnia-herzegovina:BA bulgaria:BG croatia:HR cyprus:CY czechia:CZ denmark:DK estonia:EE finland:FI france:FR germany:DE
greece:GR hungary:HU iceland:IS ireland:IE israel:IL italy:IT latvia:LV lithuania:LT luxembourg:LU malta:MT moldova:MD montenegro:ME netherlands:NL norway:NO poland:PL portugal:PT
republic-of-north-macedonia:MK romania:RO serbia:RS slovakia:SK slovenia:SI spain:ES sweden:SE switzerland:CH ukraine:UA united-kingdom:GB""".split())
# "granizo" nas línguas em que os serviços europeus escrevem o aviso
# Só na língua certa: "Grad" é grau em alemão e cidade em croata.
GRANIZO = {"en": r"\bhail", "es": r"graniz|pedrisco", "ca": r"calamarsa|graniz", "pt": r"graniz|saraiva", "fr": r"\bgrel(?:e|ons?)\b", "it": r"grandin", "de": r"hagel", "nl": r"hagel(?!slag)",
           "pl": r"\bgrad(?:u|em|zie)?\b|gradobici", "cs": r"\bkroup|krupobiti", "sk": r"\bkrup|krupobiti", "hu": r"jegeso|jegver", "ro": r"grindin", "bg": r"градушк|\bград\b", "uk": r"\bград(?:у|ом)?\b", "ru": r"\bград(?:а|ом)?\b",
           "el": r"χαλαζ", "hr": r"\btuc[aeiu]|\bkrupa", "bs": r"\btuc[aeiu]|\bgrad(?:a|om)?\b", "sr": r"\bgrad(?:a|om)?\b|\bград(?:а|ом)?\b|туч", "sl": r"\btoc[aeo]\b", "mk": r"\bград\b|градушк",
           "me": r"\bgrad(?:a|om)?\b", "sv": r"\bhagel", "da": r"\bhagl", "no": r"\bhagl", "nb": r"\bhagl", "nn": r"\bhagl", "fi": r"\brakei|\braekuur", "et": r"\brahe", "lv": r"\bkrusa", "lt": r"\bkrus", "is": r"\bhagl", "he": r"ברד"}
NIVEL = {"1": 0, "2": 2, "3": 3, "4": 4}      # verde não é aviso; amarelo, laranja e vermelho viram 2, 3 e 4
DWD = "https://opendata.dwd.de/weather/crowdsourcing/warnwetter/"
PEDRA_DWD = {"HAGEL_UNTER_1CM": 7, "HAGEL_1CM": 10, "HAGEL_2CM": 20, "HAGEL_3CM": 30, "HAGEL_5CM": 50, "HAGEL_7CM": 70, "HAGEL_GROESSER_7CM": 70, "HAGEL_UEBER_7CM": 70}


@lru_cache(1)
def areas():
    d = json.loads((CONFIG / "areas_europa.json").read_text("utf-8"))
    return d["areas"], d["apelidos"]


def _cap_poligono(t):
    """CAP escreve 'lat,lon lat,lon'; GeoJSON quer [lon, lat]."""
    p = [[float(x) for x in par.split(",")][::-1] for par in t.split()]
    if p and p[0] != p[-1]:
        p.append(p[0])
    return [p] if len(p) >= 4 else None


def geometria(lista):
    """Junta as áreas do aviso num MultiPolygon e devolve também os nomes."""
    cad, apelidos = areas()
    nomes, partes, vistos = [], [], set()
    for a in lista:
        nomes.append(a.get("areaDesc") or "")
        achou = False
        for g in a.get("geocode") or []:
            c = apelidos.get(g["value"], g["value"])
            if c in cad:
                achou = True
                if c not in vistos:
                    vistos.add(c)
                    partes += cad[c]["geo"]
        if not achou:
            pol = a.get("polygon") or []
            for t in [pol] if isinstance(pol, str) else pol:
                p = _cap_poligono(t)
                if p:
                    partes += simplificar({"type": "Polygon", "coordinates": p}, 0.02, 2, 0)["coordinates"]
    return ", ".join(dict.fromkeys(filter(None, nomes))), {"type": "MultiPolygon", "coordinates": partes} if partes else None


def cita_granizo(info):
    texto = simples(f"{info.get('event') or ''} {info.get('headline') or ''} {info.get('description') or ''}")
    if re.search(r"no hail|sin granizo", texto):
        return False
    lingua = (info.get("language") or "en")[:2].lower()
    return bool(re.search(GRANIZO.get(lingua, GRANIZO["en"]), texto) or re.search(GRANIZO["en"], texto))


def interpretar(corpo, pais, agora):
    saida, substituidos = [], set()
    alertas = json.loads(corpo).get("warnings") or []
    for w in alertas:
        for ref in re.split(r"\s+", (w.get("alert") or {}).get("references") or ""):
            if ref.count(",") >= 2:
                substituidos.add(ref.split(",")[1])
    for w in alertas:
        a = w.get("alert") or {}
        infos = a.get("info") or []
        if a.get("msgType") == "Cancel" or a.get("status", "Actual") != "Actual" or a.get("identifier") in substituidos or not infos:
            continue
        grupos = {}
        for i in infos:                            # o mesmo aviso vem repetido em várias línguas
            grupos.setdefault((i.get("onset"), i.get("expires"), json.dumps([x.get("areaDesc") for x in i.get("area") or []] if len(infos) > 4 else 0)), []).append(i)
        for k, g in enumerate(grupos.values()):
            i = next((x for x in g if x.get("area")), None)
            if not i or not i.get("expires"):
                continue
            par = {p["valueName"]: p["value"] for x in g for p in x.get("parameter") or [] if isinstance(p, dict) and "valueName" in p}
            nivel = NIVEL.get(par.get("awareness_level", "")[:1], 0)
            granizo = any(cita_granizo(x) for x in g)
            if not nivel or not (granizo or par.get("awareness_type", "").startswith("3")) or i.get("responseType") == ["AllClear"]:
                continue
            fim = datetime.fromisoformat(i["expires"])
            if fim < agora:
                continue
            nomes, geo = geometria(i["area"])
            saida.append({"id": f"ma-{pais}-{w.get('uuid') or a['identifier']}-{k}"[:90], "fonte": "meteoalarm", "pais": pais, "granizo": granizo, "nivel": nivel, "evento": (i.get("event") or "")[:80],
                          "inicio": i.get("onset") or i.get("effective") or a["sent"], "fim": i["expires"], "emitido": a["sent"], "area": nomes[:240], "url": f"https://meteoalarm.org/en/live/region/{pais if pais != 'GB' else 'UK'}",
                          "orgao": i.get("senderName") or "", "geo": geo})
    return saida


def avisos(agora):
    """Devolve (avisos, países que falharam)."""
    def um(p):
        try:
            # O arquivo completo chega a 8 MB por país: só é baixado quando a lista leve cita trovoada ou granizo.
            if not re.search(r"(?i)thunder|hail|<cap:event>[^<]*(?:torment|orage|gewitter|temporal|granizo)", baixar(LEVE + p[0], tentativas=2, limite=60)):
                return p[1], [], None
            return p[1], interpretar(baixar(URL + p[0], tentativas=2, limite=90), p[1], agora), None
        except Exception as e:
            return p[1], [], str(e)[:120]
    saida, falhas = [], []
    with ThreadPoolExecutor(8) as ex:
        for pais, lista, erro in ex.map(um, PAISES.items()):
            saida += lista
            if erro:
                falhas.append(f"{pais}: {erro}")
    return saida, falhas


def interpretar_dwd(corpo):
    saida = []
    for f in json.loads(corpo)["features"]:
        p = f["properties"]
        if p.get("category") != "HAGEL" or p.get("deleted") or not f.get("geometry"):
            continue
        lon, lat = (round(c, 2) for c in f["geometry"]["coordinates"][:2])      # 1 km de folga: é gente, não estação
        q = datetime.fromtimestamp(p["timestamp"] / 1000, UTC)
        dia, hora = local(q, lat, lon)
        saida.append(relato(f"dwd-{p['meldungId']}", dia, hora, "DE", "", p.get("place") or "", lat, lon, PEDRA_DWD.get(p.get("auspraegung")), "dwd"))
    return saida


def dwd(dias, com_atual=True):
    """Relatos de granizo feitos no aplicativo oficial WarnWetter. O arquivo do dia sai no dia seguinte."""
    nomes = [f"{d:%Y}/opendata_wettermeldung_{d:%Y%m%d}.geojson.bz2" for d in dias]
    def um(n):
        try:
            return interpretar_dwd(bz2.decompress(baixar(DWD + n, tentativas=2, limite=60, binario=True)))
        except Exception as e:
            return e
    if com_atual:
        nomes.append("opendata_wettermeldung_LATEST.geojson.bz2")
    with ThreadPoolExecutor(4) as ex:
        r = list(ex.map(um, nomes))
    bons = [x for x in r if isinstance(x, list)]
    if not bons:
        raise RuntimeError(str(r[-1])[:140] if r else "sem arquivos")
    return [x for lote in bons for x in lote]
