// Mapa: MapLibre com o mapa-base do OpenFreeMap. Se ele estiver fora do ar, ficam os contornos dos países guardados aqui.
import * as ml from "../vendor/maplibre/maplibre-gl.mjs";
import { lingua } from "./idiomas.js";

const ESTILO = { claro: "https://tiles.openfreemap.org/styles/positron", escuro: "https://tiles.openfreemap.org/styles/dark" };
const VAZIO = { type: "FeatureCollection", features: [] };
let mapa, pronto = false, dados = { casos: VAZIO, avisos: VAZIO, raios: VAZIO }, escolhido = null, centro = null, aoEscolher = () => {}, balao, margem = () => 0, vez = 0;

const cor = (n) => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
export const temWebgl = () => { try { return !!document.createElement("canvas").getContext("webgl2"); } catch { return false; } };
const tema = () => document.documentElement.dataset.tema;

// O mapa-base entra nas cores do painel: terra e água em grafite (ou cinza claro), divisas finas e nomes legíveis.
const TOM = {
  escuro: { terra: "#141b23", mata: "#161e27", agua: "#0a0f14", pais: "#46566a", divisa: "#26313d", via: "#1e2832", nome: "#93a3b4", halo: "#10161d" },
  claro: { terra: "#f3f5f8", mata: "#edf1f4", agua: "#d5dfe9", pais: "#93a2b2", divisa: "#cdd6df", via: "#e1e7ed", nome: "#5a6878", halo: "#ffffff" },
};
function tingir(e, T) {
  for (const c of e.layers) {
    const p = (c.paint ||= {}), id = c.id + " " + (c["source-layer"] || "");
    if (c.type === "background") p["background-color"] = T.terra;
    else if (c.type === "fill" || c.type === "fill-extrusion") { p[c.type + "-color"] = /water|ocean/.test(id) ? T.agua : T.mata; delete p["fill-pattern"]; delete p["fill-outline-color"]; }
    else if (c.type === "line") p["line-color"] = /country|_2\b/.test(id) ? T.pais : /boundary|admin/.test(id) ? T.divisa : /water/.test(id) ? T.agua : T.via;
    else if (c.type === "symbol") { p["text-color"] = T.nome; p["text-halo-color"] = T.halo; p["text-halo-width"] = 1.1; delete p["text-opacity"]; delete c.layout?.["icon-image"]; }
  }
}

async function estilo() {
  try {
    const r = await fetch(ESTILO[tema()], { signal: AbortSignal.timeout(9000) });
    if (!r.ok) throw new Error(r.status);
    const e = await r.json();
    for (const c of e.layers) if (c.layout?.["text-field"] && !/shield|ref|housenumber/.test(c.id)) {
      c.layout["text-field"] = ["coalesce", ["get", "name:" + lingua], ["get", "name:latin"], ["get", "name"]];
    }
    tingir(e, TOM[tema()] || TOM.claro);
    return e;
  } catch (erro) {
    console.warn("mapa-base fora do ar, usando contornos locais:", erro);
    const paises = await fetch("dados/contornos.json").then((r) => r.json()).catch(() => []);
    return { version: 8, sources: { paises: { type: "geojson", attribution: "Natural Earth", data: { type: "FeatureCollection", features: paises.map((p) => ({ type: "Feature", properties: {}, geometry: { type: "MultiPolygon", coordinates: p.geo } })) } } },
      layers: [{ id: "fundo", type: "background", paint: { "background-color": cor("--fundo-2") } }, { id: "terra", type: "fill", source: "paises", paint: { "fill-color": cor("--fundo") } }, { id: "divisa", type: "line", source: "paises", paint: { "line-color": cor("--neutro"), "line-width": 0.8 } }] };
  }
}

function camadas() {
  for (const f of ["avisos", "raios", "casos"]) if (!mapa.getSource(f)) mapa.addSource(f, { type: "geojson", data: dados[f] });
  if (!mapa.getSource("escolhido")) mapa.addSource("escolhido", { type: "geojson", data: VAZIO });
  if (!mapa.getSource("alcance")) mapa.addSource("alcance", { type: "geojson", data: VAZIO });
  if (mapa.getLayer("casos")) return;
  mapa.addLayer({ id: "alcance", type: "line", source: "alcance", paint: { "line-color": cor("--acao"), "line-width": 1, "line-opacity": ["match", ["get", "km"], 200, 0.75, 0.32] } });
  const classe = (v) => ["match", ["get", "k"], 1, v[1], 2, v[2], 3, v[3], 4, v[4], v[0]];
  const cores = classe([0, 1, 2, 3, 4].map((i) => cor("--p" + i)));
  const raio = ["interpolate", ["linear"], ["zoom"], 1, classe([2.6, 2.2, 3, 4, 5.4]), 5, classe([4.4, 3.8, 5.2, 7, 9.6]), 9, classe([8, 8, 11, 15, 20])];
  mapa.addLayer({ id: "avisos-fundo", type: "fill", source: "avisos", paint: { "fill-color": ["case", ["get", "g"], cor("--aviso"), cor("--p0")], "fill-opacity": ["interpolate", ["linear"], ["get", "n"], 1, 0.07, 4, 0.24] } });
  mapa.addLayer({ id: "avisos-linha", type: "line", source: "avisos", paint: { "line-color": ["case", ["get", "g"], cor("--aviso"), cor("--p0")], "line-width": 1, "line-opacity": 0.75 } });
  mapa.addLayer({ id: "raios", type: "symbol", source: "raios", layout: { "icon-image": "raio", "icon-size": 0.5, "icon-allow-overlap": true } });
  // anel fino em volta do que caiu de ontem para hoje
  mapa.addLayer({ id: "recentes", type: "circle", source: "casos", filter: ["==", ["get", "r"], 1], paint: { "circle-radius": ["interpolate", ["linear"], ["zoom"], 1, 7, 5, 13, 9, 24], "circle-color": cores, "circle-opacity": 0.16, "circle-stroke-width": 1, "circle-stroke-color": cores, "circle-stroke-opacity": 0.7 } });
  // cheio = confirmado; vazado = só relatado
  mapa.addLayer({ id: "casos", type: "circle", source: "casos", layout: { "circle-sort-key": ["+", ["get", "k"], ["*", 5, ["get", "c"]]] },
    paint: { "circle-radius": raio, "circle-color": ["case", ["==", ["get", "c"], 1], cores, cor("--fundo")], "circle-opacity": ["case", ["==", ["get", "c"], 1], 0.88, 0.75],
      "circle-stroke-color": ["case", ["==", ["get", "c"], 1], cor("--anel"), cores], "circle-stroke-width": ["interpolate", ["linear"], ["zoom"], 1, ["case", ["==", ["get", "c"], 1], 0.4, 1.4], 5, ["case", ["==", ["get", "c"], 1], 0.8, 2.2]] } });
  mapa.addLayer({ id: "escolhido", type: "circle", source: "escolhido", paint: { "circle-radius": 17, "circle-color": "rgba(0,0,0,0)", "circle-stroke-width": 2, "circle-stroke-color": cor("--tinta") } });
}

function figuraRaio() {
  const c = document.createElement("canvas"); c.width = c.height = 40;
  const x = c.getContext("2d");
  x.beginPath(); [[23, 3], [9, 23], [18, 23], [15, 37], [31, 16], [21, 16]].forEach(([a, b], i) => (i ? x.lineTo(a, b) : x.moveTo(a, b))); x.closePath();
  x.lineJoin = "round"; x.lineWidth = 5; x.strokeStyle = cor("--anel"); x.stroke(); x.fillStyle = cor("--p0"); x.fill();
  return x.getImageData(0, 0, 40, 40);
}

function vestir() {
  if (mapa.hasImage("raio")) mapa.removeImage("raio");
  mapa.addImage("raio", figuraRaio());
  camadas();
  pronto = true;
  for (const f of Object.keys(dados)) mapa.getSource(f).setData(dados[f]);
  marcar(escolhido); alcance(centro);
}

export async function iniciar({ escolher, folha, caixa, dica }) {
  aoEscolher = escolher; margem = folha;
  mapa = new ml.Map({ container: "mapa", style: await estilo(), bounds: caixa, fitBoundsOptions: { padding: borda() }, attributionControl: false, dragRotate: false, pitchWithRotate: false, maxZoom: 14, renderWorldCopies: true });
  mapa.touchZoomRotate.disableRotation();
  mapa.keyboard.disableRotation();
  mapa.addControl(new ml.NavigationControl({ showCompass: false }), "top-right");
  mapa.addControl(new ml.AttributionControl({ compact: true }), "bottom-right");
  mapa.on("style.load", vestir);
  mapa.on("error", (e) => console.warn("mapa:", e.error?.message || e));
  balao = new ml.Popup({ closeButton: false, closeOnClick: false, offset: 14, maxWidth: "260px" });
  const alvo = (p, f = 6) => mapa.queryRenderedFeatures([[p.x - f, p.y - f], [p.x + f, p.y + f]], { layers: ["casos", "raios"] })[0];
  if (matchMedia("(hover: hover)").matches) {
    let ultimo = null;
    mapa.on("mousemove", (e) => {
      if (!pronto) return;
      const f = alvo(e.point, 3);
      mapa.getCanvas().style.cursor = f ? "pointer" : "";
      if (f?.properties.id === ultimo) return;
      ultimo = f?.properties.id ?? null;
      if (!f) return balao.remove();
      balao.setLngLat(f.geometry.coordinates).setDOMContent(dica(f.properties.id)).addTo(mapa);
    });
    mapa.on("mouseout", () => { ultimo = null; balao.remove(); });
  }
  mapa.on("click", (e) => {
    if (!pronto) return;
    const f = alvo(e.point, 9);
    if (f) return aoEscolher("caso", f.properties.id);
    const a = mapa.queryRenderedFeatures(e.point, { layers: ["avisos-fundo"] })[0];
    if (a) aoEscolher("aviso", a.properties.id);
  });
  new ResizeObserver(() => mapa.resize()).observe(document.getElementById("mapa"));
}

const borda = () => { const estreito = innerWidth < 900; return estreito ? { top: 90, bottom: Math.min(margem(), innerHeight * 0.6) + 14, left: 16, right: 16 } : { top: 40, bottom: 70, left: document.getElementById("painel").getBoundingClientRect().right + 30, right: 70 }; };

export function mostrar(casos, avisos, raios) {
  const o = new Date(Date.now() - 864e5), ontem = new Date(o - o.getTimezoneOffset() * 6e4).toISOString().slice(0, 10);
  dados = {
    casos: { type: "FeatureCollection", features: casos.map((c) => ({ type: "Feature", properties: { id: c.id, k: c.k_, c: c.c ? 1 : 0, r: c.d >= ontem ? 1 : 0 }, geometry: { type: "Point", coordinates: [c.x, c.y] } })) },
    avisos: { type: "FeatureCollection", features: avisos.filter((a) => a.geo).map((a) => ({ type: "Feature", properties: { id: a.id, g: a.granizo, n: a.nivel }, geometry: a.geo })) },
    raios: { type: "FeatureCollection", features: raios.map((r) => ({ type: "Feature", properties: { id: r.id }, geometry: { type: "Point", coordinates: [r.lon, r.lat] } })) },
  };
  if (pronto) for (const f of Object.keys(dados)) mapa.getSource(f)?.setData(dados[f]);
}
export function marcar(ponto) {
  escolhido = ponto;
  if (pronto) mapa.getSource("escolhido")?.setData(ponto ? { type: "Feature", properties: {}, geometry: { type: "Point", coordinates: ponto } } : VAZIO);
}
/** Anéis de 100 e 200 km em volta de um ponto [lat, lon], como na tela de um radar. */
export function alcance(ponto) {
  centro = ponto;
  if (!pronto) return;
  const anel = (km) => ({ type: "Feature", properties: { km }, geometry: { type: "LineString", coordinates: Array.from({ length: 97 }, (_, i) => { const a = (i / 48) * Math.PI, la = ponto[0] + (km / 111.2) * Math.cos(a); return [ponto[1] + ((km / 111.2) * Math.sin(a)) / Math.cos((la * Math.PI) / 180), la]; }) } });
  mapa.getSource("alcance")?.setData(ponto ? { type: "FeatureCollection", features: [anel(50), anel(100), anel(150), anel(200)] } : VAZIO);
}
const calmo = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
export function irPara([x, y], zoom = 8) { mapa?.easeTo({ center: [x, y], zoom: Math.max(mapa.getZoom(), zoom), padding: borda(), duration: calmo() ? 0 : 700 }); }
export function enquadrar(caixa) { mapa?.fitBounds(caixa, { padding: borda(), maxZoom: 9, duration: calmo() ? 0 : 700 }); }
export function caixaDe(geo) {
  let a = 180, b = 90, c = -180, d = -90;
  const anda = (x) => { if (typeof x[0] === "number") { a = Math.min(a, x[0]); c = Math.max(c, x[0]); b = Math.min(b, x[1]); d = Math.max(d, x[1]); } else x.forEach(anda); };
  anda(geo.coordinates);
  return [[a, b], [c, d]];
}
export async function trocarTema() { if (!mapa) return; const minha = ++vez; const e = await estilo(); if (minha !== vez) return; pronto = false; mapa.setStyle(e, { diff: false }); }
export function esquecerDica() { balao?.remove(); }
