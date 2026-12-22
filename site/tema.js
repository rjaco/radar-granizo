// Roda antes do CSS pintar a página, para não piscar claro no modo escuro.
(function () {
  var t = null;
  try { t = localStorage.getItem("tema"); } catch (e) {}
  if (t !== "claro" && t !== "escuro") t = matchMedia("(prefers-color-scheme: dark)").matches ? "escuro" : "claro";
  document.documentElement.dataset.tema = t;
})();
