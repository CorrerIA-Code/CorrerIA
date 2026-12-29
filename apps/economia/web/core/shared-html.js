/* As partes comuns de shared/web/parts ainda devolvem texto (há app que não passou para o Lit): aqui, e só aqui, ele vira marcação do Lit. */
import * as about from "../shared/about.js";
import * as aiUsage from "../shared/ai-usage.js";
import { pronto } from "../shared/lit.js";

export function sobreApps(...a) { return pronto(about.sobreApps(...a)); }
export function versoesHtml(...a) { return pronto(about.versoesHtml(...a)); }
export function barrasUso(...a) { return pronto(aiUsage.barrasUso(...a)); }
export function custoUso(...a) { return pronto(aiUsage.custoUso(...a)); }
export function diaUso(...a) { return pronto(aiUsage.diaUso(...a)); }
export function legendaUso(...a) { return pronto(aiUsage.legendaUso(...a)); }
export function notasUso(...a) { return pronto(aiUsage.notasUso(...a)); }
export function quadrosUso(...a) { return pronto(aiUsage.quadrosUso(...a)); }
export function ultimoUso(...a) { return pronto(aiUsage.ultimoUso(...a)); }
