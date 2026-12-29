// Os cômodos e os equipamentos do InventarIA como a tela os mostra.
import { MAX_EQUIPS } from "../data/store.js";
import { store, roomsOn, equipsOn } from "../services/context.js";
import { inventaria, broadcast } from "../services/wiring.js";

// The item joined to another one in the InventarIA answers for the one that stayed. The block keeps the id of before and only what goes out is
// changed: brought back there, the item has its blocks again
export let juntados = new Map();
const deAgora = (id) => juntados.get(id) || id;
export const paraTela = (b) => (b && Array.isArray(b.equips) && b.equips.some((id) => juntados.has(id)) ? { ...b, equips: [...new Set(b.equips.map(deAgora))] } : b);
export const dadosDaTela = (d) => (juntados.size && d && Array.isArray(d.blocks) ? { ...d, blocks: d.blocks.map(paraTela) } : d);
/**
 * The items of a block as the screen sends them, with the ids it had here. Past the limit, the joined ones go by the id of who stayed (the cut took
 * out the item just added).
 */
export function equipsDaTela(vistos, tinha) {
  const ids = vistos.map((id) => { const dele = (tinha || []).filter((x) => deAgora(x) === id); return dele.length ? dele : [id]; });
  for (let i = ids.length - 1; i >= 0 && new Set(ids.flat()).size > MAX_EQUIPS; i--) if (ids[i].length > 1) ids[i] = [vistos[i]];
  return [...new Set(ids.flat())];
}
export function leuInventaria() {
  const antes = juntados;
  juntados = inventaria.juntados;
  broadcast({ kind: "rooms", rooms: inventaria.state });
  for (const block of store.data.blocks) if ((block.equips || []).some((id) => (antes.get(id) || id) !== deAgora(id))) broadcast({ kind: "block", block });
}
/** O InventarIA para as ferramentas do CorrerIA: o que está ligado, os cômodos e os equipamentos lidos. */
export const invCtx = () => ({ rooms: roomsOn(), equips: equipsOn(), comodos: inventaria.state.comodos || [], itens: inventaria.state.itens || [], juntados, erro: inventaria.state.erro });
