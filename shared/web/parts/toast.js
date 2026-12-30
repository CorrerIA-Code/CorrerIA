/* O aviso de baixo. */
import { draw, html, keyed } from "./lit.js";
/* global TOAST, ic -- de cada app */
/* acao ({rotulo, fazer, icone}): um botão nele (o Desfazer do que se apagou) e mais tempo na tela. O texto longo fica mais
   tempo. O TOAST do app diz o ícone do botão e, se é sempre o mesmo, o tempo (ms) */
export function toast(t, action) {
  const el = document.getElementById('toast');
  const close = () => el.classList.remove('on', 'with-action');
  const agir = () => { clearTimeout(toast.t); close(); action.fazer(); };
  // com o keyed, o aviso igual ao de antes nasce de novo, e o leitor de tela lê outra vez
  draw(keyed({}, html`<span class="toast-t">${t}</span>${action ? html`<button type="button" class="toast-a" @click=${agir}>${ic(action.icone || TOAST.icone, 'ic-s')}${action.rotulo}</button>` : ''}`), el);
  el.classList.toggle('with-action', !!action);
  el.classList.add('on');
  clearTimeout(toast.t);
  toast.t = setTimeout(close, action ? 6000 : TOAST.ms || Math.min(9000, Math.max(2600, String(t).length * 55)));
}
