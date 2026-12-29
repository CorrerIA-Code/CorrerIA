/* A própria tela como um aparelho do Spotify: o som sai daqui, pelo Web Playback SDK (https://developer.spotify.com/documentation/web-playback-sdk). */
import { guardada, guardar } from "../components/icons.js";
import { askSpotify } from "./spotify.js";

const SDK_ADDRESS = 'https://sdk.scdn.co/spotify-player.js', SDK_NAME = 'CorrerIA (Tela cheia)', SDK_WAIT = 20000, VOLUME_KEY = 'correria-spotify-volume';
/* Por que o som não sai desta tela. insecure e unsupported: o navegador só abre a música protegida em https e com o módulo dela (o aplicativo
   Android pode não ter); stale: a página abriu antes de o Spotify ser ligado, sem a permissão de carregar o tocador */
export const NO_SOUND = {
  insecure: 'O som só sai desta tela pelo endereço que começa com https.',
  unsupported: 'Esta tela não consegue tocar músicas do Spotify.',
  stale: 'Esta tela abriu antes de o Spotify ser ligado. Recarregue a página para tocar aqui.',
  blocked: 'O tocador do Spotify não carregou nesta tela.',
  silent: 'O Spotify não reconheceu esta tela.',
};
/* A conta que o Spotify não aceita, com o motivo nas palavras dele */
export const refusedAccount = said => Object.assign(new Error(`O Spotify não deixa esta conta tocar por aqui.${said ? ` Resposta do Spotify: «${String(said).slice(0, 160)}».` : ''}`), { code: 'free' });
let sdkLoading = null;
function loadSdk() {
  if (window.Spotify) return Promise.resolve();
  if (sdkLoading) return sdkLoading;
  sdkLoading = new Promise((resolve, reject) => {
    let barred = false;
    const onBarred = ev => { if (/^https:\/\/sdk\.scdn\.co(\/|$)/.test(ev.blockedURI)) barred = true; };
    document.addEventListener('securitypolicyviolation', onBarred);
    window.onSpotifyWebPlaybackSDKReady = resolve;
    const script = document.createElement('script');
    script.src = SDK_ADDRESS;
    // o aviso da CSP e o erro do script chegam em qualquer ordem
    script.onerror = () => setTimeout(() => { script.remove(); document.removeEventListener('securitypolicyviolation', onBarred); reject(new Error(barred ? 'stale' : 'blocked')); }, 50);
    document.head.append(script);
    setTimeout(() => reject(new Error('blocked')), SDK_WAIT);
  }).catch(err => { sdkLoading = null; throw err; });
  return sdkLoading;
}
export const spotifyLink = uri => {
  const [, kind, id] = String(uri || '').split(':');
  return kind && id ? `https://open.spotify.com/${encodeURIComponent(kind)}/${encodeURIComponent(id)}` : '';
};
// a menor capa que enche o lugar dela, como no servidor
const coverOf = images => {
  const list = (images || []).filter(i => /^https:\/\//.test(i.url)).sort((a, b) => (a.width || 0) - (b.width || 0));
  return (list.find(i => (i.width || 0) >= 300) || list.at(-1) || {}).url || '';
};
/* O estado do tocador no formato do que o servidor manda (o _playback do spotify_player.py) */
export function readSdkState(sdk, device) {
  const now = sdk.track_window && sdk.track_window.current_track, off = sdk.disallows || {};
  return {
    playing: !sdk.paused, progress: sdk.position || 0, device,
    track: now && now.type !== 'ad' ? { uri: now.uri, kind: now.type || 'track', name: now.name, by: (now.artists || []).map(a => ({ name: a.name, link: spotifyLink(a.uri) })),
      cover: coverOf(now.album && now.album.images), link: spotifyLink(now.uri), duration: sdk.duration || 0 } : null,
    blocked: { next: !!off.skipping_next, previous: !!off.skipping_prev, seek: !!off.seeking },
  };
}

export class SpotifyBrowser {
  /* onState(o que toca aqui, ou null quando a música foi para outro aparelho); onReady(); onFail(uma chave de NO_SOUND ou o erro do servidor) */
  constructor({ onState, onReady, onFail }) {
    Object.assign(this, { onState, onReady, onFail, id: '', volume: Number(guardada(VOLUME_KEY) || 50) });
  }

  async start() {
    if (!window.isSecureContext) return this.onFail('insecure');
    if (!navigator.requestMediaKeySystemAccess) return this.onFail('unsupported');
    try { await loadSdk(); } catch (err) { return this.onFail(err.message); }
    if (this.stopped) return undefined;
    const player = this.player = new window.Spotify.Player({ name: SDK_NAME, volume: this.volume / 100, getOAuthToken: give => this.giveToken(give) });
    this.waiting = setTimeout(() => this.onFail('silent'), SDK_WAIT);
    player.addListener('ready', ({ device_id: id }) => { clearTimeout(this.waiting); this.id = id; this.onReady(); });
    player.addListener('not_ready', () => { this.id = ''; this.onState(null); });
    player.addListener('player_state_changed', state => this.onState(state && readSdkState(state, this.device())));
    player.addListener('autoplay_failed', () => this.onFail('tap'));
    player.addListener('initialization_error', () => this.fail('unsupported'));
    player.addListener('account_error', ({ message } = {}) => this.fail(refusedAccount(message)));
    player.addListener('authentication_error', () => this.fail('silent'));
    player.addListener('playback_error', () => this.onFail('track'));
    return player.connect();
  }

  device() { return { id: this.id, name: '', kind: 'here', active: true, volume: this.volume }; }

  async giveToken(give) {
    try { give((await askSpotify('token', {})).token); } catch (err) { this.fail(err); }
  }

  fail(why) {
    this.stop();
    this.onFail(why);
  }

  /* O navegador só solta o som num toque: chamar dentro do clique, antes de mandar a música para cá */
  unlock() { if (this.player) this.player.activateElement(); }

  setVolume(value) {
    this.volume = value;
    guardar(VOLUME_KEY, String(value));
    return this.player.setVolume(value / 100);
  }

  stop() {
    this.stopped = true;
    clearTimeout(this.waiting);
    if (this.player) this.player.disconnect();
    this.player = null;
    this.id = '';
  }
}
