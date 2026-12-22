"""Monta os arquivos fixos de config/ (municípios, frota, aeroportos, contornos dos estados).

Só precisa rodar de novo para atualizar a frota, uma vez por ano:  python -m coletor.montar_base
Fontes: IBGE (frota e malha), kelvins/municipios-brasileiros (MIT, coordenadas), IEM e NOAA (aeroportos).
"""
import csv, io, json, time
from pathlib import Path
from .rede import baixar

CONFIG = Path(__file__).resolve().parent.parent / "config"
GH = "https://raw.githubusercontent.com/kelvins/municipios-brasileiros/main/csv/"
IBGE = "https://servicodados.ibge.gov.br/api/"


def indicadores_de_carro():
    arvore = json.loads(baixar(IBGE + "v1/pesquisas/22/indicadores"))
    achados = {}
    def anda(n):
        for x in n:
            if x["indicador"] in ("Automóvel", "Caminhonete", "Camioneta", "Utilitário"):
                achados[x["indicador"]] = x["id"]
            anda(x.get("children") or [])
    anda(arvore)
    return achados


def frota(codigos):
    ids = indicadores_de_carro()
    print("indicadores de frota:", ids)
    total, anos = {}, set()
    for i in range(0, len(codigos), 150):
        lote = "|".join(codigos[i:i + 150])
        url = f"{IBGE}v1/pesquisas/22/indicadores/{'|'.join(map(str, ids.values()))}/resultados/{lote}"
        for ind in json.loads(baixar(url)):
            for r in ind["res"]:
                validos = {a: v for a, v in r["res"].items() if v and v.isdigit()}
                if validos:
                    ano = max(validos)
                    anos.add(ano)
                    total[r["localidade"]] = total.get(r["localidade"], 0) + int(validos[ano])
        time.sleep(0.3)
    return total, max(anos)


def main():
    ufs = {l["codigo_uf"]: l for l in csv.DictReader(io.StringIO(baixar(GH + "estados.csv").lstrip("﻿")))}
    muns = list(csv.DictReader(io.StringIO(baixar(GH + "municipios.csv").lstrip("﻿"))))
    carros, ano = frota([m["codigo_ibge"] for m in muns])
    linhas = [[int(m["codigo_ibge"]), m["nome"], ufs[m["codigo_uf"]]["uf"], round(float(m["latitude"]), 4),
               round(float(m["longitude"]), 4), carros.get(m["codigo_ibge"][:6], 0)] for m in muns]
    linhas.sort()
    (CONFIG / "municipios.json").write_text(json.dumps(
        {"campos": ["codigo_ibge", "nome", "uf", "lat", "lon", "carros"], "ano_frota": ano, "linhas": linhas},
        ensure_ascii=False, separators=(",", ":")), "utf-8")
    print(len(linhas), "municípios, sem frota:", sum(not l[5] for l in linhas), "ano", ano)


if __name__ == "__main__":
    main()
