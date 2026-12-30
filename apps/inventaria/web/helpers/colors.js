/* As cores das categorias e dos cômodos: o pontinho, o botão com a cor e o campo Cor. */
import { CAT_COLORS } from "../core/constants.js";
import { D } from "../core/state.js";
import { html, live, chunks } from "../shared/lit.js";
import { ID_COLORS, PALETTE } from "../shared/palette.js";
import { ic } from "./format.js";

export function colorsOf(pairs, itemList) {
  const colors = ID_COLORS, given = Object.fromEntries(itemList.filter((c) => colors.includes(c.cor)).map((c) => [c.id, c.cor]));
  const freeList = colors.slice(0, -1).filter((k) => !Object.values(given).includes(k));
  let back = 0;
  return Object.fromEntries(pairs.map(([k]) => [k, given[k] || (k === "outros" || k === "c-outros" ? "grafite" : freeList.shift() || colors[back++ % (colors.length - 1)])]));
}
export const catColor = (k) => CAT_COLORS.casa[k] || CAT_COLORS.cons[k] || "grafite";
// a cor de uma categoria nova: a menos usada (a primeira, no empate), sem o Grafite
export const freeColor = (cons) => {
  const used = Object.values(cons ? CAT_COLORS.cons : CAT_COLORS.casa), n = (k) => used.filter((u) => u === k).length;
  return ID_COLORS.slice(0, -1).reduce((a, k) => (n(k) < n(a) ? k : a));
};
export const catPoint = (k) => html`<span class="cat-dot" data-accent="${catColor(k)}" aria-hidden="true"></span>`;
// A cor do cômodo (rooms[].cor, a conta do comodos_com_cor do clean.py). As áreas (Bens, Consumíveis) ficam sem: o botão delas continua com o
// ícone. Como nas categorias, a cor vai só no pontinho e no botão marcado; a tela continua na cor do app
export const roomColor = (rid) => { const r = D && D.roomById.get(rid); return r && !r.kind && ID_COLORS.includes(r.cor) ? r.cor : ""; };
export const roomPoint = (rid) => { const c = roomColor(rid); return c ? html`<span class="cat-dot" data-accent="${c}" aria-hidden="true"></span>` : ""; };
// o botão de um cômodo: com a cor, o pk-acc e o pontinho no lugar do ícone; sem, o ícone
export const roomPk = (rid, iconName = "rooms") => { const c = roomColor(rid); return c ? { cls: " pk-acc", attr: { 'data-accent': c }, ico: roomPoint(rid) } : { cls: "", attr: null, ico: ic(iconName, "sm") }; };
// a escolha de um cômodo nas janelas de alterar vários (as .chip com o rádio)
export const chipRoom = (chip, name, r) => (roomColor(r.id) ? chip(name, r.id, chunks([roomPoint(r.id), r.name]), false, "", { cor: roomColor(r.id) }) : chip(name, r.id, r.name, false, "rooms"));
// a cor de um cômodo novo: a menos usada (a primeira, no empate), sem o Grafite, como a de uma categoria nova
export const freeRoomColor = () => {
  const used = D.rooms.map((r) => r.cor), n = (k) => used.filter((u) => u === k).length;
  return ID_COLORS.slice(0, -1).reduce((a, k) => (n(k) < n(a) ? k : a));
};
// a amostra de uma cor: a etiqueta do ícone, com o visto na escolhida
const SW_TAG = "M8 0h20a2 2 0 0 1 2 2v16a2 2 0 0 1-2 2H8L0 13V7z";
export const SWATCH = html`<svg viewBox="-5 -5 40 30" aria-hidden="true"><path class="sw-ring" d="${SW_TAG}"/><path class="sw-gap" d="${SW_TAG}"/><path class="sw-fill" d="${SW_TAG}M9.7 10a2.7 2.7 0 1 0-5.4 0a2.7 2.7 0 1 0 5.4 0z"/><path class="sw-check" d="m14.6 10.3 3.2 3.2 6.5-6.9"/></svg>`;
// o campo Cor (as 12 da paleta), o mesmo na categoria e no cômodo
export const colorField = (id, color0) => html`<div class="field"><span class="lbl" id="${id}-l">Cor</span><div class="swatches cn-colors" role="radiogroup" aria-labelledby="${id}-l">${PALETTE.map(({ id: k, nome: v }) => html`<label class="sw" data-accent="${k}"><input type="radio" name="cor" value="${k}" .checked=${live(k === color0)}>${SWATCH}<span>${v}</span></label>`)}</div></div>`;
