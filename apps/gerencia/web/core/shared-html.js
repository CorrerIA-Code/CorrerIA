/* As partes comuns de shared/web/parts ainda devolvem texto (há app que não passou para o Lit): aqui, e só aqui, ele vira marcação do Lit. */
import * as about from "../shared/about.js";
import * as aiUsageByKind from "../shared/ai-usage-by-kind.js";
import * as aiUsage from "../shared/ai-usage.js";
import * as camera from "../shared/camera.js";
import * as sideMenu from "../shared/side-menu.js";
import { html, pronto } from "../shared/lit.js";

export function sobreApps(...a) { return pronto(about.sobreApps(...a)); }
export function versoesHtml(...a) { return pronto(about.versoesHtml(...a)); }
export function graficoUsoIA(...a) { return pronto(aiUsageByKind.graficoUsoIA(...a)); }
export function barrasUso(...a) { return pronto(aiUsage.barrasUso(...a)); }
export function diaUso(...a) { return pronto(aiUsage.diaUso(...a)); }
export function dobraOnde(...a) { return pronto(aiUsage.dobraOnde(...a)); }
export function legendaUso(...a) { return pronto(aiUsage.legendaUso(...a)); }
export function quadrosUso(...a) { return pronto(aiUsage.quadrosUso(...a)); }
export function ultimoUso(...a) { return pronto(aiUsage.ultimoUso(...a)); }
// o custoUso em dois pedaços: no meio vai o Agrupar por, que é marcação da tela
const COST_GAP = '<hr>', costParts = (values, rows) => aiUsage.custoUso(values, rows, { meio: COST_GAP }).split(COST_GAP);
export function usageCostTiles(values) { return pronto(costParts(values, [])[0].trimEnd()); }
export function usageCostList(rows) { return pronto(costParts([0, 0, 0], rows)[1].trimStart()); }
// a de lá, mas o texto aqui pode ter um ícone; função, porque há arquivo que a usa já ao carregar
export function site(href, texto) { return html`<a href="${href}" target="_blank" rel="noopener noreferrer">${texto}</a>`; }
export function camTopo(...a) { return pronto(camera.camTopo(...a)); }
export function dobraLado(...a) { return pronto(sideMenu.dobraLado(...a)); }
