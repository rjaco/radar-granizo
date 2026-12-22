"""Junta relatos sem duplicar, agrupa os que falam do mesmo granizo e diz o que está confirmado."""
from datetime import date, timedelta
from .lugares import km, simples

RAIO = 25          # km: relatos do mesmo dia dentro deste raio são o mesmo caso
MORADORES = 3      # quantos moradores precisam relatar a mesma pedra para valer como confirmação
PESO = {"manual": 0, "nws": 1, "aeroporto": 2, "cocorahs": 3, "dwd": 4, "noticia": 5}
OFICIAL = {"nws": "oficial", "aeroporto": "aeroporto", "cocorahs": "voluntario", "manual": "manual"}


def _lugar(r):
    return r.get("pais"), r.get("ibge") or simples(r.get("lugar", "")), r.get("local")


def juntar(antigos, novos):
    """Acrescenta relatos. Notícias do mesmo lugar em dias vizinhos viram um relato só, com vários links."""
    r = {o["id"]: o for o in antigos}
    onde = {}
    for o in r.values():
        if o["fonte"] == "noticia":
            onde.setdefault(_lugar(o), []).append(o)
    for n in sorted(novos, key=lambda o: (o["data"], o["id"])):
        alvo = r.get(n["id"])
        if not alvo and n["fonte"] == "noticia":
            dia = date.fromisoformat(n["data"])
            alvo = next((o for o in onde.get(_lugar(n), []) if abs((date.fromisoformat(o["data"]) - dia).days) <= 1), None)
        if not alvo:
            r[n["id"]] = n = dict(n)
            if n["fonte"] == "noticia":
                onde.setdefault(_lugar(n), []).append(n)
            continue
        urls = {l["u"] for l in alvo.get("links", [])}
        extras = [l for l in n.get("links", []) if l["u"] not in urls][:max(0, 8 - len(urls))]
        if extras:
            alvo["links"] = alvo.get("links", []) + extras
        for c in ("mm", "rajada"):
            if n.get(c):
                alvo[c] = max(alvo.get(c, 0), n[c])
        for c in ("carros", "boletim", "pedra"):
            if n.get(c) and not alvo.get(c):
                alvo[c] = n[c]
        if n["fonte"] == "aeroporto" and n.get("hora"):
            alvo["hora"] = min(alvo.get("hora", "99"), n["hora"])
    return sorted(r.values(), key=lambda o: (o["data"], o["id"]))


def veiculos(links):
    """Quantos jornais diferentes contaram a história com palavras próprias. Cópia do mesmo texto de agência conta uma vez."""
    titulos, sites = set(), set()
    for l in links:
        t = simples(l.get("t", ""))[:60]
        if l.get("v") not in sites and t not in titulos:
            sites.add(l.get("v"))
            titulos.add(t)
    return len(sites)


def confirmar(grupo):
    """Motivos pelos quais o caso está confirmado. Lista vazia: só relatado."""
    fontes = [r["fonte"] for r in grupo]
    motivos = [OFICIAL[f] for f in dict.fromkeys(fontes) if f in OFICIAL]
    links = [l for r in grupo if r["fonte"] == "noticia" for l in r.get("links", [])]
    if fontes.count("dwd") >= MORADORES:
        motivos.append("moradores")
    if veiculos(links) >= 2:
        motivos.append("jornais")
    if not motivos and "dwd" in fontes and links:
        motivos.append("cruzado")
    return motivos


def agrupar(relatos):
    """Relatos -> casos. A âncora é o relato mais confiável e, entre iguais, a maior pedra."""
    por_dia = {}
    for r in relatos:
        por_dia.setdefault((r["pais"], r["data"]), []).append(r)
    grupos = {}
    for (pais, dia), lista in sorted(por_dia.items(), key=lambda x: x[0]):
        meus = grupos.setdefault((pais, dia), [])
        ontem = grupos.get((pais, (date.fromisoformat(dia) - timedelta(days=1)).isoformat()), [])
        for r in sorted(lista, key=lambda r: (PESO[r["fonte"]], -r.get("mm", 0), r["id"])):
            # jornal costuma publicar no dia seguinte: a notícia entra no caso da véspera, se houver um ao lado
            tentar = meus + (ontem if r["fonte"] == "noticia" else [])
            alvo = None
            for g in tentar:
                a = g[0]
                if abs(a["lat"] - r["lat"]) > 0.3 or (a.get("local") != r.get("local") and a["fonte"] == r["fonte"]):
                    continue
                if km(a["lat"], a["lon"], r["lat"], r["lon"]) <= RAIO:
                    alvo = g
                    break
            if alvo is not None:
                alvo.append(r)
            else:
                meus.append([r])
    return [g for lista in grupos.values() for g in lista]


def resumir(grupo):
    """Formato curto que o site lê. Campo vazio não vai."""
    a = grupo[0]
    medidos = [r["mm"] for r in grupo if r.get("mm") and r["fonte"] != "dwd"]
    # Entre moradores vale o segundo maior tamanho: um exagero sozinho não vira recorde.
    moradores = sorted((r["mm"] for r in grupo if r.get("mm") and r["fonte"] == "dwd"), reverse=True)
    medidos += moradores[1:2] if len(moradores) >= MORADORES else moradores[:1]
    links, urls = [], set()
    for r in grupo:
        for l in r.get("links", []):
            if l["u"] not in urls and len(links) < 8:
                urls.add(l["u"])
                links.append(l)
    fontes = {}
    for r in grupo:
        fontes[r["fonte"]] = fontes.get(r["fonte"], 0) + 1
    c = {"id": a["id"], "d": a["data"], "h": min((r["hora"] for r in grupo if r.get("hora")), default=None), "p": a["pais"], "u": a.get("uf"), "l": a.get("lugar"), "b": a.get("local"), "y": a["lat"], "x": a["lon"],
         "mm": max(medidos, default=None), "n": len(grupo) if len(grupo) > 1 else None, "f": fontes, "c": confirmar(grupo), "k": links, "car": any(r.get("carros") for r in grupo),
         "v": max((r.get("rajada", 0) for r in grupo), default=0), "met": a.get("boletim"), "ap": a.get("aprox"), "ibge": a.get("ibge"), "obs": a.get("nota"), "cond": a.get("condado")}
    return {k: v for k, v in c.items() if v not in (None, "", [], 0, False)}
