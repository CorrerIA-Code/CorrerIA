/* As partes comuns de shared/web/parts ainda devolvem texto (há app que não passou para o Lit): aqui, e só aqui, ele vira marcação do Lit. */
import * as about from "../shared/about.js";
import * as aiUsage from "../shared/ai-usage.js";
import * as sideMenu from "../shared/side-menu.js";
import { html, pronto } from "../shared/lit.js";

export function sobreApps(...a) { return pronto(about.sobreApps(...a)); }
export function versoesHtml(...a) { return pronto(about.versoesHtml(...a)); }
export function corpoUso(...a) { return pronto(aiUsage.corpoUso(...a)); }
// a de lá, mas o texto aqui pode ter um ícone; função, porque há arquivo que a usa já ao carregar
export function site(href, texto) { return html`<a href="${href}" target="_blank" rel="noopener noreferrer">${texto}</a>`; }
export function dobraLado(...a) { return pronto(sideMenu.dobraLado(...a)); }
