/* As pontas da barra de abas. */
// quando as abas não cabem, a ponta de onde há mais some aos poucos, com uma seta; o tamanho de cada aba é acompanhado (muda quando
// a fonte do app termina de carregar)
export const ABAS_SEL = '.abas-wrap > .abas, .abas-wrap > .mais-abas, .tabs-wrap > .more-tabs';
export let OLHO_ABAS = null;
export function marcarAbas() {
  const t = document.querySelector(ABAS_SEL);
  if (!t) return;
  t.parentElement.classList.toggle('tem-esq', t.scrollLeft > 2);
  t.parentElement.classList.toggle('tem-dir', t.scrollLeft + t.clientWidth < t.scrollWidth - 2);
  if (window.ResizeObserver && (!OLHO_ABAS || OLHO_ABAS.t !== t)) {
    if (OLHO_ABAS) OLHO_ABAS.ro.disconnect();
    const ro = new ResizeObserver(() => marcarAbas());
    ro.observe(t);
    t.querySelectorAll('button').forEach(b => ro.observe(b));
    OLHO_ABAS = { t, ro };
  }
}
document.addEventListener('scroll', ev => { if (ev.target.matches && ev.target.matches(ABAS_SEL)) marcarAbas(); }, true);
window.addEventListener('resize', () => marcarAbas());
