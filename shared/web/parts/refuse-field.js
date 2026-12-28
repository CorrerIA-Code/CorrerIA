/* Recusar um campo: a borda vermelha e o foco nele. */
// a borda (aria-invalid) sai assim que a pessoa escreve
function recusar(campo, win = window) {
  if (!campo) return '';
  campo.setAttribute('aria-invalid', 'true');
  campo.addEventListener('input', () => campo.removeAttribute('aria-invalid'), { once: true });
  return focarRecusado(campo, win);
}
