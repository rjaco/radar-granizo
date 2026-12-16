/* Painel do Radar de granizo. Lê os arquivos de dados/ e desenha mapa e listas. Não chama nenhum serviço pago. */
(async () => {
const $ = s => document.querySelector(s);
const NIVEIS = {"Perigo Potencial": 1, "Perigo": 2, "Grande Perigo": 3};
const FONTES = {noticia: "Notícia", aeroporto: "Aeroporto", manual: "Anotado por nós"};
const REGIOES = {"Centro-Oeste": "DF GO MT MS", Sudeste: "SP MG RJ ES", Sul: "PR SC RS", Norte: "AC AM AP PA RO RR TO", Nordeste: "AL BA CE MA PB PE PI RN SE"};
const MESES = "jan fev mar abr mai jun jul ago set out nov dez".split(" ");
const PLANO = [-15.7942, -47.8822], ENTORNO = 200;
const n = v => v.toLocaleString("pt-BR");
const curto = v => v >= 1e6 ? (v / 1e6).toLocaleString("pt-BR", {maximumFractionDigits: 1}) + " mi" : v >= 1e4 ? Math.round(v / 1e3) + " mil" : n(v);
const cidadesTxt = q => q === 1 ? "1 cidade" : n(q) + " cidades";
const simples = t => t.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().trim();
const dia = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const somar = (iso, q) => { const d = new Date(iso + "T12:00"); d.setDate(d.getDate() + q); return dia(d); };
const br = iso => iso.slice(8, 10) + "/" + iso.slice(5, 7);
const sonda = document.body.appendChild(Object.assign(document.createElement("i"), {hidden: true}));
const cor = v => { sonda.style.color = `var(${v})`; return getComputedStyle(sonda).color; };   // o canvas do mapa precisa da cor já resolvida
const url = u => /^https?:\/\//.test(u) ? u : "#";

/* Monta elementos sempre por texto: nada que vem dos jornais vira HTML. */
function el(tag, props = {}, ...filhos) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) k === "cls" ? e.className = v : k === "css" ? e.style.cssText = v : k.startsWith("on") ? e[k] = v : v != null && e.setAttribute(k, v);
  e.append(...filhos.flat().filter(f => f != null && f !== false));
  return e;
}

let P, casos, muns, estados;
try {
  const ler = f => fetch("dados/" + f, {cache: "no-cache"}).then(r => { if (!r.ok) throw Error(f + ": " + r.status); return r.json(); });
  [P, casos, muns, estados] = await Promise.all([ler("painel.json"), ler("ocorrencias.json"), ler("municipios.json"), ler("estados.json")]);
} catch (e) {
  $("#manchete").textContent = "Não consegui abrir os dados. Recarregue a página; se continuar, confira a última execução em Actions, no GitHub.";
  console.error(e); return;
}
const regiaoDe = Object.fromEntries(Object.entries(REGIOES).flatMap(([r, u]) => u.split(" ").map(x => [x, r])));
const km = (a, b, c, d) => { const r = Math.PI / 180, h = Math.sin((c - a) * r / 2) ** 2 + Math.cos(a * r) * Math.cos(c * r) * Math.sin((d - b) * r / 2) ** 2; return 12742 * Math.asin(Math.sqrt(h)); };
muns = muns.linhas.map(([ibge, nome, uf, lat, lon, carros]) => ({ibge, nome, uf, lat, lon, carros, regiao: regiaoDe[uf], km: km(...PLANO, lat, lon)}));
const porNome = new Map(muns.map(m => [simples(`${m.nome}, ${m.uf}`), m]));

/* ---- avisos: quais cidades estão dentro de cada área ---- */
function dentro(lat, lon, geo) {
  return (geo.type === "MultiPolygon" ? geo.coordinates : [geo.coordinates]).some(aneis => {
    let ok = false;
    for (const a of aneis) for (let i = 0, j = a.length - 1; i < a.length; j = i++)
      if ((a[i][1] > lat) !== (a[j][1] > lat) && lon < (a[j][0] - a[i][0]) * (lat - a[i][1]) / (a[j][1] - a[i][1]) + a[i][0]) ok = !ok;
    return ok;
  });
}
for (const a of P.avisos) a.cidades = new Set(muns.filter(m => dentro(m.lat, m.lon, a.geo)).map(m => m.ibge));

/* ---- estado da tela ---- */
const hoje = dia(new Date());
const f = {aba: "vai-cair", dia: hoje, regiao: "", uf: "", cidade: null, periodo: 90, fonte: "", ano: "", tempestades: false, limite: 30};
try { Object.assign(f, {regiao: localStorage.regiao || "", uf: localStorage.uf || ""}); } catch {}
const naArea = o => (!f.uf || o.uf === f.uf) && (!f.regiao || (f.regiao === "entorno" ? o.km <= ENTORNO : o.regiao === f.regiao));
const areaTxt = () => f.uf ? estados.features.find(x => x.properties.uf === f.uf).properties.nome : f.regiao === "entorno" ? "Brasília e entorno" : f.regiao ? "região " + f.regiao : "Brasil";
const avisosDo = d => P.avisos.filter(a => a.granizo && a.inicio.slice(0, 10) <= d && a.fim.slice(0, 10) >= d);
function cidadesDo(d) {                         // cidade -> maior nível de aviso naquele dia
  const r = new Map();
  for (const a of avisosDo(d)) for (const c of a.cidades) r.set(c, Math.max(r.get(c) || 0, NIVEIS[a.nivel] || 1));
  return r;
}

/* ---- cabeçalho e fontes ---- */
const gerado = new Date(P.gerado_em), horas = (Date.now() - gerado) / 36e5;
$("#atualizado").textContent = "Atualizado em " + gerado.toLocaleString("pt-BR", {day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit"}).replace(",", " às");
{
  const c = cidadesDo(hoje), ult = casos[0];
  $("#manchete").textContent = (c.size ? `Hoje há aviso de granizo para ${cidadesTxt(c.size)}${c.has(5300108) ? ", incluindo o Distrito Federal" : ""}.` : "Nenhum aviso de granizo para hoje.") +
    (ult ? ` Último caso confirmado: ${ult.municipio}, ${ult.uf}, em ${br(ult.data)}.` : "");
  const ruins = Object.entries(P.fontes).filter(([, x]) => !x.ok).map(([k]) => k);
  if (P.previa) { $("#alerta").textContent = "Prévia: esta cópia tem dados fixos. A versão no GitHub se atualiza sozinha, de hora em hora."; $("#alerta").hidden = false; $("footer a").hidden = true; }
  else if (horas > 12) { $("#alerta").textContent = `Estes dados têm ${Math.round(horas)} horas. A coleta automática pode ter parado.`; $("#alerta").hidden = false; }
  else if (ruins.length) { $("#alerta").textContent = `Sem resposta de ${ruins.join(" e ")} na última leitura. O painel mostra o que já estava guardado.`; $("#alerta").hidden = false; }
  $("#fontes").append(...Object.entries(P.fontes).map(([k, x]) => el("li", {}, el("b", {}, k), el("small", {}, x.ok ? x.detalhe : "Falhou: " + x.erro),
    el("small", {}, x.ultimo_ok ? "Última leitura em " + br(x.ultimo_ok) + " às " + x.ultimo_ok.slice(11, 16) : "Ainda sem leitura"))));
}

/* ---- mapa ---- */
const mapa = L.map("mapa", {zoomSnap: .25, minZoom: 3, maxZoom: 14, preferCanvas: true, attributionControl: true, scrollWheelZoom: true});
mapa.attributionControl.setPrefix(false);
const ruas = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {maxZoom: 19, className: "ruas", attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'});
mapa.createPane("estados").style.zIndex = 250;
let temRuas = false;
const camadaEstados = L.geoJSON(estados, {pane: "estados", renderer: L.svg({pane: "estados"}), interactive: false, attribution: "Avisos: INMET · Malha: IBGE"}).addTo(mapa);
const pintarEstados = () => camadaEstados.setStyle({color: cor("--fraco"), weight: 1, opacity: .6, fillColor: cor("--terra"), fillOpacity: temRuas ? 0 : 1});
ruas.once("tileload", () => { temRuas = true; pintarEstados(); }).addTo(mapa);
const camada = L.layerGroup().addTo(mapa);

function enquadrar() {
  if (f.cidade) return mapa.setView([f.cidade.lat, f.cidade.lon], 9);
  if (f.uf || REGIOES[f.regiao]) {
    const ufs = f.uf ? [f.uf] : REGIOES[f.regiao].split(" ");
    return mapa.fitBounds(L.geoJSON({type: "FeatureCollection", features: estados.features.filter(x => ufs.includes(x.properties.uf))}).getBounds(), {padding: [12, 12]});
  }
  if (f.regiao === "entorno") return mapa.fitBounds(L.latLng(PLANO).toBounds(ENTORNO * 2000));
  mapa.fitBounds([[-33.8, -73.9], [5.2, -34.8]]);
}
const distancia = o => o.uf === "DF" ? "no DF" : n(Math.round(o.km)) + " km de Brasília";
const titulo = o => o.uf === "DF" ? (o.fonte === "aeroporto" ? "Brasília, DF" : o.local ? `${o.local}, DF` : "Distrito Federal") : `${o.municipio}, ${o.uf}`;

function detalhe(o) {
  return el("div", {}, el("h3", {}, titulo(o)), el("p", {}, `${br(o.data)}/${o.data.slice(0, 4)}${o.hora ? " às " + o.hora : ""}`),
    o.local && o.fonte === "aeroporto" && el("p", {}, o.local), o.pedra && el("p", {}, "Pedra: " + o.pedra),
    o.rajada_kmh && el("p", {}, `Rajada de ${o.rajada_kmh} km/h`), o.nota && el("p", {}, o.nota), el("p", {}, distancia(o) + (o.carros ? `, frota de ${curto(o.carros)}` : "")),
    (o.links || []).map(l => el("p", {}, el("a", {href: url(l.url), target: "_blank", rel: "noopener"}, l.titulo))), el("p", {css: "font-size:12px;opacity:.7;overflow-wrap:anywhere"}, "Código: " + o.id));
}
const marcas = new Map();
/* Um ponto por lugar: o mesmo aeroporto pode ter vários dias com granizo. */
function pontos(lista) {
  const g = cor("--gelo"), fundo = cor("--bg"), lugares = new Map();
  for (const o of lista) { const k = o.lat + "," + o.lon + (o.fonte === "aeroporto"); lugares.has(k) ? lugares.get(k).push(o) : lugares.set(k, [o]); }
  for (const l of [...lugares.values()].reverse()) {
    const o = l[0], aero = o.fonte === "aeroporto";              // a lista já vem do mais novo para o mais antigo
    const m = L.circleMarker([o.lat, o.lon], {radius: Math.min(6 + 2 * Math.sqrt(l.length), 14) + (o.data >= somar(hoje, -7) ? 3 : 0), color: aero ? g : fundo, weight: aero ? 3 : 1.5,
      fillColor: aero ? fundo : g, fillOpacity: .95}).bindPopup(() => {
        const e = detalhe(m.foco || o), outros = l.filter(x => x !== (m.foco || o)); m.foco = null;
        if (outros.length) e.append(el("p", {css: "margin-top:8px"}, el("b", {}, "Outros dias aqui: "), outros.slice(0, 12).map(x => br(x.data) + "/" + x.data.slice(0, 4)).join(", ") + (outros.length > 12 ? ` e mais ${outros.length - 12}` : "")));
        return e;
      }, {maxWidth: 280}).addTo(camada);
    for (const x of l) marcas.set(x.id, m);
  }
}
function abrir(o) {
  mapa.setView([o.lat, o.lon], Math.max(mapa.getZoom(), 7)); const m = marcas.get(o.id); if (m) { m.foco = o; m.openPopup(); }
  if (innerWidth <= 900) $("#area-mapa").scrollIntoView({block: "start"});
}
function legenda(itens) {
  $("#legenda").replaceChildren(...itens.map(([css, t]) => el("li", {}, el("i", {css}), t)));
}

/* ---- abas ---- */
function barras(linhas, cls = "") {
  const max = Math.max(1, ...linhas.map(l => l[1]));
  return linhas.map(([nome, v, rotulo, aoClicar]) => el("div", {cls: "barra " + cls}, aoClicar ? el("button", {type: "button", onclick: aoClicar}, nome) : el("span", {}, nome),
    el("i", {css: `width:${v / max * 100}%`}), el("span", {}, rotulo ?? n(v))));
}

function vaiCair() {
  const doDia = avisosDo(f.dia).sort((a, b) => NIVEIS[a.nivel] - NIVEIS[b.nivel]), mapaCid = cidadesDo(f.dia);
  const lista = muns.filter(m => mapaCid.has(m.ibge) && naArea(m)), saida = [];
  for (const a of doDia) L.geoJSON(a.geo, {style: {color: cor("--n" + NIVEIS[a.nivel]), weight: 2, fillColor: cor("--n" + NIVEIS[a.nivel]), fillOpacity: .3}})
    .bindPopup(() => el("div", {}, el("h3", {}, a.nivel), el("p", {}, a.riscos), el("p", {}, `De ${br(a.inicio)} ${a.inicio.slice(11)} a ${br(a.fim)} ${a.fim.slice(11)}`)), {maxWidth: 280}).addTo(camada);
  legenda([1, 2, 3].map(i => [`background:${cor("--n" + i)}`, Object.keys(NIVEIS)[i - 1]]));
  if (f.cidade) {
    const niv = mapaCid.get(f.cidade.ibge);
    saida.push(el("p", {cls: "resposta"}, niv ? `${f.cidade.nome} está em aviso de ${Object.keys(NIVEIS)[niv - 1].toLowerCase()} com granizo em ${br(f.dia)}.` : `${f.cidade.nome} não está em aviso de granizo em ${br(f.dia)}.`));
    L.circleMarker([f.cidade.lat, f.cidade.lon], {radius: 9, color: cor("--ink"), weight: 3, fillOpacity: 0}).addTo(camada);
  }
  saida.push(el("h2", {}, lista.length ? `${cidadesTxt(lista.length)} com aviso de granizo` : "Sem aviso de granizo"), el("p", {}, `${areaTxt()}, ${br(f.dia)}`));
  if (!lista.length) saida.push(el("p", {}, "Troque o dia ou a região. O INMET publica avisos para até cinco dias."));
  else {
    saida.push(el("h3", {}, "Avisos do dia"), el("ul", {cls: "lista"}, doDia.slice().reverse().map(a => {
      const q = lista.filter(m => a.cidades.has(m.ibge)).length;
      return q ? el("li", {cls: "aviso"}, el("i", {css: `background:${cor("--n" + NIVEIS[a.nivel])}`}), el("div", {}, el("b", {}, `${a.nivel}, ${cidadesTxt(q)}`),
        el("small", {}, `${br(a.inicio)} ${a.inicio.slice(11)} até ${br(a.fim)} ${a.fim.slice(11)}`), el("small", {}, a.riscos), el("a", {href: "https://avisos.inmet.gov.br/" + Number(a.id), target: "_blank", rel: "noopener"}, "Ver no INMET"))) : null;
    })), el("h3", {}, "Maiores frotas dentro do aviso"), ...barras(lista.slice().sort((a, b) => b.carros - a.carros).slice(0, 12).map(m =>
      [`${m.nome}, ${m.uf}`, m.carros, curto(m.carros), () => escolher(m)]), "frota"));
  }
  return saida;
}

function item(o) {
  const [a, m, d] = o.data.split("-");
  return el("li", {cls: "caso"}, el("time", {datetime: o.data}, `${d}/${m}`, el("small", {}, a)), el("div", {},
    el("b", {}, el("button", {type: "button", onclick: () => abrir(o)}, titulo(o))),
    el("small", {}, [FONTES[o.fonte] + (o.fonte === "aeroporto" ? ": " + o.local.replace("Aeroporto ", "") : ""), distancia(o), o.carros && `frota de ${curto(o.carros)}`].filter(Boolean).join(", ")),
    o.pedra && el("span", {cls: "marca"}, o.pedra), o.carros_citados && el("span", {cls: "marca"}, "cita carros"), o.rajada_kmh && el("span", {cls: "marca"}, `rajada ${o.rajada_kmh} km/h`),
    o.nota && el("small", {}, o.nota), (o.links || []).slice(0, 2).map(l => el("div", {}, el("a", {href: url(l.url), target: "_blank", rel: "noopener"}, l.titulo)))));
}
const filtrar = l => l.filter(o => naArea(o) && (!f.fonte || o.fonte === f.fonte) && (!f.cidade || o.ibge === f.cidade.ibge || km(o.lat, o.lon, f.cidade.lat, f.cidade.lon) <= 50));

function caiu() {
  const desde = somar(hoje, -f.periodo), lista = filtrar(casos).filter(o => o.data >= desde), saida = [];
  if (f.tempestades) for (const t of P.tempestades.filter(t => t.data >= desde && naArea(t)))
    L.circleMarker([t.lat, t.lon], {radius: 4, color: cor("--n2"), weight: 1, fillColor: cor("--n2"), fillOpacity: .7})
      .bindPopup(() => el("div", {}, el("h3", {}, `${t.municipio}, ${t.uf}`), el("p", {}, `Tempestade forte em ${br(t.data)} às ${t.hora}`), t.rajada_kmh && el("p", {}, `Rajada de ${t.rajada_kmh} km/h`), el("p", {}, t.local))).addTo(camada);
  pontos(lista);
  const g = cor("--gelo");
  legenda([[`background:${g};border-radius:50%`, "Notícia ou anotado por nós"], [`border-color:${g};border-radius:50%`, "Visto em aeroporto"], ...(f.tempestades ? [[`background:${cor("--n2")};border-radius:50%`, "Tempestade forte, sem granizo registrado (60 dias)"]] : []), ["display:none", "Ponto maior: últimos 7 dias ou vários casos"]]);
  saida.push(el("h2", {}, lista.length === 1 ? "1 caso confirmado" : `${n(lista.length)} casos confirmados`), el("p", {}, `${f.cidade ? f.cidade.nome + " e até 50 km" : areaTxt()}, últimos ${f.periodo === 365 ? "12 meses" : f.periodo + " dias"}`));
  if (!lista.length) saida.push(el("p", {}, "Nenhum registro neste recorte. Aumente o período ou a região."));
  saida.push(el("ul", {cls: "lista", css: "margin-top:14px"}, lista.slice(0, f.limite).map(item)));
  if (lista.length > f.limite) saida.push(el("button", {type: "button", cls: "mais", onclick: () => { f.limite += 30; desenhar(); }}, `Mostrar mais ${Math.min(30, lista.length - f.limite)}`));
  return saida;
}

function historico() {
  const lista = filtrar(casos).filter(o => !f.ano || o.data.startsWith(f.ano)), saida = [];
  pontos(lista);
  const g = cor("--gelo");
  legenda([[`background:${g};border-radius:50%`, "Notícia ou anotado por nós"], [`border-color:${g};border-radius:50%`, "Visto em aeroporto"], ["display:none", "Ponto maior: mais casos no lugar"]]);
  const anos = [...new Set(casos.map(o => o.data.slice(0, 4)))].sort();
  saida.push(el("h2", {}, `${n(lista.length)} ${lista.length === 1 ? "caso guardado" : "casos guardados"}`), el("p", {}, `${f.cidade ? f.cidade.nome + " e até 50 km" : areaTxt()}, ${f.ano || anos[0] + " a " + anos.at(-1)}`));
  if (!lista.length) return saida;
  const mes = Array(12).fill(0), ano = {}, cid = new Map();
  for (const o of lista) { mes[+o.data.slice(5, 7) - 1]++; ano[o.data.slice(0, 4)] = (ano[o.data.slice(0, 4)] || 0) + 1; const c = cid.get(o.ibge) || {o, q: 0}; c.q++; cid.set(o.ibge, c); }
  saida.push(el("h3", {}, "Em que mês cai"), ...barras(MESES.map((m, i) => [m, mes[i]]), "mes"));
  if (!f.ano) saida.push(el("h3", {}, "Por ano"), ...barras(anos.filter(a => ano[a]).map(a => [a, ano[a]]), "mes"), el("p", {css: "color:var(--fraco);font-size:14px;margin-top:6px"}, "Até maio de 2026 o arquivo só tem aeroportos. As notícias entram depois, então 2026 não se compara com os anos anteriores."));
  saida.push(el("h3", {}, "Cidades com mais registros"), ...barras([...cid.values()].sort((a, b) => b.q - a.q || b.o.carros - a.o.carros).slice(0, 10).map(({o, q}) => [`${o.municipio}, ${o.uf}`, q, n(q), () => escolher(muns.find(m => m.ibge === o.ibge))])));
  const comAviso = lista.filter(o => o.avisado !== null), acertou = comAviso.filter(o => o.avisado).length;
  saida.push(el("h3", {}, "O aviso acertou?"), el("p", {css: "color:var(--fraco)"}, comAviso.length ? `De ${comAviso.length} casos desde ${br(P.inicio_arquivo_avisos)}, ${acertou} estavam dentro de uma área de aviso do INMET.` :
    `A conta começa em ${P.inicio_arquivo_avisos ? br(P.inicio_arquivo_avisos) + "/" + P.inicio_arquivo_avisos.slice(0, 4) : "breve"}, quando o painel passou a guardar os avisos. Ainda não há caso confirmado depois disso.`));
  return saida;
}

/* ---- desenhar e controles ---- */
function desenhar(mover) {
  mapa.closePopup(); camada.clearLayers(); marcas.clear();
  document.querySelectorAll("[data-aba]").forEach(e => e.hidden = !e.dataset.aba.split(" ").includes(f.aba));
  document.querySelectorAll("[role=tab]").forEach(b => { const on = b.id === "aba-" + f.aba; b.setAttribute("aria-selected", on); b.tabIndex = on ? 0 : -1; });
  $("#painel").setAttribute("aria-labelledby", "aba-" + f.aba);
  $("#dias").hidden = f.aba !== "vai-cair";
  $("#limpar").hidden = !(f.regiao || f.uf || f.cidade || f.fonte || f.ano || f.tempestades || f.periodo !== 90);
  $("#dias").replaceChildren(...[0, 1, 2, 3, 4].map(i => {
    const d = somar(hoje, i), q = cidadesDo(d).size;
    return el("button", {type: "button", "aria-pressed": d === f.dia, onclick: () => { f.dia = d; desenhar(); }}, i === 0 ? "Hoje" : i === 1 ? "Amanhã" : new Date(d + "T12:00").toLocaleDateString("pt-BR", {weekday: "short"}).replace(".", "") + " " + br(d), el("small", {}, q ? cidadesTxt(q) : "sem aviso"));
  }));
  if (f.regiao === "entorno" && !f.uf) L.circle(PLANO, {radius: ENTORNO * 1000, color: cor("--ink"), weight: 1.5, dashArray: "6 6", fill: false, interactive: false}).addTo(camada);
  $("#painel").replaceChildren(...{"vai-cair": vaiCair, caiu, historico}[f.aba]());
  if (mover) enquadrar();
}
function escolher(m) { f.cidade = m; $("#cidade").value = m ? `${m.nome}, ${m.uf}` : ""; desenhar(true); if (m && innerWidth <= 900) $("#area-mapa").scrollIntoView({block: "start"}); }
function trocarAba(a) { f.aba = a; f.limite = 30; desenhar(); }
function ufsDaRegiao() {
  const pode = REGIOES[f.regiao]?.split(" ");
  $("#uf").replaceChildren(el("option", {value: ""}, "Todos"), ...estados.features.map(x => x.properties).filter(p => !pode || pode.includes(p.uf)).sort((a, b) => a.nome.localeCompare(b.nome)).map(p => el("option", {value: p.uf}, p.nome)));
  if (pode && !pode.includes(f.uf) || f.regiao === "entorno") f.uf = "";
  $("#uf").value = f.uf; $("#uf").disabled = f.regiao === "entorno";
}
const lembrar = () => { try { localStorage.regiao = f.regiao; localStorage.uf = f.uf; } catch {} };

document.querySelectorAll("[role=tab]").forEach((b, i, t) => {
  b.onclick = () => { trocarAba(b.id.slice(4)); try { history.replaceState(null, "", "#" + f.aba); } catch {} };
  b.onkeydown = e => { const p = {ArrowRight: 1, ArrowLeft: -1}[e.key]; if (p) { const x = t[(i + p + t.length) % t.length]; x.focus(); x.click(); } };
});
$("#regiao").onchange = e => { f.regiao = e.target.value; f.cidade = null; $("#cidade").value = ""; ufsDaRegiao(); lembrar(); desenhar(true); };
$("#uf").onchange = e => { f.uf = e.target.value; f.cidade = null; $("#cidade").value = ""; lembrar(); desenhar(true); };
$("#periodo").onchange = e => { f.periodo = +e.target.value; f.limite = 30; desenhar(); };
$("#fonte").onchange = e => { f.fonte = e.target.value; f.limite = 30; desenhar(); };
$("#ano").onchange = e => { f.ano = e.target.value; desenhar(); };
$("#tempestades").onchange = e => { f.tempestades = e.target.checked; desenhar(); };
$("#cidade").oninput = e => {
  const t = simples(e.target.value);
  $("#cidades").replaceChildren(...(t.length < 2 ? [] : muns.filter(m => simples(m.nome).startsWith(t)).sort((a, b) => b.carros - a.carros).slice(0, 12).map(m => el("option", {value: `${m.nome}, ${m.uf}`}))));
  const m = porNome.get(t);
  if (m) escolher(m); else if (!t && f.cidade) escolher(null);
};
$("#cidade").onchange = e => {                  // Enter sem completar: pega a maior cidade com esse começo
  const t = simples(e.target.value); if (!t || porNome.has(t)) return;
  const m = muns.filter(m => simples(m.nome).startsWith(t)).sort((a, b) => b.carros - a.carros)[0]; if (m) escolher(m);
};
$("#filtros").onsubmit = e => e.preventDefault();
$("#filtros").onreset = () => setTimeout(() => { Object.assign(f, {regiao: "", uf: "", cidade: null, periodo: 90, fonte: "", ano: "", tempestades: false, limite: 30}); ufsDaRegiao(); lembrar(); desenhar(true); });
const lerHash = () => { const h = location.hash.slice(1); if (["vai-cair", "caiu", "historico"].includes(h) && h !== f.aba) trocarAba(h); };
addEventListener("hashchange", lerHash);
const repintar = () => { pintarEstados(); desenhar(); };
matchMedia("(prefers-color-scheme:dark)").addEventListener("change", repintar);
const temaObs = new MutationObserver(repintar); temaObs.observe(document.documentElement, {attributes: true, attributeFilter: ["data-theme"]});
const tamObs = new ResizeObserver(() => mapa.invalidateSize()); tamObs.observe($("#mapa"));

$("#ano").append(...[...new Set(casos.map(o => o.data.slice(0, 4)))].sort().reverse().map(a => el("option", {}, a)));
$("#regiao").value = f.regiao; ufsDaRegiao();
enquadrar(); pintarEstados(); desenhar(); lerHash();
})();
