"""Fuso, país, medidas e o formato único dos relatos de granizo."""
import json, re
from datetime import timedelta, timezone
from functools import lru_cache
from zoneinfo import ZoneInfo
from .lugares import CONFIG, dentro, km, simples

UTC = timezone.utc
POLEGADA = 25.4
MAIOR_PEDRA = 210      # mm; o recorde medido é de 203 mm (Vivian, EUA, 2010). Acima disso é erro de digitação
# Estes códigos do cadastro de aeroportos não são ISO: vale o contorno do país.
CODIGO_RUIM = {"UN", "  ", "iS", "CM", "IO", "TU", "GH", "KM", "NF"}
# O GDELT usa códigos FIPS, que parecem ISO mas trocam muitos países.
FIPS = dict(p.split(":") for p in """AS:AU AU:AT BO:BY BH:BZ BL:BO BK:BA BF:BS BU:BG BM:MM BY:BI CB:KH CD:TD CI:CL CH:CN CJ:KY CG:CD CF:CG CS:CR IV:CI CT:CF EZ:CZ DA:DK DR:DO
DO:DM EN:EE EI:IE ES:SV EK:GQ GG:GE GM:DE GB:GA GA:GM GJ:GD GV:GN HA:HT HO:HN IC:IS IS:IL IZ:IQ JA:JP KN:KP KS:KR KU:KW KV:XK LG:LV LE:LB LH:LT LT:LS LI:LR LY:LY LO:SK MA:MG
MI:MW MP:MU MG:MN MO:MA MJ:ME MU:OM MB:MQ NU:NI NG:NE NI:NG NH:VU PA:PY PM:PA PO:PT PP:PG PC:PN RI:RS RP:PH RS:RU RQ:PR SF:ZA SG:SN SN:SG SP:ES SR:SA SU:SD SW:SE SZ:CH SV:SJ TI:TJ TU:TR TX:TM
TD:TT TS:TN TN:TO TO:TG TZ:TZ UP:UA UK:GB VM:VN VI:VG VT:VA WA:NA WZ:SZ YM:YE ZA:ZM ZI:ZW AJ:AZ SE:SC AG:DZ AC:AG AN:AD AY:AQ BA:BH BG:BD BP:SB BX:BN CE:LK CN:KM CW:CK DJ:DJ""".split())
EUROPA = set("AL AD AT BA BE BG BY CH CY CZ DE DK EE ES FI FO FR GB GG GI GR HR HU IE IM IS IT JE LI LT LU LV MC MD ME MK MT NL NO PL PT RO RS RU SE SI SK SM TR UA VA XK".split())
AMERICA_SUL = set("AR BO BR CL CO EC FK GF GY PE PY SR UY VE".split())


def pais_fips(c):
    return FIPS.get(c, c)


@lru_cache(1)
def _contornos():
    r = []
    for p in json.loads((CONFIG / "contornos.json").read_text("utf-8"))["paises"]:
        for parte in p["geo"] if p["pais"] != "-99" else []:
            xs, ys = [c[0] for c in parte[0]], [c[1] for c in parte[0]]
            r.append((min(xs), min(ys), max(xs), max(ys), p["pais"], {"type": "Polygon", "coordinates": parte}))
    return r


@lru_cache(20000)
def pais_do_ponto(lat, lon):
    for x0, y0, x1, y1, pais, geo in _contornos():
        if x0 <= lon <= x1 and y0 <= lat <= y1 and dentro(lat, lon, geo):
            return pais
    return None


@lru_cache(1)
def cadastro():
    """{sigla: (nome, lat, lon, pais, uf, fuso)}"""
    r = {}
    for sigla, nome, lat, lon, pais, uf, fuso in json.loads((CONFIG / "aeroportos_mundo.json").read_text("utf-8")):
        r[sigla] = (nome, lat, lon, (pais_do_ponto(lat, lon) or "") if pais in CODIGO_RUIM else pais, uf, fuso)
    return r


@lru_cache(1)
def _grade():
    g = {}
    for a in cadastro().values():
        g.setdefault((int(a[1] // 5), int(a[2] // 5)), []).append(a)
    return g


@lru_cache(50000)
def fuso(lat, lon):
    """Fuso horário do aeroporto mais próximo: bom o bastante para saber o dia e a hora locais."""
    for raio in (1, 3, 8):
        perto = [a for i in range(-raio, raio + 1) for j in range(-raio, raio + 1) for a in _grade().get((int(lat // 5) + i, int(lon // 5) + j), ())]
        if perto:
            try:
                return ZoneInfo(min(perto, key=lambda a: km(lat, lon, a[1], a[2]))[5])
            except Exception:
                break
    return timezone(timedelta(hours=round(lon / 15)))


def local(quando_utc, lat, lon):
    """(dia, hora) no relógio de quem estava no lugar."""
    q = quando_utc.astimezone(fuso(round(lat, 1), round(lon, 1)))
    return q.date().isoformat(), q.strftime("%H:%M")


def relato(id, dia, hora, pais, uf, lugar, lat, lon, mm, fonte, **extra):
    """Um relato no formato único. Campos vazios não são guardados."""
    r = {"id": id, "data": dia, "hora": hora, "pais": pais, "uf": uf, "lugar": lugar, "lat": round(lat, 3), "lon": round(lon, 3),
         "mm": round(mm) if mm and mm <= MAIOR_PEDRA else None, "fonte": fonte, **extra}
    return {k: v for k, v in r.items() if v is not None and v is not False and v != "" and v != []}      # 0.0 é latitude válida


# ---- tamanho da pedra, em milímetros ----
OBJETOS = [(r"ervilhas?|guisantes?|peas?|erbsen", 6), (r"bolas? de gude|canicas?|marbles?|murmel\w*|billes?|biglie", 15), (r"avelas?|avellanas?|haselnuss\w*|noisettes?|nocciol\w*|cherr(?:y|ies)|cerez\w*|kirsch\w*|ciliegi\w*", 18),
           (r"moedas?|monedas?|quarters?|coins?|munz\w*", 24), (r"nozes|noz|nuez|nueces|walnuts?|walnuss\w*|noix|noci|noce|orzech\w*|dio", 32), (r"(?:bolas?|pelotas?|balls?) de (?:pingue?-?pongue?|ping-?pong)|ping-?pong(?: ball)?s?", 40),
           (r"golf\w*(?:[ -]?balls?)?", 44), (r"limao|limoes|limon(?:es)?|limes?|zitron\w*", 48), (r"ovos? de codorna", 28), (r"ovos?|huevos?|eggs?|huhnerei\w*|oeufs?|uov[ao]|jaj(?:o|a|ka)", 50), (r"tenis|tennis\w*", 64),
           (r"base-?balls?|beisbol", 70), (r"laranjas?|naranjas?|oranges?|mandarin\w*|arance|arancia", 70), (r"soft-?balls?|toranja|grapefruit\w*", 100)]
TAMANHO = re.compile(r"(?:tamanho|tamano|size[ds]?|gro(?:ss|ß)\w*|taille|grand\w* come|come|wielkosc\w*|como|comme|wie|as big as|maior(?:es)? que)[^.;]{0,24}?\b(?:%s)\b|\b(?:%s)[- ](?:sized?|gross\w*)" % (("|".join(o for o, _ in OBJETOS),) * 2))
CM = re.compile(r"(?<![\d.,])(\d{1,2}(?:[.,]\d)?) ?-?(?:cm|centimet\w*|zentimet\w*|centymetr\w*)\b")
POL = re.compile(r"(?<![\d.,/])(\d(?:\.\d{1,2})?)[- ]?(?:inch(?:es)?|in\b|\")")


def pedra_mm(texto):
    """Tamanho citado no texto: '5 cm', '2-inch', 'do tamanho de bolas de golfe'. Fora de 5 a 160 mm não vale."""
    s = simples(texto or "")
    m = CM.search(s)
    if m:
        v = float(m.group(1).replace(",", ".")) * 10
        # "30 cm de granizo no chão" é camada acumulada, não pedra
        return round(v) if 5 <= v <= 160 and not re.search(r"camada|acumul|capa|schicht|layer|deep|couche|strato|espesor|altura", s) else None
    m = POL.search(s)
    if m and re.search(r"hail|diameter|stone", s):
        v = float(m.group(1)) * POLEGADA
        return round(v) if 5 <= v <= 160 else None
    m = TAMANHO.search(s)
    if m:
        for padrao, mm in OBJETOS:
            if re.search(rf"\b(?:{padrao})\b", m.group()):
                return mm
    return None
