"""Coleta, arquiva em dados/ e gera o site em _site/.

  python -m coletor.principal              coleta tudo e gera o site
  python -m coletor.principal --so-site    só gera o site com o que já está arquivado
  python -m coletor.principal --historico 2016   busca granizo em aeroportos desde o ano informado
"""
import argparse, csv, json, shutil, sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from . import aeroportos, inmet, noticias
from .lugares import BRASILIA, CONFIG, REGIAO, REGIOES_DF, dentro, km, por_codigo, por_nome, simples

RAIZ = Path(__file__).resolve().parent.parent
DADOS, SITE, SAIDA = RAIZ / "dados", RAIZ / "site", RAIZ / "_site"
BRT = timezone(timedelta(hours=-3))
PESO = {"manual": 0, "aeroporto": 1, "noticia": 2}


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


def juntar(antigas, novas):
    """Acrescenta sem duplicar. Notícias da mesma cidade em dias vizinhos viram um caso só, com vários links."""
    r = {o["id"]: o for o in antigas}
    for n in sorted(novas, key=lambda o: o["data"]):
        alvo = r.get(n["id"])
        if not alvo and n["fonte"] == "noticia":
            dia = date.fromisoformat(n["data"])
            alvo = next((o for o in r.values() if o["fonte"] == "noticia" and o["ibge"] == n["ibge"] and o["local"] == n["local"]
                         and abs((date.fromisoformat(o["data"]) - dia).days) <= 1), None)
        if not alvo:
            r[n["id"]] = n
            continue
        urls = {l["url"] for l in alvo["links"]}
        alvo["links"] += [l for l in n["links"] if l["url"] not in urls][:max(0, 8 - len(urls))]
        alvo["pedra"] = alvo["pedra"] or n["pedra"]
        alvo["carros_citados"] = alvo["carros_citados"] or n["carros_citados"]
        if n["fonte"] == "aeroporto":
            alvo["hora"] = min(alvo["hora"], n["hora"])
            alvo["rajada_kmh"] = max(filter(None, (alvo["rajada_kmh"], n["rajada_kmh"])), default=None)
    return sorted(r.values(), key=lambda o: (o["data"], o["id"]))


def manuais():
    """dados/manual.csv: casos que vocês souberam por fora (cliente, WhatsApp, oficina parceira)."""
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
        m, local = ops[0], l.get("local") or None
        lat, lon = REGIOES_DF.get(local, (m["lat"], m["lon"])) if m["ibge"] == BRASILIA else (m["lat"], m["lon"])
        link = l.get("link", "")
        saida.append({"id": f"manual-{m['ibge']}-{simples(local or '').replace(' ', '')}-{dia}", "data": dia, "hora": l.get("hora") or None, "ibge": m["ibge"],
                      "local": local, "lat": lat, "lon": lon, "fonte": "manual", "pedra": l.get("pedra") or None, "carros_citados": simples(l.get("carros", "")) == "sim",
                      "rajada_kmh": None, "nota": l.get("observacao") or None,
                      "links": [{"titulo": l.get("titulo") or "Fonte", "url": link}] if link.startswith(("http://", "https://")) else []})
    return saida


def montar_site(estado, agora, previa=False):
    ignorar = {l.split("#")[0].strip() for l in (DADOS / "ignorar.txt").read_text("utf-8").splitlines()} if (DADOS / "ignorar.txt").exists() else set()
    avisos = {}
    for p in sorted((DADOS / "avisos").glob("*.json")):
        avisos.update(ler(p, {}))
    casos = [dict(o) for o in ler(DADOS / "ocorrencias.json", []) + manuais() if o["id"] not in ignorar]
    com_granizo = [a for a in avisos.values() if a["granizo"]]
    inicio_arquivo = estado.get("inicio_arquivo_avisos")
    for o in casos:
        m = por_codigo()[o["ibge"]]
        o.update(municipio=m["nome"], uf=m["uf"], regiao=REGIAO[m["uf"]], carros=m["carros"], km=round(km(o["lat"], o["lon"], -15.7942, -47.8822)))
        # "tinha aviso" só faz sentido a partir do dia em que começamos a guardar avisos
        o["avisado"] = None if not inicio_arquivo or o["data"] < inicio_arquivo else any(
            a["inicio"][:10] <= o["data"] <= a["fim"][:10] and dentro(o["lat"], o["lon"], a["geo"]) for a in com_granizo)
    casos.sort(key=lambda o: (o["data"], -PESO[o["fonte"]]), reverse=True)
    tempestades = [dict(t, municipio=por_codigo()[t["ibge"]]["nome"], uf=por_codigo()[t["ibge"]]["uf"], regiao=REGIAO[por_codigo()[t["ibge"]]["uf"]],
                        km=round(km(t["lat"], t["lon"], -15.7942, -47.8822))) for t in ler(DADOS / "tempestades.json", [])]
    limite = agora.strftime("%Y-%m-%d %H:%M")
    ativos = [a for i, a in avisos.items() if i in set(estado.get("inmet_ativos", [])) and a["fim"] >= limite]

    if SAIDA.exists():
        shutil.rmtree(SAIDA)
    shutil.copytree(SITE, SAIDA)
    d = SAIDA / "dados"
    d.mkdir()
    (d / "painel.json").write_text(json.dumps({"gerado_em": agora.isoformat(timespec="minutes"), "previa": previa, "fontes": estado.get("fontes", {}), "inicio_arquivo_avisos": inicio_arquivo,
        "total_avisos_arquivados": len(avisos), "avisos": sorted(ativos, key=lambda a: (a["inicio"], a["nivel"])), "tempestades": tempestades}, ensure_ascii=False, separators=(",", ":")), "utf-8")
    (d / "ocorrencias.json").write_text("[\n" + ",\n".join(json.dumps(o, ensure_ascii=False, separators=(",", ":")) for o in casos) + "\n]\n", "utf-8")
    for f in ("municipios.json", "estados.json"):
        shutil.copy(CONFIG / f, d / f)
    with (d / "granizo.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow("data hora municipio uf regiao local km_de_brasilia carros_na_cidade fonte pedra carros_citados rajada_kmh tinha_aviso link".split())
        seguro = lambda v: "'" + v if isinstance(v, str) and v[:1] in "=+@" else v
        for o in casos:
            w.writerow([seguro(v) for v in (o["data"], o["hora"] or "", o["municipio"], o["uf"], o["regiao"], o["local"] or "", o["km"], o["carros"], o["fonte"], o["pedra"] or "",
                        "sim" if o["carros_citados"] else "", o["rajada_kmh"] or "", {True: "sim", False: "não", None: ""}[o["avisado"]], o["links"][0]["url"] if o["links"] else "")])
    print(f"site: {len(casos)} casos de granizo, {len(ativos)} avisos ativos, {len(avisos)} avisos arquivados")


def coletar(estado, agora):
    fontes, mudou = estado.setdefault("fontes", {}), False

    def registrar(nome, ok, detalhe, erro=None):
        f = fontes.setdefault(nome, {"ultimo_ok": None})
        f.update(ok=ok, detalhe=detalhe, erro=erro)
        if ok:
            f["ultimo_ok"] = agora.isoformat(timespec="minutes")
        print(("ok    " if ok else "FALHA ") + nome + ": " + (detalhe if ok else erro))

    try:
        novos = inmet.coletar()
        por_mes = {}
        for i, a in novos.items():
            por_mes.setdefault(a["inicio"][:7], {})[i] = a
        for mes, lote in por_mes.items():
            p = DADOS / "avisos" / f"{mes}.json"
            tudo = ler(p, {})
            tudo.update(lote)
            mudou |= gravar(p, dict(sorted(tudo.items(), key=lambda x: int(x[0]))))
        if estado.get("inmet_ativos") != sorted(novos):
            estado["inmet_ativos"], mudou = sorted(novos), True
        estado.setdefault("inicio_arquivo_avisos", agora.date().isoformat())
        registrar("INMET", True, f"{len(novos)} avisos de tempestade")
    except Exception as e:
        registrar("INMET", False, "", str(e)[:160])

    casos = ler(DADOS / "ocorrencias.json", [])
    try:
        hoje = datetime.now(timezone.utc).date()
        gr, ts = aeroportos.interpretar(aeroportos.boletins(hoje - timedelta(days=3), hoje + timedelta(days=1)))
        casos = juntar(casos, gr)
        velhas = [t for t in ler(DADOS / "tempestades.json", []) if t["data"] >= (agora.date() - timedelta(days=60)).isoformat()]
        mudou |= gravar(DADOS / "tempestades.json", juntar(velhas, ts))
        registrar("Aeroportos", True, f"{len(gr)} com granizo nos últimos 3 dias")
    except Exception as e:
        registrar("Aeroportos", False, "", str(e)[:160])

    achados, rel = noticias.coletar()
    bons = [r for r in rel if r["ok"]]
    for r in rel:
        if not r["ok"]:
            print("   feed fora do ar:", r["nome"], "-", r["erro"])
    if bons:
        casos = juntar(casos, achados)
        registrar("Notícias", True, f"{len(bons)} de {len(rel)} jornais lidos")
    else:
        registrar("Notícias", False, "", "nenhum jornal respondeu")
    mudou |= gravar(DADOS / "ocorrencias.json", casos)
    return mudou


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--so-site", action="store_true")
    a.add_argument("--previa", action="store_true", help="marca o site como cópia parada")
    a.add_argument("--historico", type=int, metavar="ANO")
    a = a.parse_args()
    agora = datetime.now(BRT)
    p_estado = DADOS / "estado.json"
    estado = ler(p_estado, {})
    if a.historico:
        for ano in range(a.historico, agora.year + 1):
            linhas = []
            for mes in range(1, 13, 3):                      # trimestres: pedidos menores e mais confiáveis
                ini, fim = date(ano, mes, 1), date(ano + (mes == 10), (mes + 3 - 1) % 12 + 1, 1)
                if ini <= agora.date():
                    linhas += [l for l in aeroportos.boletins(ini, fim) if "G" in l[2] or "TS" in l[2]]
            gr, ts = aeroportos.interpretar(linhas)
            gravar(DADOS / "ocorrencias.json", juntar(ler(DADOS / "ocorrencias.json", []), gr))
            rec = [t for t in ts if t["data"] >= (agora.date() - timedelta(days=60)).isoformat()]
            gravar(DADOS / "tempestades.json", juntar(ler(DADOS / "tempestades.json", []), rec))
            print(ano, len(gr), "dias com granizo em aeroportos", flush=True)
    falhou = False
    if not a.so_site and not a.historico:
        mudou = coletar(estado, agora)
        falhou = not any(f["ok"] for f in estado["fontes"].values())
        # Para não criar um commit por hora à toa, o estado só é salvo quando algo mudou ou passou quase um dia.
        salvo = estado.get("salvo_em")
        if mudou or not salvo or agora - datetime.fromisoformat(salvo) > timedelta(hours=20):
            estado["salvo_em"] = agora.isoformat(timespec="minutes")
            gravar(p_estado, estado)
    if (a.so_site or a.historico) and estado.get("salvo_em"):      # sem coleta nova, o painel mostra a hora da última
        agora = datetime.fromisoformat(estado["salvo_em"])
    montar_site(estado, agora, a.previa)
    if falhou:
        sys.exit("Todas as fontes falharam: o GitHub vai avisar por e-mail.")


if __name__ == "__main__":
    main()
