/* Falar em vez de digitar: um toque ouve, o segundo toque (o Pronto) vira texto. */
/* global Gravador, VOZ_MAX_S, VOZ_TAXA, erroMicrofone, pedir, render, toast -- de cada app */
/* A fala de um lugar da tela. o: { onde() → o objeto que guarda a fala ('', 'abrindo', 'ouvindo' ou 'entendendo'), ou null se
   fechou; pode(x), se dá para ouvir agora; antes(), nivel(n), o volume (0 a 1); ouviu(texto, x): o texto, na mesma tela } */
export function ditado(o) {
  let G = null, relogio = 0;
  const solta = () => { const g = G; G = null; clearTimeout(relogio); return g; };
  const fim = (x, msg) => { x.fala = ''; render(); if (msg) toast(msg); };
  async function entende(x) {
    const g = solta();
    if (!g) return fim(x);
    const pcm = g.stop();
    if (pcm.length < VOZ_TAXA * 0.4) return fim(x, 'Não ouvi nada. Toque no microfone e fale.');
    x.fala = 'entendendo'; render();
    try {
      const r = await pedir('fala', { method: 'POST', headers: { 'Content-Type': 'application/octet-stream' }, body: pcm.buffer });
      if (o.onde() !== x || x.fala !== 'entendendo') return;  // saiu enquanto entendia
      x.fala = '';
      return o.ouviu((r && r.texto) || '', x);
    } catch (err) {
      if (x.fala === 'entendendo') { x.fala = ''; render(); }
      toast(err.message);
    }
  }
  async function falar() {
    const x = o.onde();
    if (!x) return;
    if (x.fala === 'ouvindo') return entende(x);
    if (x.fala || (o.pode && !o.pode(x))) return;
    if (o.antes) o.antes();
    const g = G = new Gravador(o.nivel);
    x.fala = 'abrindo'; render();
    try { await g.start(); }
    catch (err) {
      g.cancel();
      if (G === g) { G = null; fim(x, erroMicrofone(err)); }
      return;
    }
    if (G !== g) return g.cancel();
    x.fala = 'ouvindo'; x.falaIni = Date.now(); render();
    relogio = setTimeout(() => o.onde() === x && x.fala === 'ouvindo' && falar(), VOZ_MAX_S * 1000);
  }
  // Cancelar, fechar ou sair do app: o que estava ouvindo some
  function parar() {
    const g = solta(), x = o.onde();
    if (g) g.cancel();
    if (x && x.fala) x.fala = '';
  }
  document.addEventListener('visibilitychange', () => { const x = o.onde(); if (document.hidden && x && x.fala) { parar(); render(); } });
  return { falar, parar };
}
