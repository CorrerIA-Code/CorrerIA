/* As mensagens entre o app e o painel do outro app. */
import { chSend } from "../api/chat.js";
import { action } from "../api/server.js";
import { $, stored } from "../components/icons.js";
import { read, howManyNew } from "../components/news-badge.js";
import { adApps, adCan, addFromPanel, panelHdr, renderNew, canAdd } from "../screens/add-menu.js";
import { QD, sendBoard, passBoard, requestBoard } from "../screens/board-editor.js";
import { YT, openConversation, armCollapse, fullScreen, collectBack, noPanel, ytRequest } from "../screens/full-screen.js";
import { timeOf } from "../screens/settings-messages.js";
import { RADIO_PANEL, hasRadio, isRadioOpen, toggleRadio } from "../screens/radio.js";
import { iaOn } from "../screens/rounds-ask.js";
import { SPOTIFY_PANEL, isSpotifyOpen, spotifyForPanel, toggleSpotify } from "../screens/spotify-place.js";
import { ytToggle, ytNv, ytCan } from "../screens/youtube.js";
import { showConversation } from "../screens/chat-pages.js";
import { goInHA } from "../shared/go-to-panel.js";
import { toast } from "../shared/toast.js";
import { openScreen } from "./navigation.js";
import { render } from "./render.js";
import { S, countNew } from "./state.js";

let waitPlace = null;
// O que o painel sabe da visita (sem a opção, nada: ele não põe o botão)
export let saidVisit;
export const panelVisit = () => S.e && S.e.visita && S.e.visita.ligada ? !!S.e.visita.agora : undefined;
export function reportToPanel() {
  const q = $('#wall-panel');
  if (!panelHdr() || !q || !q.contentWindow) return;
  // O que vai para o painel da CronologIA. pedir: a linha de pedido rápido no alto (só com a IA ligada); conversar: o botão Conversar (sem a IA, sai); recolher_ms: o Recolher daqui, que
  // as Anotações usam; adicionar: algum app da família ligado aqui; fixa: a Conversa fixada, e as Anotações abrem embaixo dela, sem
  // fechá-la; youtube e youtube_aberto. A CronologIA que desenha o botão do YouTube diz no pronto (youtube: true); para a outra, o YouTube
  // aberto conta como a Conversa aberta e fixada
  const ytA = !!(S.cheia && YT.aberto), likeConversation = (ytA && !YT.botaoPainel) || (isSpotifyOpen() && !SPOTIFY_PANEL.button), visit = panelVisit();
  saidVisit = visit;
  try { q.contentWindow.postMessage({ conversa: { aberta: (!!S.aberta && !(isRadioOpen() && RADIO_PANEL.button)) || likeConversation, radio: hasRadio(S.e), radio_aberto: isRadioOpen(), novidade: howManyNew() > 0, novas: howManyNew(), conversar: iaOn(S.e), pedir: iaOn(S.e) && S.e.apps.length > 0, recolher_ms: collapsesInPanel(), adicionar: canAdd(S.e), fixa: pinned() || likeConversation, youtube: ytCan(S.e), youtube_aberto: ytA, ...spotifyForPanel(), ...(visit === undefined ? {} : { visita: visit }) } }, location.origin); } catch { /* fechou */ }
}
/* O painel manda {painel: "pedir", texto}; vai para a Conversa de sempre, sem abrir, e a resposta volta ao painel ({pedido: {enviando, resposta,
   confirmar, erro}}), com o Sim e o Não quando a IA espera a confirmação. */
function countRequest(p) {
  const q = $('#wall-panel');
  if (!q || !q.contentWindow) return;
  try { q.contentWindow.postMessage({ pedido: p }, location.origin); } catch { /* fechou */ }
}
/* A chave de acesso de uma nota; desde julho de 2026, com letras nas 12 primeiras posições do CNPJ. No dígito, cada letra vale o código dela menos 48 */
const NFCE_KEY = /\d{6}[0-9A-Z]{12}\d{26}/;
function validNfceKey(ch) {
  if (ch.length !== 44 || !NFCE_KEY.test(ch)) return false;
  const uf = Number(ch.slice(0, 2)), month = Number(ch.slice(4, 6)), mod = ch.slice(20, 22);
  if (uf < 11 || uf > 53 || month < 1 || month > 12 || (mod !== '55' && mod !== '65')) return false;
  let total = 0, weight = 2;
  for (let i = 42; i >= 0; i--) {
    total += (ch.charCodeAt(i) - 48) * weight;
    weight = weight === 9 ? 2 : weight + 1;
  }
  const rest = total % 11;
  return (rest < 2 ? 0 : 11 - rest) === Number(ch[43]);
}
export function isNfceCoupon(text) {
  const t = String(text || '').trim();
  if (!t || /\n/.test(t)) return false;
  if (/^https?:\/\/\S+$/i.test(t)) {
    const m = t.toUpperCase().match(NFCE_KEY);
    if (m && validNfceKey(m[0])) return true;
    return /(?:sefaz|sef\.|fazenda|nfe|nfce|sat\.)/i.test(t) && /[?&](?:p|chNFe|chave)=/i.test(t);
  }
  return /^[\dA-Z\s.\-/]+$/i.test(t) && validNfceKey(t.replace(/[\s.\-/]/g, '').toUpperCase());
}
export function openNfceReceipt(text, fromConversation) {
  const a = adApps(S.e).find(x => x.app === 'inventario'), n = a && a.novos.find(x => x.tipo === 'cupom');
  if (a && n && adCan(a)) {
    countRequest(null);
    if (a.tela) {
      S.add = null;
      S.novo = { app: a.app, nome: a.nome, tipo: 'cupom', rotulo: n.nome, src: `${a.tela}/?novo=cupom&janela=1&nfce=${encodeURIComponent(text)}`, pronto: false, volta: null };
      renderNew();
      render();
      return true;
    }
    const href = `${a.painel}/novo/cupom`;
    if (!goInHA(href)) location.href = href;
    return true;
  }
  if (fromConversation) toast('Ligue o InventarIA para lançar notas fiscais.');
  else countRequest({ enviando: false, texto: text, erro: 'Ligue o InventarIA para lançar notas fiscais.' });
  return true;
}
async function requestFromPanel(text) {
  const c = S.ch;
  text = String(text || '').trim().slice(0, 2000);
  if (!text || !S.cheia || !S.e) return;
  if (isNfceCoupon(text)) { openNfceReceipt(text, false); return; }
  if (S.e.ia_on === false) return;
  if (c.enviando) { countRequest({ enviando: false, erro: 'Espere a resposta chegar.' }); return; }
  c.enviando = true;
  c.msgs = (c.msgs || []).concat([{ papel: 'eu', texto: text }]);
  const swap = c.troca;
  countRequest({ enviando: true, texto: text });
  render();
  let request;
  try {
    const r = await chSend('conversa', { texto: text });
    if (c.troca === swap) {
      showConversation(r);
      if (r.ronda) c.ronda = r.ronda.ativa || null;
    }
    c.lista = undefined;
    const m = (r.mensagens || []).findLast(x => x.papel === 'ia') || {};
    if (m.nova) { const sight = m.nova; delete m.nova; countNew(r); read(r.conversa, [sight]); }  // A resposta aparece no painel: já está lida
    request = { enviando: false, texto: text, resposta: String(m.texto || ''), confirmar: !!m.confirmar && c.troca === swap };
  } catch (err) {
    if (c.troca === swap) c.msgs = c.msgs.slice(0, -1);
    request = { enviando: false, texto: text, erro: err.message };
  }
  c.enviando = false;
  render();
  countRequest(request);
  ytRequest();  // «toca no YouTube…» abre na hora
}
export function applyPlace(l) {
  const st = document.body.style, q = $('#wall-panel'), r = q ? q.getBoundingClientRect() : { left: 0, top: 0 };
  if (l && l.w > 0 && l.h > 0) {
    st.setProperty('--lx', Math.round(r.left + l.x) + 'px'); st.setProperty('--ly', Math.round(r.top + l.y) + 'px');
    st.setProperty('--lw', Math.round(l.w) + 'px'); st.setProperty('--lh', Math.round(l.h) + 'px');
  } else ['--lx', '--ly', '--lw', '--lh'].forEach(k => st.removeProperty(k));
  if (l && l.w > 0) {
    clearTimeout(waitPlace);
    document.body.classList.remove('waiting-place');
  }
  ytMeasure();
}
// Na Tela cheia, a lista da Conversa muda de altura sozinha (o lugar do painel chega depois, o YouTube divide o quadro, a folha encolhe): quem
// estava no fim continua no fim, com a última linha à vista; quem subiu para ler, onde estava
let peekList = null;
export function holdEnd(l) {
  let topEdge = l.clientHeight, atEnd = true;
  l.scrollTop = l.scrollHeight;
  if (peekList) peekList.disconnect();
  l.onscroll = () => { if (l.clientHeight === topEdge) atEnd = l.scrollHeight - topEdge - l.scrollTop < 8; };  // um só: a lista é a mesma a cada desenho
  peekList = new ResizeObserver(() => { topEdge = l.clientHeight; if (atEnd) l.scrollTop = l.scrollHeight; });
  peekList.observe(l);
}
// Com a Conversa e o YouTube abertos, o YouTube fica em cima (o vídeo inteiro na largura) e a Conversa embaixo
export function ytMeasure() {
  const cs = getComputedStyle(document.body), lw = parseFloat(cs.getPropertyValue('--lw')) || 536, lh = parseFloat(cs.getPropertyValue('--lh')) || (innerHeight - 40);
  document.body.style.setProperty('--yh', Math.round(Math.min(lw * 9 / 16 + (ytNv() ? 128 : 66), lh * 0.62)) + 'px');
}
export function waitForPlace() {  // abrindo: a Conversa aparece já no lugar da folha (ou, sem resposta, à direita)
  if (!panelHdr()) return;
  document.body.classList.add('waiting-place');
  clearTimeout(waitPlace);
  waitPlace = setTimeout(() => document.body.classList.remove('waiting-place'), 700);
}
export function toggleConversation() {
  if (!S.cheia || !iaOn(S.e)) return;  // Sem a IA, o Conversar do painel de antes não abre nada
  if (S.aberta && S.tela) { openScreen(''); armCollapse(); return; }  // Aberta noutra tela, o Conversar mostra o chat
  if (S.aberta) collectBack(); else openConversation();
}
/* O botão Visita do alto do painel (a CronologIA desenha e tira os remédios e as contas dela). Os quadros de dinheiro, saúde e contas
   saem (o servidor já manda sem eles) e a Conversa recolhe. Vale para todas as telas da casa até a meia-noite ou outro toque. Esconde,
   não tranca. */
async function toggleVisit() {
  const v = S.e && S.e.visita;
  if (!v || !v.ligada) return;
  const goes = !v.agora;
  if (await action('config', { visita: goes }, goes ? 'Com visita: o dinheiro, os remédios e as contas voltam à meia-noite' : 'O painel mostra tudo de novo')) {
    if (goes && S.aberta) collectBack();
    reportToPanel(); requestBoard();
  }
}
window.addEventListener('message', ev => {
  const q = $('#wall-panel'), d = ev.data;
  if (!S.cheia || !q || ev.source !== q.contentWindow || ev.origin !== location.origin || !d || typeof d !== 'object') return;
  if (d.painel === 'conversa') toggleConversation();
  else if (d.painel === 'youtube') ytToggle();  // O botão do YouTube no alto do painel
  else if (d.painel === 'spotify') toggleSpotify();
  else if (d.painel === 'radio') toggleRadio();
  else if (d.painel === 'visita') toggleVisit();
  else if (d.painel === 'sair') fullScreen(false);
  else if (d.painel === 'adicionar') addFromPanel(d, q);
  else if (d.painel === 'pronto') {
    q.dataset.pronto = '1'; noPanel(false);
    if (d.blocos >= 2) { QD.blocos2 = true; QD.blocos9 = d.blocos >= 9; QD.placar = d.placar !== false; QD.tem = d.tem && typeof d.tem === 'object' ? d.tem : {}; }
    if (d.legenda === true && !QD.legenda) { QD.legenda = true; requestBoard(); }  // E o nome de quem fez, embaixo dela
    if (d.fotos === true && !QD.fotos) { QD.fotos = true; requestBoard(); }  // A CronologIA desenha uma foto
    reportToPanel(); sendBoard();
    if (RADIO_PANEL.button !== (d.radio === true)) { RADIO_PANEL.button = d.radio === true; render(); }
    if (SPOTIFY_PANEL.button !== (d.spotify === true)) { SPOTIFY_PANEL.button = d.spotify === true; render(); }
    if (YT.botaoPainel !== (d.youtube === true)) { YT.botaoPainel = d.youtube === true; render(); }  // A CronologIA desenha o botão do YouTube
  } else if (d.painel === 'placar') { QD.placar = !!d.tem; sendBoard(); }
  else if (d.painel === 'fixos') { QD.tem = d.tem && typeof d.tem === 'object' ? d.tem : {}; sendBoard(); }
  // As setas ‹ › de um bloco do painel
  else if (d.painel === 'quadro') passBoard(d.bloco, d.passo);
  else if (d.painel === 'lugar') applyPlace(d);
  else if (d.painel === 'pedir') requestFromPanel(d.texto);
  else if (d.painel === 'nfce' && d.texto) {
    const t = String(d.texto).trim();
    if (isNfceCoupon(t)) openNfceReceipt(t, false);
  }
});
/* Captura global de leitor USB/Bluetooth na Tela cheia, mesmo sem campo focado */
(() => {
  let buf = '', last = 0, endT = 0;
  const clean = () => { buf = ''; last = 0; clearTimeout(endT); endT = 0; };
  const triggers = () => {
    const t = buf.trim();
    clean();
    if (S.cheia && !S.novo && S.e && isNfceCoupon(t)) openNfceReceipt(t, false);
  };
  window.addEventListener('keydown', ev => {
    if (!S.cheia || S.novo || !S.e) { if (buf) clean(); return; }
    const el = (ev.composedPath && ev.composedPath()[0]) || ev.target;
    if (el && el.closest && el.closest('input, textarea, select, [contenteditable]')) { if (buf) clean(); return; }
    if (ev.key === 'Shift' || ev.key === 'AltGraph' || ev.key === 'CapsLock' || ev.key === 'Dead') return;
    if (ev.ctrlKey || ev.altKey || ev.metaKey) { if (buf) clean(); return; }
    const now = Date.now();
    if (buf && now - last > 180) clean();
    if (ev.key === 'Enter' || ev.key === 'Tab') {
      if (buf.length >= 10 && isNfceCoupon(buf)) {
        ev.preventDefault();
        ev.stopPropagation();
        triggers();
        return;
      }
      clean();
      return;
    }
    if (ev.key.length === 1) {
      buf += ev.key;
      last = now;
      if (buf.length > 500) { clean(); return; }
      if (buf.length >= 8 && (/^https?:/i.test(buf) || /^\d{8,}$/.test(buf))) {
        if (ev.key === ' ' || ev.key === '/') ev.preventDefault();
      }
      clearTimeout(endT);
      if (buf.length >= 44) endT = setTimeout(triggers, 260);
    } else {
      clean();
    }
  }, true);
})();
/* Na Tela cheia, a Conversa começa recolhida (uma faixa fina à direita, com o botão de abrir) e o painel fica com quase a tela toda; aberta, recolhe
   sozinha depois de 5 minutos sem uso, ou no Recolher. Fixada (o alfinete, guardado no aparelho), fica aberta e nunca recolhe. */
// 3 minutos de início; Configurações › Opções › Tela cheia muda (1, 3, 5, 10 ou o Outro: até 120)
export const collapseMs = () => timeOf('recolher') * 60 * 1000;
// O mesmo tempo vale para as Anotações da CronologIA, que aceita até uma hora: com mais, ela volta aos 3 minutos dela
const collapsesInPanel = () => Math.min(collapseMs(), 60 * 60 * 1000);
export const pinned = () => iaOn(S.e) && stored('correria-conversa-fixa') === '1';
