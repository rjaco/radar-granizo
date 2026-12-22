"""Avisos da Argentina e do Paraguai (direto) e do México e demais países pelo índice mundial da OMM."""
import json, re
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from .europa import _cap_poligono
from .lugares import CONFIG, simples
from .mundo import EUROPA, UTC
from .montar_mundo import simplificar
from .rede import baixar

CAP = {"AR": "https://ssl.smn.gob.ar/CAP/AR.php", "PY": "https://cap-sources.s3.amazonaws.com/py-dmh-es/rss.xml"}
SITE = {"AR": "https://www.smn.gob.ar/alertas", "PY": "https://www.meteorologia.gov.py/avisos/", "MX": "https://smn.conagua.gob.mx/es/pronosticos/avisos"}
OMM = "https://severeweather.wmo.int/v2/json/wmo_all.json"
TROVOADA = re.compile(r"torment|tempestade|graniz|\bhail|thunder|orage|\bgrel")
GRANIZO = re.compile(r"graniz|\bhail|\bgrel")
SEVERIDADE = {"Extreme": 4, "Severe": 3, "Moderate": 2, "Minor": 1, "Unknown": 1}
ESTADOS_MX = dict(p.split(":") for p in """AGS:AGU BC:BCN BCS:BCS CAMP:CAM CHIS:CHP CHIH:CHH CDMX:DIF COAH:COA COL:COL DGO:DUR GTO:GUA GRO:GRO HGO:HID JAL:JAL MEX:MEX EDOMEX:MEX EDOMEX.:MEX MICH:MIC MOR:MOR
NAY:NAY NL:NLE OAX:OAX PUE:PUE QRO:QUE QROO:ROO SLP:SLP SIN:SIN SON:SON TAB:TAB TAMPS:TAM TLAX:TLA VER:VER YUC:YUC ZAC:ZAC""".split())


def ler_cap(corpo, pais, agora):
    r = ET.fromstring(corpo)
    n = lambda e, t: next((x for x in e.iter() if x.tag.split("}")[-1] == t), None)
    v = lambda e, t: (n(e, t).text or "").strip() if n(e, t) is not None else ""
    if v(r, "msgType") == "Cancel" or v(r, "status") != "Actual":
        return None
    i = n(r, "info")
    if i is None or not v(i, "expires") or datetime.fromisoformat(v(i, "expires")) < agora:
        return None
    texto = simples(f"{v(i, 'event')} {v(i, 'headline')} {v(i, 'description')}")
    if not TROVOADA.search(texto):
        return None
    partes = []
    for p in (x for x in i.iter() if x.tag.split("}")[-1] == "polygon" and x.text):
        g = _cap_poligono(p.text)
        if g:
            partes += simplificar({"type": "Polygon", "coordinates": g}, 0.03, 2, 0)["coordinates"]
    return {"id": f"cap-{pais}-{v(r, 'identifier')[-40:]}", "fonte": "cap", "pais": pais, "granizo": bool(GRANIZO.search(texto)), "nivel": SEVERIDADE.get(v(i, "severity"), 1), "evento": v(i, "event")[:80],
            "inicio": v(i, "onset") or v(i, "effective") or v(r, "sent"), "fim": v(i, "expires"), "emitido": v(r, "sent"), "area": ", ".join(filter(None, (v(a, "areaDesc") for a in i.iter() if a.tag.split("}")[-1] == "area")))[:240],
            "orgao": v(i, "senderName"), "url": SITE[pais], "geo": {"type": "MultiPolygon", "coordinates": partes} if partes else None}


def listar_cap(corpo):
    """Endereços dos avisos de tempestade. O servidor argentino responde ora em RSS, ora na versão HTML da mesma lista."""
    itens = []
    for item in re.split(r'<item>|<div class="item">', corpo)[1:]:
        link = re.search(r"<link>\s*(.*?)\s*</link>", item, re.S) or re.search(r'href="([^"]+\.xml)"', item)
        if link and link.group(1).startswith("http") and TROVOADA.search(simples(item)):
            itens.append(link.group(1))
    if not itens and "<rss" not in corpo and 'class="item"' not in corpo:
        raise RuntimeError("a lista de avisos mudou de formato")
    return itens


def avisos_cap(pais, agora):
    itens = listar_cap(baixar(CAP[pais], limite=60))
    def um(u):
        try:
            return ler_cap(baixar(u, tentativas=2, limite=40), pais, agora)
        except Exception as e:
            return e
    with ThreadPoolExecutor(8) as ex:
        r = list(ex.map(um, dict.fromkeys(itens)))
    if r and all(isinstance(x, Exception) for x in r):
        raise RuntimeError(str(r[0])[:140])
    return list({a["id"]: a for a in r if isinstance(a, dict)}.values())


def interpretar_omm(corpo, agora):
    d = json.loads(corpo)
    estados = json.loads((CONFIG / "contornos.json").read_text("utf-8"))["mexico"]
    saida = []
    for x in d.get("items") if isinstance(d, dict) else d:
        origem = (x.get("capURL") or x.get("url") or "").split("/")[0]
        pais = origem[:2].upper()
        texto = simples(f"{x.get('event') or ''} {x.get('headline') or ''}")
        # os demais países já têm fonte direta
        if not re.fullmatch(r"[a-z]{2}-.*", origem) or pais in EUROPA | {"US", "BR", "AR", "PY"} or not TROVOADA.search(texto) or not x.get("expires"):
            continue
        h = lambda t: datetime.strptime(t, "%Y-%m-%d %H:%M:%S").replace(tzinfo=UTC)
        if h(x["expires"]) < agora:
            continue
        partes, area = [], x.get("areaDesc") or ""
        if pais == "MX":
            nomes = []
            for s in re.split(r"[,;y]\s*|\s+", area.upper()):
                e = estados.get(ESTADOS_MX.get(s.strip(" ."), ""))
                if e:
                    nomes.append(e["nome"])
                    partes += e["geo"]
            area = ", ".join(nomes) or area
        saida.append({"id": f"omm-{origem}-{x['id']}"[:90], "fonte": "omm", "pais": pais, "granizo": bool(GRANIZO.search(texto)), "nivel": {4: 4, 3: 3, 2: 2}.get(x.get("s"), 1), "evento": (x.get("event") or "")[:80],
                      "inicio": h(x.get("effective") or x["sent"]).isoformat(), "fim": h(x["expires"]).isoformat(), "emitido": h(x["sent"]).isoformat(), "area": area[:240],
                      "url": SITE.get(pais, "https://severeweather.wmo.int/"), "geo": {"type": "MultiPolygon", "coordinates": partes} if partes else None})
    return saida


def omm(agora):
    return interpretar_omm(baixar(OMM, limite=60), agora)
