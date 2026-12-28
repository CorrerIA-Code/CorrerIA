/* Abrir o painel de outro app no Home Assistant em volta. */
// sem recarregar (o pushState e o location-changed na página em volta); fora do Home Assistant, devolve false e o link segue
export function irNoHA(href) {
  try {
    const p = window.parent;
    if (p !== window && p.document) {
      p.history.pushState(null, '', href);
      p.dispatchEvent(new p.CustomEvent('location-changed', { detail: { replace: false } }));
      return true;
    }
  } catch { /* outra origem em volta */ }
  return false;
}
