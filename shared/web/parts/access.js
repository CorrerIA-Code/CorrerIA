/* Quem abre este app: mudar e desfazer. */
/* global S, gravarAcesso, render, toast -- de cada app */
// os logins do Home Assistant que abrem o app; o servidor confere cada pedido (o access_control.py), pelo gravarAcesso do app
export function mudarAcesso(corpo, msg) {
  const volta = { todos: S.acesso.todos, quem: S.acesso.logins.filter(u => u.pode && !u.admin).map(u => u.id) };
  const vai = (c, m, desfazer) => gravarAcesso(c).then(r => { S.acesso = r; render(); toast(m, desfazer); }, e => { render(); toast(e.message); });
  return vai(corpo, msg, { rotulo: 'Desfazer', fazer: () => vai(volta, 'Desfeito') });
}
