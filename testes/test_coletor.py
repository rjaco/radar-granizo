import json, unittest
from datetime import datetime
from coletor import aeroportos, inmet, noticias as n, principal
from coletor.lugares import achar_cidades, dentro, mais_proximo, por_codigo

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
        gr, ts = aeroportos.interpretar([["SBBR", "2026-11-07 17:14", "+TSGRRA", "SBBR 071714Z 26028G40KT 1000 +TSGRRA 20/18 Q1017"],
                                         ["SBBR", "2026-11-07 18:00", "TSGR", "SBBR 071800Z 26010KT 3000 TSGR 20/18 Q1017"],
                                         ["SBCT", "2026-11-07 18:00", "+TSRA", "SBCT 071800Z 26010KT 3000 +TSRA 20/18 Q1017"],
                                         ["SBPA", "2026-11-07 18:00", "-RA", "SBPA 071800Z 26010KT 9999 -RA 20/18 Q1017"]])
        self.assertEqual([(g["ibge"], g["data"], g["hora"], g["rajada_kmh"]) for g in gr], [(5300108, "2026-11-07", "14:14", 74)])
        self.assertEqual(len(ts), 1)

    def test_dia_muda_com_o_fuso(self):
        self.assertEqual(aeroportos.interpretar([["SBCG", "2026-12-02 01:41", "TSGR", "x"]])[0][0]["data"], "2026-12-01")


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
    def caso(self, dia, url):
        return {"id": f"noticia-1-{dia}", "data": dia, "ibge": 1, "local": None, "fonte": "noticia", "pedra": None, "carros_citados": False, "links": [{"titulo": "t", "url": url}]}

    def test_junta_dias_vizinhos_e_nao_duplica(self):
        r = principal.juntar([self.caso("2026-12-14", "a")], [self.caso("2026-12-15", "b"), self.caso("2026-12-15", "b"), self.caso("2026-12-20", "c")])
        self.assertEqual([(o["data"], len(o["links"])) for o in r], [("2026-12-14", 2), ("2026-12-20", 1)])

    def test_rodar_duas_vezes_nao_muda_nada(self):
        um = principal.juntar([], [self.caso("2026-12-14", "a")])
        antes = json.dumps(um)
        self.assertEqual(json.dumps(principal.juntar(um, [self.caso("2026-12-14", "a")])), antes)

    def test_aeroporto_mais_proximo(self):
        self.assertEqual(mais_proximo(-15.8667, -47.9333)["nome"], "Brasília")


if __name__ == "__main__":
    unittest.main()
