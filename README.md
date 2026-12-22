# Radar de granizo

Painel que mostra onde caiu granizo, de que tamanho, se está confirmado e onde pode cair. Cobre Brasil, Estados Unidos, México, Europa e América do Sul, em seis idiomas, no computador e no celular.

**No ar:** https://rjaco.github.io/radar-granizo/

Roda sozinho no GitHub Actions. Não usa IA, não gasta tokens, não tem chave de API nem servidor.

## O que dá para fazer no painel

- Filtrar por região, país, estado, **perto de mim**, período e ano (desde 2016).
- **Só granizo:** esconde tempestades e avisos que não citam granizo.
- **Mostrar:** todos, só confirmados (mesmo sem tamanho), só confirmados com medida ou ativos agora (aviso valendo ou caso nas últimas 24 horas).
- **Mais filtros:** país, estado, tamanho mínimo da pedra, só com carros atingidos.
- Ver avisos em vigor, notícias, época do granizo, maiores pedras e baixar tudo em CSV.
- Mandar um link: o endereço guarda os filtros e o caso aberto.

## O que vale como confirmado

Um destes basta:

- relato do serviço de meteorologia dos EUA, boletim de aeroporto ou voluntário treinado da CoCoRaHS;
- dois jornais diferentes, cada um com seu título;
- três moradores da Alemanha a até 25 km um do outro, no mesmo dia;
- um jornal e um morador no mesmo lugar e dia;
- um caso anotado por vocês em `dados/manual.csv`.

O resto aparece como círculo vazado, "ainda não confirmado". Relatos do mesmo dia num raio de 25 km viram um caso só, com a maior pedra medida. Entre moradores vale o segundo maior tamanho, para um exagero não virar recorde.

## De onde vêm os dados

| Fonte | O que traz | Cobertura | Uso |
| --- | --- | --- | --- |
| NOAA/NWS, pelo [arquivo da Iowa State](https://mesonet.agron.iastate.edu/lsr/) | Relatos oficiais com tamanho | EUA, desde 2016 | Domínio público |
| [CoCoRaHS](https://www.cocorahs.org/) | Voluntários treinados, pedra a partir de 1 cm | EUA e Canadá, desde 2016 | CC BY |
| [DWD, app WarnWetter](https://opendata.dwd.de/weather/crowdsourcing/) | Relatos de moradores com tamanho | Alemanha, desde 2024 | CC BY 4.0 |
| Boletins METAR, pela Iowa State | Granizo visto no aeroporto | Cerca de 6 mil aeroportos. Histórico: Brasil desde 2016, México desde 2022, Europa em 2026 | Aberto |
| [GDELT](https://www.gdeltproject.org/) | Manchetes de jornais do mundo | Mais de 20 idiomas, a partir de dezembro de 2026 | Livre, com citação |
| 39 feeds RSS | Jornais brasileiros | Brasil, desde maio de 2026 | Só título e link |
| INMET | Avisos de tempestade | Brasil | Livre, com citação |
| [MeteoAlarm](https://meteoalarm.org/) | Avisos oficiais | 38 países da Europa e vizinhos | CC BY 4.0, com link |
| NWS e [SPC](https://www.spc.noaa.gov/) | Avisos em vigor e previsão de granizo | EUA | Domínio público |
| SMN e DMH | Alertas | Argentina e Paraguai | CC BY 4.0 (SMN) |
| [Índice da OMM](https://severeweather.wmo.int/) | Avisos | México e demais países | Com citação |

Mapa: [OpenFreeMap](https://openfreemap.org), [OpenStreetMap](https://www.openstreetmap.org/copyright), [MapLibre](https://maplibre.org/). Cadastros: [GeoNames](https://www.geonames.org/) (CC BY 4.0), [Natural Earth](https://www.naturalearthdata.com/), IBGE e Senatran (frota de 2025), [municipios-brasileiros](https://github.com/kelvins/municipios-brasileiros) (MIT). Letra: Geist (OFL).

### O que ficou de fora, e por quê

- **ESWD**, o banco europeu de tempo severo: os termos proíbem uso comercial e republicação.
- **Relatos da Espanha (SINOBAS)**: exigem cadastro.
- **México**: não há relato oficial aberto. O que aparece vem de aeroportos, jornais e avisos.

### Limites

- Mais casos num país não quer dizer mais granizo. EUA e Alemanha têm rede aberta de relatos; nos outros, só aeroportos e jornais registram.
- Notícia é separada por regra de texto e pode errar. Só vira ponto no mapa quando afirma que caiu **e** traz a cidade no título.
- Não serve de alerta de emergência. O GitHub decide a hora de rodar.

## Usar no dia a dia

**Anotar um caso que vocês souberam por fora (Brasil).** Edite `dados/manual.csv` pelo site do GitHub e acrescente uma linha:

```
2026-12-16,15:30,Brasília,DF,Sobradinho,2 cm,sim,Vários carros na rua,,
```

As colunas são data, hora, município, UF, local, pedra, carros (`sim` ou vazio), observação, título e link. Se a observação tiver vírgula, coloque o texto entre aspas. **O repositório é público:** não anote nome, telefone ou placa de cliente.

**Esconder um caso errado.** Abra o caso, copie o `id` do rodapé e cole em `dados/ignorar.txt`.

**Acrescentar jornais brasileiros.** Edite `config/feeds.json`.

## De quanto em quanto tempo atualiza

O agendamento pede quatro execuções por hora, mas o GitHub pula muitas em repositórios gratuitos. Na primeira versão, que pedia uma por hora, saíram cerca de quatro por dia. O painel mostra sempre a hora da última coleta, e cada coleta busca tudo desde a anterior, então o atraso não deixa buraco. Para forçar: **Actions > Radar de granizo > Run workflow**.

## Onde fica o banco de dados

Em `dados/`, dentro do próprio repositório. Cada mudança vira um commit.

- `relatos/AAAA-MM.json`: cada relato, uma linha, com fonte, lugar, hora local e tamanho em milímetros
- `noticias.json`: manchetes dos últimos 45 dias (título, link e lugar; nunca o texto)
- `avisos/AAAA-MM.json`: avisos do INMET com a área de cada um
- `tempestades.json`: tempestades fortes sem granizo, dos últimos 14 dias
- `estado.json`: última leitura de cada fonte

## Rodar no computador

Precisa só de Python 3.11 ou mais novo, sem instalar bibliotecas.

```bash
python3 -m unittest                                # testes
python3 -m coletor.principal                       # coleta e monta o site em _site/
python3 -m http.server -d _site 8000               # abre em http://localhost:8000
python3 -m coletor.principal --so-site             # só remonta o site
python3 -m coletor.principal --historico mexico 2016   # anos anteriores: eua, brasil, mexico, europa ou alemanha
python3 -m coletor.montar_base                     # atualiza a frota brasileira
python3 -m coletor.montar_mundo /tmp/base          # atualiza aeroportos, cidades e áreas da Europa
```

| Pasta | O que tem |
| --- | --- |
| `coletor/` | Um arquivo por fonte; `casos.py` agrupa e confirma; `principal.py` conduz |
| `config/` | Cadastros: aeroportos, cidades, municípios, áreas de aviso, feeds |
| `site/` | O painel, sem etapa de compilação. Textos dos seis idiomas em `site/js/idiomas.js` |
| `testes/` | Regras de texto, leitura de cada fonte, confirmação e agrupamento |

## Se algo parar

- Uma faixa no topo do painel avisa quando uma fonte falhou na última leitura ou quando não há coleta nova há mais de 14 horas.
- Uma fonte fora do ar não derruba as outras. Se todas falharem, o GitHub marca a execução com erro e avisa por e-mail, conforme as suas notificações.
- O GitHub desliga agendamentos de repositórios públicos após 60 dias sem atividade. As coletas gravam commits, o que conta como atividade; se mesmo assim ele desligar, reative em **Actions**.
