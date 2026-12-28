/* A casa em que o app está: com o Home Assistant, sem ele ou no site do CorrerIA. */
// sem o Home Assistant (no site do CorrerIA, com tudo guardado nele), o que depende dele some das Configurações (o appsdosite.js)
export const daCasa = () => (window.appsDoSite ? window.appsDoSite.casa() : { ha: true, aparelhos: true }), noSite = () => !!(window.appsDoSite && window.appsDoSite.site());
