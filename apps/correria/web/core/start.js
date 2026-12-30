/* Abrir o app: o endereço de entrada, a primeira carga e a ligação com os arquivos comuns. */
import { carregar } from "../api/server.js";
import { $ } from "../components/icons.js";
import { FALTOU } from "../components/news-badge.js";
import { caminhoDe, mapaTelas, tocar } from "../screens/chat.js";
import { abrirConversa, recolher } from "../screens/full-screen.js";
import { andandoG, doGoogle } from "../screens/google-outlook.js";
import { iaOn } from "../screens/rounds-ask.js";
import { finishSpotifyLogin } from "../screens/spotify-settings.js";
import { CAM } from "../shared/camera.js";
import { caminhoDoHA } from "../shared/home-assistant.js";
import { abrirTela, carregarConversa } from "./navigation.js";
import { render } from "./render.js";
import { S } from "./state.js";

if (history.state && (history.state.tela || history.state.painel)) history.replaceState(null, '');  // recarregou: começa na conversa
carregar().then(carregarConversa);
window.addEventListener('online', () => carregar());  // A rede do aparelho voltou: a tela também
// as mensagens novas aparecem sozinhas (sem atrapalhar quem está digitando); com o conector ligado, a cada
// 4 segundos, para o pedido de conexão aparecer logo
let ultimaCarga = Date.now();
setInterval(() => {
  if (document.hidden || S.tela === 'sobre') return;
  const a = document.activeElement;
  // O campo vazio não segura (no computador, a tela e a janela já abrem com o cursor nele); o render devolve o foco a ele (voltarFoco, pelo id)
  if (a && (a.tagName === 'INPUT' || a.tagName === 'TEXTAREA') && !a.readOnly && a.value) return;
  // Também a cada 4 segundos enquanto falta algo pela conexão (o app reiniciando, a rede que caiu)
  const logo = !S.e || S.telegramCode || (S.e.mcp && S.e.mcp.ligado) || Object.values(FALTOU).some(x => x.caiu) || (S.tela === 'opcoes' && (doGoogle(S.e.google).some(andandoG) || (S.e.emails || {}).lendo || (S.e.outlook || {}).codigo || $('#outlook .status.manual')));
  if (!logo && Date.now() - ultimaCarga < 9500) return;
  ultimaCarga = Date.now();
  carregar();
}, 4000);
window.CORRERIA_TESTE = { S, render, carregar, get CAM() { return CAM; } };
// O Tab preso na janela de cima e as setas nas escolhas. O Abrir tudo e o Fechar tudo; Nas janelas sem a linha delas também
if (window.dobrarTudo) window.dobrarTudo.observar(document, { janelas: [{ janela: '#janela .janela', cabeca: '.jn-cab', cabecas: '.campo > .dobra-campo[aria-expanded], .card > .rot[aria-expanded], .rd-cab > [aria-expanded]' }] });
document.addEventListener('dobrartudo-todas', (ev) => { S.cfgTodas = !!ev.detail.liga; render(); });
/* O botão do meio do mouse (ou Ctrl + clique) numa linha da barra lateral abre a tela numa aba nova (o new-tab.js), pelo painel do Home
   Assistant (/app/<slug>/<caminho>), que passa o resto do endereço por mensagem (home-assistant/properties); a tela abre depois de os
   dados chegarem */
// Sem o ícone, a linha de baixo, a letra menor (o no-clipping.js, o mesmo em todos os apps). O ícone também só sai por ele, que mede, e nunca pelo CSS
// (o Tema e o Agrupar por ficavam sem ícone no celular mesmo com lugar)
if (window.semCorte) window.semCorte.observar(document, { botoes: '.seg > button, .temas > button, .btn, .chip, .quem-p' });
if (window.abaNova) window.abaNova.ligar(document);
if (window.appsDoSite) window.appsDoSite.ligar(document); // No site do CorrerIA, o nome do app no alto abre a lista de apps
if (window.parent !== window) {
  const abrirCaminho = (p, vez = 0) => {
    if (!S.e) { if (vez < 50) setTimeout(() => abrirCaminho(p, vez + 1), 300); return; }
    const m = /^\/conversa\/([^/]+)/.exec(p);  // Depois dela pode vir o id do e-mail, para cada aviso ter o seu endereço
    if (m) { let id = m[1]; try { id = decodeURIComponent(id); } catch { /* como veio */ } tocar('conv-abrir', id); }
    else if (p.startsWith('/ir/')) window.abreCaminho.ir(caminhoDe(p.slice(4)), mapaTelas());  // O lugar que a resposta diz
    else if (p === '/rondas') tocar('rondas-lado');
    else if (p === '/procurar') tocar('tela-procurar');
    else if (p === '/programar') tocar('tela-programar');  // O aviso de um pedido de programação
    else if (p === '/encomendas') tocar('tela-encomendas');  // O aviso do que chega hoje
    else if (p === '/paginas') tocar('pw-open');  // O aviso de uma página que mudou
    else if (p === '/assuntos') tocar('tp-open');  // O aviso do que saiu de novo num assunto
    else if (/^\/celular(\/|$)/.test(p)) { S.celQuer = p.slice(9); tocar('tela-celular'); }  // O aviso «Onde guardar?»
    else if (p === '/spotify') finishSpotifyLogin();  // A volta do login do Spotify
    else if (p === '/mcp') tocar('ir-mcp');  // O aviso de acesso estranho
    else if (/^\/modelos(\/(gemini|claude|chatgpt))?$/.test(p)) tocar('ir-modelos', p.slice(9));  // O aviso de um modelo novo
    else if (p === '/agora' || p === '/mais') tocar('lado-ir', p.slice(1));
  };
  caminhoDoHA(p => { if (p) abrirCaminho(p); });
}
if (window.tecladoComputador) window.tecladoComputador({ raiz: () => document, janelas: '#janela .janela, #sair .sair-caixa, #nv-menu .nv-caixa, #nv-janela .nv-quadro', grupos: '.chips-tempo, .chips, .seg, [role=radiogroup], [role=group]',
  // F2: o Adicionar da tela (a Nova ronda, o Novo quadro), a Nova <coisa> do fim, o Adicionar dos apps ou, na Conversa, a Nova conversa
  adicionar: () => { const v = (s) => [...document.querySelectorAll(s)].find((x) => x.getClientRects().length); const b = v('#app [data-a="adicionar"]') || v('#app .nova-fim .btn') || v('[data-a="ch-nova"]'); if (b) b.click(); },
  // Aqui a Conversa é uma tela; na Tela cheia, a coluna. Aberta, o F3 fecha: na Tela cheia, recolhe (noutra tela do painel, mostra o chat, como o
  // Conversar); fora dela, volta para a tela de onde o F3 veio (o Voltar, pela entrada que ele abriu)
  conversar: () => {
    if (!iaOn(S.e)) return;
    if (S.cheia) { if (S.aberta && !S.tela) return recolher(); if (!S.aberta) abrirConversa(); else abrirTela(''); }
    else if (!S.tela && history.state && history.state.f3) return history.back();
    else if (S.tela) { abrirTela(''); history.replaceState({ ...(history.state || {}), f3: 1 }, ''); }
    const t = $('#ch-txt'); if (t && !t.disabled) t.focus();
  } });
