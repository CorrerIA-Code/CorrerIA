// O que mais de uma tela do MemorIA usa: os ícones das telas e o que o aparelho guarda.
import { html, unsafeSVG } from "../../vendor/lit-all.min.js";
import { ICONS } from "../helpers/icons.js";
import { PERIODS } from "../../../rootfs/app/services/schedule.js";

export const THEME_KEY = "memoria.theme";
// O caderno aberto em duas páginas mede só estas linhas da folha: a da esquerda, com 32 px por linha, não mostra tantas nem numa TV. Antes, a folha
// inteira era desenhada três vezes a cada letra: nas duas páginas e na cópia que mede
export const LINHAS_ESQ = 200;
// The screens of Mais (a menu, like the other apps): each one goes over the menu, and Back returns to it.
export const IN_MORE = ["categorias", "graficos", "relatorio", "config", "sobre"];
export const SHELF_KEY = "memoria.blocos.categoria";

export const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name] || ICONS.notebook)}</svg>`;
// a casa sem nenhum bloco: o mesmo começo no Agora e em Blocos
export const COMECE_TXT = "Crie um bloco de anotações e escolha quando ele abre sozinho: de manhã, à tarde, à noite ou num horário exato.";
export const COMECE = html`<p>${COMECE_TXT}</p>`;
export const LADO_CURTO = "memoria-lado-curto"; // A barra lateral recolhida, em cada aparelho
export const periodOf = (id) => PERIODS.find((p) => p.id === id);
