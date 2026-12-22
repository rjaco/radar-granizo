import json, unittest
from datetime import datetime
from datetime import timezone
from coletor import aeroportos, americas, casos as banco, eua, europa, gazeta, gdelt, inmet, noticias as n, principal
from coletor.lugares import achar_cidades, dentro, mais_proximo, por_codigo
from coletor.mundo import FIPS, local, pais_do_ponto, pedra_mm, relato

QUARTA = datetime(2026, 12, 16, 9, 0, tzinfo=n.BRT)


def casos(titulo, texto="", uf=None, quando=QUARTA):
    return [(por_codigo()[o["ibge"]]["nome"], por_codigo()[o["ibge"]]["uf"], o["local"], o["data"]) for o in
            n.extrair({"titulo": titulo, "texto": texto, "link": "https://exemplo.com/x", "quando": quando}, uf)]


class CaiuOuPodeCair(unittest.TestCase):
    def test_caiu(self):
        for f in ("Granizo atinge bairros de Florianópolis sob alerta vermelho", "Temporal com granizo danifica carros em Anápolis",
                  "Chuva de granizo castiga o Sul de Minas", "Cidade registrou queda de granizo na terça-feira (15)",
                  "Moradores relataram dez minutos de granizo"):
            self.assertTrue(n.confirma(f), f)

    def test_pode_cair(self):
        for f in ("Inmet emite alerta de tempestade com granizo para 7 estados", "Temporais podem provocar granizo em Goiânia",
                  "Campo Grande entra em alerta para temporal com granizo", "Há risco de granizo e estragos no DF",
                  "Previsão de chuva, vento e queda de granizo em Brasília", "Ciclone deve causar granizo no Sul",
                  "Em outubro, 139 municípios foram atingidos por granizo", "Evite estacionar sob árvores se houver granizo"):
            self.assertFalse(n.confirma(f), f)

    def test_previsao_nao_vira_caso(self):
        self.assertEqual(casos("Paraná tem 150 cidades sob alerta de tempestade com risco de granizo", "Maringá e Londrina estão na lista.", "PR"), [])

    def test_materia_de_servico_nao_vira_caso(self):
        self.assertEqual(casos("Entrega de telhas após granizo tem filas em Florianópolis", "O granizo atingiu Florianópolis no domingo (13).", "SC"), [])


class OndeEQuando(unittest.TestCase):
    def test_data_entre_parenteses(self):
        self.assertEqual(casos("Granizo atinge Anápolis", "O temporal caiu na noite de segunda-feira (14).", "GO"), [("Anápolis", "GO", None, "2026-12-14")])

    def test_dia_da_semana_sem_numero(self):
        self.assertEqual(casos("Granizo atinge Anápolis na noite de domingo", "", "GO"), [("Anápolis", "GO", None, "2026-12-13")])

    def test_virada_de_mes_e_ano(self):
        self.assertEqual(casos("Granizo atinge Anápolis", "Foi na quinta-feira (31).", "GO", datetime(2027, 1, 2, 8, 0, tzinfo=n.BRT)), [("Anápolis", "GO", None, "2026-12-31")])

    def test_regiao_do_df(self):
        self.assertEqual(casos("Granizo atinge Sobradinho e Águas Claras nesta terça-feira (15)", "", "DF"),
                         [("Brasília", "DF", "Sobradinho", "2026-12-15"), ("Brasília", "DF", "Águas Claras", "2026-12-15")])

    def test_df_sem_regiao(self):
        self.assertEqual(casos("Temporal com granizo provoca estragos no DF", "", "DF"), [("Brasília", "DF", None, "2026-12-16")])

    def test_cidade_da_redacao_nao_conta(self):
        self.assertEqual([c[0] for c in casos("Chuva de granizo causa prejuízo em Uberlândia", "Belo Horizonte – Uma forte chuva de granizo atingiu Uberlândia.")], ["Uberlândia"])

    def test_links_relacionados_nao_contam(self):
        t = n.limpar("<p>O granizo atingiu Uberlândia.</p><ul><li><a>Granizo deixa estragos em Araxá</a></li></ul>")
        self.assertNotIn("Araxá", t)

    def test_estado_nao_vira_cidade(self):
        self.assertEqual(achar_cidades("Granizo atinge o Rio Grande do Sul, o Paraná e a Grande Florianópolis", "RS"), [])

    def test_sobrenome_nao_vira_cidade(self):
        self.assertEqual(achar_cidades("O secretário João Santos falou sobre o granizo", "SP"), [])

    def test_nome_repetido_usa_o_estado(self):
        self.assertEqual([c["uf"] for c in achar_cidades("Granizo em Boa Esperança", None, "Chuva castiga o Sul de Minas")], ["MG"])
        self.assertEqual([c["uf"] for c in achar_cidades("Granizo em Planaltina (GO)", "DF")], ["GO"])

    def test_pedra_e_carros(self):
        o = n.extrair({"titulo": "Granizo do tamanho de ovos danifica carros em Anápolis", "texto": "", "link": "https://exemplo.com", "quando": QUARTA}, "GO")[0]
        self.assertEqual((o["pedra"], o["carros_citados"]), ("tamanho de ovos", True))


class Feeds(unittest.TestCase):
    def test_atom_do_google_alertas(self):
        x = ('<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>&lt;b&gt;Granizo&lt;/b&gt; atinge Goiânia</title>'
             '<link href="https://www.google.com/url?rct=j&amp;url=https://jornal.com/a&amp;ct=ga"/><published>2026-12-16T10:00:00Z</published><content type="html">texto</content></entry></feed>')
        i = n.ler_feed(x)[0]
        self.assertEqual((i["titulo"], i["link"], i["quando"].hour), ("Granizo atinge Goiânia", "https://jornal.com/a", 7))

    def test_link_perigoso_e_descartado(self):
        self.assertEqual(n.ler_feed("<rss><channel><item><title>x</title><link>javascript:alert(1)</link><pubDate>Wed, 16 Dec 2026 10:00:00 +0000</pubDate></item></channel></rss>"), [])


class Aeroportos(unittest.TestCase):
    def test_granizo_hora_local_e_rajada(self):
        gr, ts = aeroportos.interpretar([["SBBR", "2026-11-07 17:14", "+TSGRRA", "40.00"], ["SBBR", "2026-11-07 18:00", "TSGR", ""],
                                         ["SBCT", "2026-11-07 18:00", "+TSRA", ""], ["SBPA", "2026-11-07 18:00", "-RA", ""]])
        self.assertEqual([(g["ibge"], g["data"], g["hora"], g["rajada"], g["pais"]) for g in gr], [(5300108, "2026-11-07", "14:14", 74, "BR")])
        self.assertEqual([t["id"] for t in ts], ["tempestade-SBCT-2026-11-07"])

    def test_dia_muda_com_o_fuso(self):
        self.assertEqual(aeroportos.interpretar([["SBCG", "2026-12-02 01:41", "TSGR", ""]])[0][0]["data"], "2026-12-01")

    def test_neve_granulada_nao_e_granizo(self):
        self.assertEqual(aeroportos.interpretar([["ENBR", "2026-01-02 01:41", "SHGS", ""]]), ([], []))
        self.assertEqual(aeroportos.interpretar([["ENBR", "2026-01-02 01:41", "TSGS", ""]])[0][0]["mm"], 4)


class EstadosUnidos(unittest.TestCase):
    CAB = "VALID,VALID2,LAT,LON,MAG,WFO,TYPECODE,TYPETEXT,CITY,COUNTY,STATE,SOURCE,REMARK,UGC,UGCNAME,QUALIFIER\n"

    def test_relato_oficial(self):
        r = eua.interpretar_lsr(self.CAB + '202605200115,2026/05/20 01:15,35.20,-101.83,1.75,AMA,H,HAIL,3 N Amarillo,Potter,TX,Trained Spotter,"Dents on car, broken windshield.",TXC375,Potter,M\n')
        self.assertEqual((r[0]["data"], r[0]["hora"], r[0]["mm"], r[0]["lugar"], r[0]["uf"], r[0]["carros"]), ("2026-05-19", "20:15", 44, "Amarillo", "TX", True))

    def test_erro_de_digitacao_nao_vira_recorde(self):
        r = eua.interpretar_lsr(self.CAB + "202610130115,x,34.2,-99.9,65.00,LUB,H,HAIL,Goodlett,Hardeman,TX,Public,,TXC,H,E\n")
        self.assertNotIn("mm", r[0])

    def test_voluntario_so_a_partir_de_1_cm(self):
        cab = "ObservationDate,ObservationTime,EntryDateTime,StationNumber,StationName,Latitude,Longitude,SmallestSize,AverageSize,LargestSize,Damage\n"
        linha = "2026-06-03, 10:28 PM, x, NM-BR-368, Tijeras 4.8 E, 35.083424, -106.290099, 0.250, 0.625, {}, no damage\n"
        r = eua.interpretar_cocorahs(cab + linha.format("0.750") + linha.format("0.250"))
        self.assertEqual([(x["lugar"], x["uf"], x["mm"], x["lat"], x["data"]) for x in r], [("Tijeras", "NM", 19, 35.08, "2026-06-03")])

    def test_aviso_so_cita_granizo_quando_ha_granizo(self):
        def aviso(tamanho, texto):
            return {"type": "Feature", "geometry": None, "properties": {"id": "urn:oid:2.49.0.1.840.0.abc.001.1", "status": "Actual", "messageType": "Alert", "event": "Severe Thunderstorm Warning", "areaDesc": "X",
                    "onset": "2026-12-22T20:00:00-06:00", "ends": "2026-12-22T21:00:00-06:00", "description": texto, "instruction": None, "parameters": {"maxHailSize": [tamanho]}}}
        r = eua.avisos_nws(json.dumps({"features": [aviso("0.00", "60 mph wind gusts."), aviso("1.75", "golf ball size hail")]}))
        self.assertEqual([(a["granizo"], a["mm"]) for a in r], [(False, None), (True, 44)])


class Europa(unittest.TestCase):
    AGORA = datetime(2026, 7, 1, 12, 0, tzinfo=timezone.utc)

    def aviso(self, lingua, texto, tipo="3; Thunderstorm", nivel="2; yellow; Moderate", codigo="ES001"):
        return {"uuid": "1", "alert": {"identifier": "a", "msgType": "Alert", "status": "Actual", "sent": "2026-07-01T10:00:00+02:00", "info": [
            {"language": lingua, "event": "Aviso", "headline": "", "description": texto, "onset": "2026-07-01T12:00:00+02:00", "expires": "2026-07-01T23:00:00+02:00",
             "parameter": [{"valueName": "awareness_type", "value": tipo}, {"valueName": "awareness_level", "value": nivel}], "area": [{"areaDesc": "X", "geocode": [{"valueName": "EMMA_ID", "value": codigo}]}]}]}}

    def ler(self, *avisos):
        return [(a["granizo"], a["nivel"]) for a in europa.interpretar(json.dumps({"warnings": avisos}), "ES", self.AGORA)]

    def test_cita_granizo(self):
        self.assertEqual(self.ler(self.aviso("es-ES", "Tormentas acompañadas de granizo pequeño.")), [(True, 2)])
        self.assertEqual(self.ler(self.aviso("es-ES", "Tormentas fuertes.")), [(False, 2)])

    def test_grau_alemao_nao_e_granizo_polones(self):
        self.assertEqual(self.ler(self.aviso("de-DE", "Temperaturen um minus 5 Grad.", "6; low-temperature")), [])
        self.assertEqual(self.ler(self.aviso("pl", "Burze z gradem.")), [(True, 2)])

    def test_verde_nao_e_aviso(self):
        self.assertEqual(self.ler(self.aviso("en", "No special awareness", nivel="1; green; Minor")), [])

    def test_info_sem_area_nao_quebra(self):
        a = self.aviso("en", "hail")
        del a["alert"]["info"][0]["area"]
        self.assertEqual(self.ler(a), [])

    def test_morador_alemao(self):
        f = {"type": "Feature", "geometry": {"type": "Point", "coordinates": [8.98123, 50.63123]}, "properties": {"meldungId": 1, "place": "Mücke", "timestamp": 1781914770734, "category": "HAGEL", "auspraegung": "HAGEL_3CM", "deleted": False}}
        r = europa.interpretar_dwd(json.dumps({"features": [f, {**f, "properties": {**f["properties"], "category": "BLITZ"}}]}))
        self.assertEqual([(x["mm"], x["lat"], x["data"], x["hora"]) for x in r], [(30, 50.63, "2026-06-20", "02:19")])


class Americas(unittest.TestCase):
    def test_mexico_pelo_indice_mundial(self):
        corpo = json.dumps({"items": [{"id": "x", "event": "Aviso de Tormentas con Granizo", "headline": "", "sent": "2026-07-01 10:00:00", "expires": "2026-07-01 23:00:00", "areaDesc": "CHIH, NL", "s": 3, "url": "mx-smn-es/x.xml"},
                                      {"id": "y", "event": "Aviso de Temperaturas Extremas", "sent": "2026-07-01 10:00:00", "expires": "2026-07-01 23:00:00", "areaDesc": "SON", "s": 3, "url": "mx-smn-es/y.xml"}]})
        a = americas.interpretar_omm(corpo, Europa.AGORA)
        self.assertEqual([(x["pais"], x["granizo"], x["area"]) for x in a], [("MX", True, "Chihuahua, Nuevo León")])
        self.assertTrue(dentro(25.67, -100.31, a[0]["geo"]))      # Monterrey


    def test_lista_argentina_em_rss_e_em_html(self):
        rss = "<rss><item><title>Tormentas</title><link>https://a/1.xml</link><description>granizo</description></item><item><title>Viento</title><link>https://a/2.xml</link></item></rss>"
        pagina = '<html><div class="item"><div class="titulo">Tormentas</div><a href="https://a/1.xml">Ver</a></div><div class="item">Viento<a href="https://a/2.xml">Ver</a></div></html>'
        self.assertEqual((americas.listar_cap(rss), americas.listar_cap(pagina)), (["https://a/1.xml"], ["https://a/1.xml"]))
        with self.assertRaises(RuntimeError):
            americas.listar_cap("<html>manutenção</html>")


class NoticiasDoMundo(unittest.TestCase):
    def test_caiu(self):
        for lingua, t in (("spa", "Cae tormenta con granizo en Saltillo y la región"), ("eng", "Parts of Calgary hit with heavy rain, hail"), ("deu", "Hagel und Sturm richten in Offenbach große Schäden an"),
                          ("fra", "De fortes chutes de grêle ont causé d'importants dégâts à Gyumri"), ("ita", "Violenta grandinata sulla Media Valtellina"), ("pol", "Grad zniszczył uprawy pod Lublinem, ogromne szkody po burzy"),
                          ("rus", "В Приамурье выпал крупный град"), ("tur", "Mardin Nusaybin'de Dolu Yağışı Sokakları Beyaza Bürüdü"), ("ell", "Τσάκισε το χαλάζι στο Κιλκίς"), ("slk", "Krúpy a dážď ochromili Bratislavu")):
            self.assertEqual(gdelt.classificar(t, lingua), "caiu", t)

    def test_pode_cair(self):
        for lingua, t in (("spa", "Alerta en 22 estados por lluvias intensas, tormentas y granizo"), ("eng", "Large hail, damaging winds possible as storm chances rise in Texas"), ("deu", "Warnung für Frankfurt: Nach 40 Grad drohen Hagel und Sturmböen"),
                          ("ces", "Mapa a výstraha: vedro vystřídají bouřky, hrozí kroupy i lijáky"), ("por", "Inmet renova alerta de chuva, vento e granizo em regiões de SP")):
            self.assertEqual(gdelt.classificar(t, lingua), "previsao", t)

    def test_nao_e_granizo(self):
        for lingua, t in (("eng", "Analysts hail new trade agreement"), ("eng", "All hail the queen of pop as storm of fans arrives"), ("deu", "Es hagelt Kritik nach dem Sturm auf das Rathaus"), ("deu", "Temperaturen bis 40 Grad"),
                          ("srp", "Stravična oluja pogodila evropski grad"), ("rus", "Обстрел из «Града»: повреждены дома"), ("ukr", "Удар з Градів: пошкоджено дах"), ("hrv", "Masovna tuča navijača, oštećeni auti"), ("tur", "Kazada korku dolu anlar"),
                          ("fra", "Cancer de l'intestin grêle : les dégâts"), ("nld", "Hagelslag op brood")):
            self.assertIsNone(gdelt.classificar(t, lingua), t)

    def test_seguro_e_obra_nao_viram_caso(self):
        self.assertEqual(gdelt.classificar("Does Homeowners Insurance Cover Hail Damage?", "eng"), "outro")

    def test_cidade_do_titulo(self):
        self.assertEqual([c["lugar"] for c in gazeta.achar("Cae tormenta con granizo en Saltillo y la región", ["MX"])[0]], ["Saltillo"])
        cidades, regiao = gazeta.achar("Alerta naranja en Entre Ríos por granizo", ["AR"])      # a província, não a vila homônima em Salta
        self.assertEqual((cidades, regiao[0]), ([], "AR"))

    def test_nome_do_jornal_nao_e_lugar(self):
        self.assertEqual(gdelt.limpar_titulo("Granizo sorprende a Coacalco; vialidades inundadas - El Sol de Toluca | Noticias Locales"), "Granizo sorprende a Coacalco; vialidades inundadas")

    def linha(self, titulo, url="https://jornal.mx/a", lugares="4#Saltillo, Coahuila, Mexico#MX#MX07##25.4167#-101#-1#5", lingua="spa"):
        c = [""] * 27
        c[1], c[3], c[4], c[10], c[25], c[26] = "20260620180000", "jornal.mx", url, lugares, f"srclc:{lingua};eng:x", f"<PAGE_TITLE>{titulo}</PAGE_TITLE>"
        return c

    def test_linha_vira_relato(self):
        r = principal.relatos_de_noticias([gdelt.interpretar_linha(self.linha("Granizo del tama&#241;o de pelotas de golf da&#241;a autos en Saltillo"))])
        self.assertEqual([(x["pais"], x["lugar"], x["mm"], x["carros"], x["data"]) for x in r], [("MX", "Saltillo", 44, True, "2026-06-20")])

    def test_pais_do_titulo_e_duvida_so_do_tornado(self):
        n1 = gdelt.interpretar_linha(self.linha("Tormenta golpea Argentina: reportan posible tornado y granizo enorme", lugares="1#Paraguay#PA#PA##-23#-58#PA#5"))
        self.assertEqual((n1["pais"], n1["tipo"], n1.get("lugares")), ("AR", "caiu", None))

    def test_link_perigoso_e_linha_curta(self):
        self.assertIsNone(gdelt.interpretar_linha(self.linha("Cae granizo en Saltillo", "javascript:alert(1)")))
        self.assertIsNone(gdelt.interpretar_linha(["a", "b"]))


class Medidas(unittest.TestCase):
    def test_tamanhos(self):
        for t, mm in (("Granizo do tamanho de ovos", 50), ("Golf ball-sized hail pounds town", 44), ("hail up to 2.75 inches in diameter", 70), ("Hagelkörner so groß wie Tennisbälle", 64), ("Pedras de 5 cm", 50),
                      ("30 cm de granizo acumulado", None), ("camada de 10 cm de granizo", None), ("ventos de 90 km/h", None)):
            self.assertEqual(pedra_mm(t), mm, t)

    def test_latitude_zero_fica(self):
        self.assertEqual(relato("a", "2026-01-01", None, "EC", "", "Quito", 0.0, -78.5, None, "aeroporto")["lat"], 0.0)

    def test_pais_e_fuso(self):
        self.assertEqual((pais_do_ponto(-15.8, -47.9), pais_do_ponto(48.1, 11.6), FIPS["GM"]), ("BR", "DE", "DE"))
        self.assertEqual(local(datetime(2026, 7, 1, 3, 0, tzinfo=timezone.utc), 19.4, -99.1), ("2026-06-30", "21:00"))


class Inmet(unittest.TestCase):
    AVISO = {"id": 1, "descricao": "Tempestade", "severidade": "Perigo", "inicio": "2026-12-16 00:00", "fim": "2026-12-16 23:59", "encerrado": False,
             "riscos": ["Ventos e queda de granizo."], "geocodes": "5300108,5208707", "mesorregioes": "Distrito Federal", "estados": "DF",
             "poligono": json.dumps({"type": "Polygon", "coordinates": [[[-49, -17], [-47, -17], [-47, -15], [-49, -15], [-49, -17]]]})}

    def test_filtra(self):
        calor = dict(self.AVISO, id=2, descricao="Onda de Calor", riscos=["Risco à saúde."])
        r = inmet.interpretar(json.dumps({"hoje": [self.AVISO, calor], "futuro": []}))
        self.assertEqual(list(r), ["1"])
        self.assertTrue(r["1"]["granizo"] and r["1"]["df"])

    def test_formato_novo_da_erro(self):
        with self.assertRaises(RuntimeError):
            inmet.interpretar('{"outra": []}')

    def test_ponto_no_poligono(self):
        g = json.loads(self.AVISO["poligono"])
        self.assertTrue(dentro(-15.8, -47.9, g))
        self.assertFalse(dentro(-25.4, -49.2, g))


class Banco(unittest.TestCase):
    def noticia(self, dia, url, veiculo="a.com", titulo=None, **k):
        return relato(f"noticia-1-{dia}", dia, None, k.get("pais", "MX"), "", "X", k.get("lat", 20), k.get("lon", -100), None, "noticia", links=[{"t": titulo or "titulo " + url, "u": url, "v": veiculo}])

    def outro(self, fonte, id, dia="2026-06-01", lat=20, lon=-100, mm=None, pais="MX"):
        return relato(id, dia, "15:00", pais, "", "X", lat, lon, mm, fonte)

    def test_junta_dias_vizinhos_e_nao_duplica(self):
        r = banco.juntar([self.noticia("2026-12-14", "a")], [self.noticia("2026-12-15", "b"), self.noticia("2026-12-15", "b"), self.noticia("2026-12-20", "c")])
        self.assertEqual([(o["data"], len(o["links"])) for o in r], [("2026-12-14", 2), ("2026-12-20", 1)])

    def test_rodar_duas_vezes_nao_muda_nada(self):
        lote = [self.noticia("2026-12-14", "a"), self.outro("nws", "n1", mm=44), self.outro("aeroporto", "a1")]
        um = banco.juntar([], lote)
        antes = json.dumps(um)
        self.assertEqual(json.dumps(banco.juntar(um, lote)), antes)

    def motivos(self, *relatos):
        return [banco.confirmar(g) for g in banco.agrupar(relatos)]

    def test_o_que_confirma(self):
        n1, n2 = self.noticia("2026-06-01", "a", "a.com"), self.noticia("2026-06-01", "b", "b.com")
        self.assertEqual(self.motivos(n1), [[]])
        self.assertEqual(self.motivos(*banco.juntar([n1], [n2])), [["jornais"]])
        self.assertEqual(self.motivos(self.outro("nws", "1")), [["oficial"]])
        self.assertEqual(self.motivos(self.outro("dwd", "1"), self.outro("dwd", "2")), [[]])
        self.assertEqual(self.motivos(*(self.outro("dwd", str(i)) for i in range(3))), [["moradores"]])

    def test_copia_de_agencia_nao_confirma(self):
        n1, n2 = self.noticia("2026-06-01", "a", "a.com", "Mesmo texto"), self.noticia("2026-06-01", "b", "b.com", "Mesmo texto")
        self.assertEqual(self.motivos(*banco.juntar([n1], [n2])), [[]])

    def test_agrupa_por_distancia_e_dia(self):
        g = banco.agrupar([self.outro("nws", "1", mm=20), self.outro("nws", "2", lat=20.1, mm=50), self.outro("nws", "3", lat=21), self.outro("nws", "4", dia="2026-06-02")])
        self.assertEqual(sorted(len(x) for x in g), [1, 1, 2])
        self.assertEqual(max(banco.resumir(x).get("mm", 0) for x in g), 50)

    def test_exagero_de_morador_nao_vira_recorde(self):
        g = banco.agrupar([self.outro("dwd", "1", mm=70), self.outro("dwd", "2", mm=20), self.outro("dwd", "3", mm=10)])
        self.assertEqual([banco.resumir(x)["mm"] for x in g], [20])

    def test_noticia_do_dia_seguinte_entra_no_caso_oficial(self):
        c = [banco.resumir(g) for g in banco.agrupar([self.outro("aeroporto", "1"), self.noticia("2026-06-02", "a")])]
        self.assertEqual([(x["d"], x["f"], len(x["k"])) for x in c], [("2026-06-01", {"aeroporto": 1, "noticia": 1}, 1)])

    def test_avisos_repetidos_viram_um(self):
        a = {"fonte": "cap", "pais": "AR", "evento": "Tormentas", "nivel": 2, "granizo": True, "inicio": "i", "fim": "f", "area": "A", "geo": {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 0]]]}}
        r = principal.juntar_avisos([dict(a, id="1"), dict(a, id="2", area="B"), dict(a, id="3", nivel=3)])
        self.assertEqual([(x["nivel"], x["area"], len(x["geo"]["coordinates"]) if x["geo"]["type"] == "MultiPolygon" else 1) for x in r], [(3, "A", 1), (2, "A; B", 2)])

    def test_municipio_mais_proximo(self):
        self.assertEqual(mais_proximo(-15.8667, -47.9333)["nome"], "Brasília")


if __name__ == "__main__":
    unittest.main()
