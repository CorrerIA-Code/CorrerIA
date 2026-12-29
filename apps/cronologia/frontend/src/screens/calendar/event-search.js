// A janela da busca dos compromissos, na Lista do Calendário.
import { startOfDay, addDays } from "../../helpers/util.js";

export const BUSCA_ATRAS = 14;
export const BUSCA_FRENTE = 90;
export const BUSCA_LISTA = `dos últimos ${BUSCA_ATRAS} dias aos próximos ${BUSCA_FRENTE}`;

/** A janela da busca: [hoje − 14, hoje + 90] (o fim exclusivo, o começo do dia 91). */
export function janelaBusca(now) {
  const d = startOfDay(now);
  return { start: addDays(d, -BUSCA_ATRAS), end: addDays(d, BUSCA_FRENTE + 1) };
}
