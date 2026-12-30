/* O tamanho de um quadro (iframe) na tela. */
/* o Chrome virtual no formato do lugar dele, de novo quando o lugar muda. manda(tamanho): o pedido ao servidor. Devolve o olho, para desligar (ou
   null, num navegador sem isso) */
export function followSize(board, send, waits = 400) {
  if (typeof ResizeObserver !== 'function') return null;
  let last = '', clock = null;
  const eye = new ResizeObserver(() => {
    clearTimeout(clock);
    clock = setTimeout(() => {
      const l = Math.round(board.clientWidth), a = Math.round(board.clientHeight), k = `${l}x${a}`;
      if (!board.isConnected || l < 100 || a < 100 || k === last) return;
      last = k;
      send({ largura: l, altura: a }).catch(() => { last = ''; });
    }, waits);
  });
  eye.observe(board);
  return eye;
}
