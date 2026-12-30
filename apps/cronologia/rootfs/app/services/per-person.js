// O índice do Agora é um só para a casa, e o que vem de outro app só para mostrar não vai para a tela de quem não abre esse app: as contas, os
// avisos e os cofrinhos do GerencIA, o que sai no OdisseIA, a folha do MemorIA e os caminhos que abrem cada um. O que a pessoa pôs aqui (a conta de
// um calendário, a folha escolhida numa rotina) e as tarefas das listas da casa ficam. Só o que vai para a tela muda: o índice, os avisos e as
// ferramentas do CorrerIA são os da casa.
import { opens } from "../shared/access.js";

const OUTSIDE = ["gerencia", "odisseia", "resolvia"];

/** Dos apps que o índice mostra, os que esta pessoa não abre. */
export const doesNotOpen = (share, login) => OUTSIDE.filter((app) => !opens(share, app, login));

/** O índice para quem não abre os apps de nao (o mesmo objeto, sem nada a tirar). fechado: a tela diz por que não mostra. */
export function forWho(ix, no) {
  const out = { ...ix };
  const strip = (app, field) => no.includes(app) && ix[field];
  if (strip("gerencia", "gerencia")) {
    if (ix.gerencia.ligado) out.gerencia = { ligado: false, fechado: true, contas: [], categorias: [], erro: null, versao: null, at: null };
    // da mesada fica o que os pontos daqui já dão; o que há no cofrinho e o que a pessoa quer comprar são de lá
    if (ix.score && ix.score.mesada_agora) out.score = { ...ix.score, mesada_agora: ix.score.mesada_agora.map(({ nome: name, valor: value }) => ({ nome: name, valor: value })) };
  }
  if (strip("odisseia", "odisseia") && ix.odisseia.ligado) out.odisseia = { ...ix.odisseia, fechado: true, painel: null, saem: [] };
  if (strip("resolvia", "todos") && ix.todos.app) out.todos = { ...ix.todos, app: { ...ix.todos.app, tela: null } };
  return no.length ? out : ix;
}

/** A folha do MemorIA (integrations/memoria.js, agora) de quem não o abre. */
export const CLOSED_SHEET = { ligado: true, encontrado: true, fechado: true, erro: null, trechos: [] };
