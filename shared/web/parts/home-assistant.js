/* O Home Assistant em volta da tela: quem administra, o caminho pedido e os outros painéis. */
// a casca do Home Assistant: a página de cima; na janela do CorrerIA, a do alto de todas (a do meio é o CorrerIA)
export function cascaHA() {
  for (const w of [window.parent, window.top]) {
    try {
      const ha = w && w !== window && w.document.querySelector('home-assistant');
      if (ha && ha.hass) return ha.hass;
    } catch { /* fora do Home Assistant */ }
  }
  return null;
}
/* O combinado dos 8 apps: importar, restaurar e começar do zero são de quem administra o Home Assistant. Para os outros, esses cartões e botões não
   aparecem; sem saber quem é, aparecem, e o servidor decide */
export function administra() {
  const ha = cascaHA();
  return !(ha && ha.user && ha.user.is_admin === false);
}
/* O caminho depois do painel (/app/<app>/oportunidades, o toque num aviso do celular): o Home Assistant (2026.2 ou mais novo)
   carrega a tela e passa o caminho por mensagem. abrir(caminho) é chamado quando ele muda */
export function caminhoDoHA(abrir) {
  if (window.parent === window) return;
  let visto = null;
  window.addEventListener('message', e => {
    if (e.source !== window.parent || (e.origin && e.origin !== location.origin) || !e.data || e.data.type !== 'home-assistant/properties') return;
    const p = String((e.data.route && e.data.route.path) || '').replace(/\/+$/, '');
    if (p === visto) return;
    visto = p;
    abrir(p);
  });
  try { window.parent.postMessage({ type: 'home-assistant/subscribe-properties' }, '*'); } catch { /* fora do Home Assistant */ }
}
