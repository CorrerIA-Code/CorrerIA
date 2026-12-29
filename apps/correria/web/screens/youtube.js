/* O YouTube na Tela cheia. */
import { api, pedir } from "../api/server.js";
import { attachPlayer } from "../api/youtube-browser.js";
import { $, guardar, ic } from "../components/icons.js";
import { contarAoPainel, esperarLugar, fixa } from "../core/panel-messages.js";
import { S } from "../core/state.js";
import { siteFora } from "../core/theme.js";
import { desenhar, html, live, nothing, valorVivo } from "../shared/lit.js";
import { stopHere } from "../api/radio-player.js";
import { closeSpotify } from "./spotify-place.js";
import { YT, nvAbrir, nvOuvir, nvTela, recolher, ytFixo } from "./full-screen.js";

export const ytPode = e => !!(e && e.youtube && e.youtube.ligado && e.painel_cabecalho);
// o botão de tela toda do próprio player só funciona se o quadro do Home Assistant deixar (allow="fullscreen" em toda a
// volta); sem isso, ele sai (fs=0) e o Ampliar daqui faz o papel
const ytFs = () => !!document.fullscreenEnabled;
export const ytNv = () => !!(S.e && S.e.chrome && S.e.chrome.ligado);
export const ytChrome = () => YT.modo === 'chrome' && ytNv();
export const ytEhLink = t => /youtu\.?be|^[A-Za-z0-9_-]{11}$/i.test(String(t || '').trim());
export const espera = ms => new Promise(r => setTimeout(r, ms));
function ytSrc(v) {
  const p = new URLSearchParams({ autoplay: '1', playsinline: '1', rel: '0', enablejsapi: '1', origin: location.origin, fs: ytFs() ? '1' : '0' });
  if (v.lista) p.set('list', v.lista);
  else if (v.fila && v.fila.length) p.set('playlist', [v.id, ...v.fila].join(','));  // Este e os seguintes da lista: sem ele na fila, o YouTube começa pelo segundo
  if (v.inicio) p.set('start', String(v.inicio));
  return `https://www.youtube.com/embed/${v.id ? encodeURIComponent(v.id) : 'videoseries'}?${p}`;
}
const YT_ERRO = { 100: 'Este vídeo não existe mais ou é privado.', 2: 'Este vídeo não abriu aqui.', 5: 'Este vídeo não abriu aqui.' };
export const SAIBA = {
  /* Os mesmos passos no cartão (aqui) e no Saiba mais da Tela cheia */
  // Na Tela cheia, os nomes sem o link, que abriria o navegador; a chave se cola fora dela
  chave: aqui => { const site = aqui ? siteFora : (h, t) => html`<b>${t}</b>`; return html`<div class="yt-saiba"><p>A chave é grátis, com um limite de buscas por dia.</p><ol>
      <li>Entre no ${site('https://console.cloud.google.com/projectcreate', 'Google Cloud')} com a sua conta do Google e crie um projeto (qualquer nome; pode ser o mesmo do Gemini Notebook).</li>
      <li>Ative a ${site('https://console.cloud.google.com/apis/library/youtube.googleapis.com', 'YouTube Data API v3')} nele.</li>
      <li>Em ${site('https://console.cloud.google.com/apis/credentials', 'Credenciais')}, toque em <b>Criar credenciais › Chave de API</b>.</li>
      <li>Em <b>Editar chave de API › Restrições de API</b>, escolha só a <b>YouTube Data API v3</b> e salve. A restrição de aplicativo não precisa.</li>
      <li>${aqui ? html`Cole aqui e toque em <b>Salvar e testar</b>.` : html`Cole a chave em <b>Configurações › Integrações › YouTube</b>, fora da Tela cheia, e toque em <b>Salvar e testar</b>.`}</li></ol></div>`; },
  nv: () => html`<div class="yt-saiba"><p>O Chrome virtual é um navegador completo, com a sua conta do Google, as inscrições, o mouse e o teclado daqui.</p><ol>
      <li>Fora da Tela cheia, abra <b>Configurações › Opções › Tela cheia</b>.</li>
      <li>Ligue <b>Chrome virtual</b>, embaixo do YouTube. Ele só roda quando você abre e fecha sozinho depois de 20 minutos sem uso. Um vídeo tocando conta como uso.</li>
      <li>Volte aqui: o botão do Chrome virtual aparece no alto do YouTube.</li></ol>
      <p>Só na rede de casa. Netflix, Prime Video e Disney+ não tocam nele.</p></div>`,
};
export function ytEl() {
  let el = $('#yt');
  if (!el) {
    el = document.createElement('section');
    el.id = 'yt';
    el.setAttribute('aria-label', 'YouTube');
    desenhar(html`<div class="yt-cab"></div><div class="yt-tela" hidden><div class="yt-erro" hidden></div></div>
        <div class="yt-escolha"></div><button type="button" class="yt-voltar" data-a="yt-amplo" aria-label="Voltar" title="Voltar">${ic('voltar', 'ic-s')}<span>Voltar</span></button>`, el);
    el.addEventListener('mousemove', ytVoltarMostra, { passive: true });
    document.body.insertBefore(el, $('#app'));
  }
  return el;
}
const ytItem = (v, rec) => { if (v.id && v.titulo) titles.set(v.id, v.titulo); return html`<div class="yt-item"><button type="button" class="yt-ir" data-a="yt-video" data-id="${v.id}" data-lista="${v.lista || ''}" data-titulo="${v.titulo || ''}" data-canal="${v.canal || ''}">
      ${v.id ? html`<img src="https://i.ytimg.com/vi/${encodeURIComponent(v.id)}/mqdefault.jpg" alt="" width="112" height="63" loading="lazy" decoding="async">` : html`<span class="yt-sem">${ic('list-checks')}</span>`}
      <span class="yt-txt"><b>${v.titulo || 'Vídeo do YouTube'}</b>${v.canal ? html`<small>${v.canal}</small>` : ''}</span></button>
      ${rec ? html`<button type="button" class="bt-icone peq" data-a="yt-esquecer" data-id="${v.id}" data-lista="${v.lista || ''}" aria-label="Tirar dos Recentes" title="Tirar dos Recentes">${ic('x', 'ic-s')}</button>` : ''}</div>`; };
function ytEscolha() {
  if (ytChrome()) {
    const n = YT.nv || {};
    if (n.fase === 'erro') return html`<div class="yt-carrega"><p>${n.msg || 'O Chrome virtual não abriu.'}</p><button type="button" class="btn out" data-a="yt-nv-tentar">${ic('refresh', 'ic-s')}Tentar de novo</button></div>`;
    return html`<div class="yt-carrega" role="status"><div class="ch-pensando" aria-hidden="true"><span></span><span></span><span></span></div><p>Ligando o Chrome virtual…</p><small>Leva alguns segundos na primeira vez.</small></div>`;
  }
  const chave = !!(YT.dados && YT.dados.chave), rec = (YT.dados && YT.dados.recentes) || [];
  return html`<div class="yt-busca"><div class="busca-rapida"><span class="br-ic" aria-hidden="true">${ic(chave ? 'busca' : 'link', 'ic-s')}</span>
        <input id="yt-q" class="inp" type="text" autocomplete="off" spellcheck="false" enterkeyhint="go" placeholder="${chave ? 'Cole o link ou procure' : 'Cole o link do vídeo'}" aria-label="${chave ? 'Link do vídeo ou o que procurar' : 'Link do vídeo'}" .value=${valorVivo(YT.q)}>
        <button type="button" class="busca-x" data-a="yt-limpar" aria-label="Limpar" ?hidden=${live(!YT.q)}>${ic('x', 'ic-s')}</button></div>
        <button type="button" class="btn pri" data-a="yt-ir">${ic('chev', 'ic-s')}<span id="yt-ir-n" .textContent=${live(!chave || ytEhLink(YT.q) ? 'Abrir' : 'Procurar')}></span></button></div>
      ${chave ? '' : html`<p class="dica">Para procurar pelo nome, falta a chave grátis do YouTube. <button type="button" class="yt-link" data-a="yt-saiba" data-v="chave" aria-expanded="${YT.saiba === 'chave'}">Saiba mais</button></p>${YT.saiba === 'chave' ? SAIBA.chave() : ''}`}
      ${YT.msg ? html`<p class="vazio yt-msg">${YT.msg}</p>` : ''}
      ${YT.buscando ? html`<p class="vazio yt-msg">Procurando…</p>` : ''}
      ${YT.res && YT.res.length ? html`<h3 class="yt-sub">${ic('busca', 'ic-s')}Resultados</h3><div class="yt-lista">${YT.res.map(v => ytItem(v, false))}</div>` : ''}
      ${rec.length ? html`<h3 class="yt-sub">${ic('clock', 'ic-s')}Recentes</h3><div class="yt-lista">${rec.map(v => ytItem(v, true))}</div>`
      : YT.dados && !YT.res ? html`<p class="vazio">Os vídeos que você abrir aqui ficam em Recentes.</p>` : ''}
      ${YT.dados && !ytNv() && S.e && S.e.chrome && S.e.chrome.disponivel ? html`<p class="dica yt-nv-dica">${ic('chrome', 'ic-s')}Também dá para assistir num Chrome virtual. <button type="button" class="yt-link" data-a="yt-saiba" data-v="nv" aria-expanded="${YT.saiba === 'nv'}">Saiba mais</button></p>${YT.saiba === 'nv' ? SAIBA.nv() : ''}` : ''}`;
}
export function ytDesenhar() {
  const on = !!(S.cheia && YT.aberto);
  document.body.classList.toggle('yt-on', on);
  document.body.classList.toggle('yt-junto', on && !!S.aberta);
  document.body.classList.toggle('yt-amplo', on && YT.amplo);
  const el = $('#yt');
  if (!el) return;
  const chrome = ytChrome(), src = chrome ? (YT.nv && YT.nv.fase === 'pronto' ? YT.nv.tela : '') : YT.video ? ytSrc(YT.video) : '';
  const tit = chrome ? 'Chrome virtual' : YT.video ? YT.agora || YT.video.titulo : 'YouTube', f = ytFixo(), tf = f ? 'Soltar o YouTube' : 'Fixar o YouTube aberto';
  // O Chrome virtual é um botão do alto, aceso quando está nele (o Embutido e o Chrome virtual de baixo saíram), e o fechar tem o ícone do Recolher
  // a Conversa
  const nv = ytNv(), tnv = chrome ? 'Voltar ao player do YouTube' : 'Assistir no Chrome virtual';
  desenhar(html`<h2 class="yt-tit">${ic('youtube')}<span>${tit || 'YouTube'}</span></h2>
      ${nv ? html`<button type="button" class="bt-icone${chrome ? ' on' : ''}" data-a="yt-modo" data-v="${chrome ? 'embutido' : 'chrome'}" aria-pressed="${chrome}" aria-label="${tnv}" title="${tnv}">${ic('chrome')}</button>` : ''}
      ${!chrome && player && ytTemProxima() ? html`<button type="button" class="bt-icone" data-a="yt-proxima" aria-label="Próxima" title="Próxima">${ic('skip-forward')}</button>` : ''}
      ${!chrome && YT.video ? html`<button type="button" class="bt-icone" data-a="yt-outro" aria-label="Outro vídeo" title="Outro vídeo">${ic('busca')}</button>` : ''}
      <button type="button" class="bt-icone${f ? ' on' : ''}" data-a="yt-fixar" aria-pressed="${f}" aria-label="${tf}" title="${tf}">${ic('pin')}</button>
      ${src ? html`<button type="button" class="bt-icone" data-a="yt-amplo" aria-label="Ampliar" title="Ampliar">${ic('maximize')}</button>` : ''}
      <button type="button" class="bt-icone" data-a="yt-fechar" aria-label="Recolher o YouTube" title="Recolher o YouTube">${ic('recolher')}</button>`, el.querySelector('.yt-cab'));
  const tela = el.querySelector('.yt-tela');
  let q = tela.querySelector('iframe');
  if (q && q.dataset.src !== src) { dropFrame(q); q = null; }
  if (src && !q) {
    q = document.createElement('iframe');
    q.dataset.src = src;
    q.title = chrome ? 'Chrome virtual' : 'YouTube';
    q.setAttribute('allow', chrome ? 'autoplay; fullscreen; clipboard-read; clipboard-write' : 'autoplay; encrypted-media; fullscreen; picture-in-picture');
    if (ytFs()) q.setAttribute('allowfullscreen', '');
    if (!chrome) {
      // O quadro fechado; o título, o logo e o Assistir no YouTube do player não abrem aba nem trocam a página, e a Tela cheia continua
      q.setAttribute('sandbox', 'allow-scripts allow-same-origin allow-presentation');
      // sem o Referer, o player do YouTube recusa (erro 153); a página daqui manda só a origem (Referrer-Policy same-origin)
      q.setAttribute('referrerpolicy', 'strict-origin-when-cross-origin');
    } else q.addEventListener('load', () => { nvOuvir(q); try { q.focus(); } catch { /* fechou */ } });
    q.src = src;
    tela.prepend(q);
    if (chrome) nvTela(q); else listen(q);
  }
  tela.hidden = !src;
  const erro = !chrome && YT.video && YT.erro ? YT.erro : 0, ce = tela.querySelector('.yt-erro');
  ce.hidden = !erro;
  // Sem o Assistir no YouTube, que saía da Tela cheia; com o Chrome virtual ligado, assistir nele
  desenhar(erro ? html`<p>${YT_ERRO[erro] || 'Este vídeo não toca fora do YouTube.'}</p><div class="yt-erro-acoes">${ytNv() ? html`<button type="button" class="btn pri" data-a="yt-modo" data-v="chrome">${ic('chrome', 'ic-s')}Assistir no Chrome virtual</button>` : ''}<button type="button" class="btn${ytNv() ? ' out' : ' pri'}" data-a="yt-outro">${ic('busca', 'ic-s')}Outro vídeo</button></div>` : '', ce);
  const choice = el.querySelector('.yt-escolha');
  choice.hidden = !!src;
  desenhar(src ? nothing : ytEscolha(), choice);
}
/* o que o tocador conta do quadro aberto agora */
let player = null;
const titles = new Map();  // o id → o título que a busca, os Recentes ou o servidor já disseram
function dropFrame(frame) {
  if (player) { try { player.destroy(); } catch { /* o quadro já saiu */ } }
  player = null;
  frame.remove();
}
async function listen(frame) {
  const isHere = () => frame.isConnected && !!YT.video;
  const attached = await attachPlayer(frame, { onVideo: now => { if (isHere()) onVideo(now); }, onError: code => { if (isHere()) onError(code); } });
  if (!attached || !isHere()) return;
  player = attached;
  ytDesenhar();
}
function onVideo({ id, index, total, playing }) {
  const before = [YT.agora, YT.pos && YT.pos.i];
  if (total && index >= 0) YT.pos = { i: index, n: total };
  if (playing) YT.pulos = 0;
  if (id && id !== YT.playing) { YT.playing = id; showTitle(id); }
  if (before[0] !== YT.agora || before[1] !== (YT.pos && YT.pos.i)) ytDesenhar();
}
async function showTitle(id) {
  if (id === YT.video.id) { YT.agora = ''; return; }
  if (!titles.has(id)) {
    try { titles.set(id, (await pedir('youtube/titulo?id=' + encodeURIComponent(id))).titulo); } catch { /* fica o nome comum */ }
  }
  if (!YT.video || YT.playing !== id) return;
  YT.agora = titles.get(id) || 'Vídeo do YouTube';
  ytDesenhar();
}
function onError(code) {
  // Na fila, o vídeo que não toca aqui dá a vez ao seguinte
  if (ytTemProxima() && YT.pulos < 10) { YT.pulos++; playNext(); return; }
  YT.erro = Number(code) || 150;
  ytDesenhar();
}
export function playNext() { if (player) player.nextVideo(); }
function ytTemProxima() {
  const v = YT.video;
  if (!v || YT.erro || !(v.lista || (v.fila && v.fila.length))) return false;
  return !(YT.pos && YT.pos.n && YT.pos.i >= YT.pos.n - 1);
}
export async function ytCarregar() {
  try { YT.dados = await pedir('youtube'); } catch (err) { YT.msg = err.message; }
  if (YT.aberto && ytChrome() && !YT.nv) nvAbrir();
  ytDesenhar();
}
export function ytAbrir() {
  if (!S.cheia || !ytPode(S.e)) return;
  closeSpotify(true);  // Um som de cada vez
  stopHere();
  if (!YT.aberto) {
    if (S.aberta && !fixa()) recolher();
    if (!S.aberta) esperarLugar();  // a folha do painel dá o lugar (a CronologIA abre o lugar com a conversa aberta)
    YT.aberto = true;
    YT.amplo = false;
  }
  ytEl();
  ytDesenhar();
  contarAoPainel();
  ytCarregar();
}
export function ytFechar() {
  if (YT.amplo) ytAmplo(false);
  Object.assign(YT, { aberto: false, video: null, erro: 0, nv: null, res: null, msg: '', saiba: '', agora: '', playing: '', pos: null });
  ytDesenhar();
  contarAoPainel();
}
export function ytAlternar() { if (YT.aberto) ytFechar(); else ytAbrir(); }
export async function ytTocar(corpo, fila) {
  YT.msg = '';
  try {
    const r = await api.post('youtube/abrir', corpo);
    YT.video = r.video;
    if (fila && fila.length && !r.video.lista) YT.video.fila = fila.filter(id => id !== r.video.id);
    Object.assign(YT, { agora: '', playing: '', pos: null, pulos: 0 });
    YT.erro = r.video.embutivel === false ? 150 : 0;
    if (YT.dados) YT.dados.recentes = r.recentes;
    if (YT.modo === 'chrome') { YT.modo = 'embutido'; guardar('correria-youtube-modo', 'embutido'); }
    YT.q = ''; YT.res = null;
  } catch (err) { YT.msg = err.message; }
  ytDesenhar();
}
export async function ytIr() {
  const t = YT.q.trim();
  if (!t) return;
  if (ytEhLink(t) || !(YT.dados && YT.dados.chave)) return ytTocar({ link: t });
  Object.assign(YT, { buscando: true, msg: '', res: null });
  ytDesenhar();
  try {
    YT.res = (await pedir('youtube/buscar?q=' + encodeURIComponent(t))).resultados || [];
    if (!YT.res.length) YT.msg = 'Nada com esse nome no YouTube.';
  } catch (err) { YT.msg = err.message; }
  YT.buscando = false;
  ytDesenhar();
}
export function ytAmplo(on, voltou) {
  if (!!YT.amplo === on || (on && !YT.aberto)) return;
  YT.amplo = on;
  if (on) history.pushState({ ...(history.state || {}), ytAmplo: 1 }, '');
  else if (!voltou && history.state && history.state.ytAmplo) history.back();
  ytDesenhar();
  if (on) ytVoltarMostra();
}
let ytVoltarT = null;
function ytVoltarMostra() {  // o Voltar discreto do Ampliar: aparece com o mouse e some sozinho
  const b = $('#yt .yt-voltar');
  if (!b || !YT.amplo) return;
  b.classList.add('mostra');
  clearTimeout(ytVoltarT);
  ytVoltarT = setTimeout(() => b.classList.remove('mostra'), 2500);
}
