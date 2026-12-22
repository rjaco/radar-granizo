"""Acha a cidade citada num título de jornal, em qualquer país com cadastro (GeoNames)."""
import json, re
from functools import lru_cache
from .lugares import CONFIG, simples

# Nomes de cidade que também são palavra comum em manchete de tempo.
COMUNS = set("""regen wetter sturm norden suden osten westen baden weiden singen warm kalt berg burg wald auto autos stadt region ernte haus hause essen lage moment mitte
norte centro victoria progreso libertad esperanza independencia florida navidad tarde noche granizo tormenta lluvia viento union paso campo puerto valle costa sierra laguna colonia rosario
vento mare meta nord sud ovest terme monte lago isola citta neve grandine italia natale capo castello porto villa villanueva san santa santo saint sainte
orage grele vent pluie centre ville nord ouest est mans tour tours val bourg pont france russia roma dorf meer strand nacht montag dienstag mittwoch donnerstag freitag samstag sonntag
pole gora most grad burza wieczor polska dolny slask mazury kraj deszcz kosovo hail storm north south east west central reading bath sale sandy rugby street mold ware wells battle beer
lunes martes miercoles jueves viernes sabado domingo lunedi martedi giovedi venerdi este oeste mexico espana argentina chile america europa europe estado ciudad capital pueblo barrio zona
dolu buyuk kara orta merkez yeni град гроза буря центр север юг восток запад город области море река лето""".split())


@lru_cache(1)
def _dados():
    return json.loads((CONFIG / "cidades.json").read_text("utf-8"))


@lru_cache(None)
def _indice(pais):
    r = {}
    for nome, lat, lon, uf, pop, nomes in _dados()["cidades"].get(pais, []):
        for n in nomes:
            if n not in r or pop > r[n]["pop"]:
                r[n] = {"lugar": nome, "lat": lat, "lon": lon, "uf": uf, "pop": pop, "pais": pais}
    return r


@lru_cache(None)
def regioes(pais):
    return {simples(re.sub(r"(?i)\b(?:province|region|oblast|county|voivodeship|state|department|kraj)\b", "", n)).strip(): n for n in _dados()["regioes"].get(pais, [])}


def achar(titulo, paises):
    """(cidades, região) citadas no título. Para no primeiro país em que achar cidade; o maior nome vence."""
    palavras = re.findall(r"[^\W\d_]+(?:-[^\W\d_]+)*", re.sub(r"[’'`´]", " ", titulo))
    limpas = [simples(p) for p in palavras]
    regiao = None
    for pais in paises:
        indice, regs, achadas, i = _indice(pais), regioes(pais), [], 0
        while i < len(palavras):
            for n in range(min(4, len(palavras) - i), 0, -1):
                nome = " ".join(limpas[i:i + n])
                if len(nome) < 4 or not palavras[i][:1].isupper() or not palavras[i + n - 1][:1].isupper():
                    continue
                antes = " ".join(limpas[max(0, i - 4):i])
                provincia = re.search(r"\b(?:provincia|province|region|regione|regiao|estado|norte|sur|sul|nord|sud|noroeste|noreste|interior|departamento|land|kreis|zona|alrededores|powiat|województwo)(?: de| di| del| della| do| da| of| von)?(?: la)?$", antes)
                c = indice.get(nome)
                if c and nome not in COMUNS and not provincia:
                    if nome in regs:                          # Puebla, Mendoza, Córdoba: cidade ou estado?
                        regiao = regiao or (pais, regs[nome])
                        if simples(c["uf"]) != nome and simples(c["uf"]) != simples(regs[nome]):
                            break                             # Entre Ríos é província; a vila homônima fica em outro lugar
                        c = dict(c, aprox=True)
                    if c["lugar"] not in [a["lugar"] for a in achadas]:
                        achadas.append(c)
                    i += n - 1
                    break
                if nome in regs:
                    regiao = regiao or (pais, regs[nome])
                    i += n - 1
                    break
            i += 1
        if achadas:
            certas = [a for a in achadas if not a.get("aprox")]
            return (certas or achadas)[:3], regiao
    return [], regiao
