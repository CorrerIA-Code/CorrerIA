/* A tela no mesmo lugar depois de se desenhar de novo. */
/* redesenha com o que foi tocado no mesmo lugar. Rola o que rola em volta dele (um painel, a página do app ou a do Home Assistant, na mesma origem)
   só o que ele andou. */
export function semPular(sel, fazer) {
  const antes = document.querySelector(sel), y0 = antes ? antes.getBoundingClientRect().top : null;
  fazer();
  const depois = document.querySelector(sel);
  if (y0 == null || !depois) return;
  const d = Math.round(depois.getBoundingClientRect().top - y0);
  if (Math.abs(d) < 2) return;
  for (let p = depois.parentElement; p && p !== document.body && p !== document.documentElement; p = p.parentElement) {
    const o = getComputedStyle(p).overflowY;
    if ((o === 'auto' || o === 'scroll') && p.scrollHeight > p.clientHeight) { p.scrollTop += d; return; }
  }
  window.scrollBy(0, d);
}
