/* Abrir o app: o endereço de entrada, a primeira carga e a ligação com os arquivos comuns. */
import { load } from "../api/server.js";
import { $ } from "../components/icons.js";
import { WAS_MISSING } from "../components/news-badge.js";
import { pathOf, screenMap, playChat } from "../screens/chat.js";
import { openConversation, collectBack } from "../screens/full-screen.js";
import { goingG, ofGoogle } from "../screens/google-outlook.js";
import { iaOn } from "../screens/rounds-ask.js";
import { finishSpotifyLogin } from "../screens/spotify-settings.js";
import { CAM } from "../shared/camera.js";
import { haPath } from "../shared/home-assistant.js";
import { openScreen, loadConversation } from "./navigation.js";
import { render } from "./render.js";
import { S } from "./state.js";

if (history.state && (history.state.tela || history.state.painel)) history.replaceState(null, '');  // recarregou: começa na conversa
load().then(loadConversation);
window.addEventListener('online', () => load());  // A rede do aparelho voltou: a tela também
// as mensagens novas aparecem sozinhas (sem atrapalhar quem está digitando); com o conector ligado, a cada
// 4 segundos, para o pedido de conexão aparecer logo
let lastLoad = Date.now();
setInterval(() => {
  if (document.hidden || S.tela === 'sobre') return;
  const a = document.activeElement;
  // O campo vazio não segura (no computador, a tela e a janela já abrem com o cursor nele); o render devolve o foco a ele (returnFocus, pelo id)
  if (a && (a.tagName === 'INPUT' || a.tagName === 'TEXTAREA') && !a.readOnly && a.value) return;
  // Também a cada 4 segundos enquanto falta algo pela conexão (o app reiniciando, a rede que caiu)
  const logo = !S.e || S.telegramCode || (S.e.mcp && S.e.mcp.ligado) || Object.values(WAS_MISSING).some(x => x.caiu) || (S.tela === 'opcoes' && (ofGoogle(S.e.google).some(goingG) || (S.e.emails || {}).lendo || (S.e.outlook || {}).codigo || $('#outlook .status.manual')));
  if (!logo && Date.now() - lastLoad < 9500) return;
  lastLoad = Date.now();
  load();
}, 4000);
window.CORRERIA_TESTE = { S, render, carregar: load, get CAM() { return CAM; } };
// O Tab preso na janela de cima e as setas nas escolhas. O Abrir tudo e o Fechar tudo; Nas janelas sem a linha delas também
if (window.dobrarTudo) window.dobrarTudo.observar(document, { janelas: [{ janela: '#window .window', cabeca: '.window-header', cabecas: '.form-field > .fold-field[aria-expanded], .card > .rot[aria-expanded], .rounds-header > [aria-expanded]' }] });
document.addEventListener('dobrartudo-todas', (ev) => { S.cfgTodas = !!ev.detail.liga; render(); });
/* O botão do meio do mouse (ou Ctrl + clique) numa linha da barra lateral abre a tela numa aba nova (o new-tab.js), pelo painel do Home
   Assistant (/app/<slug>/<caminho>), que passa o resto do endereço por mensagem (home-assistant/properties); a tela abre depois de os
   dados chegarem */
// Sem o ícone, a linha de baixo, a letra menor (o no-clipping.js, o mesmo em todos os apps). O ícone também só sai por ele, que mede, e nunca pelo CSS
// (o Tema e o Agrupar por ficavam sem ícone no celular mesmo com lugar)
if (window.semCorte) window.semCorte.observar(document, { botoes: '.seg > button, .theme-list > button, .btn, .chip, .who-p' });
if (window.abaNova) window.abaNova.ligar(document);
if (window.appsDoSite) window.appsDoSite.ligar(document); // No site do CorrerIA, o nome do app no alto abre a lista de apps
if (window.parent !== window) {
  const openPath = (p, occasion = 0) => {
    if (!S.e) { if (occasion < 50) setTimeout(() => openPath(p, occasion + 1), 300); return; }
    const m = /^\/conversa\/([^/]+)/.exec(p);  // Depois dela pode vir o id do e-mail, para cada aviso ter o seu endereço
    if (m) { let id = m[1]; try { id = decodeURIComponent(id); } catch { /* como veio */ } playChat('conv-abrir', id); }
    else if (p.startsWith('/ir/')) window.abreCaminho.ir(pathOf(p.slice(4)), screenMap());  // O lugar que a resposta diz
    else if (p === '/rondas') playChat('rondas-lado');
    else if (p === '/procurar') playChat('tela-procurar');
    else if (p === '/programar') playChat('tela-programar');  // O aviso de um pedido de programação
    else if (p === '/encomendas') playChat('tela-encomendas');  // O aviso do que chega hoje
    else if (p === '/paginas') playChat('pw-open');  // O aviso de uma página que mudou
    else if (p === '/assuntos') playChat('tp-open');  // O aviso do que saiu de novo num assunto
    else if (/^\/celular(\/|$)/.test(p)) { S.celQuer = p.slice(9); playChat('tela-celular'); }  // O aviso «Onde guardar?»
    else if (p === '/spotify') finishSpotifyLogin();  // A volta do login do Spotify
    else if (p === '/mcp') playChat('ir-mcp');  // O aviso de acesso estranho
    else if (/^\/modelos(\/(gemini|claude|chatgpt))?$/.test(p)) playChat('ir-modelos', p.slice(9));  // O aviso de um modelo novo
    else if (p === '/agora' || p === '/mais') playChat('lado-ir', p.slice(1));
  };
  haPath(p => { if (p) openPath(p); });
}
if (window.tecladoComputador) window.tecladoComputador({ raiz: () => document, janelas: '#window .window, #leave .leave-box, #add-menu-list .add-menu-box, #add-menu-window .add-menu-board', grupos: '.chips-time, .chips, .seg, [role=radiogroup], [role=group]',
  // F2: o Adicionar da tela (a Nova ronda, o Novo quadro), a Nova <coisa> do fim, o Adicionar dos apps ou, na Conversa, a Nova conversa
  adicionar: () => { const v = (s) => [...document.querySelectorAll(s)].find((x) => x.getClientRects().length); const b = v('#app [data-a="adicionar"]') || v('#app .new-end .btn') || v('[data-a="ch-nova"]'); if (b) b.click(); },
  // Aqui a Conversa é uma tela; na Tela cheia, a coluna. Aberta, o F3 fecha: na Tela cheia, recolhe (noutra tela do painel, mostra o chat, como o
  // Conversar); fora dela, volta para a tela de onde o F3 veio (o Voltar, pela entrada que ele abriu)
  conversar: () => {
    if (!iaOn(S.e)) return;
    if (S.cheia) { if (S.aberta && !S.tela) return collectBack(); if (!S.aberta) openConversation(); else openScreen(''); }
    else if (!S.tela && history.state && history.state.f3) return history.back();
    else if (S.tela) { openScreen(''); history.replaceState({ ...(history.state || {}), f3: 1 }, ''); }
    const t = $('#ch-txt'); if (t && !t.disabled) t.focus();
  } });
