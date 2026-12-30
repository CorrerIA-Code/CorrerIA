/* Recusar um campo: a borda vermelha e o foco nele. */
/* global focusRejected -- de cada app */
// a borda (aria-invalid) sai assim que a pessoa escreve
export function refuse(field, win = window) {
  if (!field) return '';
  field.setAttribute('aria-invalid', 'true');
  field.addEventListener('input', () => field.removeAttribute('aria-invalid'), { once: true });
  return focusRejected(field, win);
}
