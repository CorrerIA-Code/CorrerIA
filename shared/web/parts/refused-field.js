/* O campo que o Salvar recusou. */
/* O PADROES.md, «Campo obrigatório» no computador, o foco nele, já à vista; no celular, só a rolagem até ele, quando está fora da tela ou atrás dos
   botões do pé. Devolve "foco", "rolou" ou "". */
export function focarRecusado(campo, win = window) {
  if (win.matchMedia && win.matchMedia('(hover: hover) and (pointer: fine)').matches) {
    campo.focus({ preventScroll: true });
    campo.scrollIntoView({ block: 'center' });
    return 'foco';
  }
  const pe = campo.closest && campo.closest('.janela, .folha-corpo') ? document.querySelector('#janela .jn-pe, #janela .folha-pe') : null;
  const r = campo.getBoundingClientRect();
  if (r.top < 0 || r.bottom > (pe ? pe.getBoundingClientRect().top : win.innerHeight || 0)) { campo.scrollIntoView({ block: 'center' }); return 'rolou'; }
  return '';
}
