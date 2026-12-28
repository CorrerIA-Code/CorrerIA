/* Medir um quadro (iframe): a altura do que há dentro e o tamanho dele na tela. */
/* a altura do que a janela do outro app tem dentro (a .sheet dos apps em Lit, que ocupa a página toda): rolando, a altura toda; senão, até o fim do
   último filho. 0 quando não dá para medir (outra origem, outra tela): a janela fica como o CSS diz */
export function alturaDentro(quadro) {
  let doc = null;
  try { doc = quadro.contentDocument; } catch { /* outra origem */ }
  if (!doc || !doc.body) return 0;
  const host = [...doc.body.children].find(x => x.shadowRoot);
  const folhas = [...(host ? host.shadowRoot : doc).querySelectorAll('.sheet, .janela-vazia')].filter(x => x.getClientRects().length);
  const s = folhas[folhas.length - 1];
  if (!s) return 0;
  if (s.scrollHeight > s.clientHeight + 1) return s.scrollHeight;
  const r = s.getBoundingClientRect(), cs = getComputedStyle(s);
  let fundo = r.top;
  for (const k of s.children) { const b = k.getBoundingClientRect(); if (b.height) fundo = Math.max(fundo, b.bottom); }
  return Math.ceil(fundo - r.top + (parseFloat(cs.paddingBottom) || 0) + (parseFloat(cs.borderBottomWidth) || 0));
}
/* o Chrome virtual no formato do lugar dele, de novo quando o lugar muda. manda(tamanho): o pedido ao servidor. Devolve o olho, para desligar (ou
   null, num navegador sem isso) */
export function seguirTamanho(quadro, manda, espera = 400) {
  if (typeof ResizeObserver !== 'function') return null;
  let ultimo = '', relogio = null;
  const olho = new ResizeObserver(() => {
    clearTimeout(relogio);
    relogio = setTimeout(() => {
      const l = Math.round(quadro.clientWidth), a = Math.round(quadro.clientHeight), k = `${l}x${a}`;
      if (!quadro.isConnected || l < 100 || a < 100 || k === ultimo) return;
      ultimo = k;
      manda({ largura: l, altura: a }).catch(() => { ultimo = ''; });
    }, espera);
  });
  olho.observe(quadro);
  return olho;
}
