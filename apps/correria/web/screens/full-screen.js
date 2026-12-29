/* A Tela cheia. */
import { api, pedir } from "../api/server.js";
import { $, guardada, guardar, ic } from "../components/icons.js";
import { nomeNovas, novasB } from "../components/news-badge.js";
import { pararFala } from "../components/voice.js";
import { abrirTela } from "../core/navigation.js";
import { aplicarLugar, contarAoPainel, esperarLugar, fixa, recolheMs, ytMedir } from "../core/panel-messages.js";
import { render } from "../core/render.js";
import { DESK, S } from "../core/state.js";
import { CAM } from "../shared/camera.js";
import { seguirTamanho } from "../shared/frame-size.js";
import { desenhar, html, live } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { cabPainel, responde } from "./add-menu.js";
import { quadroNaCheia } from "./board-editor.js";
import { LARGA, podeCheia } from "./chat.js";
import { hasRadio, watchRadio } from "./radio.js";
import { closeSpotify, collapseSpotify } from "./spotify-place.js";
import { espera, ytAbrir, ytCarregar, ytChrome, ytDesenhar, ytEl, ytFechar, ytPode } from "./youtube.js";

let timerRecolhe = null;
export function armarRecolher() {
  clearTimeout(timerRecolhe);
  if (!S.cheia || !S.aberta || fixa()) return;
  timerRecolhe = setTimeout(() => {
    if (!S.cheia || !S.aberta || fixa()) return;
    if (S.ch.enviando || S.ch.fala || CAM) return armarRecolher();  // no meio de algo: espera mais
    recolher();
  }, recolheMs());
}
export function abrirConversa() {
  collapseSpotify();
  const tinhaLugar = !!(S.cheia && YT.aberto);  // O YouTube já tem o lugar
  if (tinhaLugar && !ytFixo()) ytFechar();
  // A tela que ficou aberta no painel (o Mais, o Relatório, as Configurações) sai pelo abrirTela, que acerta o histórico
  if (S.tela) abrirTela('');
  S.aberta = true;
  if (!tinhaLugar) esperarLugar();
  document.body.classList.remove('recolhida');
  render();
  armarRecolher();
  setTimeout(() => { const t = $('#ch-txt'); if (t) t.focus(); }, 60);
}
export function recolher() {
  clearTimeout(timerRecolhe);
  pararFala();
  S.aberta = false;
  S.ch.menu = false;
  document.body.classList.add('recolhida');
  render();
}
export function trilho() {
  return html`<div class="trilho">
      <button class="tr-bt pri" data-a="conversa-abrir" data-novas-nome="Abrir a Conversa" aria-label=${live(nomeNovas('Abrir a Conversa'))} title="Abrir a Conversa">${ic('chat')}${novasB()}</button>
      <span class="tr-nome" aria-hidden="true">Conversa</span><span class="tr-esp"></span>
      <button class="tr-bt" data-a="cheia" aria-label="Sair da tela cheia" title="Sair da tela cheia">${ic('minimize')}</button></div>`;
}
/* O YouTube da Tela cheia, no lugar da Conversa (o que o painel da CronologIA diz: --lx, --ly, --lw, --lh), num #yt fora do #app para o
   player não recarregar a cada render.
   Embutido: o player normal (www.youtube.com/embed: vale a conta do Google do navegador da TV), pelo link colado, pela busca ou pelos
   Recentes; o vídeo que não deixa tocar fora do YouTube (erro 101 ou 150) mostra o Assistir no YouTube. Chrome virtual (com a opção
   ligada, só no amd64): o Chrome inteiro do neko, na tela chrome/ daqui.
   Abrir um fecha a Conversa e vice-versa, menos o fixado. A CronologIA que tem o botão no alto diz no pronto (youtube: true) e manda
   {painel: 'youtube'}; sem isso, o botão fica no alto da Conversa. */
export const YT = { aberto: false, amplo: false, video: null, erro: 0, q: '', res: null, buscando: false, msg: '', dados: null,
  nv: null, visto: null, botaoPainel: false, saiba: '', agora: '', playing: '', pos: null, pulos: 0, modo: guardada('correria-youtube-modo') === 'chrome' ? 'chrome' : 'embutido' };
export const ytFixo = () => guardada('correria-youtube-fixo') === '1';
/* A tela virtual do neko no formato do lugar dela. Ela sai deitada (1920 x 1080), e o lugar na Tela cheia é em pé: sobravam as faixas pretas */
let nvObs = null;
export function nvTela(q) {
  if (nvObs) nvObs.disconnect();
  nvObs = seguirTamanho(q, t => api.post('chrome/tela', t));
}
export async function nvAbrir() {
  if (YT.nv && YT.nv.fase !== 'erro') return;
  const nv = YT.nv = { fase: 'ligando', desde: Date.now() };
  const vale = () => YT.nv === nv && YT.aberto && ytChrome();
  ytDesenhar();
  try {
    // O CorrerIA liga o neko (a tela virtual, o som, o Chrome) e diz pronto quando a tela dele responde
    let r = await api.post('chrome/ligar');
    while (vale() && !r.pronto) {
      if (r.erro) throw new Error(r.erro);
      if (Date.now() - nv.desde > 150000) throw new Error('O Chrome virtual não respondeu.');
      await espera(1500);
      r = await pedir('chrome');
    }
    if (vale()) { YT.nv = { fase: 'pronto', tela: 'chrome/?embed=1' }; nvMexer(); }  // O embed tira a barra do neko e o painel do lado
  } catch (err) { if (vale()) YT.nv = { fase: 'erro', msg: err.message }; }
  ytDesenhar();
}
/* O mouse, o teclado e o toque, aqui e dentro do Chrome virtual, contam como uso; um vídeo tocando nele também (o api/chrome?tocando=1). Depois dos
   minutos do servidor sem nada, o YouTube fixado volta ao player e o solto recolhe; o servidor desliga na hora (api/chrome/parar) */
const NV_USO = ['pointerdown', 'pointermove', 'keydown', 'wheel', 'touchstart'];
let nvMexeu = Date.now();
function nvMexer() { nvMexeu = Date.now(); }
NV_USO.forEach(t => window.addEventListener(t, nvMexer, { capture: true, passive: true }));
export function nvOuvir(q) {
  try { NV_USO.forEach(t => q.contentWindow.addEventListener(t, nvMexer, { capture: true, passive: true })); } catch { /* fechou */ }
}
async function nvConferir() {
  const min = (S.e && S.e.chrome && S.e.chrome.minutos) || 20, vale = () => YT.aberto && ytChrome() && YT.nv && YT.nv.fase === 'pronto';
  if (!vale() || Date.now() - nvMexeu < min * 60000) return;
  let r;
  try { r = await pedir('chrome?tocando=1'); } catch { return; }
  if (r.tocando) return nvMexer();
  if (!vale()) return;
  YT.modo = 'embutido';
  guardar('correria-youtube-modo', 'embutido');
  YT.nv = null;
  api.post('chrome/parar').catch(() => {});
  if (ytFixo()) { ytMedir(); ytDesenhar(); } else ytFechar();
  toast(`Chrome virtual fechado depois de ${min} minutos sem uso.`);
}
setInterval(nvConferir, 30000);
// o youtube_tocar da IA (pelo Pedir algo, pela voz, pelo WhatsApp ou por um conector MCP): a Tela cheia pergunta a cada 3 s
let ytPede = null;
export function ytVigiar(on) {
  clearInterval(ytPede);
  ytPede = null;
  if (on) { ytPedido(); ytPede = setInterval(ytPedido, 3000); }
}
export async function ytPedido() {
  if (!S.cheia || !ytPode(S.e) || document.hidden) return;
  let r;
  try { r = await pedir('youtube/pedido'); } catch { return; }
  const novo = (YT.visto === null || r.n !== YT.visto) && !!(r.video || r.abrir);
  YT.visto = r.n;
  if (!novo || !S.cheia) return;
  if (r.video) Object.assign(YT, { video: r.video, erro: r.video.embutivel === false ? 150 : 0, res: null, msg: '', agora: '', pos: null, pulos: 0 });  // o título e a fila são os do vídeo novo
  if (r.video && YT.modo === 'chrome') YT.modo = 'embutido';
  if (!YT.aberto) ytAbrir(); else { ytDesenhar(); ytCarregar(); }
}

// usar a Conversa (tocar, escrever, rolar) conta o tempo de novo
['pointerdown', 'keydown', 'input', 'wheel', 'touchstart'].forEach(t => document.addEventListener(t, ev => { if (S.cheia && S.aberta && ev.target && ev.target.closest && ev.target.closest('#app')) armarRecolher(); }, { passive: true }));
window.addEventListener('scroll', () => { if (S.cheia && S.aberta) armarRecolher(); }, { passive: true });
export let fsDoc = null, fsLigada = false, voltouNaCheia = 0;
export function setVoltouNaCheia(v) { return (voltouNaCheia = v); }
/* O vídeo em tela toda (o botão do próprio player) fica por cima da Tela cheia, e o Esc do navegador tira as duas. ytTodaEm: -1 com o
   player em tela toda; ao sair, a hora. Uma saída logo depois é a do vídeo, e a Tela cheia volta: na hora ou no próximo toque (o Esc não
   vale como toque para o navegador) */
let ytTodaEm = 0;
document.addEventListener('fullscreenchange', () => {
  const f = document.fullscreenElement, y = $('#yt');
  if (f && y && y.contains(f)) ytTodaEm = -1;
  else if (ytTodaEm === -1) ytTodaEm = Date.now();
});
const ytSaiuDaTelaToda = () => ytTodaEm === -1 || (ytTodaEm > 0 && Date.now() - ytTodaEm < 1500);
function aoTelaCheiaDoNavegador() {  // saiu da tela cheia do navegador (o Esc dele): sai daqui também
  if (fsDoc && fsDoc.fullscreenElement) { fsLigada = true; return; }
  if (!fsLigada) return;
  fsLigada = false;
  if (!S.cheia) return;
  if (ytSaiuDaTelaToda()) { ytTodaEm = 0; monitorTodo(true, true); return; }
  // O navegador que sai do monitor todo no Voltar (o botão do mouse) não tira a Tela cheia: o monitor todo volta
  if (Date.now() - voltouNaCheia < 1500) { monitorTodo(true, true); return; }
  cheia(false);
}
// o quadro do Home Assistant (a mesma origem) ocupa o monitor todo, quando o navegador deixa
function monitorTodo(on, deNovo) {
  let el = document.documentElement;
  try { if (window.frameElement) el = window.frameElement; } catch { /* outra origem: só esta página */ }
  const doc = el.ownerDocument;
  if (fsDoc !== doc) {
    if (fsDoc) fsDoc.removeEventListener('fullscreenchange', aoTelaCheiaDoNavegador);
    fsDoc = doc;
    doc.addEventListener('fullscreenchange', aoTelaCheiaDoNavegador);
  }
  try {
    if (on && !doc.fullscreenElement && el.requestFullscreen) {
      el.requestFullscreen().catch(() => {
        if (!deNovo) return;  // a volta depois do vídeo sem um toque: no próximo toque nesta página
        const deVolta = () => { if (S.cheia && !doc.fullscreenElement) monitorTodo(true); };
        document.addEventListener('pointerdown', deVolta, { once: true, capture: true });
      });
    }
    if (!on && doc.fullscreenElement && doc.exitFullscreen) doc.exitFullscreen().catch(() => {});
  } catch { /* o navegador não deixa: o painel e a conversa, sem o monitor todo */ }
}
// O painel que não abriu (o vigiarPainel): a frase e o Sair no meio da tela
export function semPainel(on) {
  let el = $('#sem-painel');
  if (!on || el) { if (!on && el) el.remove(); return; }
  el = document.createElement('div');
  el.id = 'sem-painel';
  el.setAttribute('role', 'status');
  desenhar(html`<p class="vazio">O CronologIA não respondeu agora. Tentando de novo…</p><button type="button" class="btn out" data-a="cheia">${ic('minimize', 'ic-s')}Sair da tela cheia</button>`, el);
  document.body.appendChild(el);
}
// O painel com os botões no alto diz «pronto» quando abre. O que carregou e não disse está fechado: a frase, e a pergunta a cada 5 s; de
// volta, o quadro abre de novo (cada vez com mais espera), sem pôr uma entrada no histórico, para o Sair voltar só uma. O que está
// carregando não recomeça
function vigiarPainel(q) {
  let parou = false, voltas = 0, relogio = 0;
  const daqui = ms => { clearTimeout(relogio); relogio = setTimeout(olhar, ms); };
  const acabou = () => q !== $('#painel') || !!q.dataset.pronto;
  const olhar = async () => {
    if (acabou()) return;
    const url = S.e.painel, ok = !!url && await responde(url);
    if (acabou()) return;
    semPainel(!ok);
    if (!ok) { parou = true; voltas = 0; }
    else if (parou) { parou = false; voltas++; q.contentWindow.location.replace(url); }
    daqui(ok ? 15000 : 5000);
  };
  q.addEventListener('load', () => { parou = true; daqui(Math.min(60000, 1500 * 4 ** voltas)); });
  daqui(10000);
}
export function cheia(on, voltou) {
  if (!!S.cheia === on || (on && !podeCheia(S.e))) return;
  S.cheia = on;
  S.aberta = on && fixa();
  // O YouTube fixado abre junto (sem vídeo); saindo, ele fecha (e o Ampliar sai do histórico junto)
  const amplo = YT.amplo;
  Object.assign(YT, { aberto: on && ytFixo() && ytPode(S.e), amplo: false, video: null, erro: 0, nv: null, res: null, msg: '' });
  clearTimeout(timerRecolhe);
  document.body.classList.toggle('cheia', on);
  document.body.classList.toggle('recolhida', on && !S.aberta);
  document.body.classList.toggle('cab-painel', cabPainel());
  if (on && (S.aberta || YT.aberto)) esperarLugar();
  if (!on) { closeSpotify(); aplicarLugar(null); document.body.classList.remove('espera-lugar'); }
  if (on && YT.aberto) { ytEl(); ytCarregar(); }
  else if (!on && $('#yt')) $('#yt').remove();
  ytVigiar(on && ytPode(S.e));
  watchRadio(on && hasRadio(S.e));
  ytDesenhar();
  quadroNaCheia(on);  // O Quadro de sensores do painel
  let quadro = $('#painel');
  if (on && !quadro) {
    quadro = document.createElement('iframe');
    quadro.id = 'painel';
    quadro.title = 'Painel do CronologIA';
    quadro.src = S.e.painel;
    quadro.addEventListener('load', contarAoPainel);
    document.body.insertBefore(quadro, $('#app'));
    if (cabPainel()) vigiarPainel(quadro);
  } else if (!on && quadro) { quadro.remove(); semPainel(false); }
  if (on) history.pushState({ ...(history.state || {}), cheia: 1 }, '');
  else if (!voltou && history.state && history.state.cheia) history.go(amplo && history.state.ytAmplo ? -2 : -1);
  monitorTodo(on);
  render();
}
if (LARGA) {
  try { LARGA.addEventListener('change', () => { if (!LARGA.matches && S.cheia) cheia(false); else render(); }); } catch { /* antigo */ }
}
if (DESK) {
  try { DESK.addEventListener('change', () => render()); } catch { /* antigo */ }
}

// o botão redondo da conversa: com a caixa vazia, o microfone (Falar); ouvindo, o Pronto; com texto ou arquivo, o Enviar: com um anexo e a caixa
// vazia, o Falar fica ao lado do Enviar; o que falou vai com os anexos (o enviarConversa leva os dois)
export function botaoFalar2(e) {
  const c = S.ch;
  return !c.fala && (e.fala_tela || {}).pronta && c.anexos.length && !c.texto.trim()
    ? html`<button class="ch-bt ch-falar2" data-a="ch-falar" aria-label="Falar: a legenda do anexo" title="Falar" ?disabled=${c.enviando}>${ic('mic')}<span class="ch-bt-n">Falar</span></button>` : '';
}
// Sem nenhum app ligado nem a casa do Home Assistant, ninguém responde: a caixa, o Falar e o Enviar ficam apagados
export const semQuemResponda = e => !e.apps.length && !(e.casa && e.casa.ligado && e.casa.disponivel);
const canSpeak = e => !S.ch.fala && (e.fala_tela || {}).pronta && !S.ch.texto.trim() && !S.ch.anexos.length;
// a ação do botão redondo, para saber, a cada letra, se ele muda
export const mainAction = e => (canSpeak(e) || S.ch.fala === 'ouvindo' || S.ch.fala === 'abrindo' ? 'ch-falar' : 'ch-enviar');
export function botaoPri(e) {
  const c = S.ch, f = c.fala, mudo = semQuemResponda(e);
  if (f === 'ouvindo' || f === 'abrindo')
    return html`<button id="ch-pri" class="ch-bt pri gravando" data-a="ch-falar" aria-label="Pronto: enviar o que falei" title="Pronto: enviar o que falei" ?disabled=${f === 'abrindo'}>${ic('check')}<span class="ch-bt-n">Pronto</span></button>`;
  if (canSpeak(e))
    return html`<button id="ch-pri" class="ch-bt pri" data-a="ch-falar" aria-label="Falar" title="Falar" ?disabled=${c.enviando || mudo}>${ic('mic')}<span class="ch-bt-n">Falar</span></button>`;
  return html`<button id="ch-pri" class="ch-bt pri" data-a="ch-enviar" aria-label="Enviar" ?disabled=${c.enviando || f || mudo}>${ic('send')}<span class="ch-bt-n">Enviar</span></button>`;
}
