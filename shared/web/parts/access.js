/* Quem abre este app: mudar e desfazer. */
/* global S, writeAccess, render, toast -- de cada app */
// os logins do Home Assistant que abrem o app; o servidor confere cada pedido (o access_control.py), pelo writeAccess do app
export function editAccess(body, msg) {
  const back = { todos: S.acesso.todos, quem: S.acesso.logins.filter(u => u.pode && !u.admin).map(u => u.id) };
  const goes = (c, m, undo) => writeAccess(c).then(r => { S.acesso = r; render(); toast(m, undo); }, e => { render(); toast(e.message); });
  return goes(body, msg, { rotulo: 'Desfazer', fazer: () => goes(back, 'Desfeito') });
}
