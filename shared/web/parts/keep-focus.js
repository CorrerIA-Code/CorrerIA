/* O foco no mesmo lugar depois de a tela se desenhar de novo. */
/* o teclado de verdade (o computador); o elemento com o foco dentro de uma caixa, para pôr de novo depois de desenhar */
export const keyboard = () => matchMedia('(hover: hover) and (pointer: fine)').matches;
export const FOCUS_SEL = 'a[href], button, input, select, textarea, [tabindex]';
export function focusOf(box) {
  const a = document.activeElement;
  if (!a || a === document.body || a === box || !box.contains(a) || a.classList.contains('page-sheet')) return null;
  return { id: a.id, a: a.dataset && a.dataset.a, v: a.dataset && a.dataset.v, i: [...box.querySelectorAll(FOCUS_SEL)].indexOf(a), janela: a.classList.contains('window') };
}
export function returnFocus(box, f) {
  const sel = f.janela ? '.window' : f.id ? '#' + CSS.escape(f.id) : f.a ? `[data-a="${CSS.escape(f.a)}"]${f.v != null ? `[data-v="${CSS.escape(f.v)}"]` : ':not([data-v])'}` : '';
  // só o que está à vista (com a lista fechada, o foco ia para um botão escondido)
  const el = (sel && [...box.querySelectorAll(sel)].find(x => x.getClientRects().length)) || (f.i >= 0 ? box.querySelectorAll(FOCUS_SEL)[f.i] : null);
  if (el && el !== document.activeElement) el.focus({ preventScroll: true });
}
