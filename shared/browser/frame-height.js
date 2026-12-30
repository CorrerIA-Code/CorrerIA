// A altura do que há dentro de um quadro com a janela de outro app.

/**
 * A última .sheet (ou .janela-vazia) à vista, no Shadow DOM do app: se ela rola, a altura toda; senão, até o fim do último filho, com o padding e a borda de
 * baixo. 0 quando não dá para medir (outra origem, nada desenhado): a janela fica como o CSS diz.
 */
export function visibleHeight(board) {
  let doc = null;
  try {
    doc = board && board.contentDocument;
  } catch {
    /* outra origem */
  }
  if (!doc || !doc.body) return 0;
  const host = [...doc.body.children].find((x) => x.shadowRoot);
  const sheets = [...(host ? host.shadowRoot : doc).querySelectorAll(".sheet, .janela-vazia")].filter((x) => x.getClientRects().length);
  const s = sheets[sheets.length - 1];
  if (!s) return 0;
  if (s.scrollHeight > s.clientHeight + 1) return s.scrollHeight;
  const r = s.getBoundingClientRect();
  const cs = getComputedStyle(s);
  let background = r.top;
  for (const k of s.children) {
    const b = k.getBoundingClientRect();
    if (b.height) background = Math.max(background, b.bottom);
  }
  return Math.ceil(background - r.top + (parseFloat(cs.paddingBottom) || 0) + (parseFloat(cs.borderBottomWidth) || 0));
}
