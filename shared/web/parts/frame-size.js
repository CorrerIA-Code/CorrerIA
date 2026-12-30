/* Medir um quadro (iframe): a altura do que há dentro e o tamanho dele na tela. */
/* a altura do que a janela do outro app tem dentro (a .sheet dos apps em Lit, que ocupa a página toda): rolando, a altura toda; senão, até o fim do
   último filho. 0 quando não dá para medir (outra origem, outra tela): a janela fica como o CSS diz */
export function visibleHeight(board) {
  let doc = null;
  try { doc = board.contentDocument; } catch { /* outra origem */ }
  if (!doc || !doc.body) return 0;
  const host = [...doc.body.children].find(x => x.shadowRoot);
  const sheets = [...(host ? host.shadowRoot : doc).querySelectorAll('.sheet, .janela-vazia')].filter(x => x.getClientRects().length);
  const s = sheets[sheets.length - 1];
  if (!s) return 0;
  if (s.scrollHeight > s.clientHeight + 1) return s.scrollHeight;
  const r = s.getBoundingClientRect(), cs = getComputedStyle(s);
  let background = r.top;
  for (const k of s.children) { const b = k.getBoundingClientRect(); if (b.height) background = Math.max(background, b.bottom); }
  return Math.ceil(background - r.top + (parseFloat(cs.paddingBottom) || 0) + (parseFloat(cs.borderBottomWidth) || 0));
}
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
