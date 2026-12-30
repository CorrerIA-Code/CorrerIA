/* As pontas da barra de abas. */
// quando as abas não cabem, a ponta de onde há mais some aos poucos, com uma seta; o tamanho de cada aba é acompanhado (muda quando
// a fonte do app termina de carregar)
export const TABS_SEL = '.tab-row-wrap > .tab-row, .tab-row-wrap > .more-tab-row, .tabs-wrap > .more-tabs';
export let PEEK_TABS = null;
export function markAllTabs() {
  const t = document.querySelector(TABS_SEL);
  if (!t) return;
  t.parentElement.classList.toggle('has-left', t.scrollLeft > 2);
  t.parentElement.classList.toggle('has-right', t.scrollLeft + t.clientWidth < t.scrollWidth - 2);
  if (window.ResizeObserver && (!PEEK_TABS || PEEK_TABS.t !== t)) {
    if (PEEK_TABS) PEEK_TABS.ro.disconnect();
    const ro = new ResizeObserver(() => markAllTabs());
    ro.observe(t);
    t.querySelectorAll('button').forEach(b => ro.observe(b));
    PEEK_TABS = { t, ro };
  }
}
document.addEventListener('scroll', ev => { if (ev.target.matches && ev.target.matches(TABS_SEL)) markAllTabs(); }, true);
window.addEventListener('resize', () => markAllTabs());
