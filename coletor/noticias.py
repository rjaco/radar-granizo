"""Lê feeds RSS/Atom de jornais e separa 'caiu granizo' de 'pode cair granizo'. Regras fixas, sem IA.

Guarda só título, link e fatos (lugar, data, pedra, carros). O texto da matéria não é armazenado.
"""
import html, json, re, urllib.parse
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from .lugares import BRASILIA, CONFIG, REGIOES_DF, achar_cidades, achar_regioes_df, por_codigo, simples
from .rede import baixar

BRT = timezone(timedelta(hours=-3))
VERBO = (r"(?:atingi\w+|atinge|atingem|caiu|cairam|castig(?:a|am|ou|aram)|danific(?:a|am|ou|aram)|destelh(?:a|am|ou|aram)|destr(?:oi|oem|uiu|uiram)|"
         r"provoc(?:a|am|ou|aram)|caus(?:a|am|ou|aram)|deix(?:a|am|ou|aram)|assust(?:a|am|ou|aram)|surpreend(?:e|eu|eram)|cobr(?:e|iu|iram)|"
         r"quebr(?:a|am|ou|aram)|arranc(?:a|am|ou|aram)|acumul(?:a|ou|aram)|afet(?:a|am|ou|aram))")
CAIU = [re.compile(rf"granizo[^.;]{{0,90}}?\b{VERBO}\b"),
        re.compile(r"\b(?:atingi(?:u|ram|d[oa]s?)|registr(?:a|am|ou|aram|ad[oa]s?|os?)|teve|tiveram|houve|caiu|cairam|estragos?|prejuizos?|danos?|danificad[oa]s?|destruid[oa]s?|afetad[oa]s?|relat(?:os|aram))\b[^.;]{0,90}?\bgranizo")]
FUTURO = re.compile(r"\b(?:pode(?:m|ra|rao|ria)?|deve(?:m|ra|rao|ria)?|risco|previs\w+|preve(?:em)?|possibilidade|probabilidade|chances?|alertas?|avisos?|potencial|"
                    r"esperad[oa]s?|favorec\w+|tendencia|condicoes|ameac\w+|havera|tera|terao|vai|vao|prox(?:imo|ima)s?|caso|se houver|quando ha|evit\w+|protej\w+|costuma\w*)\b")
# Matéria sobre consequências, serviço ou memória: cita granizo antigo e enganaria a data.
FORA = re.compile(r"\b(?:relembre|pacote|beneficiad\w+|fgts|auxilio|decret\w+|lista de|entrega de|seguro|saiba|como (?:proteger|evitar|funciona)|entenda|canhao|balanco|indeniza\w+|historico|recorde|ha \d+ anos|reconhec\w+|"
                  r"envia|ajuda|apoio|auxili\w+|perdas|agroneg\w+|agricultor\w*|projeto|anuncia|reconstru\w+|contabiliza|afetam mais de|ocorrencias em|meses)\b")
# O título precisa falar de tempo: colunas e resumos citam granizo de passagem.
TEMPO = re.compile(r"\b(?:granizo|chuvas?|temporal|temporais|tempestades?|vendava\w+|ventania|ventos?|tornado|ciclone|estragos?|destelh\w+|alag\w+)\b")
# "Em outubro, 139 cidades foram atingidas" é retrospecto, não notícia do dia.
PASSADO = re.compile(r"\b(?:em (?:janeiro|fevereiro|marco|abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro)|mes passado|ano passado|semana passada|nos ultimos|desde|em 20\d\d)\b")
CARRO = re.compile(r"\b(?:carros?|veiculos?|automove(?:l|is)|para-?brisas?|lataria|capo)\b")
PEDRA = re.compile(r"(?:pedras? (?:de granizo )?(?:de|com|do tamanho de|maiores que) (?:ate |cerca de )?(\d{1,2}(?:[.,]\d)?) ?(?:cm|centimetros))|tamanho de (?:um |uma )?(ovos?|bolas? de (?:golfe|tenis|pingue-pongue|gude)|limao|limoes|laranjas?|nozes|noz|moedas?)")
DIAS = ["segunda", "terca", "quarta", "quinta", "sexta", "sabado", "domingo"]
SEMANA = rf"(?:{'|'.join(DIAS)})(?: ?-feira)?"


def limpar(t):
    t = re.sub(r"<(script|style|ul|figure|blockquote)\b.*?</\1>", " ", t or "", flags=re.S | re.I)   # <ul>: links de "leia também"
    t = re.sub(r"</(?:p|h\d|li|div)>|<br\s*/?>", ". ", t, flags=re.I)
    t = html.unescape(re.sub(r"<[^>]+>", " ", t))
    return re.sub(r"(?:\s*\.){2,}", ".", re.sub(r"\s+", " ", t)).strip()


def ler_feed(xml):
    """Devolve dicts titulo/texto/link/quando. Aceita RSS 2.0 e Atom (Google Alertas)."""
    raiz = ET.fromstring(re.sub(r"^[^<]+", "", xml))
    itens = []
    for e in raiz.iter():
        tag = e.tag.split("}")[-1]
        if tag not in ("item", "entry"):
            continue
        c = {}
        for f in e:
            n = f.tag.split("}")[-1]
            c.setdefault(n, (f.text or "").strip() or f.get("href", ""))
        link = c.get("link", "")
        if "google.com/url" in link:                       # Google Alertas embrulha o endereço
            link = urllib.parse.parse_qs(urllib.parse.urlparse(link).query).get("url", [link])[0]
        q = c.get("pubDate") or c.get("published") or c.get("updated") or ""
        try:
            quando = parsedate_to_datetime(q) if "," in q[:5] else datetime.fromisoformat(q.replace("Z", "+00:00"))
            if quando.tzinfo is None:
                quando = quando.replace(tzinfo=BRT)
        except (ValueError, TypeError):
            continue
        if link.startswith(("http://", "https://")):
            itens.append({"titulo": limpar(c.get("title")), "texto": limpar(c.get("description") or c.get("summary") or "") + ". " +
                          limpar(c.get("encoded") or c.get("content") or ""), "link": link, "quando": quando.astimezone(BRT)})
    return itens


def confirma(frase):
    """True se a frase afirma que o granizo caiu."""
    s = simples(frase)
    if PASSADO.search(s):
        return False
    for padrao in CAIU:
        for m in padrao.finditer(s):
            trecho = s[max(0, m.start() - 60):m.end()]
            if not FUTURO.search(trecho):
                return True
    return False


def data_do_fato(texto, publicado):
    s = simples(texto)
    m = re.search(rf"{SEMANA}[^()]{{0,12}}\((\d{{1,2}})(?:/(\d{{1,2}})(?:/\d{{2,4}})?|[ºo]?)\)", s)
    if m:
        dia, mes = int(m.group(1)), int(m.group(2) or publicado.month)
        for ano, mm in ((publicado.year, mes), (publicado.year, publicado.month - 1) if not m.group(2) and publicado.month > 1 else (publicado.year - 1, 12 if not m.group(2) else mes)):
            try:
                d = date(ano, mm, dia)
            except ValueError:
                continue
            if 0 <= (publicado.date() - d).days <= 31:
                return d
    m = re.search(rf"\b(?:n?est[ae]|dest[ae]|dess[ae]|ness[ae]|n[oa]|de|do|da|ultim[oa]) ({'|'.join(DIAS)})\b", s)
    if m:
        return publicado.date() - timedelta(days=(publicado.weekday() - DIAS.index(m.group(1))) % 7)
    if re.search(r"\b(?:ontem|noite passada|madrugada de ontem)\b", s):
        return publicado.date() - timedelta(days=1)
    return publicado.date()


def extrair(item, uf_feed=None):
    """Transforma uma notícia em zero ou mais ocorrências."""
    titulo, texto = item["titulo"], item["texto"]
    t = simples(titulo)
    if "granizo" not in t + " " + simples(texto) or FORA.search(t) or not TEMPO.search(t):
        return []
    # "Belo Horizonte – Uma forte chuva": é a cidade da redação, não do fato
    texto = re.sub(r"(^|[.!?]\s+)[A-ZÀ-Ý][\wà-ÿ ]{2,30}?(?: ?\([^)]*\)| ?/[A-Z]{2})?\s+[–—-]\s+(?=[A-ZÀ-Ý])", r"\1", texto)
    tudo = f"{titulo}. {texto}"
    frases = [f.strip() for f in re.split(r"(?<=[.!?])\s+(?=[\"“A-ZÀ-Ý])", tudo) if f.strip()]
    boas = [i for i, f in enumerate(frases) if confirma(f)]
    if not boas:
        return []
    cidades, trechos = [], []
    for i in boas:
        trechos.append(frases[i])
        novas = achar_cidades(frases[i], uf_feed, tudo)
        if not novas and i + 1 < len(frases) and "granizo" not in simples(titulo):
            novas = achar_cidades(frases[i + 1], uf_feed, tudo) if not FUTURO.search(simples(frases[i + 1])) else []
        cidades += [c for c in novas if c not in cidades]
    if not cidades and confirma(titulo):
        cidades = achar_cidades(" ".join(frases[:4]), uf_feed, tudo)
    prova = " ".join(trechos)
    df = uf_feed == "DF" or "distrito federal" in simples(prova) or re.search(r"\bDF\b", prova)
    if not cidades and df:
        cidades = [por_codigo()[BRASILIA]]
    dia = data_do_fato(prova if re.search(SEMANA, simples(prova)) else " ".join(frases[:5]), item["quando"])
    if (item["quando"].date() - dia).days > 10:
        return []
    s = simples(tudo)
    p = PEDRA.search(simples(prova)) or PEDRA.search(s)
    pedra = (p.group(1) and p.group(1).replace(".", ",") + " cm" or "tamanho de " + p.group(2)) if p else None
    saida = []
    for c in cidades[:12]:
        locais = [(None, c["lat"], c["lon"])]
        if c["ibge"] == BRASILIA:
            ras = achar_regioes_df(prova)
            locais = [(r, *REGIOES_DF[r]) for r in ras] or locais
        for local, lat, lon in locais:
            saida.append({"id": "-".join(filter(None, ["noticia", str(c["ibge"]), re.sub(r"\W+", "", simples(local or "")), dia.isoformat()])),
                          "data": dia.isoformat(), "hora": None, "ibge": c["ibge"], "local": local, "lat": lat, "lon": lon, "fonte": "noticia",
                          "pedra": pedra, "carros_citados": bool(CARRO.search(simples(prova))), "rajada_kmh": None,
                          "links": [{"titulo": titulo[:180], "url": item["link"]}]})
    return saida


def coletar():
    feeds = [f for f in json.loads((CONFIG / "feeds.json").read_text("utf-8"))["feeds"] if f.get("ativo", True)]
    def um(f):
        try:
            return f, ler_feed(baixar(f["url"], tentativas=2, limite=40)), None
        except Exception as e:
            return f, [], str(e)[:140]
    achados, relatorio = [], []
    with ThreadPoolExecutor(8) as ex:
        for f, itens, erro in ex.map(um, feeds):
            n = 0
            for it in itens:
                novos = extrair(it, f.get("uf"))
                achados += novos
                n += len(novos)
            relatorio.append({"nome": f["nome"], "ok": erro is None, "itens": len(itens), "ocorrencias": n, "erro": erro})
    return achados, relatorio
