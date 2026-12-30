/* O campo que o Salvar recusou. */
/* O PADROES.md, «Campo obrigatório» no computador, o foco nele, já à vista; no celular, só a rolagem até ele, quando está fora da tela ou atrás dos
   botões do pé. Devolve "foco", "rolou" ou "". */
export function focusRejected(field, win = window) {
  if (win.matchMedia && win.matchMedia('(hover: hover) and (pointer: fine)').matches) {
    field.focus({ preventScroll: true });
    field.scrollIntoView({ block: 'center' });
    return 'foco';
  }
  const foot = field.closest && field.closest('.janela, .folha-corpo') ? document.querySelector('#janela .jn-pe, #janela .folha-pe') : null;
  const r = field.getBoundingClientRect();
  if (r.top < 0 || r.bottom > (foot ? foot.getBoundingClientRect().top : win.innerHeight || 0)) { field.scrollIntoView({ block: 'center' }); return 'rolou'; }
  return '';
}
