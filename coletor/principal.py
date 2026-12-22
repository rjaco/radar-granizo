"""Coleta, arquiva em dados/ e gera o site em _site/.

  python -m coletor.principal              coleta tudo e gera o site
  python -m coletor.principal --so-site    só gera o site com o que já está arquivado
  python -m coletor.principal --historico eua 2016       busca anos anteriores (eua, brasil, mexico, europa ou alemanha)
"""
import argparse, csv, json, re, shutil, sys, time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from . import aeroportos, americas, eua, europa, gdelt, inmet, noticias
from .casos import agrupar, juntar, resumir
from .lugares import BRASILIA, CONFIG, REGIOES_DF, dentro, km, por_codigo, por_nome, simples
from .mundo import EUROPA, UTC, cadastro, local, pedra_mm, relato

RAIZ = Path(__file__).resolve().parent.parent
DADOS, SITE, SAIDA = RAIZ / "dados", RAIZ / "site", RAIZ / "_site"
BRT = timezone(timedelta(hours=-3))
NOMES = set("inmet aeroportos nws cocorahs dwd avisos_eua meteoalarm smn_ar dmh_py omm jornais_br gdelt".split())
DIAS_RECENTES, DIAS_NOTICIAS, DIAS_TEMPESTADE = 92, 45, 14


def ler(p, padrao):
    return json.loads(p.read_text("utf-8")) if p.exists() else padrao


def gravar(p, obj):
    """Um registro por linha: o histórico do Git fica legível. Só grava se mudou."""
    if isinstance(obj, dict) and p.parent.name == "avisos":
        t = "{\n" + ",\n".join(f"{json.dumps(k)}:{json.dumps(v, ensure_ascii=False, separators=(',', ':'))}" for k, v in obj.items()) + "\n}\n"
    elif isinstance(obj, list):
        t = "[\n" + ",\n".join(json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in obj) + "\n]\n"
    else:
        t = json.dumps(obj, ensure_ascii=False, indent=1) + "\n"
    if p.exists() and p.read_text("utf-8") == t:
        return False
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(t, "utf-8")
    tmp.replace(p)
    return True


def guardar_relatos(novos):
    """Arquiva por mês. Lê também o mês vizinho para não duplicar notícia na virada."""
    mudou, por_mes = False, {}
    for r in novos:
        por_mes.setdefault(r["data"][:7], []).append(r)
    for mes, lote in sorted(por_mes.items()):
        p = DADOS / "relatos" / f"{mes}.json"
        antes = (date.fromisoformat(mes + "-01") - timedelta(days=1)).isoformat()[:7]
        vizinho = [r for r in ler(DADOS / "relatos" / f"{antes}.json", []) if r["data"][8:] >= "28"] if any(r["data"].endswith("-01") for r in lote) else []
        ja = {r["id"] for r in vizinho}
        tudo = juntar(vizinho + ler(p, []), lote)
        mudou |= gravar(p, [r for r in tudo if r["id"] not in ja])
    return mudou


def do_brasil(o):
    """Converte uma ocorrência das regras brasileiras (com código do IBGE) para o formato único."""
    m = por_codigo()[o["ibge"]]
    mm = pedra_mm(o["pedra"]) if o.get("pedra") else None
    if o.get("pedra") == "granizo pequeno":
        mm = 4
    links = [{"t": l["titulo"], "u": l["url"], "v": re.sub(r"^https?://(?:www\.)?([^/]+).*", r"\1", l["url"])} for l in o.get("links", [])]
    lugar = o["local"].replace("Aeroporto ", "") if o["fonte"] == "aeroporto" else m["nome"]
    return relato(o["id"], o["data"], o.get("hora"), "BR", m["uf"], lugar, o["lat"], o["lon"], mm, o["fonte"], ibge=o["ibge"], local=o.get("local") if o["fonte"] != "aeroporto" else None,
                  pedra=o.get("pedra"), carros=o.get("carros_citados"), rajada=o.get("rajada_kmh"), boletim=o.get("boletim"), nota=o.get("nota"), links=links)


def migrar():
    """Passa o banco da primeira versão, que era só do Brasil, para o formato novo. Roda uma vez."""
    velho = DADOS / "ocorrencias.json"
    if velho.exists():
        lista = ler(velho, [])
        guardar_relatos([do_brasil(o) for o in lista])
        velho.unlink()
        (DADOS / "tempestades.json").unlink(missing_ok=True)
        print(f"migrados {len(lista)} casos da versão anterior")


def manuais():
    """dados/manual.csv: casos que vocês souberam por fora (cliente, WhatsApp, oficina parceira). Só Brasil."""
    saida, p = [], DADOS / "manual.csv"
    if not p.exists():
        return saida
    for n, l in enumerate(csv.DictReader(p.open(encoding="utf-8-sig")), 2):
        l = {k: (v or "").strip() for k, v in l.items() if k}
        if not l.get("data"):
            continue
        ops = [m for m in por_nome().get(simples(l["municipio"]), []) if m["uf"] == l["uf"].upper()]
        try:
            dia = date.fromisoformat(l["data"]).isoformat()
        except ValueError:
            dia = None
        if not ops or not dia:
            print(f"aviso: manual.csv linha {n} ignorada (confira data AAAA-MM-DD, município e UF)", file=sys.stderr)
            continue
        m, onde = ops[0], l.get("local") or None
        lat, lon = REGIOES_DF.get(onde, (m["lat"], m["lon"])) if m["ibge"] == BRASILIA else (m["lat"], m["lon"])
        link = l.get("link", "")
        saida.append(do_brasil({"id": f"manual-{m['ibge']}-{simples(onde or '').replace(' ', '')}-{dia}", "data": dia, "hora": l.get("hora") or None, "ibge": m["ibge"], "local": onde, "lat": lat, "lon": lon,
                                "fonte": "manual", "pedra": l.get("pedra") or None, "carros_citados": simples(l.get("carros", "")) == "sim", "nota": l.get("observacao") or None,
                                "links": [{"titulo": l.get("titulo") or link, "url": link}] if link.startswith(("http://", "https://")) else []}))
    return saida


def relatos_de_noticias(lista):
    """Só vira ponto no mapa a notícia que afirma que caiu e diz a cidade no título."""
    saida = []
    for n in lista:
        if n["tipo"] != "caiu":
            continue
        for l in n.get("lugares", []):
            dia, _ = local(datetime.fromisoformat(n["quando"]), l["lat"], l["lon"])
            chave = l.get("ibge") or re.sub(r"\W+", "", simples(l["lugar"]))
            prefixo = "noticia" if n["pais"] == "BR" else f"noticia-{n['pais']}"
            saida.append(relato(f"{prefixo}-{chave}-{dia}", dia, None, n["pais"], l.get("uf"), l["lugar"], l["lat"], l["lon"], n.get("mm"), "noticia", ibge=l.get("ibge"), aprox=l.get("aprox"),
                                carros=bool(re.search(r"\b(?:carros?|veiculos?|autos|coches?|vehiculos?|cars?|vehicles?|autom\w+|fahrzeuge?|voitures?|samochod\w*|vozil\w*|arac\w*)\b", simples(n["titulo"]))),
                                links=[{"t": n["titulo"], "u": n["url"], "v": n["veiculo"]}]))
    return saida


# ---------------------------------------------------------------- coleta
def coletar(estado, agora):
    fontes, ate = estado.setdefault("fontes", {}), estado.setdefault("ate", {})
    utc = agora.astimezone(UTC)
    novos, avisos, mudou = [], [], [False]

    def desde(chave, padrao, folga=timedelta(0), teto=timedelta(days=5)):
        t = datetime.fromisoformat(ate[chave]) if chave in ate else utc - padrao
        return max(t - folga, utc - teto)

    def fonte(nome, fazer):
        """Uma fonte fora do ar não derruba as outras."""
        t = time.time()
        f = fontes.setdefault(nome, {"ultimo_ok": None})
        try:
            f.update(ok=True, detalhe=fazer(), erro=None, ultimo_ok=agora.isoformat(timespec="minutes"))
        except Exception as e:
            f.update(ok=False, detalhe="", erro=str(e)[:160] or type(e).__name__)
        print(f"{'ok   ' if f['ok'] else 'FALHA'} {nome}: {f['detalhe'] if f['ok'] else f['erro']} ({time.time() - t:.0f} s)", flush=True)

    def do_inmet():
        achados = inmet.coletar()
        por_mes = {}
        for i, a in achados.items():
            por_mes.setdefault(a["inicio"][:7], {})[i] = a
        for mes, lote in por_mes.items():
            p = DADOS / "avisos" / f"{mes}.json"
            tudo = ler(p, {})
            tudo.update(lote)
            mudou[0] |= gravar(p, dict(sorted(tudo.items(), key=lambda x: int(x[0]))))
        if estado.get("inmet_ativos") != sorted(achados):
            estado["inmet_ativos"], mudou[0] = sorted(achados), True
        estado.setdefault("inicio_arquivo_avisos", agora.date().isoformat())
        return len(achados)

    def dos_aeroportos():
        gr, ts = aeroportos.coletar(desde("aeroportos", timedelta(days=3), timedelta(hours=3)), utc)
        novos.extend(gr)
        limite = (agora.date() - timedelta(days=DIAS_TEMPESTADE)).isoformat()
        velhas = {t["id"]: t for t in ler(DADOS / "tempestades.json", []) if t["data"] >= limite}
        com_granizo = {g["id"].replace("aeroporto-", "tempestade-") for g in gr}
        mudou[0] |= gravar(DADOS / "tempestades.json", [t for t in juntar(velhas.values(), ts) if t["id"] not in com_granizo])
        ate["aeroportos"] = utc.isoformat(timespec="minutes")
        return len(gr)

    def somar(lista):
        novos.extend(lista)
        return len(lista)

    def avisar(lista):
        avisos.extend(lista)
        return len(lista)

    def da_europa():
        lista, falhas = europa.avisos(utc)
        if len(falhas) == len(europa.PAISES):
            raise RuntimeError(falhas[0])
        for f in falhas:
            print("   sem resposta:", f)
        return avisar(lista)

    def dos_jornais_brasileiros():
        achados, rel = noticias.coletar()
        bons = [r for r in rel if r["ok"]]
        for r in rel:
            if not r["ok"]:
                print("   feed fora do ar:", r["nome"], "-", r["erro"])
        if not bons:
            raise RuntimeError("nenhum jornal respondeu")
        return somar([do_brasil(o) for o in achados])

    def do_gdelt():
        lista, lido, falhas = gdelt.coletar(desde("gdelt", timedelta(hours=24), timedelta(minutes=45), timedelta(hours=48)), utc)
        limite = (utc - timedelta(days=DIAS_NOTICIAS)).isoformat()
        velhas = {n["id"]: n for n in ler(DADOS / "noticias.json", []) if n["quando"] >= limite}
        for n in lista:
            velhas.setdefault(n["id"], n)
        mudou[0] |= gravar(DADOS / "noticias.json", sorted(velhas.values(), key=lambda n: (n["quando"], n["id"])))
        somar(relatos_de_noticias(lista))
        ate["gdelt"] = lido.astimezone(UTC).isoformat(timespec="minutes")
        return len(lista)

    hoje, antes = utc.date(), set(fontes)
    fonte("inmet", do_inmet)
    fonte("aeroportos", dos_aeroportos)
    fonte("nws", lambda: somar(eua.relatos(utc - timedelta(days=4), utc)))
    fonte("cocorahs", lambda: somar(eua.cocorahs(hoje - timedelta(days=6), hoje + timedelta(days=1))))
    fonte("dwd", lambda: somar(europa.dwd([hoje - timedelta(days=d) for d in (1, 2, 3)])))
    fonte("avisos_eua", lambda: avisar(eua.avisos()))
    fonte("meteoalarm", da_europa)
    fonte("smn_ar", lambda: avisar(americas.avisos_cap("AR", utc)))
    fonte("dmh_py", lambda: avisar(americas.avisos_cap("PY", utc)))
    fonte("omm", lambda: avisar(americas.omm(utc)))
    fonte("jornais_br", dos_jornais_brasileiros)
    fonte("gdelt", do_gdelt)
    for nome in antes - NOMES:                 # fonte que mudou de nome ou saiu do projeto
        del fontes[nome]
    mudou[0] |= guardar_relatos(novos)
    return mudou[0], avisos


# ---------------------------------------------------------------- site
def juntar_avisos(avisos):
    """O mesmo aviso chega repartido em dezenas de áreas (Argentina, Grécia): junta num só."""
    r = {}
    for a in avisos:
        k = tuple(str(a.get(c)) for c in ("fonte", "pais", "evento", "nivel", "granizo", "inicio", "fim", "mm", "chance"))
        if k not in r:
            r[k] = {c: v for c, v in a.items() if v not in (None, "")}
            continue
        b = r[k]
        if a.get("area") and a["area"] not in b.get("area", ""):
            b["area"] = (b.get("area", "") + "; " + a["area"]).strip("; ")
        if a.get("geo"):
            partes = lambda g: g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
            b["geo"] = {"type": "MultiPolygon", "coordinates": (partes(b["geo"]) if b.get("geo") else []) + partes(a["geo"])}
    for a in r.values():
        if len(a.get("area", "")) > 260:
            a["area"] = a["area"][:257].rsplit(" ", 1)[0] + "…"
    return sorted(r.values(), key=lambda a: (-a["nivel"], a["inicio"]))


def agrupar_noticias(lista):
    """A mesma manchete em vários sites aparece uma vez, com a contagem."""
    r = {}
    for n in sorted(lista, key=lambda n: n["quando"], reverse=True):
        k = simples(n["titulo"])[:70]
        if k in r:
            r[k]["mais"] = r[k].get("mais", 0) + 1
            r[k]["lugares"] = r[k].get("lugares") or n.get("lugares")
        else:
            r[k] = dict(n)
    return [{c: v for c, v in n.items() if v} for n in r.values()]


def montar_site(estado, agora, avisos_mundo=()):
    ignorar = {l.split("#")[0].strip() for l in (DADOS / "ignorar.txt").read_text("utf-8").splitlines()} if (DADOS / "ignorar.txt").exists() else set()
    arquivo = {}
    for p in sorted((DADOS / "avisos").glob("*.json")):
        arquivo.update(ler(p, {}))
    com_granizo = [a for a in arquivo.values() if a["granizo"]]
    inicio = estado.get("inicio_arquivo_avisos")

    relatos = [r for p in sorted((DADOS / "relatos").glob("*.json")) for r in ler(p, [])] + manuais()
    relatos = [r for r in relatos if r["id"] not in ignorar and r["data"] <= (agora.date() + timedelta(days=1)).isoformat()]
    casos = []
    for g in agrupar(relatos):
        c = resumir(g)
        if c["p"] == "BR" and c.get("ibge"):
            m = por_codigo()[c["ibge"]]
            c["fr"] = m["carros"]
            c["km"] = round(km(c["y"], c["x"], -15.7942, -47.8822))
            if c.get("l") != m["nome"]:
                c["mun"] = m["nome"]
            # "tinha aviso" só faz sentido a partir do dia em que começamos a guardar avisos
            if inicio and c["d"] >= inicio:
                c["av"] = int(any(a["inicio"][:10] <= c["d"] <= a["fim"][:10] and dentro(c["y"], c["x"], a["geo"]) for a in com_granizo))
        casos.append(c)
    casos.sort(key=lambda c: (c["d"], c.get("h", ""), c["id"]), reverse=True)

    limite = agora.strftime("%Y-%m-%d %H:%M")
    nivel = {"Perigo Potencial": 2, "Perigo": 3, "Grande Perigo": 4}
    brasil = [{"id": f"inmet-{i}", "fonte": "inmet", "pais": "BR", "granizo": a["granizo"], "nivel": nivel.get(a["nivel"], 2), "evento": a["evento"], "inicio": a["inicio"].replace(" ", "T") + ":00-03:00",
               "fim": a["fim"].replace(" ", "T") + ":00-03:00", "area": re.sub(r"\s*,\s*", ", ", a["areas"] or a["estados"]), "texto": a["riscos"][:400], "url": f"https://avisos.inmet.gov.br/{i}", "geo": a["geo"]}
              for i, a in arquivo.items() if i in set(estado.get("inmet_ativos", [])) and a["fim"] >= limite]
    todos_avisos = juntar_avisos(brasil + list(avisos_mundo))

    # Quantos casos por mês, por país e por estado (Brasil e EUA): alimenta o gráfico da época de granizo.
    resumo = {}
    for c in casos:
        for k in [c["p"]] + ([f"{c['p']}-{c['u']}"] if c["p"] in ("BR", "US") and c.get("u") else []):
            v = resumo.setdefault(k, {}).setdefault(c["d"][:7], [0, 0, 0, 0])
            v[0] += 1
            v[1] += bool(c.get("c"))
            v[2] += c.get("mm", 0) >= 20
            v[3] += c.get("mm", 0) >= 40

    if SAIDA.exists():
        shutil.rmtree(SAIDA)
    shutil.copytree(SITE, SAIDA)
    d = SAIDA / "dados"
    (d / "casos").mkdir(parents=True)

    def escrever(nome, obj):
        if isinstance(obj, list):
            t = "[\n" + ",\n".join(json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in obj) + "\n]\n"
        else:
            t = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
        (d / nome).write_text(t, "utf-8")

    corte = (agora.date() - timedelta(days=DIAS_RECENTES)).isoformat()
    escrever("casos/recentes.json", [c for c in casos if c["d"] >= corte])
    anos = sorted({c["d"][:4] for c in casos}, reverse=True)
    for ano in anos:
        escrever(f"casos/{ano}.json", [c for c in casos if c["d"][:4] == ano])
    escrever("avisos.json", todos_avisos)
    noticias_dias = (agora.astimezone(UTC) - timedelta(days=DIAS_NOTICIAS)).isoformat()
    escrever("noticias.json", agrupar_noticias([n for n in ler(DADOS / "noticias.json", []) if n["quando"] >= noticias_dias]))
    escrever("tempestades.json", ler(DADOS / "tempestades.json", []))
    escrever("contornos.json", [p for p in ler(CONFIG / "contornos.json", {})["paises"]])
    escrever("painel.json", {"gerado_em": agora.isoformat(timespec="minutes"), "coletado_em": estado.get("coletado_em"), "fontes": estado.get("fontes", {}), "anos": anos, "total": len(casos), "resumo": resumo,
                             "inicio_arquivo_avisos": inicio})
    print(f"site: {len(casos)} casos ({sum(1 for c in casos if c.get('c'))} confirmados), {len(todos_avisos)} avisos em vigor")


# ---------------------------------------------------------------- anos anteriores
def historico(de_onde, ano, agora):
    """Busca o passado uma vez, com calma, para não pesar nos serviços públicos."""
    fim_geral = agora.astimezone(UTC)
    for a in range(ano, agora.year + 1):
        ini, fim = datetime(a, 1, 1, tzinfo=UTC), min(datetime(a + 1, 1, 1, tzinfo=UTC), fim_geral)
        total = 0
        if de_onde == "eua":
            lista = eua.relatos(ini, fim)
            time.sleep(2)
            lista += eua.cocorahs(ini, fim)
            guardar_relatos(lista)
            total = len(lista)
        elif de_onde == "alemanha":
            dias = [ini.date() + timedelta(days=i) for i in range((fim.date() - ini.date()).days)]
            lista = europa.dwd(dias, com_atual=False)
            guardar_relatos(lista)
            total = len(lista)
        else:
            paises = {"brasil": {"BR"}, "mexico": {"MX"}, "europa": EUROPA - {"RU"}}[de_onde]
            siglas = sorted(s for s, x in cadastro().items() if x[3] in paises)
            for i in range(0, len(siglas), 60):
                t = ini
                while t < fim:
                    ate = min(fim, t + timedelta(days=92))
                    gr, _ = aeroportos.interpretar(l for l in aeroportos.boletins(t, ate, siglas[i:i + 60]) if len(l) > 2 and l[2])
                    guardar_relatos(gr)
                    total += len(gr)
                    t = ate
                    time.sleep(1)
        print(de_onde, a, total, "relatos", flush=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--so-site", action="store_true")
    p.add_argument("--historico", nargs=2, metavar=("ONDE", "ANO"))
    p = p.parse_args()
    agora = datetime.now(BRT)
    arq = DADOS / "estado.json"
    estado = ler(arq, {})
    migrar()
    if p.historico:
        historico(p.historico[0], int(p.historico[1]), agora)
        return
    avisos, falhou = [], False
    if not p.so_site:
        mudou, avisos = coletar(estado, agora)
        falhou = not any(f["ok"] for f in estado["fontes"].values())
        if not falhou:
            estado["coletado_em"] = agora.isoformat(timespec="minutes")
        # Sem novidade, o estado só vira commit a cada 3 horas: evita dezenas de commits vazios por dia.
        salvo = estado.get("salvo_em")
        if not falhou and (mudou or not salvo or agora - datetime.fromisoformat(salvo) > timedelta(hours=3)):
            estado["salvo_em"] = agora.isoformat(timespec="minutes")
            gravar(arq, estado)
    montar_site(estado, agora, avisos)
    if falhou:
        sys.exit("Todas as fontes falharam: o GitHub vai avisar por e-mail.")


if __name__ == "__main__":
    main()
