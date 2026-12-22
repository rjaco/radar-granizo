"""Municípios, regiões do DF, distâncias e polígonos."""
import json, math, re, unicodedata
from functools import lru_cache
from pathlib import Path

CONFIG = Path(__file__).resolve().parent.parent / "config"
REGIAO = {**dict.fromkeys("DF GO MT MS".split(), "Centro-Oeste"), **dict.fromkeys("SP MG RJ ES".split(), "Sudeste"),
          **dict.fromkeys("PR SC RS".split(), "Sul"), **dict.fromkeys("AC AM AP PA RO RR TO".split(), "Norte"),
          **dict.fromkeys("AL BA CE MA PB PE PI RN SE".split(), "Nordeste")}
FUSO = {"AC": -5, **dict.fromkeys("AM RO RR MT MS".split(), -4)}      # os demais usam -3
ESTADOS = {"AC": "Acre", "AL": "Alagoas", "AP": "Amapá", "AM": "Amazonas", "BA": "Bahia", "CE": "Ceará", "DF": "Distrito Federal",
           "ES": "Espírito Santo", "GO": "Goiás", "MA": "Maranhão", "MT": "Mato Grosso", "MS": "Mato Grosso do Sul", "MG": "Minas Gerais",
           "PA": "Pará", "PB": "Paraíba", "PR": "Paraná", "PE": "Pernambuco", "PI": "Piauí", "RJ": "Rio de Janeiro",
           "RN": "Rio Grande do Norte", "RS": "Rio Grande do Sul", "RO": "Rondônia", "RR": "Roraima", "SC": "Santa Catarina",
           "SP": "São Paulo", "SE": "Sergipe", "TO": "Tocantins"}
BRASILIA = 5300108
# Centro aproximado de cada região do DF: serve para posicionar no mapa, não como endereço.
REGIOES_DF = {
    "Plano Piloto": (-15.794, -47.882), "Asa Norte": (-15.763, -47.882), "Asa Sul": (-15.817, -47.903), "Gama": (-16.019, -48.065),
    "Taguatinga": (-15.833, -48.057), "Brazlândia": (-15.675, -48.200), "Sobradinho": (-15.653, -47.786), "Sobradinho II": (-15.644, -47.826),
    "Planaltina": (-15.619, -47.653), "Paranoá": (-15.775, -47.779), "Núcleo Bandeirante": (-15.871, -47.968), "Ceilândia": (-15.819, -48.107),
    "Guará": (-15.826, -47.980), "Cruzeiro": (-15.790, -47.937), "Samambaia": (-15.876, -48.085), "Santa Maria": (-16.013, -48.013),
    "São Sebastião": (-15.902, -47.778), "Recanto das Emas": (-15.910, -48.062), "Lago Sul": (-15.845, -47.870), "Lago Norte": (-15.740, -47.862),
    "Riacho Fundo": (-15.883, -48.017), "Candangolândia": (-15.853, -47.950), "Águas Claras": (-15.840, -48.028), "Sudoeste": (-15.799, -47.925),
    "Noroeste": (-15.740, -47.905), "Varjão": (-15.710, -47.879), "Park Way": (-15.902, -47.960), "Estrutural": (-15.783, -47.994),
    "Jardim Botânico": (-15.870, -47.800), "Itapoã": (-15.748, -47.768), "SIA": (-15.805, -47.953), "Vicente Pires": (-15.806, -48.030),
    "Fercal": (-15.600, -47.870), "Sol Nascente": (-15.830, -48.140), "Arniqueira": (-15.860, -48.010), "Grande Colorado": (-15.668, -47.862),
}


# letras que não são "letra + acento" e por isso sobrevivem à limpeza
TROCA = str.maketrans({"ı": "i", "ł": "l", "Ł": "L", "đ": "d", "Đ": "D", "ø": "o", "Ø": "O", "æ": "ae", "Æ": "AE", "œ": "oe", "Œ": "OE"})


def simples(t):
    return "".join(c for c in unicodedata.normalize("NFD", t.translate(TROCA)) if unicodedata.category(c) != "Mn").lower()


@lru_cache(1)
def municipios():
    d = json.loads((CONFIG / "municipios.json").read_text("utf-8"))
    return [dict(zip(("ibge", "nome", "uf", "lat", "lon", "carros"), l)) for l in d["linhas"]]


@lru_cache(1)
def por_codigo():
    return {m["ibge"]: m for m in municipios()}


@lru_cache(1)
def por_nome():
    r = {}
    for m in municipios():
        r.setdefault(simples(m["nome"]), []).append(m)
    return r


def km(a, b, c, d):
    a, b, c, d = map(math.radians, (a, b, c, d))
    h = math.sin((c - a) / 2) ** 2 + math.cos(a) * math.cos(c) * math.sin((d - b) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def mais_proximo(lat, lon):
    return min(municipios(), key=lambda m: km(lat, lon, m["lat"], m["lon"]))


def dentro(lat, lon, geo):
    """Ponto dentro de um Polygon ou MultiPolygon GeoJSON (regra par-ímpar, respeita buracos)."""
    partes = geo["coordinates"] if geo["type"] == "MultiPolygon" else [geo["coordinates"]]
    for aneis in partes:
        ok = False
        for anel in aneis:
            j = len(anel) - 1
            for i in range(len(anel)):
                xi, yi = anel[i][:2]
                xj, yj = anel[j][:2]
                if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / (yj - yi) + xi:
                    ok = not ok
                j = i
        if ok:
            return True
    return False


# ---- nomes de cidade dentro de um texto ----
GENTILICO = {"gaucho": "RS", "gaucha": "RS", "catarinense": "SC", "paranaense": "PR", "paulista": "SP", "mineiro": "MG", "mineira": "MG",
             "goiano": "GO", "goiana": "GO", "sul-mato-grossense": "MS", "mato-grossense": "MT", "fluminense": "RJ", "capixaba": "ES", "brasiliense": "DF"}
# Nomes de cidade que também são palavra, sobrenome, estado ou região: só valem com contexto claro.
AMBIGUOS = set(map(simples, """Serra Central Natal Colorado Planalto Progresso Alegria Estação Califórnia Independência Liberdade Triunfo Vitória Paraná Goiás Bahia
Pará Amazonas Tocantins Mundo Novo Santos Martins Campos Palmeiras Cruzeiro Flores Floresta Prata Lagoa Barra Barras Praia Grande Ribeirão Capela Cachoeira Saúde Esperança
União Aurora Primavera Paraíso Mar Vermelho Contagem Posse Formosa Alvorada Belém Salvador Centenário Encantado Feliz Selvagem Bom Retiro Garibaldi Pelotas Osório Rio Grande
Bom Jesus Nova Aurora Palmas Jardim Bonito Sertão Campo Novo Campo Verde Água Clara Passagem Cristal Marco Caseiros Ponte Alta Barracão Tupi Coronel Sul Norte Arara Curral
Pinhais Laranjal Iracema Viana Anchieta Getúlio Vargas Presidente Dutra Presidente Getúlio Tenente Portela Santa Luzia Santa Rita Santa Maria São Francisco São José São João
Bandeirantes Democrata República Nacional Inter Novo Horizonte Brasil Novo Luz Mata Campestre Arvoredo Ouro Prado Anta Gorda Trindade Altamira Planaltina Segredo Macieira Painel""".split("\n"))) 
AMBIGUOS = {p for linha in AMBIGUOS for p in linha.split()} | {"mundo novo", "praia grande", "rio grande", "bom jesus", "santa luzia", "santa rita",
            "santa maria", "sao francisco", "sao jose", "sao joao", "novo horizonte", "bom retiro", "santa cruz", "campo novo", "campo verde", "ponte alta",
            "boa vista", "sao paulo", "rio de janeiro", "nova aurora", "agua clara", "presidente dutra", "getulio vargas", "brasil novo", "santo antonio"}
MASCARAS = [r"Rio Grande do (?:Sul|Norte)", r"Santa Catarina", r"Mato Grosso(?: do Sul)?", r"Minas Gerais", r"Distrito Federal", r"Esp[ií]rito Santo",
            r"Grande (?:Florian[oó]polis|S[aã]o Paulo|Curitiba|Belo Horizonte|Porto Alegre|Goi[aâ]nia|Vit[oó]ria|Dourados)",
            r"(?:Vale|Alto Vale|M[eé]dio Vale|Baixo Vale|Litoral|Planalto|Serra|Oeste|Extremo[- ]Oeste|Meio[- ]Oeste|Norte|Sul|Centro|Noroeste|Campos?) (?:d[oae]s?|de) [A-ZÀ-Ý][\wà-ÿ]+(?: [A-ZÀ-Ý][\wà-ÿ]+)*"]
PALAVRA = r"[A-ZÀ-Ý][\wà-ÿ'’-]*"
CANDIDATO = re.compile(rf"{PALAVRA}(?:(?: (?:d[aeo]s?|e|d'))? {PALAVRA})*")


def ufs_citadas(texto):
    s, r = simples(texto), set()
    for uf, nome in ESTADOS.items():
        if re.search(rf"\b{simples(nome)}\b", s):
            r.add(uf)
    if "MS" in r and not re.search(r"mato grosso(?! do sul)", s):
        r.discard("MT")
    if re.search(r"\b(?:de|em|interior de) minas\b", s):
        r.add("MG")
    for g, uf in GENTILICO.items():
        if re.search(rf"(?<![\w-]){g}s?\b", s):
            r.add(uf)
    r |= {u for u in re.findall(r"(?<![A-Za-z])([A-Z]{2})(?![A-Za-z])", texto) if u in ESTADOS}
    return r


def achar_cidades(texto, uf_feed=None, contexto=""):
    """Lista municípios citados em `texto`. `uf_feed` e os estados citados resolvem nomes repetidos."""
    for m in MASCARAS:
        texto = re.sub(m, lambda x: "#" * len(x.group()), texto)
    dicas = ufs_citadas(contexto or texto) | ({uf_feed} if uf_feed else set())
    achados, vistos = [], set()
    for c in CANDIDATO.finditer(texto):
        palavras = c.group().split(" ")
        i = 0
        while i < len(palavras):
            for j in range(len(palavras), i, -1):
                nome = " ".join(palavras[i:j])
                opcoes = por_nome().get(simples(nome))
                if not opcoes:
                    continue
                antes = texto[:c.start()] + " ".join(palavras[:i]) + (" " if i else "")
                depois = " ".join([""] + palavras[j:]) + texto[c.end():]
                # colado a outro nome próprio: "João Santos", "Santos Silva"
                if re.search(rf"{PALAVRA} $", antes) and not re.search(r"(?:^|[.!?:;,(] ?)\S+ $", antes):
                    continue
                if re.match(rf" {PALAVRA}", depois):
                    continue
                sigla = re.match(r"\s*(?:\(|-|–|/|,)\s*([A-Z]{2})\b", depois)
                locativo = re.search(r"(?:\b(?:em|munic[ií]pios? de|cidades? de|prefeitura de|moradores de|bairros? de)) $", antes, re.I)
                if sigla and sigla.group(1) in ESTADOS:
                    serve = [m for m in opcoes if m["uf"] == sigla.group(1)]
                else:
                    serve = [m for m in opcoes if m["uf"] in dicas]
                    if simples(nome) in AMBIGUOS and not (locativo and serve):
                        continue
                    unico = len(opcoes) == 1 and (nome.count(" ") >= 2 or (" " in nome and len(nome) >= 13))
                    if not serve and len(opcoes) == 1 and (unico or (locativo and not dicas)):
                        serve = opcoes
                if len(serve) == 1 and serve[0]["ibge"] not in vistos:
                    vistos.add(serve[0]["ibge"])
                    achados.append(serve[0])
                i = j - 1
                break
            i += 1
    return achados


def achar_regioes_df(texto):
    return [r for r in REGIOES_DF if re.search(rf"(?<![\wÀ-ÿ]){re.escape(r)}(?![\wà-ÿ])(?! II)", texto)]
