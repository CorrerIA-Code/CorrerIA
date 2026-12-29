/* As partes comuns de shared/web/parts ainda devolvem texto (há app que não passou para o Lit): aqui, e só aqui, ele vira marcação do Lit. */
import * as about from "../shared/about.js";
import * as aiUsageByKind from "../shared/ai-usage-by-kind.js";
import * as aiUsage from "../shared/ai-usage.js";
import * as sideMenu from "../shared/side-menu.js";
import { pronto } from "../shared/lit.js";

export function sobreApps(...a) { return pronto(about.sobreApps(...a)); }
export function versoesHtml(...a) { return pronto(about.versoesHtml(...a)); }
export function graficoUsoIA(...a) { return pronto(aiUsageByKind.graficoUsoIA(...a)); }
export function corpoUso(...a) { return pronto(aiUsage.corpoUso(...a)); }
export function dobraLado(...a) { return pronto(sideMenu.dobraLado(...a)); }
