// O que mais de uma tela do ResolvIA usa: os ícones das telas, as opções da repetição e o que o aparelho guarda.
import { html, unsafeSVG } from "../../vendor/lit-all.min.js";
import { ICONS } from "../helpers/icons.js";

export const THEME_KEY = "resolvia.theme";
export const LOCAL_PREFS_KEY = "resolvia.prefs";

export const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name] || ICONS["list-checks"])}</svg>`;
export const store = {
  get(key, fallback) {
    try {
      const v = localStorage.getItem(key);
      return v == null ? fallback : JSON.parse(v);
    } catch {
      return fallback;
    }
  },
  set(key, value) {
    try {
      localStorage.setItem(key, JSON.stringify(value));
    } catch {
      /* private mode etc. */
    }
  },
};
export const LADO_CURTO = "resolvia-lado-curto"; // A barra lateral recolhida, em cada aparelho
// Buscar › Incluir: closed or open, and De quem é (the person whose lists are shown), kept on the device
export const INCLUIR_KEY = "resolvia-incluir-fechado";
export const AGRUPAR_FECHADO_KEY = "resolvia-agrupar-fechado"; // O bloco Agrupar por fechado
export const quickIc = (label) => ({ Hoje: "sun", "Amanhã": "sunrise", Ontem: "undo-2" })[label] || "calendar-days";
// the screens opened from the menu Mais: the bar keeps Mais lit, and "‹ Mais" goes back to the menu
export const IN_MORE = ["listas", "graficos", "relatorio", "consertos", "config", "sobre"];
// Novo/Editar item › Horário: Dia todo, this one or another
export const DEFAULT_TIME = "08:00";
