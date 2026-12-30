// O que mais de uma tela do CronologIA usa: os ícones, a janela embutida em outro app e o que o aparelho guarda.
import { html, unsafeSVG } from "../../vendor/lit-all.min.js";
import { ICONS } from "../helpers/icons.js";
import { holiday as feriadoNacional } from "../../../rootfs/app/shared/holidays.js";

// Opções › Feriados desligado, nenhum feriado na tela nem rotina pulada por ele (o holidaysOn vem das opções a cada pintura)
let holidaysOn = true;
export const holiday = (d) => (holidaysOn ? feriadoNacional(d) : null);
export const enableHolidays = (yes) => (holidaysOn = yes);

export const THEME_KEY = "cronologia.theme";
export const MODE_KEY = "cronologia.mode";
export const HOUR_H = 48;
// ?painel=1, the panel of the Tela cheia inside another app (the CorrerIA, beside its Conversa): always in the Tela cheia, at any width, without the
// button to leave it (the app around it has its own)
export const EMBED = (() => {
  try {
    return typeof location !== "undefined" && new URLSearchParams(location.search).has("painel");
  } catch {
    return false;
  }
})();
// ?conversa=1 (the CorrerIA 1.4.0): the buttons of its Conversa and of its Sair da tela cheia in the top of the panel, in place of its strip at the
// side; they tell the page around (postMessage {painel: "conversa" | "sair"}), and it tells back whether its Conversa is open and how many of its
// answers are new ({conversa: {aberta, novidade, novas}})
export const EMBED_CHAT = (() => {
  try {
    return EMBED && new URLSearchParams(location.search).has("conversa");
  } catch {
    return false;
  }
})();

export const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name] || ICONS.calendar)}</svg>`;
export const SHORT_SIDE = "cronologia-lado-curto"; // A barra lateral recolhida, em cada aparelho
/** The heading of a card (Mais and the cards of the Agora): its first child, one of these. */
export const HEAD = ".more-head, .meds-head, .bills-head, .chores-head, .prize-head, .sec-head";

export const local = {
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
