# Radar de granizo

Painel que mostra onde pode cair granizo, onde já caiu e o histórico. Roda sozinho no GitHub, de hora em hora, e não usa IA nem gasta tokens.

## Colocar no ar

1. No GitHub, crie um repositório **público** vazio chamado `radar-granizo`.
2. Nesta pasta, rode:

   ```bash
   git init -b main
   git add .
   git commit -m "Radar de granizo"
   git remote add origin https://github.com/rjaco/radar-granizo.git
   git push -u origin main
   ```

3. No repositório, abra **Settings > Pages** e, em **Source**, escolha **GitHub Actions**.
4. Abra **Actions > Radar de granizo > Run workflow**.

O painel fica em `https://rjaco.github.io/radar-granizo/`. A primeira execução, disparada pelo `push`, pode falhar se o passo 3 ainda não tiver sido feito. Basta rodar de novo.

### Público ou privado

Em repositório público, as execuções são gratuitas, mas qualquer pessoa com o link vê o painel e os dados. No GitHub gratuito, o Pages exige repositório público. Para manter tudo privado, use um plano pago ou publique a pasta `_site` em outra hospedagem. Não anote nome, telefone ou placa de cliente em `dados/manual.csv`.

## De onde vêm os dados

| O que mostra | Fonte | Limite |
| --- | --- | --- |
| Onde pode cair | Avisos do INMET | Áreas grandes: indica risco, não certeza |
| Onde caiu, observado | Boletins de 112 aeroportos (METAR), pelo arquivo da Universidade Estadual de Iowa | Só vê o que cai no aeroporto |
| Onde caiu, noticiado | Feeds RSS de 39 jornais, com regras fixas de texto | Pode errar cidade ou data; confira a notícia |
| Onde caiu, anotado | `dados/manual.csv` | Depende de vocês |
| Frota por cidade | IBGE e Senatran, 2025 | Carros, caminhonetes, camionetas e utilitários |

O INMET permite reproduzir o conteúdo com citação da fonte. Das notícias, o projeto guarda só título, link e fatos, nunca o texto.

## Usar no dia a dia

**Anotar um caso que vocês souberam por fora.** Edite `dados/manual.csv` pelo site do GitHub e acrescente uma linha:

```
2026-12-16,15:30,Brasília,DF,Sobradinho,2 cm,sim,Cliente mandou foto do capô,,
```

As colunas são data, hora, município, UF, local, pedra, carros (`sim` ou vazio), observação, título e link. Se a observação tiver vírgula, coloque o texto entre aspas. O painel se atualiza em seguida.

**Esconder um caso errado.** Toque no ponto do mapa, copie o código e cole em `dados/ignorar.txt`.

**Acrescentar jornais.** Edite `config/feeds.json`. Para ampliar a busca, crie um alerta no Google Alertas com as palavras `"chuva de granizo"`, escolha entrega em **Feed RSS** e cole o endereço como mais um item.

## Onde fica o banco de dados

Em `dados/`, dentro do próprio repositório. Cada mudança vira um commit, então nada se perde e dá para voltar a qualquer data.

- `ocorrencias.json`: granizo que caiu, desde 2016 nos aeroportos e desde maio de 2026 nas notícias
- `avisos/AAAA-MM.json`: avisos do INMET, com a área de cada um
- `tempestades.json`: tempestades fortes sem granizo, dos últimos 60 dias
- `estado.json`: última leitura de cada fonte

## Rodar no computador

Precisa só de Python 3.11 ou mais novo, sem instalar bibliotecas.

```bash
python3 -m unittest                      # testes
python3 -m coletor.principal             # coleta e monta o site
python3 -m http.server -d _site 8000     # abre em http://localhost:8000
python3 -m coletor.principal --historico 2010   # busca mais anos nos aeroportos
python3 -m coletor.montar_base           # atualiza a frota, uma vez por ano
```

## Se algo parar

- O painel mostra uma faixa vermelha quando uma fonte falha ou quando os dados têm mais de 12 horas.
- Se todas as fontes falharem, o GitHub marca a execução com erro e avisa por e-mail, conforme as suas notificações.
- O GitHub desliga agendamentos de repositórios públicos após 60 dias sem atividade. As coletas que gravam dados contam como atividade; se mesmo assim ele desligar, reative em **Actions**.
- O endereço de avisos do INMET não tem documentação pública que eu tenha encontrado. Se o formato mudar, a coleta acusa o erro em vez de gravar dado errado.

Mapa com [Leaflet](https://leafletjs.com) e [OpenStreetMap](https://www.openstreetmap.org/copyright). Coordenadas dos municípios: [kelvins/municipios-brasileiros](https://github.com/kelvins/municipios-brasileiros), licença MIT.
