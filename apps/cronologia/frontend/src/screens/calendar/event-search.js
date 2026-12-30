// A janela da busca dos compromissos, na Lista do Calendário.
import { startOfDay, addDays } from "../../helpers/util.js";

export const SEARCH_BEHIND = 14;
export const SEARCH_AHEAD = 90;
export const SEARCH_LIST = `dos últimos ${SEARCH_BEHIND} dias aos próximos ${SEARCH_AHEAD}`;

/** A janela da busca: [hoje − 14, hoje + 90] (o fim exclusivo, o começo do dia 91). */
export function searchDialog(now) {
  const d = startOfDay(now);
  return { start: addDays(d, -SEARCH_BEHIND), end: addDays(d, SEARCH_AHEAD + 1) };
}
