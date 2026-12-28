/* O foco no mesmo lugar depois de a tela se desenhar de novo. */
/* o teclado de verdade (o computador); o elemento com o foco dentro de uma caixa, para pôr de novo depois de desenhar */
export const teclado = () => matchMedia('(hover: hover) and (pointer: fine)').matches;
export const FOCO_SEL = 'a[href], button, input, select, textarea, [tabindex]';
export function focoDe(caixa) {
  const a = document.activeElement;
  if (!a || a === document.body || a === caixa || !caixa.contains(a) || a.classList.contains('folha')) return null;
  return { id: a.id, a: a.dataset && a.dataset.a, v: a.dataset && a.dataset.v, i: [...caixa.querySelectorAll(FOCO_SEL)].indexOf(a), janela: a.classList.contains('janela') };
}
export function voltarFoco(caixa, f) {
  const sel = f.janela ? '.janela' : f.id ? '#' + CSS.escape(f.id) : f.a ? `[data-a="${CSS.escape(f.a)}"]${f.v != null ? `[data-v="${CSS.escape(f.v)}"]` : ':not([data-v])'}` : '';
  // só o que está à vista (com a lista fechada, o foco ia para um botão escondido)
  const el = (sel && [...caixa.querySelectorAll(sel)].find(x => x.getClientRects().length)) || (f.i >= 0 ? caixa.querySelectorAll(FOCO_SEL)[f.i] : null);
  if (el && el !== document.activeElement) el.focus({ preventScroll: true });
}
