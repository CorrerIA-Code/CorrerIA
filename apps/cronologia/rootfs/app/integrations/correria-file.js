// O arquivo que o CorrerIA lê: as ferramentas, os assuntos e os recursos ligados agora.
import { novosDaqui } from "../services/kinds.js";
import { telaPath } from "./presence.js";
import { store, feriadosOn } from "../services/context.js";
import { home, correria } from "../services/wiring.js";

/**
 * O que está ligado aqui, para o CorrerIA (o recursos do correria.json; o CONTRATO.md de lá). Sem chave própria, sempre true: remédios, manutenção e
 * as contas daqui.
 */
export function recursosAgora() {
  const app = store.data.app || {};
  return { recompensas: !!home.placarInfo().ativo, remedios: true, manutencao: true, contas: true, feriados: feriadosOn(), resolvia: app.resolvia_on === true, ia: !app.ai_off, anexos: true };
}
/** The novos of now: the Tarefa only with a list of tasks that takes new ones (the ResolvIA on). */
export const novosAgora = () => novosDaqui(home.index && home.index.todos && home.index.todos.lists, { recompensas: !!home.placarInfo().ativo });
export const correriaFile = { last: "" };
/** The correria.json written again when its tela or its novos change. */
export function correriaSync() {
  const now = JSON.stringify([telaPath, novosAgora(), recursosAgora()]);
  if (now === correriaFile.last) return;
  correriaFile.last = now;
  publicarCorreria();
}
/** Com os dados que não abriram, as opções são as de casa nova: o correria.json (e a chave) fica como está. */
export function publicarCorreria() {
  if (!store.arquivo.naoAbriu) correria.publish();
}
