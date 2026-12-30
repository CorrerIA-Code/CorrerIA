/* A Tela cheia. */
import { api, askFor } from "../api/server.js";
import { $, stored, stash, ic } from "../components/icons.js";
import { newOnesName, newB } from "../components/news-badge.js";
import { stopSpeech } from "../components/voice.js";
import { openScreen } from "../core/navigation.js";
import { applyPlace, reportToPanel, waitForPlace, pinned, collapseMs, ytMeasure } from "../core/panel-messages.js";
import { render } from "../core/render.js";
import { DESK, S } from "../core/state.js";
import { CAM } from "../shared/camera.js";
import { followSize } from "../shared/frame-size.js";
import { draw, html, live } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { panelHdr, answers } from "./add-menu.js";
import { boardInFullScreen } from "./board-editor.js";
import { WIDE, canFullScreen } from "./chat.js";
import { hasRadio, watchRadio } from "./radio.js";
import { iaOn } from "./rounds-ask.js";
import { closeSpotify, collapseSpotify } from "./spotify-place.js";
import { waits, ytOpen, ytLoad, ytChrome, ytDraw, ytEl, ytClose, ytCan } from "./youtube.js";

let collapseTimer = null;
export function armCollapse() {
  clearTimeout(collapseTimer);
  if (!S.cheia || !S.aberta || pinned()) return;
  collapseTimer = setTimeout(() => {
    if (!S.cheia || !S.aberta || pinned()) return;
    if (S.ch.enviando || S.ch.fala || CAM) return armCollapse();  // no meio de algo: espera mais
    collectBack();
  }, collapseMs());
}
/** Abre a coluna ao lado do painel: na Conversa ou noutra tela, como a Rádio. */
export function openConversation(screen = '') {
  collapseSpotify();
  const hadPlace = !!(S.cheia && YT.aberto);  // O YouTube já tem o lugar
  if (hadPlace && !ytPinned()) ytClose();
  // A tela que ficou aberta no painel (o Mais, o Relatório, as Configurações) sai pelo openScreen, que acerta o histórico
  if (S.tela) openScreen('');
  S.aberta = true;
  if (!hadPlace) waitForPlace();
  document.body.classList.remove('collapsed');
  if (screen) openScreen(screen); else render();
  armCollapse();
  setTimeout(() => { const t = $('#ch-txt'); if (t) t.focus(); }, 60);
}
export function collectBack() {
  clearTimeout(collapseTimer);
  stopSpeech();
  S.aberta = false;
  S.ch.menu = false;
  document.body.classList.add('collapsed');
  render();
}
export function rail() {
  return html`<div class="rail">
      ${iaOn(S.e) ? html`<button class="rail-bt pri" data-a="conversa-abrir" data-novas-nome="Abrir a Conversa" aria-label=${live(newOnesName('Abrir a Conversa'))} title="Abrir a Conversa">${ic('chat')}${newB()}</button>
      <span class="rail-name" aria-hidden="true">Conversa</span>` : ''}<span class="rail-spacer"></span>
      <button class="rail-bt" data-a="cheia" aria-label="Sair da tela cheia" title="Sair da tela cheia">${ic('minimize')}</button></div>`;
}
/* O YouTube da Tela cheia, no lugar da Conversa (o que o painel da CronologIA diz: --lx, --ly, --lw, --lh), num #yt fora do #app para o
   player não recarregar a cada render.
   Embutido: o player normal (www.youtube.com/embed: vale a conta do Google do navegador da TV), pelo link colado, pela busca ou pelos
   Recentes; o vídeo que não deixa tocar fora do YouTube (erro 101 ou 150) mostra o Assistir no YouTube. Chrome virtual (com a opção
   ligada, só no amd64): o Chrome inteiro do neko, na tela chrome/ daqui.
   Abrir um fecha a Conversa e vice-versa, menos o fixado. A CronologIA que tem o botão no alto diz no pronto (youtube: true) e manda
   {painel: 'youtube'}; sem isso, o botão fica no alto da Conversa. */
export const YT = { aberto: false, amplo: false, video: null, erro: 0, q: '', res: null, buscando: false, msg: '', dados: null,
  nv: null, visto: null, botaoPainel: false, saiba: '', agora: '', playing: '', pos: null, pulos: 0, modo: stored('correria-youtube-modo') === 'chrome' ? 'chrome' : 'embutido' };
export const ytPinned = () => stored('correria-youtube-fixo') === '1';
/* A tela virtual do neko no formato do lugar dela. Ela sai deitada (1920 x 1080), e o lugar na Tela cheia é em pé: sobravam as faixas pretas */
let fsObs = null;
export function fsScreen(q) {
  if (fsObs) fsObs.disconnect();
  fsObs = followSize(q, t => api.post('chrome/tela', t));
}
export async function fsOpen() {
  if (YT.nv && YT.nv.fase !== 'erro') return;
  const nv = YT.nv = { fase: 'ligando', desde: Date.now() };
  const isValid = () => YT.nv === nv && YT.aberto && ytChrome();
  ytDraw();
  try {
    // O CorrerIA liga o neko (a tela virtual, o som, o Chrome) e diz pronto quando a tela dele responde
    let r = await api.post('chrome/ligar');
    while (isValid() && !r.pronto) {
      if (r.erro) throw new Error(r.erro);
      if (Date.now() - nv.desde > 150000) throw new Error('O Chrome virtual não respondeu.');
      await waits(1500);
      r = await askFor('chrome');
    }
    if (isValid()) { YT.nv = { fase: 'pronto', tela: 'chrome/?embed=1' }; fsTouch(); }  // O embed tira a barra do neko e o painel do lado
  } catch (err) { if (isValid()) YT.nv = { fase: 'erro', msg: err.message }; }
  ytDraw();
}
/* O mouse, o teclado e o toque, aqui e dentro do Chrome virtual, contam como uso; um vídeo tocando nele também (o api/chrome?tocando=1). Depois dos
   minutos do servidor sem nada, o YouTube fixado volta ao player e o solto recolhe; o servidor desliga na hora (api/chrome/parar) */
const FS_USAGE = ['pointerdown', 'pointermove', 'keydown', 'wheel', 'touchstart'];
let fsTouched = Date.now();
function fsTouch() { fsTouched = Date.now(); }
FS_USAGE.forEach(t => window.addEventListener(t, fsTouch, { capture: true, passive: true }));
export function fsListen(q) {
  try { FS_USAGE.forEach(t => q.contentWindow.addEventListener(t, fsTouch, { capture: true, passive: true })); } catch { /* fechou */ }
}
async function fsCheck() {
  const C = (S.e && S.e.chrome) || {}, min = Number.isInteger(C.minutos) ? C.minutos : 20, isValid = () => YT.aberto && ytChrome() && YT.nv && YT.nv.fase === 'pronto';
  if (!min || !isValid() || Date.now() - fsTouched < min * 60000) return;
  let r;
  try { r = await askFor('chrome?tocando=1'); } catch { return; }
  if (r.tocando) return fsTouch();
  if (!isValid()) return;
  YT.modo = 'embutido';
  stash('correria-youtube-modo', 'embutido');
  YT.nv = null;
  api.post('chrome/parar').catch(() => {});
  if (ytPinned()) { ytMeasure(); ytDraw(); } else ytClose();
  toast(`Chrome virtual fechado depois de ${min} minutos sem uso.`);
}
setInterval(fsCheck, 30000);
// o youtube_tocar da IA (pelo Pedir algo, pela voz, pelo WhatsApp ou por um conector MCP): a Tela cheia pergunta a cada 3 s
let ytAsk = null;
export function ytWatch(on) {
  clearInterval(ytAsk);
  ytAsk = null;
  if (on) { ytRequest(); ytAsk = setInterval(ytRequest, 3000); }
}
export async function ytRequest() {
  if (!S.cheia || !ytCan(S.e) || document.hidden) return;
  let r;
  try { r = await askFor('youtube/pedido'); } catch { return; }
  const newItem = (YT.visto === null || r.n !== YT.visto) && !!(r.video || r.abrir);
  YT.visto = r.n;
  if (!newItem || !S.cheia) return;
  if (r.video) Object.assign(YT, { video: r.video, erro: r.video.embutivel === false ? 150 : 0, res: null, msg: '', agora: '', pos: null, pulos: 0 });  // o título e a fila são os do vídeo novo
  if (r.video && YT.modo === 'chrome') YT.modo = 'embutido';
  if (!YT.aberto) ytOpen(); else { ytDraw(); ytLoad(); }
}

// usar a Conversa (tocar, escrever, rolar) conta o tempo de novo
['pointerdown', 'keydown', 'input', 'wheel', 'touchstart'].forEach(t => document.addEventListener(t, ev => { if (S.cheia && S.aberta && ev.target && ev.target.closest && ev.target.closest('#app')) armCollapse(); }, { passive: true }));
window.addEventListener('scroll', () => { if (S.cheia && S.aberta) armCollapse(); }, { passive: true });
export let fsDoc = null, fsEnabled = false, backInFull = 0;
export function setBackInFull(v) { return (backInFull = v); }
/* O vídeo em tela toda (o botão do próprio player) fica por cima da Tela cheia, e o Esc do navegador tira as duas. ytTodaEm: -1 com o
   player em tela toda; ao sair, a hora. Uma saída logo depois é a do vídeo, e a Tela cheia volta: na hora ou no próximo toque (o Esc não
   vale como toque para o navegador) */
let ytAllAt = 0;
document.addEventListener('fullscreenchange', () => {
  const f = document.fullscreenElement, y = $('#yt');
  if (f && y && y.contains(f)) ytAllAt = -1;
  else if (ytAllAt === -1) ytAllAt = Date.now();
});
const ytLeftFullScreen = () => ytAllAt === -1 || (ytAllAt > 0 && Date.now() - ytAllAt < 1500);
function onBrowserFullScreen() {  // saiu da tela cheia do navegador (o Esc dele): sai daqui também
  if (fsDoc && fsDoc.fullscreenElement) { fsEnabled = true; return; }
  if (!fsEnabled) return;
  fsEnabled = false;
  if (!S.cheia) return;
  if (ytLeftFullScreen()) { ytAllAt = 0; monitorTodo(true, true); return; }
  // O navegador que sai do monitor todo no Voltar (o botão do mouse) não tira a Tela cheia: o monitor todo volta
  if (Date.now() - backInFull < 1500) { monitorTodo(true, true); return; }
  fullScreen(false);
}
// o quadro do Home Assistant (a mesma origem) ocupa o monitor todo, quando o navegador deixa
function monitorTodo(on, again) {
  let el = document.documentElement;
  try { if (window.frameElement) el = window.frameElement; } catch { /* outra origem: só esta página */ }
  const doc = el.ownerDocument;
  if (fsDoc !== doc) {
    if (fsDoc) fsDoc.removeEventListener('fullscreenchange', onBrowserFullScreen);
    fsDoc = doc;
    doc.addEventListener('fullscreenchange', onBrowserFullScreen);
  }
  try {
    if (on && !doc.fullscreenElement && el.requestFullscreen) {
      el.requestFullscreen().catch(() => {
        if (!again) return;  // a volta depois do vídeo sem um toque: no próximo toque nesta página
        const backAgain = () => { if (S.cheia && !doc.fullscreenElement) monitorTodo(true); };
        document.addEventListener('pointerdown', backAgain, { once: true, capture: true });
      });
    }
    if (!on && doc.fullscreenElement && doc.exitFullscreen) doc.exitFullscreen().catch(() => {});
  } catch { /* o navegador não deixa: o painel e a conversa, sem o monitor todo */ }
}
// O painel que não abriu (o watchPanel): a frase e o Sair no meio da tela
export function noPanel(on) {
  let el = $('#no-panel');
  if (!on || el) { if (!on && el) el.remove(); return; }
  el = document.createElement('div');
  el.id = 'no-panel';
  el.setAttribute('role', 'status');
  draw(html`<p class="empty-text">O CronologIA não respondeu agora. Tentando de novo…</p><button type="button" class="btn out" data-a="cheia">${ic('minimize', 'ic-s')}Sair da tela cheia</button>`, el);
  document.body.appendChild(el);
}
// O painel com os botões no alto diz «pronto» quando abre. O que carregou e não disse está fechado: a frase, e a pergunta a cada 5 s; de
// volta, o quadro abre de novo (cada vez com mais espera), sem pôr uma entrada no histórico, para o Sair voltar só uma. O que está
// carregando não recomeça
function watchPanel(q) {
  let hasStopped = false, laps = 0, clock = 0;
  const fromHere = ms => { clearTimeout(clock); clock = setTimeout(lookAt, ms); };
  const ranOut = () => q !== $('#wall-panel') || !!q.dataset.pronto;
  const lookAt = async () => {
    if (ranOut()) return;
    const url = S.e.painel, ok = !!url && await answers(url);
    if (ranOut()) return;
    noPanel(!ok);
    if (!ok) { hasStopped = true; laps = 0; }
    else if (hasStopped) { hasStopped = false; laps++; q.contentWindow.location.replace(url); }
    fromHere(ok ? 15000 : 5000);
  };
  q.addEventListener('load', () => { hasStopped = true; fromHere(Math.min(60000, 1500 * 4 ** laps)); });
  fromHere(10000);
}
export function fullScreen(on, cameBack) {
  if (!!S.cheia === on || (on && !canFullScreen(S.e))) return;
  S.cheia = on;
  S.aberta = on && pinned();
  // O YouTube fixado abre junto (sem vídeo); saindo, ele fecha (e o Ampliar sai do histórico junto)
  const wide = YT.amplo;
  Object.assign(YT, { aberto: on && ytPinned() && ytCan(S.e), amplo: false, video: null, erro: 0, nv: null, res: null, msg: '' });
  clearTimeout(collapseTimer);
  document.body.classList.toggle('full-screen', on);
  document.body.classList.toggle('collapsed', on && !S.aberta);
  document.body.classList.toggle('header-panel', panelHdr());
  if (on && (S.aberta || YT.aberto)) waitForPlace();
  if (!on) { closeSpotify(); applyPlace(null); document.body.classList.remove('waiting-place'); }
  if (on && YT.aberto) { ytEl(); ytLoad(); }
  else if (!on && $('#yt')) $('#yt').remove();
  ytWatch(on && ytCan(S.e));
  watchRadio(on && hasRadio(S.e));
  ytDraw();
  boardInFullScreen(on);  // O Quadro de sensores do painel
  let board = $('#wall-panel');
  if (on && !board) {
    board = document.createElement('iframe');
    board.id = 'wall-panel';
    board.title = 'Painel do CronologIA';
    board.src = S.e.painel;
    board.addEventListener('load', reportToPanel);
    document.body.insertBefore(board, $('#app'));
    if (panelHdr()) watchPanel(board);
  } else if (!on && board) { board.remove(); noPanel(false); }
  if (on) history.pushState({ ...(history.state || {}), cheia: 1 }, '');
  else if (!cameBack && history.state && history.state.cheia) history.go(wide && history.state.ytAmplo ? -2 : -1);
  monitorTodo(on);
  render();
}
if (WIDE) {
  try { WIDE.addEventListener('change', () => { if (!WIDE.matches && S.cheia) fullScreen(false); else render(); }); } catch { /* antigo */ }
}
if (DESK) {
  try { DESK.addEventListener('change', () => render()); } catch { /* antigo */ }
}

// o botão redondo da conversa: com a caixa vazia, o microfone (Falar); ouvindo, o Pronto; com texto ou arquivo, o Enviar: com um anexo e a caixa
// vazia, o Falar fica ao lado do Enviar; o que falou vai com os anexos (o sendConversation leva os dois)
export function speakButton2(e) {
  const c = S.ch;
  return !c.fala && (e.fala_tela || {}).pronta && c.anexos.length && !c.texto.trim()
    ? html`<button class="ch-bt ch-speak-2" data-a="ch-falar" aria-label="Falar: a legenda do anexo" title="Falar" ?disabled=${c.enviando}>${ic('mic')}<span class="ch-bt-n">Falar</span></button>` : '';
}
// Sem nenhum app ligado nem a casa do Home Assistant, ninguém responde: a caixa, o Falar e o Enviar ficam apagados
export const noAnswerer = e => !e.apps.length && !(e.casa && e.casa.ligado && e.casa.disponivel);
const canSpeak = e => !S.ch.fala && (e.fala_tela || {}).pronta && !S.ch.texto.trim() && !S.ch.anexos.length;
// a ação do botão redondo, para saber, a cada letra, se ele muda
export const mainAction = e => (canSpeak(e) || S.ch.fala === 'ouvindo' || S.ch.fala === 'abrindo' ? 'ch-falar' : 'ch-enviar');
export function priButton(e) {
  const c = S.ch, f = c.fala, isMuted = noAnswerer(e);
  if (f === 'ouvindo' || f === 'abrindo')
    return html`<button id="ch-pri" class="ch-bt pri recording-now" data-a="ch-falar" aria-label="Pronto: enviar o que falei" title="Pronto: enviar o que falei" ?disabled=${f === 'abrindo'}>${ic('check')}<span class="ch-bt-n">Pronto</span></button>`;
  if (canSpeak(e))
    return html`<button id="ch-pri" class="ch-bt pri" data-a="ch-falar" aria-label="Falar" title="Falar" ?disabled=${c.enviando || isMuted}>${ic('mic')}<span class="ch-bt-n">Falar</span></button>`;
  return html`<button id="ch-pri" class="ch-bt pri" data-a="ch-enviar" aria-label="Enviar" ?disabled=${c.enviando || f || isMuted}>${ic('send')}<span class="ch-bt-n">Enviar</span></button>`;
}
