// Recompensas em palavras: o nome de cada período, as cores e as ideias de demérito.
import { html, unsafeSVG } from "../../../vendor/lit-all.min.js";
import { ICONS } from "../../helpers/icons.js";

export const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name] || ICONS.calendar)}</svg>`;
// a text of one line in a box that shows all of it: Enter doesn't break the line
export const oneLine = (e) => e.key === "Enter" && !e.shiftKey && e.preventDefault();
export const initial = (name) => (name || "?").trim().charAt(0).toUpperCase();
// Quem fez Todos, cada pessoa do placar com os pontos inteiros (o servidor: o TODOS do services/home.js)
export const TODOS = "*";
export const THIS = { semana: "desta semana", quinzena: "desta quinzena", mes: "deste mês", outro: "deste período" };
export const IN = { semana: "nesta semana", quinzena: "nesta quinzena", mes: "neste mês", outro: "neste período" };
