/* O som da rádio nesta tela: um <audio> só, que continua quando a pessoa muda de tela. Quem toca é o navegador, direto da estação; o CorrerIA dá o endereço, já conferido. */
import { contarAoPainel } from "../core/panel-messages.js";
import { render } from "../core/render.js";
import { guardada, guardar } from "../components/icons.js";
import { YT } from "../screens/full-screen.js";
import { closeSpotify } from "../screens/spotify-place.js";
import { ytFechar } from "../screens/youtube.js";

const ONLY_BOX = 'O navegador não abre essa rádio nesta página. Ela toca nas caixas de som.', SILENT = 'Essa rádio parou de responder. Tente de novo ou escolha outra.',
  NEEDS_TAP = 'O navegador pede um toque: aperte Tocar.', RELOAD = 'Recarregue a página para a rádio tocar aqui.';
const VOLUME = 'correria-radio-volume', HLS = 'application/vnd.apple.mpegurl';

/* state: '' (parada), 'loading' ou 'playing'. station fica com o erro à vista, para o Tocar de novo */
export const RADIO = { station: null, state: '', error: '', volume: Number(guardada(VOLUME) || 100) };
let sound = null;

function show(state, error = '') {
  Object.assign(RADIO, { state, error });
  if (navigator.mediaSession) navigator.mediaSession.playbackState = state ? 'playing' : 'none';
  render();
  contarAoPainel();
}
/* Solta a conexão: pausada, a transmissão continuaria a chegar */
function hush() {
  if (!sound) return;
  sound.pause();
  sound.removeAttribute('src');
  sound.load();
}
function fail(text) {
  if (!RADIO.state) return;
  hush();
  show('', text);
}
function speaker() {
  if (sound) return sound;
  sound = new Audio();
  sound.preload = 'none';
  sound.addEventListener('playing', () => { if (RADIO.state) show('playing'); });
  sound.addEventListener('waiting', () => { if (RADIO.state === 'playing') show('loading'); });
  sound.addEventListener('ended', () => fail(SILENT));
  sound.addEventListener('error', () => { if (sound.getAttribute('src')) fail(location.protocol === 'https:' && RADIO.station.url.startsWith('http:') ? ONLY_BOX : SILENT); });
  // a página aberta antes de ligar a rádio ainda não deixa tocar nada de fora
  document.addEventListener('securitypolicyviolation', ev => { if (ev.effectiveDirective === 'media-src') fail(RELOAD); });
  if (navigator.mediaSession) for (const action of ['pause', 'stop']) navigator.mediaSession.setActionHandler(action, stopHere);
  return sound;
}
/* No toque, antes de esperar o servidor: o Safari só deixa tocar depois o som que nasceu de um toque */
export function wakeSound() { if (!RADIO.state) speaker().load(); }
/* Um som de cada vez: o YouTube fecha e o Spotify para. browser: o servidor viu que um navegador entende a estação */
export function playHere(station, browser = true) {
  if (YT.aberto) ytFechar();
  closeSpotify(true);
  speaker();
  hush();
  RADIO.station = station;
  if (!browser || (station.hls && !sound.canPlayType(HLS))) { show('', ONLY_BOX); return; }
  show('loading');
  if (navigator.mediaSession && window.MediaMetadata) navigator.mediaSession.metadata = new MediaMetadata({ title: station.name, artist: 'Rádio' });
  sound.volume = RADIO.volume / 100;
  sound.src = station.url;
  sound.play().catch(err => { if (err.name === 'NotAllowedError') fail(NEEDS_TAP); });  // o resto chega no «error» do som
}
export function stopHere() {
  if (!RADIO.station) return;
  hush();
  RADIO.station = null;
  show('');
}
export function setVolumeHere(value) {
  RADIO.volume = Math.min(100, Math.max(0, Math.round(value)));
  guardar(VOLUME, String(RADIO.volume));
  if (sound) sound.volume = RADIO.volume / 100;
  render();
}
