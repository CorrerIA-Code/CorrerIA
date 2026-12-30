// Os cômodos e os equipamentos do InventarIA como a tela os mostra.
import { MAX_EQUIPS } from "../data/store.js";
import { store, roomsOn, equipsOn } from "../services/context.js";
import { inventaria, broadcast } from "../services/wiring.js";

// The item joined to another one in the InventarIA answers for the one that stayed. The block keeps the id of before and only what goes out is
// changed: brought back there, the item has its blocks again
export let merged = new Map();
const currentId = (id) => merged.get(id) || id;
export const toScreen = (b) => (b && Array.isArray(b.equips) && b.equips.some((id) => merged.has(id)) ? { ...b, equips: [...new Set(b.equips.map(currentId))] } : b);
export const screenData = (d) => (merged.size && d && Array.isArray(d.blocks) ? { ...d, blocks: d.blocks.map(toScreen) } : d);
/**
 * The items of a block as the screen sends them, with the ids it had here. Past the limit, the joined ones go by the id of who stayed (the cut took
 * out the item just added).
 */
export function screenEquips(seenItems, had) {
  const ids = seenItems.map((id) => { const dele = (had || []).filter((x) => currentId(x) === id); return dele.length ? dele : [id]; });
  for (let i = ids.length - 1; i >= 0 && new Set(ids.flat()).size > MAX_EQUIPS; i--) if (ids[i].length > 1) ids[i] = [seenItems[i]];
  return [...new Set(ids.flat())];
}
export function leuInventaria() {
  const before = merged;
  merged = inventaria.juntados;
  broadcast({ kind: "rooms", rooms: inventaria.state });
  for (const block of store.data.blocks) if ((block.equips || []).some((id) => (before.get(id) || id) !== currentId(id))) broadcast({ kind: "block", block });
}
/** O InventarIA para as ferramentas do CorrerIA: o que está ligado, os cômodos e os equipamentos lidos. */
export const invCtx = () => ({ rooms: roomsOn(), equips: equipsOn(), comodos: inventaria.state.comodos || [], itens: inventaria.state.itens || [], juntados: merged, erro: inventaria.state.erro });
