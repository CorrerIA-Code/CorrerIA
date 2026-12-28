/* A Ordem dos cartões: as contas da ordem guardada. */
/* global GRAF_IDS, moverEm -- de cada app */
// os ids guardados que existem, sem repetir (um desconhecido sai)
export const cartoesGraf = (lista, todos = GRAF_IDS) => (Array.isArray(lista) ? lista.filter((id, i, a) => todos.includes(id) && a.indexOf(id) === i) : []);
// a ordem guardada primeiro; um cartão que ela não tem (um novo) vai para o fim
export function ordemGraficos(salva, todos = GRAF_IDS) {
  const fica = cartoesGraf(salva, todos);
  return fica.concat(todos.filter(id => !fica.includes(id)));
}
// o cartão solto no lugar de outro, na ordem inteira (os que a tela não tem agora não saem do lugar)
export function moverGrafico(ordem, id, para) {
  const ids = ordem.slice(), i = ids.indexOf(id), j = ids.indexOf(para);
  return i < 0 || j < 0 || i === j ? ids : moverEm(ids, i, j);
}
