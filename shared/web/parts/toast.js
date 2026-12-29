/* O aviso de baixo. */
import { desenhar, html, keyed } from "./lit.js";
/* global TOAST, ic -- de cada app */
/* acao ({rotulo, fazer, icone}): um botão nele (o Desfazer do que se apagou) e mais tempo na tela. O texto longo fica mais
   tempo. O TOAST do app diz o ícone do botão e, se é sempre o mesmo, o tempo (ms) */
export function toast(t, acao) {
  const el = document.getElementById('toast');
  const fechar = () => el.classList.remove('on', 'com-acao');
  const agir = () => { clearTimeout(toast.t); fechar(); acao.fazer(); };
  // com o keyed, o aviso igual ao de antes nasce de novo, e o leitor de tela lê outra vez
  desenhar(keyed({}, html`<span class="toast-t">${t}</span>${acao ? html`<button type="button" class="toast-a" @click=${agir}>${ic(acao.icone || TOAST.icone, 'ic-s')}${acao.rotulo}</button>` : ''}`), el);
  el.classList.toggle('com-acao', !!acao);
  el.classList.add('on');
  clearTimeout(toast.t);
  toast.t = setTimeout(fechar, acao ? 6000 : TOAST.ms || Math.min(9000, Math.max(2600, String(t).length * 55)));
}
