/* A janela de escrever uma coisa só: pequena, no meio da tela, e o Enter faz o mesmo que o botão verde. */
var ONE = 'input:not([type="hidden"]):not([type="file"]):not([hidden]), textarea:not([hidden]), select:not([hidden])';

// só um campo, e nada mais para escolher nem conferir
export function isOneField(body){
  return body.querySelectorAll(ONE).length === 1 && !body.querySelector('ul, table, .seg, .picks, .foldable, details, img');
}
export function fitsSmall(body){ body.closest('.window').classList.toggle('is-small', isOneField(body)); }
document.addEventListener('keydown', function(e){
  var body = e.key === 'Enter' && !e.defaultPrevented && !e.isComposing && e.target.closest && e.target.closest('.window.is-small .window-body');
  if (!body || e.target.tagName !== 'INPUT' || e.target.form && e.target.form.querySelector('[type="submit"]')) return;  // o formulário já grava com o Enter
  var green = body.querySelector('.btn:not([disabled]):not(.risk)'); if (!green) return;
  e.preventDefault(); green.click();
});
