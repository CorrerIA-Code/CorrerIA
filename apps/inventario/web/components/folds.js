/* O que abre e fecha, e as abas que rolam. */
import { $$, LS, ic } from "../helpers/format.js";
import { nfceIgnorarAdd } from "../screens/settings-options.js";
import { mosaicoDepois } from "./mosaic.js";

// ------------------------------------------------------------------ renderização das telas
// 1.61.0 (padrão da família): toda seção (cartão) contrai e expande num toque no cabeçalho, com a seta no canto; o
// aparelho lembra as que ficaram fechadas (pela seção: o id dela ou o título)
export const foldKey = (sec) => sec.id || ((sec.querySelector(":scope > h2") || {}).textContent || "").trim();
// Um cartão com data-recolhida (o «Onde está o valor» dos Gráficos) começa fechado; aberto, o aparelho lembra (na mesma lista, pela chave com
// «:aberta»)
const fechadaDe = (sec, shut) => (sec.hasAttribute("data-recolhida") ? !shut.has(`${foldKey(sec)}:aberta`) : shut.has(foldKey(sec)));
export function foldPanels() {
  const shut = new Set(LS.get("fechadas", []));
  $$("#view .more-panel > section.panel, #view .mscreen > section.panel, #view .mscreen .chart-pair > section.panel").forEach((sec) => {
    const h = sec.querySelector(":scope > h2");
    if (!h) return;
    if (!h.querySelector(".fold-ic")) h.insertAdjacentHTML("beforeend", `<span class="fold-ic" aria-hidden="true">${ic("chev", "sm")}</span>`);
    const closed = fechadaDe(sec, shut);
    sec.classList.add("dobra");
    sec.classList.toggle("fechada", closed);
    h.setAttribute("role", "button");
    h.setAttribute("tabindex", "-1");
    h.setAttribute("aria-expanded", String(!closed));
  });
}
// Os cartões do Agora (Cômodos, Bens, Consumíveis, Últimos cadastros) fecham e abrem pelo título, como os de Mais; o aparelho lembra (a mesma lista
// "fechadas", pelo id)
export function foldSecs() {
  const shut = new Set(LS.get("fechadas", []));
  $$("#view section.sec[id]").forEach((sec) => {
    const hd = sec.querySelector(":scope > .sec-h");
    if (!hd) return;
    if (!hd.querySelector(".fold-ic")) hd.insertAdjacentHTML("beforeend", `<span class="fold-ic" aria-hidden="true">${ic("chev", "sm")}</span>`);
    const closed = shut.has(sec.id);
    sec.classList.add("dobra");
    sec.classList.toggle("fechada", closed);
    const h = hd.querySelector("h2");
    h.setAttribute("role", "button");
    h.setAttribute("tabindex", "-1");
    h.setAttribute("aria-expanded", String(!closed));
  });
}
function toggleSec(hd) {
  const sec = hd.closest("section.sec"), shut = new Set(LS.get("fechadas", []));
  const closed = !sec.classList.contains("fechada");
  if (closed) shut.add(sec.id); else shut.delete(sec.id);
  LS.set("fechadas", [...shut]);
  sec.classList.toggle("fechada", closed);
  hd.querySelector("h2").setAttribute("aria-expanded", String(!closed));
}
function toggleFold(h) {
  const sec = h.closest("section.panel"), key = foldKey(sec), shut = new Set(LS.get("fechadas", []));
  const closed = !sec.classList.contains("fechada");
  if (sec.hasAttribute("data-recolhida")) { if (closed) shut.delete(`${key}:aberta`); else shut.add(`${key}:aberta`); }
  else if (closed) shut.add(key); else shut.delete(key);
  LS.set("fechadas", [...shut]);
  sec.classList.toggle("fechada", closed);
  h.setAttribute("aria-expanded", String(!closed));
  // a altura dele mudou (num mosaico) ou o mosaico de dentro (o do «Onde está o valor») apareceu
  if ((sec.parentElement && sec.parentElement.classList.contains("mosaico")) || sec.querySelector(".mosaico")) mosaicoDepois();
}
document.addEventListener("click", (e) => {
  const h = e.target.closest && e.target.closest("section.panel.dobra > h2");
  if (h && !e.target.closest("button, a, input, label, select, summary")) toggleFold(h);
  const hd = e.target.closest && e.target.closest("section.sec.dobra > .sec-h");
  if (hd && !e.target.closest("button, a, input, label, select, summary")) toggleSec(hd);
});
document.addEventListener("keydown", (e) => {
  if ((e.key === "Enter" || e.key === " ") && e.target.matches && e.target.matches("section.panel.dobra > h2")) { e.preventDefault(); toggleFold(e.target); }
  if (e.key === "Enter" && !e.isComposing && e.target.id === "nfce-ign-in") { e.preventDefault(); nfceIgnorarAdd(); }
});
