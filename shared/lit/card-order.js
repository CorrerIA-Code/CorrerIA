// A ordem dos cartões na Ordem dos cartões dos três em Lit: pôr um no lugar de outro.

/** O cartão solto no lugar de outro, na ordem inteira: os que não estão à vista, com o recurso desligado, não saem do lugar. */
export function moveCard(order, id, to) {
  const ids = [...order];
  const i = ids.indexOf(id);
  const j = ids.indexOf(to);
  if (i < 0 || j < 0 || i === j) return ids;
  ids.splice(i, 1);
  ids.splice(j, 0, id);
  return ids;
}
