// A ordem dos cartões do Agora e os escondidos: cada pessoa com a dela (Agora › Ordem dos cartões).
import { NOW_CARDS, nowOrder } from "../services/kinds.js";
import { PLENTY } from "../helpers/plenty.js";
import { NAME } from "../shared/text-sizes.js";

export function cleanCardOrder(raw) {
  const out = {};
  // Agora › Ordem dos cartões: {person (or "" without one): [card ids]}, each person their own
  if ("now_order" in raw) {
    const by = {};
    const src = raw.now_order && typeof raw.now_order === "object" && !Array.isArray(raw.now_order) ? raw.now_order : {};
    for (const [who, ids] of Object.entries(src).slice(0, PLENTY)) {
      const list = nowOrder(ids);
      if (Array.isArray(ids) && ids.some((x) => NOW_CARDS.includes(x)) && list.join() !== NOW_CARDS.join()) by[String(who).slice(0, NAME)] = list;
    }
    out.now_order = Object.keys(by).length ? by : null;
  }
  // Agora › Ordem dos cartões › Mostrar desligado: {person (or ""): [card ids]}, the cards each person hid
  if ("now_hidden" in raw) {
    const by = {};
    const src = raw.now_hidden && typeof raw.now_hidden === "object" && !Array.isArray(raw.now_hidden) ? raw.now_hidden : {};
    for (const [who, ids] of Object.entries(src).slice(0, PLENTY)) {
      const list = Array.isArray(ids) ? [...new Set(ids.filter((x) => NOW_CARDS.includes(x)))] : [];
      if (list.length) by[String(who).slice(0, NAME)] = list;
    }
    out.now_hidden = Object.keys(by).length ? by : null;
  }
  return out;
}
