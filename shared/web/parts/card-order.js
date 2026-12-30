/* A Ordem dos cartões: as contas da ordem guardada. */
/* global GRAPH_IDS, moveAt -- de cada app */
// os ids guardados que existem, sem repetir (um desconhecido sai)
export const cardsChart = (itemList, allItems = GRAPH_IDS) => (Array.isArray(itemList) ? itemList.filter((id, i, a) => allItems.includes(id) && a.indexOf(id) === i) : []);
// a ordem guardada primeiro; um cartão que ela não tem (um novo) vai para o fim
export function chartsSortOrder(saves, allItems = GRAPH_IDS) {
  const stays = cardsChart(saves, allItems);
  return stays.concat(allItems.filter(id => !stays.includes(id)));
}
// o cartão solto no lugar de outro, na ordem inteira (os que a tela não tem agora não saem do lugar)
export function moveChart(order, id, to) {
  const ids = order.slice(), i = ids.indexOf(id), j = ids.indexOf(to);
  return i < 0 || j < 0 || i === j ? ids : moveAt(ids, i, j);
}
