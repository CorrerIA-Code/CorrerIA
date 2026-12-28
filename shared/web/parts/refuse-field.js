/* Recusar um campo: a borda vermelha e o foco nele. */
/* global focarRecusado -- de cada app */
// a borda (aria-invalid) sai assim que a pessoa escreve
export function recusar(campo, win = window) {
  if (!campo) return '';
  campo.setAttribute('aria-invalid', 'true');
  campo.addEventListener('input', () => campo.removeAttribute('aria-invalid'), { once: true });
  return focarRecusado(campo, win);
}
