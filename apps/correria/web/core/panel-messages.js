/* As mensagens entre o app e o painel do outro app. */
import { chMandar } from "../api/chat.js";
import { acao } from "../api/server.js";
import { $, guardada } from "../components/icons.js";
import { lida, quantasNovas } from "../components/news-badge.js";
import { adApps, adPode, adicionarDoPainel, cabPainel, pintarNovo, temAdicionar } from "../screens/add-menu.js";
import { QD, mandarQuadro, passarQuadro, pedirQuadro } from "../screens/board-editor.js";
import { YT, abrirConversa, armarRecolher, cheia, recolher, semPainel, ytPedido } from "../screens/full-screen.js";
import { tempoDe } from "../screens/settings-messages.js";
import { RADIO_PANEL, hasRadio, isRadioOpen, toggleRadio } from "../screens/radio.js";
import { SPOTIFY_PANEL, isSpotifyOpen, spotifyForPanel, toggleSpotify } from "../screens/spotify-place.js";
import { ytAlternar, ytNv, ytPode } from "../screens/youtube.js";
import { irNoHA } from "../shared/go-to-panel.js";
import { toast } from "../shared/toast.js";
import { abrirTela } from "./navigation.js";
import { render } from "./render.js";
import { S, contarNovas } from "./state.js";

let esperaLugar = null;
// O que o painel sabe da visita (sem a opção, nada: ele não põe o botão)
export let visitaDita;
export const visitaDoPainel = () => S.e && S.e.visita && S.e.visita.ligada ? !!S.e.visita.agora : undefined;
export function contarAoPainel() {
  const q = $('#painel');
  if (!cabPainel() || !q || !q.contentWindow) return;
  // O que vai para o painel da CronologIA. pedir: a linha de pedido rápido no alto (só com a IA ligada); recolher_ms: o Recolher daqui, que
  // as Anotações usam; adicionar: algum app da família ligado aqui; fixa: a Conversa fixada, e as Anotações abrem embaixo dela, sem
  // fechá-la; youtube e youtube_aberto. A CronologIA que desenha o botão do YouTube diz no pronto (youtube: true); para a outra, o YouTube
  // aberto conta como a Conversa aberta e fixada
  const ytA = !!(S.cheia && YT.aberto), comoConversa = (ytA && !YT.botaoPainel) || (isSpotifyOpen() && !SPOTIFY_PANEL.button), visita = visitaDoPainel();
  visitaDita = visita;
  try { q.contentWindow.postMessage({ conversa: { aberta: (!!S.aberta && !(isRadioOpen() && RADIO_PANEL.button)) || comoConversa, radio: hasRadio(S.e), radio_aberto: isRadioOpen(), novidade: quantasNovas() > 0, novas: quantasNovas(), pedir: !!(S.e && S.e.ia_on !== false && S.e.apps.length), recolher_ms: recolheNoPainel(), adicionar: temAdicionar(S.e), fixa: fixa() || comoConversa, youtube: ytPode(S.e), youtube_aberto: ytA, ...spotifyForPanel(), ...(visita === undefined ? {} : { visita }) } }, location.origin); } catch { /* fechou */ }
}
/* O painel manda {painel: "pedir", texto}; vai para a Conversa de sempre, sem abrir, e a resposta volta ao painel ({pedido: {enviando, resposta,
   confirmar, erro}}), com o Sim e o Não quando a IA espera a confirmação. */
function contarPedido(p) {
  const q = $('#painel');
  if (!q || !q.contentWindow) return;
  try { q.contentWindow.postMessage({ pedido: p }, location.origin); } catch { /* fechou */ }
}
/* A chave de acesso de uma nota; desde julho de 2026, com letras nas 12 primeiras posições do CNPJ. No dígito, cada letra vale o código dela menos 48 */
const NFCE_KEY = /\d{6}[0-9A-Z]{12}\d{26}/;
function chaveNfceValida(ch) {
  if (ch.length !== 44 || !NFCE_KEY.test(ch)) return false;
  const uf = Number(ch.slice(0, 2)), mes = Number(ch.slice(4, 6)), mod = ch.slice(20, 22);
  if (uf < 11 || uf > 53 || mes < 1 || mes > 12 || (mod !== '55' && mod !== '65')) return false;
  let soma = 0, peso = 2;
  for (let i = 42; i >= 0; i--) {
    soma += (ch.charCodeAt(i) - 48) * peso;
    peso = peso === 9 ? 2 : peso + 1;
  }
  const resto = soma % 11;
  return (resto < 2 ? 0 : 11 - resto) === Number(ch[43]);
}
export function ehCupomNfce(texto) {
  const t = String(texto || '').trim();
  if (!t || /\n/.test(t)) return false;
  if (/^https?:\/\/\S+$/i.test(t)) {
    const m = t.toUpperCase().match(NFCE_KEY);
    if (m && chaveNfceValida(m[0])) return true;
    return /(?:sefaz|sef\.|fazenda|nfe|nfce|sat\.)/i.test(t) && /[?&](?:p|chNFe|chave)=/i.test(t);
  }
  return /^[\dA-Z\s.\-/]+$/i.test(t) && chaveNfceValida(t.replace(/[\s.\-/]/g, '').toUpperCase());
}
export function abrirCupomNfce(texto, daConversa) {
  const a = adApps(S.e).find(x => x.app === 'inventario'), n = a && a.novos.find(x => x.tipo === 'cupom');
  if (a && n && adPode(a)) {
    contarPedido(null);
    if (a.tela) {
      S.add = null;
      S.novo = { app: a.app, nome: a.nome, tipo: 'cupom', rotulo: n.nome, src: `${a.tela}/?novo=cupom&janela=1&nfce=${encodeURIComponent(texto)}`, pronto: false, volta: null };
      pintarNovo();
      render();
      return true;
    }
    const href = `${a.painel}/novo/cupom`;
    if (!irNoHA(href)) location.href = href;
    return true;
  }
  if (daConversa) toast('Ligue o InventarIA para lançar notas fiscais.');
  else contarPedido({ enviando: false, texto, erro: 'Ligue o InventarIA para lançar notas fiscais.' });
  return true;
}
async function pedirDoPainel(texto) {
  const c = S.ch;
  texto = String(texto || '').trim().slice(0, 2000);
  if (!texto || !S.cheia || !S.e) return;
  if (ehCupomNfce(texto)) { abrirCupomNfce(texto, false); return; }
  if (S.e.ia_on === false) return;
  if (c.enviando) { contarPedido({ enviando: false, erro: 'Espere a resposta chegar.' }); return; }
  c.enviando = true;
  c.msgs = (c.msgs || []).concat([{ papel: 'eu', texto }]);
  const troca = c.troca;
  contarPedido({ enviando: true, texto });
  render();
  let pedido;
  try {
    const r = await chMandar('conversa', { texto });
    if (c.troca === troca) {
      c.msgs = r.mensagens || [];
      c.conversa = r.conversa || null;
      if (r.ronda) c.ronda = r.ronda.ativa || null;
    }
    c.lista = undefined;
    const m = (r.mensagens || []).findLast(x => x.papel === 'ia') || {};
    if (m.nova) { const vista = m.nova; delete m.nova; contarNovas(r); lida(r.conversa, [vista]); }  // A resposta aparece no painel: já está lida
    pedido = { enviando: false, texto, resposta: String(m.texto || ''), confirmar: !!m.confirmar && c.troca === troca };
  } catch (err) {
    if (c.troca === troca) c.msgs = c.msgs.slice(0, -1);
    pedido = { enviando: false, texto, erro: err.message };
  }
  c.enviando = false;
  render();
  contarPedido(pedido);
  ytPedido();  // «toca no YouTube…» abre na hora
}
export function aplicarLugar(l) {
  const st = document.body.style, q = $('#painel'), r = q ? q.getBoundingClientRect() : { left: 0, top: 0 };
  if (l && l.w > 0 && l.h > 0) {
    st.setProperty('--lx', Math.round(r.left + l.x) + 'px'); st.setProperty('--ly', Math.round(r.top + l.y) + 'px');
    st.setProperty('--lw', Math.round(l.w) + 'px'); st.setProperty('--lh', Math.round(l.h) + 'px');
  } else ['--lx', '--ly', '--lw', '--lh'].forEach(k => st.removeProperty(k));
  if (l && l.w > 0) {
    clearTimeout(esperaLugar);
    document.body.classList.remove('espera-lugar');
  }
  ytMedir();
}
// Na Tela cheia, a lista da Conversa muda de altura sozinha (o lugar do painel chega depois, o YouTube divide o quadro, a folha encolhe): quem
// estava no fim continua no fim, com a última linha à vista; quem subiu para ler, onde estava
let olhoLista = null;
export function segurarFim(l) {
  let alto = l.clientHeight, noFim = true;
  l.scrollTop = l.scrollHeight;
  if (olhoLista) olhoLista.disconnect();
  l.onscroll = () => { if (l.clientHeight === alto) noFim = l.scrollHeight - alto - l.scrollTop < 8; };  // um só: a lista é a mesma a cada desenho
  olhoLista = new ResizeObserver(() => { alto = l.clientHeight; if (noFim) l.scrollTop = l.scrollHeight; });
  olhoLista.observe(l);
}
// Com a Conversa e o YouTube abertos, o YouTube fica em cima (o vídeo inteiro na largura) e a Conversa embaixo
export function ytMedir() {
  const cs = getComputedStyle(document.body), lw = parseFloat(cs.getPropertyValue('--lw')) || 536, lh = parseFloat(cs.getPropertyValue('--lh')) || (innerHeight - 40);
  document.body.style.setProperty('--yh', Math.round(Math.min(lw * 9 / 16 + (ytNv() ? 128 : 66), lh * 0.62)) + 'px');
}
export function esperarLugar() {  // abrindo: a Conversa aparece já no lugar da folha (ou, sem resposta, à direita)
  if (!cabPainel()) return;
  document.body.classList.add('espera-lugar');
  clearTimeout(esperaLugar);
  esperaLugar = setTimeout(() => document.body.classList.remove('espera-lugar'), 700);
}
export function alternarConversa() {
  if (!S.cheia) return;
  if (S.aberta && S.tela) { abrirTela(''); armarRecolher(); return; }  // Aberta noutra tela, o Conversar mostra o chat
  if (S.aberta) recolher(); else abrirConversa();
}
/* O botão Visita do alto do painel (a CronologIA desenha e tira os remédios e as contas dela). Os quadros de dinheiro, saúde e contas
   saem (o servidor já manda sem eles) e a Conversa recolhe. Vale para todas as telas da casa até a meia-noite ou outro toque. Esconde,
   não tranca. */
async function alternarVisita() {
  const v = S.e && S.e.visita;
  if (!v || !v.ligada) return;
  const vai = !v.agora;
  if (await acao('config', { visita: vai }, vai ? 'Com visita: o dinheiro, os remédios e as contas voltam à meia-noite' : 'O painel mostra tudo de novo')) {
    if (vai && S.aberta) recolher();
    contarAoPainel(); pedirQuadro();
  }
}
window.addEventListener('message', ev => {
  const q = $('#painel'), d = ev.data;
  if (!S.cheia || !q || ev.source !== q.contentWindow || ev.origin !== location.origin || !d || typeof d !== 'object') return;
  if (d.painel === 'conversa') alternarConversa();
  else if (d.painel === 'youtube') ytAlternar();  // O botão do YouTube no alto do painel
  else if (d.painel === 'spotify') toggleSpotify();
  else if (d.painel === 'radio') toggleRadio();
  else if (d.painel === 'visita') alternarVisita();
  else if (d.painel === 'sair') cheia(false);
  else if (d.painel === 'adicionar') adicionarDoPainel(d, q);
  else if (d.painel === 'pronto') {
    q.dataset.pronto = '1'; semPainel(false);
    if (d.blocos >= 2) { QD.blocos2 = true; QD.blocos9 = d.blocos >= 9; QD.placar = d.placar !== false; QD.tem = d.tem && typeof d.tem === 'object' ? d.tem : {}; }
    if (d.legenda === true && !QD.legenda) { QD.legenda = true; pedirQuadro(); }  // E o nome de quem fez, embaixo dela
    if (d.fotos === true && !QD.fotos) { QD.fotos = true; pedirQuadro(); }  // A CronologIA desenha uma foto
    contarAoPainel(); mandarQuadro();
    if (RADIO_PANEL.button !== (d.radio === true)) { RADIO_PANEL.button = d.radio === true; render(); }
    if (SPOTIFY_PANEL.button !== (d.spotify === true)) { SPOTIFY_PANEL.button = d.spotify === true; render(); }
    if (YT.botaoPainel !== (d.youtube === true)) { YT.botaoPainel = d.youtube === true; render(); }  // A CronologIA desenha o botão do YouTube
  } else if (d.painel === 'placar') { QD.placar = !!d.tem; mandarQuadro(); }
  else if (d.painel === 'fixos') { QD.tem = d.tem && typeof d.tem === 'object' ? d.tem : {}; mandarQuadro(); }
  // As setas ‹ › de um bloco do painel
  else if (d.painel === 'quadro') passarQuadro(d.bloco, d.passo);
  else if (d.painel === 'lugar') aplicarLugar(d);
  else if (d.painel === 'pedir') pedirDoPainel(d.texto);
  else if (d.painel === 'nfce' && d.texto) {
    const t = String(d.texto).trim();
    if (ehCupomNfce(t)) abrirCupomNfce(t, false);
  }
});
/* Captura global de leitor USB/Bluetooth na Tela cheia, mesmo sem campo focado */
(() => {
  let buf = '', ult = 0, fimT = 0;
  const limpa = () => { buf = ''; ult = 0; clearTimeout(fimT); fimT = 0; };
  const dispara = () => {
    const t = buf.trim();
    limpa();
    if (S.cheia && !S.novo && S.e && ehCupomNfce(t)) abrirCupomNfce(t, false);
  };
  window.addEventListener('keydown', ev => {
    if (!S.cheia || S.novo || !S.e) { if (buf) limpa(); return; }
    const el = (ev.composedPath && ev.composedPath()[0]) || ev.target;
    if (el && el.closest && el.closest('input, textarea, select, [contenteditable]')) { if (buf) limpa(); return; }
    if (ev.key === 'Shift' || ev.key === 'AltGraph' || ev.key === 'CapsLock' || ev.key === 'Dead') return;
    if (ev.ctrlKey || ev.altKey || ev.metaKey) { if (buf) limpa(); return; }
    const agora = Date.now();
    if (buf && agora - ult > 180) limpa();
    if (ev.key === 'Enter' || ev.key === 'Tab') {
      if (buf.length >= 10 && ehCupomNfce(buf)) {
        ev.preventDefault();
        ev.stopPropagation();
        dispara();
        return;
      }
      limpa();
      return;
    }
    if (ev.key.length === 1) {
      buf += ev.key;
      ult = agora;
      if (buf.length > 500) { limpa(); return; }
      if (buf.length >= 8 && (/^https?:/i.test(buf) || /^\d{8,}$/.test(buf))) {
        if (ev.key === ' ' || ev.key === '/') ev.preventDefault();
      }
      clearTimeout(fimT);
      if (buf.length >= 44) fimT = setTimeout(dispara, 260);
    } else {
      limpa();
    }
  }, true);
})();
/* Na Tela cheia, a Conversa começa recolhida (uma faixa fina à direita, com o botão de abrir) e o painel fica com quase a tela toda; aberta, recolhe
   sozinha depois de 5 minutos sem uso, ou no Recolher. Fixada (o alfinete, guardado no aparelho), fica aberta e nunca recolhe. */
// 3 minutos de início; Configurações › Opções › Tela cheia muda (1, 3, 5, 10 ou o Outro: até 120)
export const recolheMs = () => tempoDe('recolher') * 60 * 1000;
// O mesmo tempo vale para as Anotações da CronologIA, que aceita até uma hora: com mais, ela volta aos 3 minutos dela
const recolheNoPainel = () => Math.min(recolheMs(), 60 * 60 * 1000);
export const fixa = () => guardada('correria-conversa-fixa') === '1';
