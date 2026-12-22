"""Monta os cadastros do mundo em config/. Só precisa rodar de novo se um cadastro oficial mudar.

  python -m coletor.montar_mundo PASTA_DE_RASCUNHO

aeroportos_mundo.json   estações com boletim METAR (Iowa Environmental Mesonet)
areas_europa.json       áreas oficiais de aviso da MeteoAlarm, com contorno simplificado
contornos.json          países e estados do México (Natural Earth, domínio público)
cidades.json            cidades com 5 mil habitantes ou mais (GeoNames, CC BY 4.0): acha no mapa a cidade citada num título
"""
import csv, io, json, re, sys, zipfile
from pathlib import Path
from .lugares import simples
from .rede import baixar

CONFIG = Path(__file__).resolve().parent.parent / "config"
IEM = "https://mesonet.agron.iastate.edu/geojson/network/AZOS.geojson"
MA = "https://gitlab.com/meteoalarm-pm-group/documents/-/raw/master/MeteoAlarm_Geocodes{}_2026_11_13.{}"
GN = "https://download.geonames.org/export/dump/"
ESCRITA = {**dict.fromkeys("RU UA BG RS MK BY KZ ME".split(), "а-яёіїєґђјљњћџѓќ"), **dict.fromkeys(["GR", "CY"], "α-ω")}
NE = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_{}.geojson"


def reduzir(anel, tol):
    """Douglas-Peucker sem recursão: tira pontos que mudam o traço menos que `tol` graus."""
    if len(anel) < 5:
        return anel
    fica, pilha = {0, len(anel) - 1}, [(0, len(anel) - 1)]
    if anel[0] == anel[-1]:                       # anel fechado: divide no ponto mais distante do começo
        m = max(range(len(anel)), key=lambda i: (anel[i][0] - anel[0][0]) ** 2 + (anel[i][1] - anel[0][1]) ** 2)
        fica.add(m)
        pilha = [(0, m), (m, len(anel) - 1)]
    while pilha:
        a, b = pilha.pop()
        (x1, y1), (x2, y2) = anel[a][:2], anel[b][:2]
        dx, dy = x2 - x1, y2 - y1
        n = (dx * dx + dy * dy) ** 0.5 or 1e-12
        pior, onde = 0, None
        for i in range(a + 1, b):
            d = abs(dy * (anel[i][0] - x1) - dx * (anel[i][1] - y1)) / n
            if d > pior:
                pior, onde = d, i
        if onde and pior > tol:
            fica.add(onde)
            pilha += [(a, onde), (onde, b)]
    return [anel[i] for i in sorted(fica)]


def simplificar(geo, tol=0.02, casas=2, minimo=0.02):
    """Devolve MultiPolygon leve. Ilhas menores que `minimo` graus somem, menos a maior parte da área."""
    partes = geo["coordinates"] if geo["type"] == "MultiPolygon" else [geo["coordinates"]]
    tam = lambda p: (max(c[0] for c in p[0]) - min(c[0] for c in p[0])) * (max(c[1] for c in p[0]) - min(c[1] for c in p[0]))
    partes = sorted(partes, key=tam, reverse=True)
    saida = []
    for i, p in enumerate(partes):
        if i and tam(p) < minimo ** 2:
            continue
        aneis = []
        for k, anel in enumerate(p):
            r = [[round(c[0], casas), round(c[1], casas)] for c in reduzir(anel, tol)]
            r = [c for j, c in enumerate(r) if not j or c != r[j - 1]]
            if len(r) >= 4:
                aneis.append(r)
            elif k == 0:
                break
        if aneis:
            saida.append(aneis)
    return {"type": "MultiPolygon", "coordinates": saida}


def guardar(nome, obj):
    t = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    (CONFIG / nome).write_text(t + "\n", "utf-8")
    print(nome, len(t) // 1024, "KB")


def main(pasta):
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)

    def pegar(nome, url):
        p = pasta / nome
        if not p.exists():
            p.write_text(baixar(url, limite=300), "utf-8")
        return p.read_text("utf-8")

    linhas = []
    for f in json.loads(pegar("azos.json", IEM))["features"]:
        p, (lon, lat) = f["properties"], f["geometry"]["coordinates"]
        if p["country"] and p["archive_end"] is None:
            linhas.append([p["sid"], p["sname"].strip(), round(lat, 3), round(lon, 3), p["country"], p["state"] if p["country"] == "US" else "", p["tzname"]])
    guardar("aeroportos_mundo.json", sorted(linhas))

    apelidos = {}
    for l in csv.DictReader(io.StringIO(pegar("apelidos.csv", MA.format("-Aliases", "csv")))):
        apelidos[l["ALIAS_CODE"]] = l["CODE"]
    areas = {}
    for f in json.loads(pegar("areas.json", MA.format("", "json")))["features"]:
        p = f["properties"]
        areas[p["code"]] = {"nome": p["name"], "pais": p["country"], "geo": simplificar(f["geometry"])["coordinates"]}
    guardar("areas_europa.json", {"areas": areas, "apelidos": {a: c for a, c in apelidos.items() if c in areas}})

    paises = [{"pais": f["properties"]["ISO_A2_EH"], "geo": simplificar(f["geometry"], 0.1, 1, 0.5)["coordinates"]}
              for f in json.loads(pegar("paises.json", NE.format("50m_admin_0_countries")))["features"]]
    mexico = {f["properties"]["iso_3166_2"][3:]: {"nome": f["properties"]["name"], "geo": simplificar(f["geometry"], 0.03)["coordinates"]}
              for f in json.loads(pegar("estados10.json", NE.format("10m_admin_1_states_provinces")))["features"] if f["properties"]["iso_a2"] == "MX"}
    guardar("contornos.json", {"paises": paises, "mexico": mexico})

    estados = {l.split("\t")[0]: l.split("\t")[1] for l in pegar("admin1CodesASCII.txt", GN + "admin1CodesASCII.txt").splitlines()}
    zipado = pasta / "cities5000.zip"
    if not zipado.exists():
        zipado.write_bytes(baixar(GN + "cities5000.zip", limite=300, binario=True))
    cidades = {}
    for l in zipfile.ZipFile(zipado).read("cities5000.txt").decode("utf-8").splitlines():
        c = l.split("\t")
        pais, pop = c[8], int(c[14] or 0)
        if pais in ("US", "BR") or c[7] == "PPLX":        # EUA têm relatos oficiais; Brasil tem cadastro próprio; PPLX é bairro
            continue
        nomes, letras = [c[1], c[2]], ESCRITA.get(pais)
        for n in c[3].split(","):
            n1 = simples(n)
            if letras and re.fullmatch(rf"[{letras} .'-]{{4,30}}", n1) or pop >= 100000 and re.fullmatch(r"[a-z .'-]{4,30}", n1):
                nomes.append(n)
        nomes = list(dict.fromkeys(simples(n).replace("'", " ").strip() for n in nomes))
        cidades.setdefault(pais, []).append([c[1], round(float(c[4]), 3), round(float(c[5]), 3), estados.get(f"{pais}.{c[10]}", ""), pop, [n for n in nomes if len(n) >= 4][:30]])
    regioes = {}
    for k, n in estados.items():
        if k[:2] not in ("US", "BR"):
            regioes.setdefault(k[:2], []).append(n)
    guardar("cidades.json", {"cidades": cidades, "regioes": regioes})


if __name__ == "__main__":
    main(sys.argv[1])
