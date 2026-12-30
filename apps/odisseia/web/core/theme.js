/* O tema (claro, escuro, automático) e a cor do app. */
import { stash, ic } from "../components/icons.js";
import { manages } from "../shared/home-assistant.js";
import { attrs, html, renderToText } from "../shared/lit.js";
import { PALETTE, dayColor } from "../shared/palette.js";
import { renderColor, renderTheme } from "../shared/theme-paint.js";
import { S, readJSON } from "./state.js";

// As chaves da casa: quem não administra vê o estado e, no lugar dos campos e dos botões, esta dica
export const ownerOnly = fields => (manages() ? fields : html`<p class="nota">Só quem administra muda as chaves e as contas da casa.</p>`);
export function applyTheme() { renderTheme(S.tema); }
// a cor de uma categoria: a paleta da família
const colorOf = id => PALETTE.find(c => c.id === id) || PALETTE[PALETTE.length - 1];
export const colorStyle = id => { const c = colorOf(id); return `--c:${c.fill};--ci:${c.ink}`; };
export const freeColor = itemList => { const u = new Set(itemList.map(c => c.cor)), L = PALETTE.slice(0, -1); return (L.find(c => !u.has(c.id)) || L[itemList.length % L.length]).id; };
// A escolha de uma categoria é como a das listas do ResolvIA e a das categorias do MemorIA: a bolinha na cor dela e, escolhida, o fundo na cor dela
export const pickCat = (a, c, on, extra = null) => html`<button class="escolha cor${on ? ' on' : ''}" style="${colorStyle(c.cor)}" data-a="${a}" data-v="${c.id}" aria-pressed="${on}" ${attrs(extra)}><span class="dot"></span>${c.nome}</button>`;
export const tagCat = c => html`<span class="cat-tag" style="${colorStyle(c.cor)}">${c.nome}</span>`;
// a mesma etiqueta, para tocar (dentro do botão da linha, o toque nela vai para ela); sem categoria, Sem categoria: sem categoria, nada (o
// «+ Categoria» tracejado saiu; escolhe-se na janela do título). A área do toque vai até embaixo da etiqueta (o .cat-toque), sem mudar o
// desenho nem tomar o meio da linha, que abre o título
export const tagCatTap = (c, id) => c ? html`<span class="cat-toque" role="button" data-a="cat-rapida" data-id="${id}"><span class="cat-tag toque" style="${colorStyle(c.cor)}">${c.nome}</span></span>` : '';
export function currentColor() {
  const a = (S.e && S.e.ajustes) || readJSON('odisseia-cor', {});
  return a.cor_dia !== false ? dayColor() : (PALETTE.some(c => c.id === a.cor) ? a.cor : 'lilas');
}
export function applyColor() {
  const c = PALETTE.find(x => x.id === currentColor());
  renderColor(c.fill, c.ink);
  if (S.e) stash('odisseia-cor', JSON.stringify({ cor: S.e.ajustes.cor, cor_dia: S.e.ajustes.cor_dia }));
}
applyTheme();
applyColor();
setInterval(applyTheme, 2000);
setInterval(applyColor, 60000);
window.__selectSheet && (window.__selectSheet.icon = sel => sel.dataset.ic ? renderToText(ic(sel.dataset.ic)) : '');
