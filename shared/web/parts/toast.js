/* O aviso de baixo. */
/* global TOAST, esc, ic -- de cada app */
/* acao ({rotulo, fazer, icone}): um botão nele (o Desfazer do que se apagou) e mais tempo na tela. O texto longo fica mais
   tempo. O TOAST do app diz o ícone do botão e, se é sempre o mesmo, o tempo (ms) */
export function toast(t, acao) {
  const el = document.getElementById('toast');
  el.innerHTML = `<span class="toast-t">${esc(t)}</span>${acao ? `<button type="button" class="toast-a">${ic(acao.icone || TOAST.icone, 'ic-s')}${esc(acao.rotulo)}</button>` : ''}`;
  el.classList.toggle('com-acao', !!acao);
  el.classList.add('on');
  clearTimeout(toast.t);
  const fechar = () => el.classList.remove('on', 'com-acao');
  if (acao) el.querySelector('.toast-a').onclick = () => { clearTimeout(toast.t); fechar(); acao.fazer(); };
  toast.t = setTimeout(fechar, acao ? 6000 : TOAST.ms || Math.min(9000, Math.max(2600, String(t).length * 55)));
}
