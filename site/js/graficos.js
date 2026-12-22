// Gráficos em SVG, com dica ao passar o dedo ou o mouse, e a mesma informação em tabela.
import { t, num } from "./idiomas.js";
const NS = "http://www.w3.org/2000/svg";
const s = (n, a = {}, ...f) => { const e = document.createElementNS(NS, n); for (const k in a) e.setAttribute(k, a[k]); e.append(...f); return e; };

/** Barras empilhadas: cada item é {rotulo, curto, partes: [n1, n2], forte}. */
export function barras(itens, { cores, nomes, altura = 150, cada = 1, formato = num, descricao }) {
  const caixa = document.createElement("div"); caixa.className = "grafico";
  const L = 390, base = altura - 22, topo = 16, max = Math.max(1, ...itens.map((i) => i.partes.reduce((a, b) => a + b, 0)));
  const passo = L / itens.length, larg = Math.min(26, Math.max(1.5, passo - Math.max(2, passo * 0.22)));
  const svg = s("svg", { viewBox: `0 0 ${L} ${altura}`, role: "img", "aria-label": descricao });
  svg.append(s("line", { class: "eixo", x1: 0, x2: L, y1: base + 0.5, y2: base + 0.5 }));
  const dica = document.createElement("div"); dica.className = "dica"; dica.hidden = true;
  const pico = itens.reduce((m, i, k) => (soma(i) > soma(itens[m]) ? k : m), 0);
  itens.forEach((it, k) => {
    const x = passo * k + (passo - larg) / 2; let y = base;
    it.partes.forEach((v, p) => {
      if (!v) return;
      const h = Math.max(1.5, (v / max) * (base - topo)), ultimo = it.partes.slice(p + 1).every((n) => !n), r = ultimo ? Math.min(4, larg / 2, h) : 0;
      y -= h;
      const alto = Math.max(0.8, h - (p && larg > 3 ? 1.5 : 0));
      svg.append(s("path", { fill: cores[p], d: `M${x} ${y + alto}V${y + r}Q${x} ${y} ${x + r} ${y}H${x + larg - r}Q${x + larg} ${y} ${x + larg} ${y + r}V${y + alto}Z` }));
    });
    if (k === pico && soma(it)) svg.append(s("text", { class: "forte", x: Math.min(L - 14, Math.max(14, x + larg / 2)), y: y - 5, "text-anchor": "middle" }, formato(soma(it))));
    if (it.curto && k % cada === 0) svg.append(s("text", { class: it.forte ? "forte" : "", x: cada > 1 && k === 0 ? 0 : cada > 1 && k + cada / 2 > itens.length ? L : x + larg / 2, y: altura - 6, "text-anchor": cada === 1 ? "middle" : k === 0 ? "start" : k + cada / 2 > itens.length ? "end" : "middle" }, it.curto));
    const zona = s("rect", { class: "toque", x: passo * k, y: 0, width: passo, height: base });
    const abre = () => {
      dica.replaceChildren(); const b = document.createElement("strong"); b.textContent = it.rotulo; dica.append(b);
      it.partes.forEach((v, p) => { const d = document.createElement("div"); d.textContent = nomes[p] ? `${nomes[p]}: ${formato(v)}` : formato(v); dica.append(d); });
      dica.hidden = false; dica.style.left = Math.min(82, Math.max(18, ((x + larg / 2) / L) * 100)) + "%"; dica.style.top = (y / altura) * 100 - 3 + "%";
    };
    zona.addEventListener("pointerenter", abre); zona.addEventListener("click", abre); zona.addEventListener("pointerleave", () => (dica.hidden = true));
    svg.append(zona);
  });
  caixa.append(svg, dica);
  if (nomes.filter(Boolean).length > 1) {
    const l = document.createElement("p"); l.className = "chaveamento";
    nomes.forEach((n, p) => { const x = document.createElement("span"), i = document.createElement("i"); i.style.background = cores[p]; x.append(i, n); l.append(x); });
    caixa.append(l);
  }
  return caixa;
}
const soma = (i) => i.partes.reduce((a, b) => a + b, 0);

export function tabela(cabecas, linhas, numericas = [1]) {
  const f = document.createElement("table"), h = f.createTHead().insertRow();
  cabecas.forEach((c, i) => { const x = document.createElement("th"); x.scope = "col"; x.textContent = c; if (numericas.includes(i)) x.className = "num"; h.append(x); });
  const b = f.createTBody();
  for (const l of linhas) { const r = b.insertRow(); l.forEach((c, i) => { const x = r.insertCell(); x.append(c); if (numericas.includes(i)) x.className = "num"; }); }
  return f;
}
export function emTabela(...a) { const d = document.createElement("details"); d.className = "tabela"; const x = document.createElement("summary"); x.textContent = t("tabela"); d.append(x, tabela(...a)); return d; }

/** Pedra ao lado de uma moeda, na mesma escala. Os anéis são as camadas de gelo de uma pedra cortada ao meio. */
export function pedraEMoeda(mm, moeda, nomeMoeda, corPedra) {
  const maior = Math.max(mm, moeda), e = Math.min(3.1, 128 / maior), R = (mm * e) / 2, r = (moeda * e) / 2, H = Math.max(R, r) * 2 + 26, W = (R + r) * 2 + 18, cy = Math.max(R, r) + 2;
  const g = s("svg", { viewBox: `0 0 ${Math.max(W, 130)} ${H}`, width: Math.max(W, 130), role: "img", "aria-label": `${num(mm / 10, 1)} cm; ${nomeMoeda}` });
  g.append(s("circle", { cx: R + 1, cy: cy + Math.max(R, r) - R, r: R, fill: corPedra }));
  [0.72, 0.46, 0.22].forEach((f, i) => R > 9 && g.append(s("circle", { cx: R + 1 + R * 0.05 * i, cy: cy + Math.max(R, r) - R - R * 0.05 * i, r: R * f, class: "camada", fill: "none", "stroke-width": 1.4 })));
  g.append(s("circle", { cx: R * 2 + 14 + r, cy: cy + Math.max(R, r) - r, r, fill: "none", stroke: "#b9974a", "stroke-width": 2 }), s("circle", { cx: R * 2 + 14 + r, cy: cy + Math.max(R, r) - r, r: r * 0.72, fill: "none", stroke: "#b9974a", "stroke-width": 1, "stroke-opacity": 0.7 }));
  return g;
}
