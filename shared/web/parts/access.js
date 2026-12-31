/* Quem abre este app: mudar e desfazer. */
/* global S, writeAccess, render, toast -- de cada app */
let accessQueue = Promise.resolve(), accessTurn = 0, accessGoing = 0, accessSaved = null;  // accessSaved: o que o servidor confirmou por último
// os logins do Home Assistant que abrem o app; o servidor confere cada pedido (o access_control.py), pelo writeAccess do app. A escolha aparece no
// toque, e o toque seguinte parte dela; os pedidos vão um de cada vez, na ordem
export function editAccess(body, msg, undoes = true) {
  const A = S.acesso, before = { todos: A.todos, quem: A.logins.filter(u => u.pode && !u.admin).map(u => u.id) }, d = { ...before, ...body }, mine = ++accessTurn;
  if (!accessGoing++) accessSaved = A;
  S.acesso = { ...A, todos: d.todos, logins: A.logins.map(u => ({ ...u, pode: u.admin || d.quem.includes(u.id) })) };
  render();
  const arrived = r => { if (r) accessSaved = r; accessGoing--; if (mine === accessTurn) S.acesso = accessSaved; render(); };
  return accessQueue = accessQueue.then(() => writeAccess(body)).then(
    r => { arrived(r); toast(msg, undoes ? { rotulo: 'Desfazer', fazer: () => editAccess(before, 'Desfeito', false) } : undefined); },
    e => { arrived(null); toast(e.message); });
}
