/* O tema (claro, escuro, automático) e a cor do app. */
import { guardar, ic } from "../components/icons.js";
import { administra } from "../shared/home-assistant.js";
import { attrs, html, renderToText } from "../shared/lit.js";
import { PALETA, corDoDia } from "../shared/palette.js";
import { pintarCor, pintarTema } from "../shared/theme-paint.js";
import { S, lerJSON } from "./state.js";

// As chaves da casa: quem não administra vê o estado e, no lugar dos campos e dos botões, esta dica
export const soDono = campos => (administra() ? campos : html`<p class="nota">Só quem administra muda as chaves e as contas da casa.</p>`);
export function aplicarTema() { pintarTema(S.tema); }
// a cor de uma categoria: a paleta da família
const corDe = id => PALETA.find(c => c.id === id) || PALETA[PALETA.length - 1];
export const estiloCor = id => { const c = corDe(id); return `--c:${c.fill};--ci:${c.ink}`; };
export const corLivre = lista => { const u = new Set(lista.map(c => c.cor)), L = PALETA.slice(0, -1); return (L.find(c => !u.has(c.id)) || L[lista.length % L.length]).id; };
// A escolha de uma categoria é como a das listas do ResolvIA e a das categorias do MemorIA: a bolinha na cor dela e, escolhida, o fundo na cor dela
export const pickCat = (a, c, on, extra = null) => html`<button class="escolha cor${on ? ' on' : ''}" style="${estiloCor(c.cor)}" data-a="${a}" data-v="${c.id}" aria-pressed="${on}" ${attrs(extra)}><span class="dot"></span>${c.nome}</button>`;
export const tagCat = c => html`<span class="cat-tag" style="${estiloCor(c.cor)}">${c.nome}</span>`;
// a mesma etiqueta, para tocar (dentro do botão da linha, o toque nela vai para ela); sem categoria, Sem categoria: sem categoria, nada (o
// «+ Categoria» tracejado saiu; escolhe-se na janela do título). A área do toque vai até embaixo da etiqueta (o .cat-toque), sem mudar o
// desenho nem tomar o meio da linha, que abre o título
export const tagCatToque = (c, id) => c ? html`<span class="cat-toque" role="button" data-a="cat-rapida" data-id="${id}"><span class="cat-tag toque" style="${estiloCor(c.cor)}">${c.nome}</span></span>` : '';
export function corAtual() {
  const a = (S.e && S.e.ajustes) || lerJSON('odisseia-cor', {});
  return a.cor_dia !== false ? corDoDia() : (PALETA.some(c => c.id === a.cor) ? a.cor : 'lilas');
}
export function aplicarCor() {
  const c = PALETA.find(x => x.id === corAtual());
  pintarCor(c.fill, c.ink);
  if (S.e) guardar('odisseia-cor', JSON.stringify({ cor: S.e.ajustes.cor, cor_dia: S.e.ajustes.cor_dia }));
}
aplicarTema();
aplicarCor();
setInterval(aplicarTema, 2000);
setInterval(aplicarCor, 60000);
window.__selectSheet && (window.__selectSheet.icon = sel => sel.dataset.ic ? renderToText(ic(sel.dataset.ic)) : '');
