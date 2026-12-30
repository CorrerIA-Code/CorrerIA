// O arquivo que o CorrerIA lê: as ferramentas, os assuntos e os recursos ligados agora.
import { newFromHere } from "../services/kinds.js";
import { screenPath } from "./presence.js";
import { store, holidaysOn } from "../services/context.js";
import { home, correria, football } from "../services/wiring.js";

/**
 * O que está ligado aqui, para o CorrerIA (o recursos do correria.json; o CONTRATO.md de lá). Sem chave própria, sempre true: remédios, manutenção e
 * as contas daqui.
 */
export function featuresNow() {
  const app = store.data.app || {};
  return { recompensas: !!home.scoreboardInfo().ativo, remedios: true, manutencao: true, contas: true, feriados: holidaysOn(), resolvia: app.resolvia_on === true, local: app.event_details === true || app.sair_on === true, observacoes: app.event_details === true, ia: !app.ai_off, anexos: true, futebol: football.index().on };
}
/** The novos of now: the Tarefa only with a list of tasks that takes new ones (the ResolvIA on). */
export const newNow = () => newFromHere(home.index && home.index.todos && home.index.todos.lists, { recompensas: !!home.scoreboardInfo().ativo });
export const correriaFile = { last: "" };
/** The correria.json written again when its tela or its novos change. */
export function correriaSync() {
  const now = JSON.stringify([screenPath, newNow(), featuresNow()]);
  if (now === correriaFile.last) return;
  correriaFile.last = now;
  publishCorreria();
}
/** Com os dados que não abriram, as opções são as de casa nova: o correria.json (e a chave) fica como está. */
export function publishCorreria() {
  if (!store.arquivo.naoAbriu) correria.publish();
}
