"""Avisos meteorológicos do INMET (onde pode cair)."""
import json
from .rede import baixar

URL = "https://apiprevmet3.inmet.gov.br/avisos/ativos"


def arredondar(c):
    return [round(c[0], 3), round(c[1], 3)] if isinstance(c[0], (int, float)) else [arredondar(x) for x in c]


def interpretar(corpo):
    """Fica só com tempestade e com qualquer aviso que cite granizo."""
    d = json.loads(corpo)
    if "hoje" not in d and "futuro" not in d:
        raise RuntimeError("o INMET mudou o formato da resposta")
    saida = {}
    for a in (d.get("hoje") or []) + (d.get("futuro") or []):
        riscos = " ".join(a.get("riscos") or [])
        granizo = "granizo" in riscos.lower()
        if a.get("encerrado") or not (granizo or "tempestade" in a["descricao"].lower()):
            continue
        geo = a["poligono"] if isinstance(a["poligono"], dict) else json.loads(a["poligono"])
        codigos = [int(x) for x in a["geocodes"].split(",") if x.strip().isdigit()]
        saida[str(a["id"])] = {
            "id": a["id"], "evento": a["descricao"], "granizo": granizo, "nivel": a["severidade"], "inicio": a["inicio"][:16], "fim": a["fim"][:16],
            "riscos": riscos, "areas": a.get("mesorregioes", ""), "estados": a.get("estados", ""), "municipios": len(codigos), "df": 5300108 in codigos,
            "geo": {"type": geo["type"], "coordinates": arredondar(geo["coordinates"])}}
    return saida


def coletar():
    return interpretar(baixar(URL))
