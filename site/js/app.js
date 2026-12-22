import { LINGUAS, t, num, nomePais, fmtData, ha, usarLingua, descobrirLingua, lingua } from "./idiomas.js";
import { barras, tabela, emTabela, pedraEMoeda } from "./graficos.js";

const $ = (s) => document.getElementById(s);
const EUROPA = new Set("AL AD AT BA BE BG BY CH CY CZ DE DK EE ES FI FO FR GB GG GI GR HR HU IE IM IS IT JE LI LT LU LV MC MD ME MK MT NL NO PL PT RO RS RU SE SI SK SM TR UA VA XK".split(" "));
const SUL = new Set("AR BO BR CL CO EC FK GF GY PE PY SR UY VE".split(" "));
const CAIXAS = { mundo: [[-125, -50], [60, 66]], BR: [[-73, -33], [-35, 4]], brasilia: [[-49.9, -17.7], [-45.9, -13.9]], US: [[-124, 25], [-68, 49]], MX: [[-117, 14.5], [-87, 32.5]], europa: [[-11, 35], [40, 66]], america_sul: [[-80, -52], [-35, 9]] };
const PERIODOS = { h24: 1, d7: 7, d30: 30, d90: 90 };
const TAMANHOS = [0, 10, 20, 40, 70];
const BRASILIA = [-15.7942, -47.8822];
const PASSO_LISTA = 60;
const REGIOES = ["BR", "brasilia", "america_sul", "europa", "US", "MX", "mundo", "perto"];
const SITUACOES = ["todos", "conf", "medida", "ativos"];

// ---------------------------------------------------------------- estado e memória
const memoria = { ler(k, p) { try { return localStorage.getItem(k) ?? p; } catch { return p; } }, gravar(k, v) { try { localStorage.setItem(k, v); } catch { /* janela anônima */ } } };
const padrao = { onde: "mundo", estado: "", quando: "d30", mm: 0, granizo: true, sit: "todos", carros: false, aba: "casos", caso: "", ordem: "data", tipo: "tudo" };
const e = { ...padrao };
let painel = null, casos = [], avisos = [], noticias = null, raios = [], unidade = "cm", mapa = null, perto = null, mostrados = PASSO_LISTA, porId = new Map(), arquivo = new Map(), carregado = "";

function ondeProvavel() {
  let z = ""; try { z = Intl.DateTimeFormat().resolvedOptions().timeZone; } catch { /* sem fuso */ }
  const pais = (navigator.language || "").slice(3, 5).toUpperCase();
  if (/Sao_Paulo|Bahia|Fortaleza|Recife|Belem|Manaus|Cuiaba|Campo_Grande|Porto_Velho|Rio_Branco|Maceio|Araguaina|Boa_Vista|Santarem|Noronha/.test(z) || pais === "BR") return "BR";
  if (/^America\/(Mexico|Monterrey|Merida|Cancun|Chihuahua|Ciudad_Juarez|Hermosillo|Mazatlan|Tijuana|Matamoros|Ojinaga|Bahia_Banderas)/.test(z)) return "MX";
  if (/^America\/(New_York|Chicago|Denver|Phoenix|Los_Angeles|Detroit|Boise|Indiana|Kentucky|North_Dakota|Anchorage|Juneau)/.test(z)) return "US";
  if (/^Europe\//.test(z)) return "europa";
  if (/^America\/(Argentina|Buenos_Aires|Santiago|Bogota|Lima|La_Paz|Caracas|Montevideo|Asuncion|Guayaquil)/.test(z)) return "america_sul";
  return "mundo";
}
function lerEndereco() {
  const p = new URLSearchParams(location.hash.slice(1));
  Object.assign(e, padrao, { onde: memoria.ler("onde", ondeProvavel()) });
  if (e.onde === "perto") e.onde = ondeProvavel();
  if (p.has("onde")) [e.onde, e.estado] = [p.get("onde").split(".")[0], p.get("onde").split(".")[1] || ""];
  if (/^(h24|d7|d30|d90|20\d\d)$/.test(p.get("quando") || "")) e.quando = p.get("quando");
  if (TAMANHOS.includes(+p.get("mm"))) e.mm = +p.get("mm");
  if (p.has("granizo")) e.granizo = p.get("granizo") !== "0";
  if (p.get("conf") === "1") e.sit = "conf";
  if (SITUACOES.includes(p.get("sit"))) e.sit = p.get("sit");
  e.carros = p.get("carros") === "1";
  if (ABAS.includes(p.get("aba"))) e.aba = p.get("aba");
  e.caso = p.get("caso") || "";
}
function escreverEndereco() {
  const p = new URLSearchParams();
  if (e.onde !== "perto") p.set("onde", e.onde + (e.estado ? "." + e.estado : ""));
  p.set("quando", e.quando);
  if (e.mm) p.set("mm", e.mm);
  if (!e.granizo) p.set("granizo", "0");
  if (e.sit !== "todos") p.set("sit", e.sit);
  if (e.carros) p.set("carros", "1");
  if (e.aba !== "casos") p.set("aba", e.aba);
  if (e.caso) p.set("caso", e.caso);
  history.replaceState(null, "", "#" + p);
  memoria.gravar("onde", e.onde);
}

// ---------------------------------------------------------------- utilidades
function el(tag, atr = {}, ...filhos) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(atr)) {
    if (v === undefined || v === null || v === false) continue;
    if (k === "class") n.className = v; else if (k === "style") n.style.cssText = v; else if (k.startsWith("on")) n.addEventListener(k.slice(2), v); else n.setAttribute(k, v === true ? "" : v);
  }
  n.append(...filhos.flat().filter((f) => f !== null && f !== undefined && f !== false));
  return n;
}
const svg = (d, classe) => { const x = document.createElementNS("http://www.w3.org/2000/svg", "svg"); x.setAttribute("viewBox", "0 0 24 24"); x.setAttribute("aria-hidden", "true"); if (classe) x.setAttribute("class", classe); const p = document.createElementNS("http://www.w3.org/2000/svg", "path"); p.setAttribute("d", d); x.append(p); return x; };
const elo = (url, ...f) => (/^https?:\/\//.test(url || "") ? el("a", { href: url, target: "_blank", rel: "noopener noreferrer" }, ...f) : el("span", {}, ...f));
const classe = (mm) => (!mm ? 0 : mm < 20 ? 1 : mm < 40 ? 2 : mm < 70 ? 3 : 4);
const DIAMETRO = [9, 9, 15, 22, 30];
const corPedra = (mm) => `var(--p${classe(mm)})`;
// aeroporto que anota "granizo miúdo" quer dizer menos de 5 mm, não uma medida
const medida = (mm) => mm < 5 ? (unidade === "pol" ? "<0.2 in" : `<${num(0.5, 1)} cm`) : (unidade === "pol" ? num(mm / 25.4, mm < 25 ? 2 : 1) + " in" : num(mm / 10, mm % 10 ? 1 : 0) + " cm");
const marcaTamanho = (mm) => (unidade === "pol" ? num(mm / 25.4, 1) + " in" : medida(mm));
const vento = (v) => (unidade === "pol" ? num(Math.round(v / 1.609)) + " mph" : num(v) + " km/h");
const distancia = (k) => (unidade === "pol" ? num(Math.round(k / 1.609)) + " mi" : num(k) + " km");
function objeto(mm) { for (const [ate, o] of [[11, "ervilha"], [18, "gude"], [28, "moeda"], [40, "noz"], [47, "golfe"], [58, "ovo"], [69, "tenis"], [88, "laranja"]]) if (mm < ate) return t("o_" + o); return t("o_toranja"); }
const km = (a, b, c, d) => { const r = Math.PI / 180, h = Math.sin(((c - a) * r) / 2) ** 2 + Math.cos(a * r) * Math.cos(c * r) * Math.sin(((d - b) * r) / 2) ** 2; return 12742 * Math.asin(Math.sqrt(h)); };
const lugar = (c) => (c.b ? `${c.b}, ${c.mun || c.l}` : c.l) || nomePais(c.p);
const onde2 = (c) => [c.mun && !c.b ? c.mun : null, c.u && c.u !== c.l ? c.u : null, nomePais(c.p)].filter(Boolean).join(", ");
const maiuscula = (s) => s.charAt(0).toUpperCase() + s.slice(1);
const diaDe = (s) => new Date(s + "T12:00:00");
const hojeLocal = () => { const d = new Date(); return new Date(d - d.getTimezoneOffset() * 6e4).toISOString().slice(0, 10); };
function nomeDia(s) {
  const dif = Math.round((diaDe(hojeLocal()) - diaDe(s)) / 864e5);
  const longo = fmtData(diaDe(s), { weekday: "long", day: "numeric", month: "long", ...(s.slice(0, 4) !== hojeLocal().slice(0, 4) && { year: "numeric" }) });
  return dif === 0 ? t("hoje") : dif === 1 ? t("ontem") : longo.charAt(0).toUpperCase() + longo.slice(1);
}
const momento = (iso) => fmtData(new Date(iso), { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

// ---------------------------------------------------------------- filtros
function naRegiao(pais, lat, lon, uf) {
  if (e.onde === "mundo") return true;
  if (e.onde === "europa") return EUROPA.has(pais);
  if (e.onde === "america_sul") return SUL.has(pais);
  if (e.onde === "brasilia") return lat !== undefined ? km(...BRASILIA, lat, lon) <= 200 : pais === "BR" && /^(DF|GO)$|Distrito Federal|Goiás/.test(uf || "");
  if (e.onde === "perto") return !!perto && lat !== undefined && km(...perto, lat, lon) <= 200;
  return pais === e.onde && (!e.estado || uf === undefined || uf === e.estado);
}
// "ativos agora" olha sempre as últimas 24 horas, qualquer que seja o período escolhido
const vigente = () => (e.sit === "ativos" ? "h24" : e.quando);
const inicioPeriodo = () => { const d = new Date(Date.now() - PERIODOS[vigente()] * 864e5); return new Date(d - d.getTimezoneOffset() * 6e4).toISOString().slice(0, 10); };
const eAno = () => /^\d{4}$/.test(vigente());
function noPeriodo(dia) { return eAno() ? dia.startsWith(vigente()) : dia >= inicioPeriodo(); }
const casosFiltrados = () => casos.filter((c) => noPeriodo(c.d) && naRegiao(c.p, c.y, c.x, c.u) && (!e.mm || (c.mm || 0) >= e.mm) && (!e.carros || c.car) && (e.sit === "conf" ? c.c : e.sit === "medida" ? c.c && c.mm : true));
const raiosFiltrados = () => (e.granizo ? [] : raios.filter((r) => noPeriodo(r.data) && naRegiao(r.pais, r.lat, r.lon, r.uf)));
function tocaRegiao(a) {
  if (e.onde === "brasilia" || e.onde === "perto") {
    if (e.onde === "perto" && !perto) return false;
    if (!a.geo) return false;
    const [y, x] = e.onde === "perto" ? perto : BRASILIA, [[a1, b1], [c1, d1]] = (a.caixa ||= caixa(a.geo));
    return x > a1 - 2 && x < c1 + 2 && y > b1 - 1.8 && y < d1 + 1.8;
  }
  return naRegiao(a.pais);
}
const caixa = (g) => { let a = 180, b = 90, c = -180, d = -90; const f = (p) => { if (typeof p[0] === "number") { a = Math.min(a, p[0]); c = Math.max(c, p[0]); b = Math.min(b, p[1]); d = Math.max(d, p[1]); } else p.forEach(f); }; f(g.coordinates); return [[a, b], [c, d]]; };
const avisosFiltrados = () => avisos.filter((a) => (!e.granizo || a.granizo) && tocaRegiao(a) && new Date(a.fim) > Date.now()).sort((a, b) => b.granizo - a.granizo || b.nivel - a.nivel);
function noticiasFiltradas() {
  const provadas = e.sit === "conf" || e.sit === "medida" ? new Set(casos.filter((c) => c.c).flatMap((c) => (c.k || []).map((k) => k.u))) : null;
  return (noticias || []).filter((n) => { const l = n.lugares?.[0]; return noPeriodo(n.quando.slice(0, 10)) && naRegiao(n.pais, l?.lat, l?.lon, l?.uf ?? n.uf) && (e.tipo === "tudo" || n.tipo === e.tipo) && (!provadas || provadas.has(n.url)); });
}

// ---------------------------------------------------------------- dados
const pegar = async (n) => { const r = await fetch("dados/" + n, { cache: "no-cache" }); if (!r.ok) throw new Error(n + " " + r.status); return r.json(); };
async function carregarCasos() {
  const nome = eAno() ? vigente() : "recentes";
  if (!arquivo.has(nome)) arquivo.set(nome, (await pegar(`casos/${nome}.json`)).map((c) => ({ ...c, k_: classe(c.mm) })));
  carregado = nome; casos = arquivo.get(nome); porId = new Map(casos.map((c) => [c.id, c]));
}
async function abrirCasoDoEndereco() {
  if (!e.caso || porId.has(e.caso)) return;
  const ano = (e.caso.match(/(20\d\d)-?\d\d-?\d\d/) || [])[1];
  if (ano && painel.anos.includes(ano) && vigente() !== ano) { e.quando = ano; if (e.sit === "ativos") e.sit = "todos"; await carregarCasos().catch(() => {}); }
  if (!porId.has(e.caso)) e.caso = "";
}

// ---------------------------------------------------------------- desenho
const ABAS = ["casos", "avisos", "noticias", "historico", "fontes"];
function textoOnde() { const k = e.onde; return k === "mundo" ? t("mundo") : CAIXAS[k] && k.length > 2 || k === "perto" ? t(k) : e.estado ? `${e.estado}, ${nomePais(k)}` : nomePais(k); }

function apertavel(caixa, lista, atual, ao) {
  const foco = caixa.contains(document.activeElement) ? document.activeElement.dataset.v : null;
  caixa.replaceChildren(...lista.map(([v, ...n]) => el("button", { type: "button", "data-v": v, "aria-pressed": String(v === atual), onclick: () => ao(v) }, n)));
  if (foco) caixa.querySelector(`[data-v="${foco}"]`)?.focus();
}
let centrada = "";
function desenharFiltros() {
  const curto = (r) => (r === "brasilia" ? "Brasília 200 km" : r === "perto" ? t("perto_curto") : r === "mundo" ? t("mundo_curto") : r === "US" ? t("eua") : r.length === 2 ? nomePais(r) : t(r));
  const fichas = REGIOES.includes(e.onde) ? REGIOES : [e.onde, ...REGIOES];
  const rolagem = $("regioes").scrollLeft;
  apertavel($("regioes"), fichas.map((r) => [r, curto(r)]), e.onde, (v) => mudar({ onde: v }));
  $("regioes").scrollLeft = rolagem;
  if (centrada !== e.onde + lingua) { centrada = e.onde + lingua; const b = $("regioes").querySelector('[aria-pressed="true"]'); $("regioes").scrollLeft = b.offsetLeft - ($("regioes").offsetWidth - b.offsetWidth) / 2; }
  const agora = e.sit === "ativos";
  apertavel($("periodo"), Object.keys(PERIODOS).map((k) => [k, k === "h24" ? "24 h" : t(k)]), agora ? "h24" : e.quando, (v) => mudar({ quando: v, ...(agora && { sit: "todos" }) }));
  $("ano").replaceChildren(el("option", { value: "" }, t("ano")), ...(painel?.anos || []).map((a) => el("option", { value: a }, a)));
  $("ano").value = eAno() ? e.quando : ""; $("ano").classList.toggle("ativo", eAno());
  apertavel($("situacao"), SITUACOES.map((k) => [k, k === "ativos" && el("i"), t("s_" + k)].filter(Boolean)), e.sit, (v) => mudar({ sit: v }));
  $("explica").textContent = t("x_" + e.sit);
  // filtros de uso raro
  const paises = Object.keys(painel?.resumo || {}).filter((p) => p.length === 2).concat(e.onde.length === 2 && !painel?.resumo[e.onde] ? [e.onde] : []).map((p) => [p, nomePais(p)]).sort((a, b) => a[1].localeCompare(b[1], lingua));
  $("onde").replaceChildren(el("option", { value: "" }, t("pela_regiao")), ...paises.map(([p, n]) => el("option", { value: p }, n)));
  $("onde").value = e.onde.length === 2 ? e.onde : "";
  const temEstado = ["BR", "US"].includes(e.onde);
  $("rotulo-estado").hidden = !temEstado;
  if (temEstado && painel) {
    const ufs = Object.keys(painel.resumo).filter((k) => k.startsWith(e.onde + "-")).map((k) => k.slice(3)).sort();
    $("estado").replaceChildren(el("option", { value: "" }, t("todos_estados")), ...ufs.map((u) => el("option", { value: u }, u)));
    $("estado").value = ufs.includes(e.estado) ? e.estado : "";
    if ($("estado").value !== e.estado) e.estado = "";
  } else if (!temEstado) e.estado = "";
  $("pedra").replaceChildren(...TAMANHOS.map((mm) => el("option", { value: mm }, mm ? marcaTamanho(mm) : t("todas"))));
  $("pedra").value = e.mm;
  $("so-granizo").checked = e.granizo; $("so-carros").checked = e.carros;
  const q = [e.estado, e.mm, e.carros, !e.granizo].filter(Boolean).length;
  $("quantos-filtros").hidden = !q; $("quantos-filtros").textContent = q; $("limpar").hidden = !q;
}
function desenharFixos() {
  document.title = t("nome");
  document.querySelectorAll("[data-t]").forEach((n) => (n.textContent = t(n.dataset.t)));
  document.querySelectorAll("[data-t-aria]").forEach((n) => { n.setAttribute("aria-label", t(n.dataset.tAria)); if (n.tagName === "BUTTON") n.title = t(n.dataset.tAria); });
  $("idioma").replaceChildren(...Object.entries(LINGUAS).map(([k, v]) => el("option", { value: k, selected: k === lingua }, v)));
  $("unidade").value = unidade;
  desenharFiltros();
  const n = { casos: casosFiltrados().length + (e.sit === "ativos" ? avisosFiltrados().length : 0), avisos: avisosFiltrados().length };
  $("abas").replaceChildren(...ABAS.map((a) => el("button", { type: "button", role: "tab", id: "aba-" + a, "aria-selected": String(a === e.aba), "aria-controls": "conteudo", tabindex: a === e.aba ? 0 : -1, onclick: () => mudar({ aba: a, caso: "" }) }, t("a_" + a), n[a] !== undefined && el("span", { class: "n" }, num(n[a])))));
  const so = (mm) => marcaTamanho(mm).replace(/ (cm|in)$/, "");
  const li = (m, txt) => el("li", {}, m, txt), bola = (k, vazada) => el("span", { class: "pedra" + (vazada ? " relatada" : ""), style: `--d:${[9, 9, 12, 16, 21][k]}px;--c:var(--p${k})` });
  $("legenda-corpo").replaceChildren(el("ul", {}, li(bola(1), `< ${so(20)}`), li(bola(2), `${so(20)}–${so(40)}`), li(bola(3), `${so(40)}–${so(70)}`), li(bola(4), `${so(70)}+ ${unidade === "pol" ? "in" : "cm"}`), li(bola(0), t("sem_medida"))),
    el("hr"), el("ul", {}, li(bola(2, true), t("relatado").toLocaleLowerCase(lingua)), li(el("span", { class: "area" }), t("l_aviso")), !e.granizo && li(svg("M14 2 5 14h6l-2 8 10-13h-6z", "raio"), t("tempestade"))));
}

function maiorDe(lista) { const provados = lista.filter((c) => c.c && c.mm); return (provados.length ? provados : lista).reduce((a, b) => ((b.mm || 0) > (a?.mm || 0) ? b : a), null); }
function desenharNumeros(lista) {
  const maior = maiorDe(lista), agora = e.sit === "ativos", av = avisosFiltrados().filter((a) => a.granizo).length;
  const caixa = (n, rotulo, c) => el("div", {}, el("b", { class: c }, n), el("span", {}, rotulo));
  $("numeros").replaceChildren(
    ...(agora ? [caixa(num(av), t("k_avisos", { n: av }), av ? "vivo" : ""), caixa(num(lista.length), t("k_24h", { n: lista.length }))] : [caixa(num(lista.length), t("k_casos", { n: lista.length })), caixa(num(lista.filter((c) => c.c).length), t("k_conf", { n: lista.filter((c) => c.c).length }))]),
    maior?.mm ? el("button", { type: "button", onclick: () => escolher("caso", maior.id) }, el("b", {}, medida(maior.mm)), el("span", {}, t("k_maior", { lugar: lugar(maior) }))) : el("div"));
}
function desenharResumo(lista) {
  const quando = t(eAno() ? "em_ano" : "em_" + vigente(), { ano: vigente() });
  if (!painel) return ($("resumo").textContent = t("carregando"));
  desenharNumeros(lista);
  if (!lista.length) return ($("resumo").textContent = t("r_zero", { quando }));
  const maior = maiorDe(lista);
  const certos = lista.filter((c) => c.c).length;
  let s = `${t("r_casos", { n: lista.length, quando })}, ${!certos ? t("r_conf0") : certos === lista.length && certos > 1 ? t("r_todos") : t("r_conf", { n: certos })}.`;
  if (maior?.mm >= 5) s += " " + t("r_maior", { mm: medida(maior.mm), lugar: lugar(maior) + (["BR", "US"].includes(e.onde) && maior.u ? ` (${maior.u})` : e.onde.length > 2 ? ` (${nomePais(maior.p)})` : "") });
  $("resumo").textContent = s;
}

function desenharFaixas() {
  const f = [], c = painel?.coletado_em;
  if (c && Date.now() - new Date(c) > 14 * 36e5) f.push(t("parado", { quando: momento(c) }));
  const ruins = Object.entries(painel?.fontes || {}).filter(([, x]) => !x.ok).map(([k]) => t("q_" + k));
  if (ruins.length) f.push(t("fora", { lista: ruins.join("; ") }));
  if (e.onde === "perto" && perto === false) f.push(t("perto_negado"));
  $("faixas").replaceChildren(...f.map((x) => el("p", { class: "faixa" }, x)));
  $("atualizado").textContent = c ? t("atualizado", { ha: ha(c) }) : "";
}

const bolinha = (c) => el("span", { class: "pedra" + (c.c ? "" : " relatada"), style: `--d:${DIAMETRO[classe(c.mm)]}px;--c:${corPedra(c.mm)}` });
const SOMENTE_FONTE = (c) => Object.keys(c.f).map((f) => t("f_" + f)).join(", ");
function linhaCaso(c) {
  return el("li", {}, el("button", { type: "button", class: "caso", onclick: () => escolher("caso", c.id) }, bolinha(c),
    el("span", {}, el("strong", {}, lugar(c)), el("small", {}, onde2(c)), el("small", {}, [c.h, c.c ? SOMENTE_FONTE(c) : `${SOMENTE_FONTE(c)}, ${t("relatado").toLocaleLowerCase(lingua)}`].filter(Boolean).join(", "))),
    c.mm ? el("span", { class: "medida" }, medida(c.mm)) : el("span", { class: "medida vazia" }, t("sem_medida"))));
}
function linhaRaio(r) {
  return el("li", {}, el("button", { type: "button", class: "caso", onclick: () => mapa?.irPara([r.lon, r.lat]) }, svg("M14 2 5 14h6l-2 8 10-13h-6z", "raio"),
    el("span", {}, el("strong", {}, r.lugar), el("small", {}, [r.uf, nomePais(r.pais)].filter(Boolean).join(", ")), el("small", {}, [r.hora, t("tempestade")].join(", "))), r.rajada ? el("span", { class: "medida vazia" }, vento(r.rajada)) : el("span")));
}
const opcoes = (lista, atual, ao) => el("div", { class: "opcoes", role: "group" }, lista.map(([v, n]) => el("button", { type: "button", "aria-pressed": String(v === atual), onclick: () => ao(v) }, n)));

function abaAtivos(lista) {
  const av = avisosFiltrados();
  return [el("h2", { class: "dia" }, t("ativos_avisos")), av.length ? el("ul", { class: "lista" }, av.slice(0, 40).map(itemAviso)) : el("p", { class: "vazio", style: "padding-block:.4rem 1rem" }, t(e.granizo ? "vazio_avisos" : "vazio_avisos2")),
    av.length > 40 ? el("button", { type: "button", class: "botao mais", onclick: () => mudar({ aba: "avisos" }) }, t("mostrar_mais", { n: av.length - 40 })) : null,
    el("h2", { class: "dia" }, t("ativos_casos")), ...(lista.length ? [el("ul", { class: "lista" }, [...lista].sort((a, b) => (a.d + (a.h || "") < b.d + (b.h || "") ? 1 : -1)).slice(0, mostrados).map(linhaCaso))] : [el("p", { class: "vazio", style: "padding-block:.4rem" }, t("ativos_nenhum"))]),
    lista.length > mostrados ? el("button", { type: "button", class: "botao mais", onclick: () => { mostrados += PASSO_LISTA * 2; desenharConteudo(); } }, t("mostrar_mais", { n: lista.length - mostrados })) : null];
}
function abaCasos(lista) {
  if (e.sit === "ativos") return abaAtivos(lista);
  const itens = [...lista.map((c) => ({ d: c.d, h: c.h || "", mm: c.mm || 0, no: () => linhaCaso(c) })), ...raiosFiltrados().map((r) => ({ d: r.data, h: r.hora || "", mm: 0, no: () => linhaRaio(r) }))];
  if (!itens.length) return [el("div", { class: "vazio" }, t("vazio_casos"), el("br"), el("button", { type: "button", class: "botao", onclick: () => mudar({ mm: 0, sit: "todos", carros: false, quando: e.quando === "h24" ? "d30" : e.quando === "d7" ? "d30" : "d90", estado: "" }) }, t("limpar")))];
  itens.sort(e.ordem === "mm" ? (a, b) => b.mm - a.mm || (a.d < b.d ? 1 : -1) : (a, b) => (a.d === b.d ? (a.h < b.h ? 1 : -1) : a.d < b.d ? 1 : -1));
  const saida = [el("div", { class: "barra" }, opcoes([["data", t("recentes")], ["mm", t("maiores")]], e.ordem, (v) => mudar({ ordem: v }, false)))];
  let ul = null, dia = null;
  for (const i of itens.slice(0, mostrados)) {
    if (e.ordem === "data" && i.d !== dia) { dia = i.d; saida.push(el("h2", { class: "dia" }, nomeDia(dia))); ul = null; }
    if (!ul) saida.push((ul = el("ul", { class: "lista" })));
    const no = i.no();
    if (e.ordem === "mm") no.querySelector("small").textContent += ", " + fmtData(diaDe(i.d), { day: "numeric", month: "short", year: "numeric" });
    ul.append(no);
  }
  const falta = itens.length - mostrados;
  if (falta > 0) saida.push(el("button", { type: "button", class: "botao mais", onclick: () => { mostrados += PASSO_LISTA * 2; desenharConteudo(); } }, t("mostrar_mais", { n: Math.min(falta, PASSO_LISTA * 2) })));
  return saida;
}

function abaDetalhe(c) {
  const eu = EUROPA.has(c.p), moeda = c.p === "BR" ? ["BR", 27] : c.p === "MX" ? ["MX", 28] : eu ? ["EU", 23.25] : ["US", 24.3];
  const n = Object.values(c.f).reduce((a, b) => a + b, 0);
  const ficha = [[t("d_quando"), nomeDia(c.d) + (c.h ? ", " + t("hora_local", { h: c.h }) : "")], [t("d_relatos"), Object.entries(c.f).map(([k, v]) => (n > 1 ? `${t("f_" + k)} (${num(v)})` : t("f_" + k))).join(", ")],
    c.car && [t("d_danos"), t("citados")], c.v && [t("d_vento"), t("rajada", { v: vento(c.v) })], c.cond && [t("d_condado"), c.cond], c.fr && [t("d_carros"), num(c.fr)], c.km !== undefined && [t("d_dist"), distancia(c.km)],
    c.av !== undefined && [t("d_aviso"), t(c.av ? "sim" : "nao")], c.obs && ["", c.obs], c.met && [t("d_boletim"), el("span", {}, c.met), "fino"]].filter(Boolean);
  const porque = c.c ? c.c.map((m) => t("m_" + m)) : [c.f.dwd ? t("nao_morador") : t("nao_jornal")];
  const busca = `https://news.google.com/search?q=${encodeURIComponent(`${{ pt: "granizo", en: "hail", es: "granizo", de: "Hagel", fr: "grêle", it: "grandine" }[{ BR: "pt", PT: "pt", DE: "de", AT: "de", FR: "fr", IT: "it" }[c.p] || (SUL.has(c.p) || ["MX", "ES"].includes(c.p) ? "es" : "en")]} ${c.b || c.mun || c.l} after:${desloca(c.d, -1)} before:${desloca(c.d, 6)}`)}`;
  const copiar = el("button", { type: "button", class: "botao", onclick: async () => { try { await navigator.clipboard.writeText(location.href); copiar.textContent = t("copiado"); } catch { prompt(t("copiar"), location.href); } } }, t("copiar"));
  return [el("article", { class: "detalhe" },
    el("button", { type: "button", class: "voltar", onclick: () => mudar({ caso: "" }) }, svg("M15 5l-7 7 7 7"), t("voltar")),
    el("h2", { tabindex: -1, id: "titulo-caso" }, lugar(c)), el("p", { class: "sub" }, onde2(c)),
    c.mm ? el("div", { class: "comparacao" }, pedraEMoeda(c.mm, moeda[1], t("c_" + moeda[0]), `var(--p${classe(c.mm)})`), el("p", {}, el("b", {}, medida(c.mm)), t("tamanho_de", { obj: objeto(c.mm) }), " ", el("br"), maiuscula(t("c_" + moeda[0])) + ": " + (unidade === "pol" ? num(moeda[1] / 25.4, 2) + " in" : num(moeda[1] / 10, 1) + " cm"))) : null,
    el("dl", { class: "ficha" }, ficha.flatMap(([a, b, k]) => [el("dt", {}, a), el("dd", { class: k }, b)])),
    el("span", { class: "selo " + (c.c ? "ok" : "") }, c.c ? svg("M5 13l4 4L19 7") : null, t(c.c ? "confirmado" : "relatado")),
    el("h3", {}, t(c.c ? "por_que" : "por_que_nao")), el("ul", { class: "porque" }, porque.map((p) => el("li", {}, p))),
    c.ap ? el("p", { class: "nota" }, t("aprox")) : null,
    c.k ? [el("h3", {}, t("noticias_caso")), el("ul", { class: "elos" }, c.k.map((k) => el("li", {}, elo(k.u, k.t), el("small", {}, k.v))))] : null,
    el("div", { class: "acoes" }, el("button", { type: "button", class: "botao", onclick: () => { folhaPara("baixa"); mapa?.irPara([c.x, c.y], 9); } }, t("ver_mapa")), el("a", { class: "botao", href: busca, target: "_blank", rel: "noopener noreferrer" }, t("buscar")), copiar),
    el("p", { class: "nota", style: "margin-top:1.2rem;overflow-wrap:anywhere" }, "id: " + c.id))];
}
const desloca = (d, n) => new Date(new Date(d + "T12:00:00Z").getTime() + n * 864e5).toISOString().slice(0, 10);

const itemAviso = (a) => el("li", { class: "item", id: "av-" + a.id }, el("div", { class: "aviso" + (a.granizo ? " g" : "") },
    el("strong", {}, a.fonte === "spc" ? t("ev_spc") : maiuscula(a.evento || t("a_avisos")), ", ", nomePais(a.pais)),
    a.chance ? el("p", {}, t("chance", { n: a.chance })) : null, a.area ? el("p", {}, a.area) : null, a.texto ? el("p", {}, a.texto) : null,
    el("p", {}, new Date(a.inicio) > Date.now() ? t("de_ate", { a: momento(a.inicio), b: momento(a.fim) }) : t("ate", { b: momento(a.fim) })),
    el("span", { class: "selo" + (a.granizo ? " granizo" : "") }, t(a.granizo ? "cita" : "nao_cita")), el("span", { class: "selo" }, t("n" + Math.max(1, a.nivel))), a.mm ? el("span", { class: "selo" }, t("pedra_ate", { mm: medida(a.mm) })) : null,
    el("p", {}, a.geo ? el("button", { type: "button", class: "voltar", style: "padding:0;margin-right:1rem", onclick: () => { folhaPara("baixa"); mapa?.enquadrar(caixa(a.geo)); } }, t("ver_mapa")) : el("span", { style: "margin-right:1rem" }, t("sem_contorno")), elo(a.url, t("oficial")))));
function abaAvisos() {
  const lista = avisosFiltrados(), nota = e.granizo && avisos.some((a) => !a.granizo && tocaRegiao(a)) ? el("div", { class: "vazio" }, el("button", { type: "button", class: "botao", onclick: () => mudar({ granizo: false }) }, t("incluir_trovoada"))) : null;
  if (!lista.length) return [el("p", { class: "vazio" }, t(e.granizo ? "vazio_avisos" : "vazio_avisos2")), nota];
  return [el("ul", { class: "lista" }, lista.map(itemAviso)), nota];
}

function abaNoticias() {
  if (!noticias) return [el("p", { class: "vazio" }, t("carregando"))];
  const barra = el("div", { class: "barra" }, opcoes([["tudo", t("tudo")], ["caiu", t("t_caiu")], ["previsao", t("t_previsao")], ["outro", t("t_outro")]], e.tipo, (v) => mudar({ tipo: v }, false)));
  const lista = noticiasFiltradas();
  const pe = el("p", { class: "vazio nota" }, t("nota_noticias"), " ", t("noticias_45"));
  if (!lista.length) return [barra, el("p", { class: "vazio" }, t("vazio_noticias")), pe];
  return [barra, el("ul", { class: "lista" }, lista.slice(0, mostrados * 2).map((n) => el("li", { class: "item noticia" }, elo(n.url, el("strong", {}, n.titulo),
    el("small", {}, [n.veiculo + (n.mais ? " " + t("mais_veiculos", { n: n.mais }) : ""), n.pais && (n.lugares?.[0] ? `${n.lugares[0].lugar}, ${nomePais(n.pais)}` : nomePais(n.pais)), ha(n.quando)].filter(Boolean).join(", ")), el("br"), el("span", { class: "selo" + (n.tipo === "previsao" ? " granizo" : "") }, t("t_" + n.tipo)))))), pe];
}

function abaHistorico(lista) {
  const cores = ["var(--p2)", "var(--neutro)"], nomes = [t("confirmado"), t("relatado")], porAno = eAno(), caixas = new Map();
  if (porAno) for (let m = 1; m <= 12; m++) { const k = `${vigente()}-${String(m).padStart(2, "0")}`; if (k <= hojeLocal().slice(0, 7)) caixas.set(k, [0, 0]); }
  else for (let d = inicioPeriodo(); d <= hojeLocal(); d = desloca(d, 1)) caixas.set(d, [0, 0]);
  for (const c of lista) { const k = porAno ? c.d.slice(0, 7) : c.d; if (caixas.has(k)) caixas.get(k)[c.c ? 0 : 1]++; }
  const chaves = [...caixas.keys()], cada = porAno ? 1 : Math.max(1, Math.ceil(chaves.length / 5));
  const itens = chaves.map((k) => { const d = diaDe(porAno ? k + "-01" : k); return { rotulo: fmtData(d, porAno ? { month: "long", year: "numeric" } : { day: "numeric", month: "long" }), curto: fmtData(d, porAno ? { month: "short" } : { day: "numeric", month: "short" }).replace(".", ""), partes: caixas.get(k) }; });
  const passo = t(porAno ? "mes" : "dia"), titulo = t("h_periodo", { passo });
  // época: soma dos meses de todos os anos guardados
  const cod = (p) => (e.onde === "mundo" ? p.length === 2 : e.onde === "europa" ? EUROPA.has(p) : e.onde === "america_sul" ? SUL.has(p) : e.onde === "brasilia" ? p === "BR-DF" || p === "BR-GO" : e.onde === "perto" ? false : p === e.onde + (e.estado ? "-" + e.estado : ""));
  const meses = Array(12).fill(0); let desde = "9";
  for (const [p, ms] of Object.entries(painel.resumo)) if (cod(p)) for (const [m, v] of Object.entries(ms)) { meses[+m.slice(5) - 1] += v[0]; if (m < desde) desde = m; }
  const agora = new Date().getMonth(), nomeMes = (i, o) => fmtData(new Date(2026, i, 15), { month: o });
  const epoca = meses.map((v, i) => ({ rotulo: nomeMes(i, "long"), curto: nomeMes(i, "short").replace(".", ""), partes: [v], forte: i === agora }));
  const agrupa = e.onde.length === 2 && ["BR", "US"].includes(e.onde) && !e.estado ? (c) => c.u : e.onde.length === 2 || e.onde === "brasilia" || e.onde === "perto" ? (c) => `${c.mun || c.l}${c.u ? ", " + c.u : ""}` : (c) => nomePais(c.p);
  const conta = new Map(); for (const c of lista) { const k = agrupa(c) || "?"; const v = conta.get(k) || [0, 0]; v[0]++; v[1] = Math.max(v[1], c.mm || 0); conta.set(k, v); }
  const topo = [...conta].sort((a, b) => b[1][0] - a[1][0] || b[1][1] - a[1][1]).slice(0, 10);
  const grandes = lista.filter((c) => c.mm).sort((a, b) => b.mm - a.mm).slice(0, 8);
  return [el("div", { class: "historico" },
    el("h3", {}, titulo), barras(itens, { cores, nomes, cada, descricao: titulo }), emTabela([passo, ...nomes], itens.filter((i) => i.partes[0] + i.partes[1]).map((i) => [i.rotulo, num(i.partes[0]), num(i.partes[1])]), [1, 2]),
    meses.some(Boolean) ? [el("h3", {}, t("h_epoca")), el("p", { class: "nota" }, t("h_epoca_nota", { ano: desde.slice(0, 4), onde: textoOnde() })), barras(epoca, { cores: ["var(--p2)"], nomes: [""], descricao: t("h_epoca") }), emTabela([t("mes"), t("casos")], epoca.map((m) => [m.rotulo, num(m.partes[0])]))] : null,
    topo.length ? [el("h3", {}, t("h_onde")), tabela([t("lugar"), t("casos"), t("maiores")], topo.map(([k, v]) => [k, num(v[0]), v[1] ? medida(v[1]) : ""]), [1, 2])] : null,
    grandes.length ? [el("h3", {}, t("maiores")), tabela([t("lugar"), t("data"), t("tamanho")], grandes.map((c) => [el("button", { type: "button", class: "voltar", style: "padding:0;min-height:28px;text-align:left", onclick: () => escolher("caso", c.id) }, `${lugar(c)}, ${c.u || nomePais(c.p)}`), fmtData(diaDe(c.d), { day: "numeric", month: "short", year: "2-digit" }), medida(c.mm)]), [2])] : null,
    el("p", { class: "nota", style: "margin-top:1.2rem" }, t("h_cobertura")))];
}

const ORIGEM = { inmet: ["INMET", "https://avisos.inmet.gov.br/"], aeroportos: ["Iowa Environmental Mesonet", "https://mesonet.agron.iastate.edu/"], nws: ["NOAA/NWS, IEM", "https://mesonet.agron.iastate.edu/lsr/"], cocorahs: ["CoCoRaHS", "https://www.cocorahs.org/"], dwd: ["Deutscher Wetterdienst", "https://opendata.dwd.de/weather/crowdsourcing/"],
  avisos_eua: ["NWS, Storm Prediction Center", "https://www.spc.noaa.gov/"], meteoalarm: ["EUMETNET - MeteoAlarm", "https://meteoalarm.org/"], smn_ar: ["SMN Argentina", "https://www.smn.gob.ar/alertas"], dmh_py: ["DMH Paraguay", "https://www.meteorologia.gov.py/"], omm: ["WMO SWIC", "https://severeweather.wmo.int/"], jornais_br: ["RSS", ""], gdelt: ["GDELT Project", "https://www.gdeltproject.org/"] };
function abaFontes(lista) {
  return [el("div", { class: "sobre" }, el("h3", {}, t("s_como")), el("ul", { class: "porque" }, [1, 2, 3].map((i) => el("li", {}, t("s_como" + i)))),
    el("h3", {}, t("s_fontes")), Object.entries(painel.fontes).map(([k, f]) => el("div", { class: "fonte" }, el("strong", {}, t("q_" + k)), el("p", {}, elo(ORIGEM[k]?.[1], ORIGEM[k]?.[0] || k), " ", el("span", { class: f.ok ? "estado-ok" : "estado-falha" }, f.ok ? t("s_lida", { ha: ha(f.ultimo_ok) }) : t("s_falhou"))))),
    el("h3", {}, t("s_limites")), el("ul", { class: "porque" }, el("li", {}, t("h_cobertura")), el("li", {}, t("s_limites2")), el("li", {}, t("s_limites1"))),
    el("h3", {}, t("creditos")), el("p", { class: "nota" }, elo("https://openfreemap.org", "OpenFreeMap"), ", ", elo("https://www.openstreetmap.org/copyright", "OpenStreetMap"), ", ", elo("https://www.openmaptiles.org/", "OpenMapTiles"), ", ", elo("https://www.geonames.org/", "GeoNames (CC BY 4.0)"), ", ", elo("https://www.naturalearthdata.com/", "Natural Earth"), ", IBGE, ", elo("https://maplibre.org/", "MapLibre"), ". MeteoAlarm, CoCoRaHS, DWD, SMN: CC BY 4.0."),
    el("div", { class: "acoes" }, el("button", { type: "button", class: "botao", onclick: () => baixarCsv(lista) }, t("baixar"))))];
}
function baixarCsv(lista) {
  // "=", "+", "-" e "@" no começo viram fórmula em planilha: ganham um apóstrofo
  const q = (v) => { v = typeof v === "number" && lingua !== "en" ? String(v).replace(".", ",") : String(v ?? ""); if (/^[=+@]|^-(?![\d.,]+$)/.test(v)) v = "'" + v; return /[;"\n]/.test(v) ? `"${v.replace(/"/g, '""')}"` : v; };
  const linhas = [["data", "hora", "pais", "estado", "lugar", "latitude", "longitude", "pedra_mm", "confirmado", "fontes", "relatos", "carros_na_cidade", "links"], ...lista.map((c) => [c.d, c.h, c.p, c.u, lugar(c), c.y, c.x, c.mm, c.c ? 1 : 0, Object.keys(c.f).join(" "), c.n || 1, c.fr, (c.k || []).map((k) => k.u).join(" ")])];
  const a = el("a", { href: URL.createObjectURL(new Blob(["\ufeff" + linhas.map((l) => l.map(q).join(";")).join("\n")], { type: "text/csv" })), download: `granizo_${e.onde}${e.estado ? "_" + e.estado : ""}_${vigente()}.csv` });
  document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}

function desenharConteudo() {
  if (!painel) return;
  const lista = casosFiltrados(), c = e.caso && porId.get(e.caso);
  $("conteudo").setAttribute("aria-labelledby", "aba-" + e.aba);
  $("conteudo").replaceChildren(...(c ? abaDetalhe(c) : { casos: abaCasos, avisos: abaAvisos, noticias: abaNoticias, historico: abaHistorico, fontes: abaFontes }[e.aba](lista)).flat().filter(Boolean));
}
function desenhar() {
  desenharFixos(); desenharFaixas();
  const lista = casosFiltrados();
  desenharResumo(lista); desenharConteudo();
  // aviso de agora não combina com mapa de ano passado
  mapa?.mostrar(lista, eAno() && e.aba !== "avisos" ? [] : avisosFiltrados(), raiosFiltrados());
  const c = e.caso && porId.get(e.caso); mapa?.marcar(c ? [c.x, c.y] : null);
  mapa?.alcance(e.onde === "brasilia" ? BRASILIA : e.onde === "perto" && perto ? perto : null);
}

// ---------------------------------------------------------------- ações
let pedido = 0;
async function mudar(novo, rolar = true) {
  const antes = { ...e }; Object.assign(e, novo);
  if ("onde" in novo) e.estado = "";
  if (["onde", "estado", "quando", "mm", "granizo", "sit", "carros"].some((k) => k in novo)) { e.caso = ""; mostrados = PASSO_LISTA; }
  if ("aba" in novo || "ordem" in novo || "tipo" in novo) mostrados = PASSO_LISTA;
  const meu = ++pedido;
  if ((eAno() ? vigente() : "recentes") !== carregado) { $("resumo").textContent = t("carregando"); try { await carregarCasos(); } catch { return falha(); } if (meu !== pedido) return; }
  if (e.onde === "perto" && !perto) { perto = await localizar(); if (meu !== pedido) return; }
  escreverEndereco(); desenhar();
  if (rolar) { const r = innerWidth < 900 ? $("rolagem") : $("conteudo"); if ("aba" in novo || "caso" in novo) r.scrollTop = innerWidth < 900 ? Math.max(0, $("conteudo").offsetTop - $("abas").offsetHeight - $("rolagem").offsetTop) : 0; }
  if ("caso" in novo && e.caso) $("titulo-caso")?.focus({ preventScroll: true });
  if (e.onde !== antes.onde || e.estado !== antes.estado) enquadrarRegiao();
  if (e.aba === "noticias" || e.sit !== "todos") buscarNoticias();
}
async function buscarNoticias() { if (noticias) return; try { noticias = await pegar("noticias.json"); } catch { noticias = []; } if (e.aba === "noticias" && !e.caso) desenharConteudo(); }
function escolher(tipo, id) {
  mapa?.esquecerDica();
  if (tipo === "aviso") { folhaPara("meia"); mudar({ aba: "avisos", caso: "" }, false); return document.getElementById("av-" + id)?.scrollIntoView({ block: "start" }); }
  const r = raios.find((x) => x.id === id);
  if (r) return mapa.irPara([r.lon, r.lat]);
  folhaPara("meia"); mudar({ caso: id });
  const c = porId.get(id); if (c) mapa?.irPara([c.x, c.y], 7);
}
const localizar = () => new Promise((ok) => { if (!navigator.geolocation) return ok(false); navigator.geolocation.getCurrentPosition((p) => ok([p.coords.latitude, p.coords.longitude]), () => ok(false), { timeout: 12000, maximumAge: 6e5 }); });
function caixaRegiao() {
  if (e.onde === "perto") return perto ? [[perto[1] - 2.2, perto[0] - 2], [perto[1] + 2.2, perto[0] + 2]] : CAIXAS.mundo;
  if (CAIXAS[e.onde] && !e.estado) return CAIXAS[e.onde];
  const pts = [...arquivo.values()].flat().filter((c) => naRegiao(c.p, c.y, c.x, c.u));
  if (!pts.length) return CAIXAS[e.onde] || CAIXAS.mundo;
  const xs = pts.map((c) => c.x), ys = pts.map((c) => c.y), f = 0.8, faixa = (v) => [v.reduce((a, b) => Math.min(a, b)), v.reduce((a, b) => Math.max(a, b))], [a, b] = faixa(xs), [c, d] = faixa(ys);
  return [[a - f, c - f], [b + f, d + f]];
}
const enquadrarRegiao = () => mapa?.enquadrar(caixaRegiao());
function falha() { $("resumo").textContent = t("erro_dados"); $("conteudo").replaceChildren(el("div", { class: "vazio" }, el("button", { type: "button", class: "botao", onclick: () => location.reload() }, t("tentar")))); }
function dica(id) {
  const c = porId.get(id); if (c) return el("div", {}, lugar(c), el("small", {}, [nomeDia(c.d), c.mm ? medida(c.mm) : t("sem_tamanho")].join(", ")), el("small", {}, t(c.c ? "confirmado" : "relatado")));
  const r = raios.find((x) => x.id === id); return el("div", {}, r?.lugar || "", el("small", {}, t("tempestade")));
}

// ---------------------------------------------------------------- folha do celular
const ALTURAS = { baixa: 0.27, meia: 0.56, cheia: 0.94 };
let posicao = "meia";
const folhaPx = () => (innerWidth < 900 ? $("painel").offsetHeight : 0);
function folhaPara(p) { posicao = p; $("painel").style.setProperty("--folha", ALTURAS[p] * 100 + "%"); }
function ligarFolha() {
  const alca = $("alca"), painelEl = $("painel"); let ini = null;
  alca.addEventListener("pointerdown", (ev) => { ini = { y: ev.clientY, h: painelEl.offsetHeight, andou: false }; alca.setPointerCapture(ev.pointerId); painelEl.classList.add("arrastando"); });
  alca.addEventListener("pointermove", (ev) => { if (!ini) return; const d = ini.y - ev.clientY; if (Math.abs(d) > 5) ini.andou = true; const total = painelEl.parentElement.offsetHeight; painelEl.style.setProperty("--folha", Math.min(0.94, Math.max(0.12, (ini.h + d) / total)) * 100 + "%"); });
  let arrastou = false;
  const proxima = () => folhaPara({ baixa: "meia", meia: "cheia", cheia: "baixa" }[posicao]);
  const solta = () => {
    if (!ini) return;
    painelEl.classList.remove("arrastando"); arrastou = ini.andou; ini = null;
    const f = painelEl.offsetHeight / painelEl.parentElement.offsetHeight;
    if (arrastou) folhaPara(Object.keys(ALTURAS).reduce((a, b) => (Math.abs(ALTURAS[b] - f) < Math.abs(ALTURAS[a] - f) ? b : a)));
  };
  alca.addEventListener("pointerup", solta); alca.addEventListener("pointercancel", solta);
  alca.addEventListener("click", () => { if (!arrastou) proxima(); arrastou = false; });      // toque ou teclado
}

// ---------------------------------------------------------------- partida
async function carregarTudo() {
  const [p, a, r] = await Promise.all([pegar("painel.json"), pegar("avisos.json").catch(() => []), pegar("tempestades.json").catch(() => [])]);
  painel = p; avisos = a; raios = r; arquivo.clear();
  if (eAno() && !painel.anos.includes(e.quando)) e.quando = padrao.quando;
  await carregarCasos(); await abrirCasoDoEndereco();
}
async function partir() {
  usarLingua(memoria.ler("idioma", "") || descobrirLingua());
  unidade = memoria.ler("unidade", lingua === "en" && /US|LR|MM/.test(navigator.language) ? "pol" : "cm");
  lerEndereco();
  if (innerWidth >= 1240) $("legenda").open = true;
  desenharFixos(); $("resumo").textContent = t("carregando");
  $("idioma").addEventListener("change", (ev) => { usarLingua(ev.target.value); memoria.gravar("idioma", lingua); desenhar(); mapa?.trocarTema(); });
  $("unidade").addEventListener("change", (ev) => { unidade = ev.target.value; memoria.gravar("unidade", unidade); desenhar(); });
  $("tema").addEventListener("click", () => { const n = document.documentElement.dataset.tema === "escuro" ? "claro" : "escuro"; document.documentElement.dataset.tema = n; memoria.gravar("tema", n); mapa?.trocarTema(); });
  $("onde").addEventListener("change", (ev) => mudar({ onde: ev.target.value || "mundo" }));
  $("estado").addEventListener("change", (ev) => mudar({ estado: ev.target.value }));
  $("ano").addEventListener("change", (ev) => mudar({ quando: ev.target.value || "d30", ...(e.sit === "ativos" && { sit: "todos" }) }));
  $("pedra").addEventListener("change", (ev) => mudar({ mm: +ev.target.value }));
  $("so-carros").addEventListener("change", (ev) => mudar({ carros: ev.target.checked }));
  $("limpar").addEventListener("click", () => mudar({ estado: "", mm: 0, carros: false, granizo: true }));
  $("so-granizo").addEventListener("change", (ev) => mudar({ granizo: ev.target.checked }));
  $("filtros").addEventListener("submit", (ev) => ev.preventDefault());
  $("abas").addEventListener("keydown", (ev) => { const d = { ArrowRight: 1, ArrowLeft: -1 }[ev.key]; if (!d) return; ev.preventDefault(); mudar({ aba: ABAS[(ABAS.indexOf(e.aba) + d + ABAS.length) % ABAS.length], caso: "" }).then(() => $("aba-" + e.aba).focus()); });
  addEventListener("hashchange", async () => { lerEndereco(); await carregarCasos().catch(() => {}); await abrirCasoDoEndereco(); desenhar(); enquadrarRegiao(); });
  addEventListener("keydown", (ev) => { if (ev.key === "Escape" && e.caso) mudar({ caso: "" }); });
  ligarFolha();
  try { await carregarTudo(); } catch (erro) { console.error(erro); return falha(); }
  desenhar();
  if (e.aba === "noticias" || e.sit !== "todos") buscarNoticias();
  try {
    const m = await import("./mapa.js");
    if (!m.temWebgl()) throw new Error("sem WebGL");
    await m.iniciar({ escolher, folha: folhaPx, caixa: caixaRegiao(), dica });
    mapa = m; desenhar();
    const c = porId.get(e.caso); if (c) mapa.irPara([c.x, c.y], 7);
  } catch (erro) { console.warn("mapa:", erro); $("sem-mapa").hidden = false; $("sem-mapa").textContent = t("sem_webgl"); $("legenda").hidden = true; mapa = null; folhaPara("cheia"); }
  // Página aberta o dia todo: confere se há coleta nova, sem mexer no que a pessoa está vendo.
  setInterval(async () => {
    if (document.hidden) return;
    try { const p = await pegar("painel.json"); if (p.gerado_em !== painel.gerado_em) { noticias = null; await carregarTudo(); desenhar(); if (e.aba === "noticias" || e.sit !== "todos") buscarNoticias(); } else desenharFaixas(); } catch { /* tenta de novo depois */ }
  }, 10 * 6e4);
}
partir();
