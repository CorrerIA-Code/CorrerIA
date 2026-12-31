/* Falar em vez de digitar: um toque ouve, o segundo toque (o Pronto) vira texto. */
/* global Recorder, talkFor, VOICE_MAX_S, VOICE_RATE, micError, askFor, render, toast -- de cada app */
/* A fala de um lugar da tela. o: { onde() → o objeto que guarda a fala ('', 'abrindo', 'ouvindo' ou 'entendendo'), ou null se
   fechou; pode(x), se dá para ouvir agora; minutos(), até quando ouvir; antes(), nivel(n), o volume (0 a 1); ouviu(texto, x): o texto, na mesma tela } */
export function dictation(o) {
  let G = null, clock = 0;
  const release = () => { const g = G; G = null; clearTimeout(clock); return g; };
  const end = (x, msg) => { x.fala = ''; render(); if (msg) toast(msg); };
  async function understand(x) {
    const g = release();
    if (!g) return end(x);
    const pcm = g.stop();
    if (pcm.length < VOICE_RATE * 0.4) return end(x, 'Não ouvi nada. Toque no microfone e fale.');
    x.fala = 'entendendo'; render();
    try {
      const r = await askFor('fala', { method: 'POST', headers: { 'Content-Type': 'application/octet-stream' }, body: pcm.buffer });
      if (o.onde() !== x || x.fala !== 'entendendo') return;  // saiu enquanto entendia
      x.fala = '';
      return o.ouviu((r && r.texto) || '', x);
    } catch (err) {
      if (x.fala === 'entendendo') { x.fala = ''; render(); }
      toast(err.message);
    }
  }
  async function speak() {
    const x = o.onde();
    if (!x) return;
    if (x.fala === 'ouvindo') return understand(x);
    if (x.fala || (o.pode && !o.pode(x))) return;
    if (o.antes) o.antes();
    const g = G = new Recorder(o.nivel);
    x.fala = 'abrindo'; render();
    try { await g.start(); }
    catch (err) {
      g.cancel();
      if (G === g) { G = null; end(x, micError(err)); }
      return;
    }
    if (G !== g) return g.cancel();
    x.fala = 'ouvindo'; x.falaIni = Date.now(); render();
    talkFor(o.minutos && o.minutos());
    clock = setTimeout(() => o.onde() === x && x.fala === 'ouvindo' && speak(), VOICE_MAX_S * 1000);
  }
  // Cancelar, fechar ou sair do app: o que estava ouvindo some
  function stop() {
    const g = release(), x = o.onde();
    if (g) g.cancel();
    if (x && x.fala) x.fala = '';
  }
  document.addEventListener('visibilitychange', () => { const x = o.onde(); if (document.hidden && x && x.fala) { stop(); render(); } });
  return { falar: speak, parar: stop };
}
