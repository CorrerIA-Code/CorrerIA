/* A tela nova no lugar pedido, quando o navegador poria nela a rolagem de antes (uma entrada do histórico desfeita pelo próprio app). */
// O navegador devolve a rolagem um pouco antes ou um pouco depois do quadro seguinte, conforme a página: por uns quadros, ela volta ao lugar pedido.
// Se a pessoa rola nesse meio tempo, vale o que ela fez
const FRAMES = 8, BY_HAND = ['wheel', 'touchmove', 'keydown'];
export function holdPlace(place) {
  let left = FRAMES;
  const release = () => { left = 0; };
  BY_HAND.forEach(kind => addEventListener(kind, release, { passive: true }));
  history.scrollRestoration = 'manual';
  const step = () => {
    if (left > 0) { place(); left--; requestAnimationFrame(step); return; }
    BY_HAND.forEach(kind => removeEventListener(kind, release));
    history.scrollRestoration = 'auto';
  };
  requestAnimationFrame(step);
}
