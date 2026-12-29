/* O campo de busca e a busca dentro das Configurações. */
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { fechadas } from "../core/theme.js";
import { semAcento, temTudo } from "../screens/rounds.js";
import { semPular } from "../shared/keep-scroll.js";
import { html, live, valorVivo } from "../shared/lit.js";
import { guardar, ic } from "./icons.js";
import { mosaicoDepois } from "./mosaic.js";

/* O campo fica sempre no alto da lista e filtra enquanto se escreve, sem acento nem maiúscula; o X limpa e a lista volta inteira. S.busca: o que
   está escrito em cada busca. O que se filtra tem data-bq (a chave) e data-bt (o texto); um grupo, data-bq-grupo; o «Nada encontrado»,
   data-bq-vazio. O filtro é feito na página, sem desenhar de novo (o teclado não fecha). */
export const buscaTxt = k => (S.busca && S.busca[k]) || '';
// Lado, o que vai na mesma linha, à direita do campo: dentro do campo, só «Procurar»; o ph é o nome para o leitor de tela («Procurar
// etapa»). Sem nada com o que se procura, a mesma frase em toda tela e o Limpar embaixo
export const NADA_ACHADO = 'Nada com esse nome. Tente outra palavra.';
export const limparBusca = k => html`<button type="button" class="btn out" data-a="busca-limpar" data-v="${k}">${ic('x', 'ic-s')}Limpar</button>`;
export const nadaAchado = k => html`<p class="lead">${NADA_ACHADO}</p>${limparBusca(k)}`;
export const campoBusca = (k, ph, lado = '') => {
  const campo = html`<div class="busca-rapida"><span class="br-ic" aria-hidden="true">${ic('busca', 'ic-s')}</span>
      <input id="busca-${k}" class="inp" type="search" autocomplete="off" enterkeyhint="search" data-busca="${k}" placeholder="Procurar" aria-label="${ph}" .value=${valorVivo(buscaTxt(k))}>${['conv', 'casa', 'config', 'rondas', 'quadros'].includes(k) ? html`<kbd aria-hidden="true">/</kbd>` : ''}
      <button type="button" class="busca-x" data-a="busca-limpar" data-v="${k}" aria-label="Limpar a busca" ?hidden=${live(!buscaTxt(k))}>${ic('x', 'ic-s')}</button></div>`;
  return html`${lado ? html`<div class="busca-linha">${campo}${lado}</div>` : campo}
    <div class="bq-vazio" data-bq-vazio="${k}" hidden>${nadaAchado(k)}</div>`;
};
export const bqAttr = (k, ...txt) => ({ 'data-bq': k, 'data-bt': semAcento(txt.join(' ')) });
export function aplicarBuscas() {
  document.querySelectorAll('input[data-busca]').forEach(inp => {
    const k = inp.dataset.busca, q = semAcento(buscaTxt(k));
    const x = inp.parentNode.querySelector('.busca-x');
    if (x) x.hidden = !buscaTxt(k);
    if (k === 'conv' || k === 'casa') return;  // As conversas são procuradas no servidor (também dentro das mensagens); A casa toda, em cada app
    if (k === 'config') document.querySelectorAll('#app > .cfg-grade > section.card').forEach(c => { c.dataset.bq = 'config'; });
    let algum = false;
    document.querySelectorAll(`[data-bq="${k}"]`).forEach(x => {
      const v = !q || temTudo(x.dataset.bt != null ? x.dataset.bt : semAcento(x.textContent), q);
      x.hidden = !v;
      if (v) algum = true;
    });
    document.querySelectorAll(`[data-bq-grupo="${k}"]`).forEach(g => {
      g.hidden = !!q && !g.querySelector(`[data-bq="${k}"]:not([hidden])`);
      g.classList.toggle('buscando', !!q);
    });
    document.querySelectorAll(`[data-bq-vazio="${k}"]`).forEach(v => { v.hidden = !q || algum; });
  });
  if (document.querySelector('#app .cfg-grade')) mosaicoDepois();  // O cartão que a busca deixou sozinho, na largura toda
}
export function dobrar(rot) {
  const t = rot.dataset.dobra, F = fechadas(), fechar = !F.has(t);
  if (fechar) F.add(t); else F.delete(t);
  guardar('correria-fechadas', JSON.stringify([...F]));
  // O título tocado fica no mesmo lugar da tela, aberto ou fechado
  semPular(`.rot[data-dobra="${CSS.escape(t)}"]`, render);
}
