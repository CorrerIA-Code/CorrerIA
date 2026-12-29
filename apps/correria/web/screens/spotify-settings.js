/* Configurações: a chave do Spotify da Tela cheia, e o cartão dele em Integrações, com o Client ID da casa e a conta de quem está na tela. */
import { mudou, api } from "../api/server.js";
import { SPOTIFY_RETURN, askSpotify, spotifyReturnAddress } from "../api/spotify.js";
import { $, guardar, ic } from "../components/icons.js";
import { abrirTela } from "../core/navigation.js";
import { render } from "../core/render.js";
import { site } from "../core/shared-html.js";
import { S } from "../core/state.js";
import { cab, rotulo, tituloLinha } from "../core/theme.js";
import { administra } from "../shared/home-assistant.js";
import { desenhar, html, pedacos, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { closeSpotify } from "./spotify-place.js";

export function spotifySwitch(e) {
  if (!e.painel_cabecalho) return '';
  const on = !!(e.spotify && e.spotify.on);
  return html`<div class="linha-sw" id="spotify-switch"><div>${tituloLinha('music', 'Spotify')}<span>Um botão abre o Spotify no lugar da Conversa. A música sai desta tela, da TV, da caixa ou do celular.</span></div>
      <button class="sw${on ? ' on' : ''}" data-a="spotify-switch" role="switch" aria-checked="${on}" aria-label="Spotify"></button></div>`;
}
export async function flipSpotify() {
  const on = !!(S.e.spotify && S.e.spotify.on);
  try {
    mudou(await api.post('config', { spotify_on: !on }));
    if (on) closeSpotify();
    toast(on ? 'Spotify desligado' : `Spotify ligado. Falta entrar com a conta, em Integrações.`);
    render();
  } catch (err) { toast(err.message); }
}
export const spotifySettingsCard = e => (e.cheia && e.spotify && e.spotify.on ? html`<section class="card" id="spotify">${cab('music', 'Spotify')}<spotify-settings></spotify-settings></section>` : '');

/* Trocar de aba tira este elemento da página, e ele nasce outra vez na volta: o que ele já sabia e o que a pessoa escrevia ficam aqui */
const memory = { account: null, client: '', address: '' };
const steps = (...items) => html`<ol>${items.map(item => html`<li>${item}</li>`)}</ol>`;
const button = (kind, icon, text, onClick) => html`<button type="button" class="btn ${kind}" @click=${onClick}>${ic(icon, 'ic-s')}${text}</button>`;
const actions = (...buttons) => html`<div class="dados-acoes${buttons.filter(Boolean).length > 1 ? ' dois' : ''}">${pedacos(buttons.map(b => b || ''))}</div>`;
const status = (text, kind = '') => html`<div class="${`status ${kind}`.trim()}">${text}</div>`;
const hint = text => html`<p class="dica">${text}</p>`;

class SpotifySettings extends HTMLElement {
  connectedCallback() {
    this.paint();
    this.load();
  }

  async load() {
    try {
      memory.account = await askSpotify('account');
      this.paint();
    } catch (err) { if (!memory.account) desenhar(html`${status(err.message, 'erro')}${actions(button('out', 'refresh', 'Tentar de novo', () => this.load()))}`, this); }
  }

  paint() {
    const a = memory.account;
    desenhar(!a ? hint('Lendo…') : !a.client ? this.clientPart(a) : a.linked && !a.expired ? this.linkedPart(a) : this.loginPart(a), this);
  }

  /* route: o que muda; o servidor responde como ficou */
  async change(route, body, done) {
    try {
      memory.account = await askSpotify(route, body);
      Object.assign(memory, { client: '', address: '' });
      if (done) toast(done);
      this.paint();
    } catch (err) { toast(err.message); }
  }

  field(id, icon, title, key, placeholder) {
    return html`<div class="campo">${rotulo(id, icon, title)}<input id="${id}" class="inp" type="text" autocomplete="off" autocapitalize="none" spellcheck="false" placeholder="${placeholder}" .value=${valorVivo(memory[key])} @input=${ev => { memory[key] = ev.target.value; }}></div>`;
  }

  returnField(address) {
    return html`<div class="campo">${rotulo('spotify-return', 'link', 'Endereço de volta')}<div class="copiar pilha"><input id="spotify-return" class="inp" readonly .value=${valorVivo(address)}>
        <button type="button" class="btn peq out" data-a="copiar" data-v="spotify-return" aria-label="Copiar o endereço de volta">${ic('copy', 'ic-s')}Copiar</button></div></div>`;
  }

  clientPart(a) {
    if (!administra()) return html`${status('Falta o Client ID do Spotify', 'manual')}${hint('Só quem administra põe o Client ID da casa.')}`;
    const address = spotifyReturnAddress(S.e.atalho);
    return html`<p class="lead">A casa cria a chave dela no Spotify, uma vez só. O Spotify pede uma conta Premium.</p>
      ${this.addressNotice(a, address)}${this.returnField(address || a.loopback)}
      <div class="yt-saiba">${steps(
        html`Em ${site('https://developer.spotify.com/dashboard', 'Spotify for Developers')}, entre com a conta Premium e toque em <b>Create app</b>.`,
        html`Em <b>App name</b> e <b>App description</b>, escreva «Música da casa». O nome não pode ter a palavra Spotify.`,
        html`Em <b>Redirect URIs</b>, cole o <b>Endereço de volta</b> daqui de cima e toque em <b>Add</b>.`,
        html`Se a página perguntar o que você vai usar, marque <b>Web API</b> e <b>Web Playback SDK</b>.`,
        html`Aceite os termos e toque em <b>Save</b>.`,
        html`Copie o <b>Client ID</b> e cole aqui embaixo. O Client Secret não é preciso.`,
        html`Outra pessoa da casa vai entrar com a conta dela? Em <b>User Management</b>, ponha o nome e o e-mail. Cabem cinco.`)}</div>
      ${this.field('spotify-client', 'key', 'Client ID', 'client', 'Cole aqui')}
      ${actions(button('pri', 'check', 'Salvar', () => this.change('client', { client_id: memory.client }, 'Client ID salvo')))}`;
  }

  /* O Spotify só devolve a pessoa a um endereço https: aberto pelo da rede, a tela diz por onde entrar */
  addressNotice(a, address) {
    if (address) return '';
    return html`${status('Esta tela abriu pelo endereço da rede de casa', 'manual')}${hint('O Spotify só aceita voltar para um endereço que começa com https.')}
      ${hint(a.https ? html`Abra uma vez ${site(a.https, a.https)}, entre por lá e depois use em qualquer tela da casa.` : 'Se a casa tem um endereço https, entre por ele uma vez e depois use em qualquer tela.')}
      ${hint('Sem um endereço https, siga por aqui mesmo com o endereço abaixo.')}`;
  }

  loginPart(a) {
    const address = spotifyReturnAddress(S.e.atalho), admin = administra();
    return html`${status(a.expired ? 'O acesso ao Spotify venceu' : 'Falta entrar com o Spotify', a.expired ? 'erro' : 'manual')}
      ${a.house_name && !a.expired ? hint(`Na Tela cheia já toca a conta de ${a.house_name}. Entre para poder tocar a sua.`) : ''}
      ${this.addressNotice(a, address)}${address ? '' : this.returnField(a.loopback)}
      <div class="yt-saiba">${address ? steps(html`Toque em <b>Entrar com o Spotify</b> e aceite.`, 'O CorrerIA abre de novo aqui, já conectado.')
        : steps(html`Confira se o <b>Endereço de volta</b> está em <b>Redirect URIs</b>, no site do Spotify.`, html`Toque em <b>Entrar com o Spotify</b> e aceite.`,
          'No fim, a página não abre, e tudo bem: copie o endereço inteiro da barra e cole aqui.')}
        <p>Apareceu <b>Invalid redirect URI</b>? O endereço de volta no site do Spotify tem de ser igual a <b>${address || a.loopback}</b>.</p></div>
      ${address ? '' : this.field('spotify-address', 'link', 'Endereço copiado', 'address', 'http://127.0.0.1…')}
      ${this.privacy()}
      ${address ? actions(admin && this.forgetButton(), button('pri', 'external-link', 'Entrar com o Spotify', () => this.enter(address)))
        : actions(button('out', 'external-link', 'Entrar com o Spotify', () => this.enter('')), button('pri', 'check', 'Concluir', () => this.change('finish', { address: memory.address }, 'Spotify conectado')))}
      ${address || !admin ? '' : actions(this.forgetButton())}`;
  }

  linkedPart(a) {
    return html`${status('Conectado')}
      <div class="linha-sw" id="spotify-house"><div>${tituloLinha('casa', 'Tocar na Tela cheia da casa')}<span>${!a.house && a.house_name ? `Hoje toca a conta de ${a.house_name}. Ligue para tocar a sua.` : 'Quem usa a Tela cheia toca pela sua conta e vê as suas playlists.'}</span></div>
        <button type="button" class="sw${a.house ? ' on' : ''}" role="switch" aria-checked="${a.house}" aria-label="Tocar na Tela cheia da casa"
          @click=${() => this.change('share', { on: !a.house }, a.house ? 'A sua conta não toca mais para a casa' : 'A sua conta toca na Tela cheia da casa')}></button></div>
      ${this.privacy()}${actions(button('perigo', 'unlink', 'Sair da conta', () => this.change('unlink', {}, 'Saiu do Spotify. O acesso foi apagado')), administra() && this.forgetButton())}`;
  }

  privacy() { return hint('O CorrerIA guarda só o acesso à conta, neste servidor. As músicas não ficam guardadas nem vão para a IA. Sair da conta apaga o acesso na hora.'); }

  forgetButton() { return button('perigo', 'trash', 'Apagar o Client ID', () => this.change('forget', {}, 'Client ID apagado. Todos saíram do Spotify')); }

  /* Sem endereço de volta, a página do Spotify abre em outra aba: esta fica à espera do endereço copiado */
  async enter(address) {
    const tab = address ? null : window.open('about:blank', '_blank');
    try {
      const { url } = await askSpotify('login', { return: address });
      if (address) window.top.location.assign(url);
      else if (tab) { tab.opener = null; tab.location.replace(url); } else window.open(url, '_blank', 'noopener');
    } catch (err) {
      if (tab) tab.close();
      toast(err.message);
    }
  }
}
customElements.define('spotify-settings', SpotifySettings);

export function openSpotifySettings() {
  S.aba = 'apps';
  guardar('correria-aba', 'apps');
  if (S.tela !== 'opcoes') abrirTela('opcoes'); else render();
  const card = $('#spotify');
  if (!card) return;
  card.querySelector('spotify-settings').paint();  // a volta do login muda a conta, e o elemento pode já estar na página
  card.scrollIntoView({ block: 'start' });
}
/* A volta do login: a página em volta está no endereço que o Spotify abriu, com o código. Ele sai da barra antes de tudo, e vale uma vez só */
export async function finishSpotifyLogin() {
  const page = window.parent, address = page.location.href;
  page.history.replaceState(page.history.state, '', page.location.pathname.replace(new RegExp(SPOTIFY_RETURN + '/?$'), '') || '/');
  if (/[?&]state=/.test(address)) {
    try {
      memory.account = await askSpotify('finish', { address });
      toast('Spotify conectado');
    } catch (err) { toast(err.message); }
  }
  openSpotifySettings();
}
