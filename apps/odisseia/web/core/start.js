/* Abrir o app: o endereço de entrada, a primeira carga e a ligação com os arquivos comuns. */
import { openNew } from "../api/lists.js";
import { statusOnly } from "../components/fields.js";
import { $, SIDE_MQ } from "../components/icons.js";
import { categoryOnly } from "../components/nav.js";
import { screenMap } from "../screens/chat.js";
import { openTogether } from "../screens/draw-title.js";
import { haPath } from "../shared/home-assistant.js";
import { noSkip } from "../shared/keep-scroll.js";
import { open, openTitle, checkRev, reenable } from "./changes.js";
import { storeClose, goTo } from "./navigation.js";
import { render } from "./render.js";
import { DIALOG, S, STATUS, notify } from "./state.js";

// a lista muda pelo CorrerIA ou em outro aparelho: a tela vê pela revisão (a cada 20 s, com a tela à vista). O campo vazio não segura (no
// computador, a tela já abre com o cursor nele), nem o Procurar da barra do lado: o render e o paintSide guardam o campo
setInterval(async () => {
  const a = document.activeElement;
  if (!S.e || document.visibilityState !== 'visible' || a && /^(INPUT|TEXTAREA)$/.test(a.tagName) && a.value && a.id !== 'side-q') return;
  try { await checkRev(); reenable(); } catch { /* sem conexão agora */ }
}, 20000);
addEventListener('online', () => { if (S.e) reenable(); else if ($('#app [data-a="abrir-de-novo"]')) open(); });

// A barra lateral aparece ou some com a largura (o styles.css); a tela desenha de novo junto (o Mais sem o que a barra já tem; Os Filtros como
// começam em cada um e a ficha em pares)
try { matchMedia(SIDE_MQ).addEventListener('change', render); } catch { /* navegador antigo */ }

history.replaceState({ t: 'agora' }, '');
open();
// O Tab preso na janela de cima e as setas nas escolhas, no computador (o keyboard-keys.js, o mesmo em todos os apps). O Abrir tudo e o Fechar
// tudo; Nas janelas também, numa linha no alto
if (window.dobrarTudo) window.dobrarTudo.observar(document, { janelas: [{ janela: '.dialog-body', topo: '.dialog-header', cabecas: '.form-field > .fold-field[aria-expanded]' }] });  // o botão no .dialog-header, antes do X
// Por um instante, as Configurações desenham os cartões de todas as abas, e o Abrir tudo e o Fechar tudo tocam em todos
document.addEventListener('dobrartudo-todas', (e) => { S.cfgTodas = !!e.detail.liga; noSkip('#app .fold-all-button', render); });
/* O botão do meio do mouse (ou Ctrl + clique) numa linha da barra lateral abre a tela numa aba nova (o new-tab.js, o mesmo em todos os apps), pelo
   painel do Home Assistant (/app/<slug>/<caminho>), que passa o resto do endereço por mensagem (home-assistant/properties) */
if (window.abaNova) window.abaNova.ligar(document);
if (window.appsDoSite) window.appsDoSite.ligar(document); // No site do CorrerIA, o nome do app no alto abre a lista de apps
// Sem o ícone, a linha de baixo, a letra menor (o no-clipping.js, o mesmo em todos os apps)
if (window.semCorte) window.semCorte.observar(document, { botoes: '.seg > button, .mode > button, .theme-list > button, .btn, .choice, .chip, .f-chip' });
// A ordem da página em volta (o CorrerIA), só dela e da mesma origem: fechar é o mesmo que tocar no X (o + daqui não tem Salvar: nunca pergunta)
if (DIALOG) {
  window.addEventListener('message', e => {
    if (e.source !== window.parent || e.origin !== location.origin || !e.data || e.data.novo !== 'fechar' || DIALOG.fim) return;
    if (!DIALOG.aberta) { DIALOG.fim = true; notify('fechou'); return; }  // ainda abrindo
    storeClose();
  });
} else if (window.parent !== window) {
  haPath(p => {
    const m = /^\/buscar\/([a-z]+)$/.exec(p), nv = /^\/novo\/([a-z_]{1,20})$/.exec(p), ct = /^\/categoria\/(\w+)$/.exec(p), tt = /^\/titulo\/(\w+)$/.exec(p);
    if (nv) openNew(nv[1]);
    else if (m && STATUS[m[1]]) statusOnly(m[1]);
    else if (ct) categoryOnly(ct[1]);
    else if (tt) openTitle(tt[1]);
    else if (p.startsWith('/ir/')) { try { window.abreCaminho.ir(p.slice(4).split('/').map(decodeURIComponent).filter(Boolean).slice(0, 8), screenMap()); } catch { /* um endereço quebrado */ } }  // O Abrir da Conversa do CorrerIA
    else if (p === '/juntos') openTogether();  // O toque no aviso do celular
    else if (/^\/(agora|buscar|vistos|mais|config|sobre|categorias|graficos|relatorio|pesquisas|biblioteca)$/.test(p)) goTo(p.slice(1));
  });
}
if (window.tecladoComputador) window.tecladoComputador({ raiz: () => document, janelas: '#window .page-sheet, #window .leave-box', grupos: '.choices, .mode, .colors, .theme-list, [role=radiogroup], [role=group]', adicionar: '.add-top, #nav [data-a="adicionar"]' });
// O keyboard-keys.js (igual em todos os apps) abre pelo Conversar e, com uma janela aberta, deixa a tecla passar; aqui, com a Conversa por cima, o F3 fecha
// pelo mesmo caminho do X dela (o storeClose)
/* A tecla «/» leva ao Procurar da tela, como no ResolvIA; sem ele, ao das Mídias. Não vale com uma janela aberta nem enquanto se escreve. */
document.addEventListener('keydown', ev => {
  if (ev.key !== '/' || ev.ctrlKey || ev.metaKey || ev.altKey || ev.defaultPrevented || S.folha || S.sair || (window.__selectSheet && window.__selectSheet.isOpen())) return;
  if (ev.target.closest && ev.target.closest('input, textarea, select, [contenteditable]')) return;
  ev.preventDefault();
  const field = () => [...document.querySelectorAll('#app input[type=search]')].find(i => i.offsetWidth);
  if (!field()) goTo('buscar');
  const c = field(); if (c) { c.focus(); c.select(); }
});
document.addEventListener('keydown', ev => {
  if (ev.key !== 'F3' || ev.shiftKey || ev.ctrlKey || ev.altKey || ev.metaKey || ev.repeat || ev.defaultPrevented) return;
  if (!(S.folha && S.folha.tipo === 'conversa') || S.sair || (window.__selectSheet && window.__selectSheet.isOpen())) return;
  ev.preventDefault();
  storeClose();
});
