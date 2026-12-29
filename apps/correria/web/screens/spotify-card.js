/* O cartão do Spotify na Tela cheia, no lugar da Conversa: a música, os botões, as playlists, a busca e Onde tocar.

   É um elemento próprio (<spotify-card>), solto no body: nenhum desenho do app refaz ele, e a música não para. Fechado com a música tocando, vira
   a barra de baixo: as regras do Spotify não deixam tocar sem a capa, o nome e a marca à vista (https://developer.spotify.com/policy, II). Elas
   também não deixam pôr nada em cima da capa, cortar a capa, nem mostrar as músicas ao lado das de outro serviço: por isso o YouTube e o Spotify
   nunca ficam abertos juntos. O tempo da música só informa. */
import { NO_SOUND, SpotifyBrowser } from "../api/spotify-browser.js";
import { askSpotify, formatTime } from "../api/spotify.js";
import { ic } from "../components/icons.js";
import { site } from "../core/shared-html.js";
import { desenhar, html, intercalar, keyed, keyedRow, keyedRows, nothing, valorVivo } from "../shared/lit.js";
import { closeSpotify, hideSpotify, openSpotify } from "./spotify-place.js";

/* A marca do Spotify, com o desenho oficial (https://developer.spotify.com/documentation/design): preta no claro, branca no escuro, nunca menor que 21 px */
const MARK = html`<svg viewBox="0 0 115.6 115.6" class="spotify-mark" role="img" aria-label="Spotify"><path d="M60.14,2.24C29.26,1.01,3.23,25.05,2.01,55.93c-1.23,30.88,22.81,56.91,53.69,58.13,30.88,1.23,56.9-22.81,58.13-53.69,1.23-30.88-22.81-56.9-53.69-58.13ZM83.76,84.21c-.7,1.23-2.05,1.84-3.37,1.66-.41-.06-.81-.19-1.19-.41-7.4-4.21-15.46-6.95-23.96-8.15-8.5-1.19-17-.78-25.27,1.23-1.79.44-3.6-.67-4.04-2.46-.44-1.79.67-3.6,2.46-4.04,9.09-2.21,18.44-2.66,27.78-1.35,9.34,1.31,18.2,4.33,26.33,8.95,1.6.91,2.16,2.95,1.25,4.56ZM91.11,69.52c-1.14,2.11-3.78,2.9-5.89,1.75-8.66-4.68-18.02-7.76-27.85-9.14-9.82-1.38-19.68-1.01-29.29,1.11-.52.11-1.04.13-1.54.06-1.75-.25-3.24-1.55-3.64-3.37-.52-2.34.97-4.66,3.31-5.17,10.62-2.34,21.51-2.75,32.36-1.23,10.85,1.52,21.2,4.92,30.77,10.1,2.11,1.14,2.9,3.78,1.75,5.89ZM99.26,52.96c-1.07,2.06-3.31,3.14-5.49,2.83-.59-.08-1.17-.26-1.72-.55-10.08-5.24-20.93-8.7-32.26-10.3-11.33-1.59-22.72-1.25-33.85,1.01-2.89.59-5.71-1.28-6.3-4.18-.59-2.89,1.28-5.71,4.18-6.3,12.32-2.5,24.93-2.88,37.46-1.12,12.53,1.76,24.55,5.6,35.7,11.4,2.62,1.36,3.64,4.59,2.28,7.21Z"/></svg>`;
const GROUPS = { track: 'Músicas', artist: 'Artistas', album: 'Álbuns', playlist: 'Playlists' };
const DEVICE_ICONS = { here: 'monitor', computer: 'monitor', smartphone: 'phone', tablet: 'phone', tv: 'tv', stb: 'tv', castvideo: 'tv', gameconsole: 'gamepad', automobile: 'car' };
// sem isto não há o que mostrar: a pessoa resolve nas Configurações ou no site do Spotify
const NEEDS_SETUP = new Set(['no_client', 'no_account', 'expired', 'bad_client', 'not_listed', 'free']);
const TRY_AGAIN = new Set(['busy', 'offline', 'restricted', 'refused']);
const PLAYING_EVERY = 10000, IDLE_EVERY = 30000, AFTER_COMMAND = 700, SKIP_BY = 15000;

const roundButton = (icon, label, onClick, className = '', disabled = false) => html`<button type="button" class="${`bt-icone ${className}`.trim()}" aria-label="${label}" title="${label}" ?disabled=${disabled} @click=${onClick}>${ic(icon)}</button>`;
const outsideButton = (href, text, className) => html`<a href="${href}" target="_blank" rel="noopener noreferrer" class="${className}">${ic('external-link', 'ic-s')}${text}</a>`;
/* Quem canta, com o endereço de cada um; por texto, para o rótulo dos botões */
const peopleLinks = by => intercalar(by.map(who => (who.link ? site(who.link, who.name) : who.name)), ', ');
const peopleText = by => by.map(who => who.name).join(', ');

class SpotifyCard extends HTMLElement {
  connectedCallback() {
    Object.assign(this, { owner: 'Música', playback: null, readAt: 0, devices: [], items: null, found: null, query: '', view: 'lists', chosen: '', wanted: null, note: null, noSound: '', setup: '' });
    this.paint();
    this.startSound();
    this.clock = setInterval(() => { if (this.playback && this.playback.playing) this.paint(); }, 1000);
    this.onVisible = () => { if (!document.hidden) this.refresh(); };
    document.addEventListener('visibilitychange', this.onVisible);
    this.loadOwner();
    this.loadPlaylists();
  }

  disconnectedCallback() {
    this.browser.stop();
    clearInterval(this.clock);
    clearTimeout(this.timer);
    clearTimeout(this.volumeTimer);
    document.removeEventListener('visibilitychange', this.onVisible);
  }

  startSound() {
    this.browser = new SpotifyBrowser({ onState: state => this.heard(state), onReady: () => this.soundCame(), onFail: why => this.soundFailed(why) });
    this.first = this.refresh();  // antes do tocador: se ele falhar na hora, o cartão já espera saber o que toca em outro aparelho
    this.browser.start();
  }

  // ---- o desenho: o Lit troca só o que mudou, e o cartão é sempre o mesmo elemento
  paint() {
    this.classList.toggle('setup', !!this.setup);
    const stops = this.here() && this.playback.playing, { note } = this;
    desenhar(html`<header class="spotify-head">${MARK}<h2 class="spotify-owner">${this.owner}</h2>
        ${roundButton('recolher', 'Recolher o Spotify', () => hideSpotify(), 'spotify-only-card')}${roundButton('maximize', 'Abrir o Spotify', () => openSpotify(), 'spotify-only-bar')}${roundButton('x', stops ? 'Parar e fechar' : 'Fechar', () => closeSpotify(), 'spotify-only-bar')}</header>
      <div class="spotify-body">${this.nowPart()}
        <div class="spotify-note" role="status" ?hidden=${!note}>${note ? keyed(note, html`<p>${note.text}</p>${note.action ? html`<button type="button" class="btn out" @click=${note.action[2]}>${ic(note.action[0], 'ic-s')}${note.action[1]}</button>` : ''}`) : ''}</div>
        <div class="spotify-search spotify-only-card" ?hidden=${this.view === 'devices'}><div class="busca-rapida"><span class="br-ic" aria-hidden="true">${ic('busca', 'ic-s')}</span>
          <input id="spotify-query" class="inp" type="text" autocomplete="off" spellcheck="false" enterkeyhint="search" maxlength="200" placeholder="Música ou artista" aria-label="Procurar no Spotify" .value=${valorVivo(this.query)}
            @input=${ev => { this.query = ev.target.value; this.paint(); }} @keydown=${ev => { if (ev.key === 'Enter' && !ev.isComposing) this.search(); }}>
          <button type="button" class="busca-x" aria-label="Limpar" ?hidden=${!this.query} @click=${() => { this.query = ''; this.found = null; this.paint(); }}>${ic('x', 'ic-s')}</button></div>
          <button type="button" class="btn pri" @click=${() => this.search()}>${ic('busca', 'ic-s')}Procurar</button></div>
        <div class="spotify-list">${this.listPart()}</div></div>`, this);
  }

  /* O que toca: a capa, os nomes, o tempo, os botões e o volume */
  nowPart() {
    const now = this.playback || {}, { track, device } = now, playing = !!now.playing, timed = !!(track && track.duration), at = this.position();
    const volume = device ? device.volume : null, slider = this.querySelector('.spotify-volume input');
    return html`<div class="spotify-now${track ? '' : ' empty'}">
        <img class="spotify-cover" alt="" width="300" height="300" decoding="async" ?hidden=${!(track && track.cover)} src=${(track && track.cover) || nothing}>
        <div class="spotify-names"><p class="spotify-name">${!track ? 'Nada tocando' : track.link ? site(track.link, track.name) : track.name}</p><p class="spotify-by">${track ? peopleLinks(track.by) : ''}</p>
          <p class="spotify-at" ?hidden=${!(device && track)}>${device ? `Tocando em ${this.nameOf(device)}` : ''}</p></div>
        <div class="spotify-time" ?hidden=${!timed}><span>${formatTime(at)}</span><div class="spotify-track" aria-hidden="true"><i style="--at:${timed ? at / track.duration : 0}"></i></div><span>${timed ? formatTime(track.duration) : ''}</span></div>
        <div class="spotify-controls">${this.skipButton('previous')}${roundButton(playing ? 'pause' : 'play', playing ? 'Pausar' : 'Tocar', () => this.press('play'), 'spotify-play', !!this.setup)}${this.skipButton('next')}</div>
        <label class="spotify-volume" ?hidden=${volume === null || volume === undefined}>${ic('volume')}<input type="range" min="0" max="100" step="1" aria-label="Volume"
          .value=${valorVivo(slider && document.activeElement === slider ? slider.value : volume)} @input=${ev => this.changeVolume(Number(ev.target.value))}></label>
        <div class="spotify-actions"><button type="button" class="btn out spotify-where" aria-expanded="${this.view === 'devices'}" @click=${() => this.toggleDevices()}>${ic('speaker', 'ic-s')}Onde tocar</button>${outsideButton((track && track.link) || 'https://open.spotify.com/', 'Abrir no Spotify', 'btn out spotify-only-card')}</div></div>`;
  }

  /* Num episódio de podcast, os dois botões andam 15 segundos, como o Spotify pede */
  skipButton(which) {
    const { track, blocked = {} } = this.playback || {}, back = which === 'previous', episode = !!track && track.kind === 'episode';
    const [icon, label] = episode ? (back ? ['rotate-ccw', 'Voltar 15 segundos'] : ['rotate-cw', 'Avançar 15 segundos']) : back ? ['skip-back', 'Anterior'] : ['skip-forward', 'Próxima'];
    return roundButton(icon, label, () => this.press(which), '', !track || !!blocked[episode ? 'seek' : which] || !!this.setup);
  }

  position() {
    const now = this.playback;
    if (!now || !now.track) return 0;
    return Math.min(now.track.duration, now.progress + (now.playing ? performance.now() - this.readAt : 0));
  }

  /* O aviso debaixo dos botões. action: [o ícone, o nome, o que faz]. Dito de novo, ele nasce de novo, e o leitor de tela lê outra vez */
  say(text, action) {
    this.note = text ? { text, action } : null;
    this.paint();
  }

  // ---- as listas
  listPart() {
    if (this.view === 'devices') return keyed('devices', this.deviceList());
    if (this.found) return keyed(this.found, html`${this.found.groups.length ? this.found.groups.map(g => this.itemList(GROUPS[g.kind], g.items)) : html`<p class="vazio">Nada com esse nome no Spotify.</p>`}${this.moreLink(this.found.more)}`);
    if (!this.items) return '';
    return keyed('playlists', html`${this.items.length ? this.itemList(GROUPS.playlist, this.items) : html`<p class="vazio">As playlists que você criar no Spotify aparecem aqui.</p>`}${this.moreLink(this.more)}`);
  }

  moreLink(href) { return outsideButton(href, 'Ver mais no Spotify', 'btn out'); }

  itemList(title, items) {
    return html`<h3 class="spotify-title">${title}</h3><ul class="spotify-items">${keyedRows(items.map(item => {
      const by = peopleText(item.by), name = item.name || 'Sem nome';
      return keyedRow(item.uri, html`<li><button type="button" class="spotify-item" aria-label="Tocar ${name}${by ? `, de ${by}` : ''}" @click=${() => this.play(item)}>
          ${item.cover ? html`<img src="${item.cover}" alt="" width="56" height="56" loading="lazy" decoding="async">` : html`<span class="spotify-no-cover">${ic('music', 'ic-s')}</span>`}
          <span class="spotify-item-names"><b>${name}</b>${by ? html`<small>${by}</small>` : ''}</span></button>
        ${item.link ? html`<a href="${item.link}" target="_blank" rel="noopener noreferrer" class="bt-icone" aria-label="Abrir ${name} no Spotify" title="Abrir no Spotify">${ic('external-link', 'ic-s')}</a>` : ''}</li>`);
    }))}</ul>`;
  }

  nameOf(device) { return device.kind === 'here' || (device.id && device.id === this.browser.id) ? 'Nesta tela' : device.name; }

  deviceList() {
    const active = this.chosen || (this.playback && this.playback.device && this.playback.device.id) || '';
    const all = [...(this.browser.id ? [{ id: this.browser.id, kind: 'here' }] : []), ...this.devices.filter(d => d.id !== this.browser.id)];
    const chip = d => keyedRow(d.id, html`<button type="button" role="radio" class="chip${d.id === active ? ' on' : ''}" aria-checked="${d.id === active}" @click=${() => this.choose(d.id)}>${ic(DEVICE_ICONS[d.kind] || 'speaker', 'ic-s')}${this.nameOf(d)}</button>`);
    return html`<h3 class="spotify-title">Onde tocar</h3>${all.length ? html`<div class="chips-tempo" role="radiogroup" aria-label="Onde tocar">${keyedRows(all.map(chip))}</div>` : ''}
      ${this.noSound ? html`<p class="dica">${this.noSound}</p>` : ''}
      <p class="dica">A TV, a caixa de som ou o celular aparece aqui com o Spotify aberto na mesma conta.</p>
      <button type="button" class="btn out" @click=${() => this.loadDevices()}>${ic('refresh', 'ic-s')}Procurar aparelhos</button>`;
  }

  toggleDevices() {
    if (this.view !== 'devices' || this.classList.contains('bar')) return this.askWhere();
    this.wanted = null;
    return this.show('lists');
  }

  show(view) {
    this.view = view;
    this.paint();
  }

  askWhere() {
    if (this.classList.contains('bar')) openSpotify();  // na barra não cabe a lista
    this.show('devices');
    return this.loadDevices();
  }

  // ---- o que chega
  here() { return !!(this.playback && this.playback.device && this.playback.device.kind === 'here'); }

  receive(playback) {
    this.playback = playback;
    if (playback.device && playback.device.id === this.chosen) this.chosen = '';
    this.readAt = performance.now();
    this.paint();
  }

  /* O tocador desta tela conta cada mudança; null: a música foi para outro aparelho */
  heard(state) {
    if (state) {
      clearTimeout(this.timer);
      this.chosen = '';
      return this.receive(state);
    }
    if (this.here()) this.playback = null;
    return this.refresh();
  }

  schedule(ms) {
    clearTimeout(this.timer);
    this.timer = setTimeout(() => this.refresh(), ms);
  }

  /* O que toca em outro aparelho, só com a tela à vista: o Spotify conta os pedidos de cada casa */
  async refresh() {
    clearTimeout(this.timer);
    if (!this.isConnected || document.hidden || this.here()) return;
    try {
      const now = await askSpotify('playback');
      if (!this.isConnected || this.here() || this.setup) return;
      if (this.offline) this.cameBack();
      this.receive(now);
      const left = now.playing && now.track ? now.track.duration - now.progress + 500 : Infinity;
      this.schedule(Math.max(1000, Math.min(now.playing ? PLAYING_EVERY : IDLE_EVERY, left)));
    } catch (err) {
      this.failed(err);
      if (TRY_AGAIN.has(err.code)) this.schedule(Math.max(err.wait * 1000, IDLE_EVERY));
    }
  }

  async loadOwner() {
    try {
      const { playing_name: name } = await askSpotify('account');
      if (name) this.owner = `Conta de ${name}`;
      this.paint();
    } catch { /* fica o «Música»: o refresh já diz o que houve */ }
  }

  async loadPlaylists() {
    try {
      const { items, more } = await askSpotify('playlists');
      Object.assign(this, { items, more });
      this.paint();
    } catch (err) { this.failed(err); }
  }

  async loadDevices() {
    try {
      this.devices = (await askSpotify('devices')).devices;
      this.paint();
    } catch (err) { this.failed(err); }
  }

  async search() {
    const text = this.query.trim();
    if (!text) return;
    this.say('Procurando…');
    try {
      this.found = await askSpotify('search?q=' + encodeURIComponent(text));
      this.say('');
    } catch (err) { this.failed(err); }
  }

  failed(err) {
    if (!this.isConnected) return;
    if (NEEDS_SETUP.has(err.code)) {
      this.setup = err.code;
      clearTimeout(this.timer);
      return this.say(err.message, ['refresh', 'Tentar de novo', () => this.retry()]);
    }
    this.say(err.message);
    if (err.code === 'offline') this.offline = true;
    if (err.code !== 'no_device') return undefined;
    this.chosen = '';
    return this.askWhere();
  }

  /* O Spotify voltou a responder: o aviso sai, e o que faltou vem */
  cameBack() {
    this.offline = false;
    this.say('');
    if (!this.items) this.loadPlaylists();
  }

  retry() {
    this.setup = '';
    this.say('');
    this.browser.stop();
    this.startSound();
    this.loadOwner();
    this.loadPlaylists();
  }

  // ---- o som desta tela
  soundCame() {
    this.noSound = '';
    this.paint();
  }

  /* Não deu para tocar aqui: sem outro aparelho tocando, o cartão já abre em Onde tocar, com o motivo */
  async soundFailed(why) {
    if (why === 'tap') return this.say('Toque em Tocar para o som sair desta tela.');
    if (why === 'track') return this.say('Esta música não tocou aqui. Escolha outra.');
    if (this.here()) this.playback = null;
    if (typeof why !== 'string') return this.failed(why);
    if (why === 'free') return this.failed(Object.assign(new Error(NO_SOUND.free), { code: 'free' }));
    this.noSound = NO_SOUND[why];
    await this.first;
    if (!this.isConnected || this.setup) return undefined;
    if (why === 'stale') this.say(NO_SOUND.stale, ['refresh', 'Recarregar', () => location.reload()]);
    if (this.playback && this.playback.device) return this.paint();
    return this.askWhere();
  }

  // ---- os botões
  async send(action, body = {}) {
    try {
      await askSpotify(action, body);
      this.say('');
      this.schedule(AFTER_COMMAND);
    } catch (err) {
      this.failed(err);
      this.schedule(AFTER_COMMAND);
    }
  }

  press(which) {
    const now = this.playback, player = this.browser.player, episode = now && now.track && now.track.kind === 'episode';
    if (which === 'play') {
      if (this.here()) { this.browser.unlock(); return player.togglePlay(); }
      if (!now || !now.playing) return this.play();
      this.receive({ ...now, playing: false, progress: this.position() });
      return this.send('pause');
    }
    if (episode) {
      const to = Math.round(Math.max(0, Math.min(now.track.duration, this.position() + (which === 'next' ? SKIP_BY : -SKIP_BY))));
      return this.here() ? player.seek(to) : this.send('seek', { value: to });
    }
    if (this.here()) return which === 'next' ? player.nextTrack() : player.previousTrack();
    return this.send(which);
  }

  /* item: o que tocar; sem ele, continua o que estava. Sem nenhum aparelho escolhido nem tocando, a pessoa escolhe antes */
  play(item = null) {
    const now = this.playback, device = this.chosen || (now && now.device ? now.device.id || 'active' : this.browser.id);
    if (!device) {
      this.wanted = { item };
      this.say('Escolha onde tocar.');
      return this.askWhere();
    }
    if (device === this.browser.id) this.browser.unlock();
    return this.send('play', { ...(item ? { uri: item.uri, context: item.context } : {}), ...(device === 'active' ? {} : { device }) });
  }

  choose(id) {
    this.chosen = id;
    this.say('');
    this.show('lists');
    const { wanted } = this;
    this.wanted = null;
    if (wanted) return this.play(wanted.item);
    if (!this.playback || !this.playback.track) return undefined;
    if (id === this.browser.id) this.browser.unlock();
    return this.send('transfer', { device: id });
  }

  changeVolume(value) {
    if (this.playback && this.playback.device) this.playback.device.volume = value;
    if (this.here()) return this.browser.setVolume(value);
    clearTimeout(this.volumeTimer);
    this.volumeTimer = setTimeout(() => this.send('volume', { value }), 350);
    return undefined;
  }

  /* Outro som vai começar, ou a pessoa fechou: o que toca nesta tela para; o que toca em outro aparelho, só quando pausar é pedido */
  quiet(everywhere) {
    if (this.here()) { if (this.browser.player) this.browser.player.pause(); } else if (everywhere && this.playback && this.playback.playing) askSpotify('pause', {}).catch(() => { /* o cartão já saiu: a pessoa pausa no aparelho */ });
  }
}
customElements.define('spotify-card', SpotifyCard);
