/* Abrir o app: o endereço de entrada, a primeira carga e a ligação com os arquivos comuns. */
import { abrirNovo } from "../api/lists.js";
import { soSituacao } from "../components/fields.js";
import { $ } from "../components/icons.js";
import { LADO_MQ, soCategoria } from "../components/nav.js";
import { mapaTelas } from "../screens/chat.js";
import { abrirJuntos } from "../screens/draw-title.js";
import { deNovo } from "../screens/home.js";
import { caminhoDoHA } from "../shared/home-assistant.js";
import { semPular } from "../shared/keep-scroll.js";
import { opening } from "../shared/opening.js";
import { abrirTitulo, carregar, conferirRev, religar } from "./changes.js";
import { guardaFechar, ir } from "./navigation.js";
import { render } from "./render.js";
import { JANELA, S, SIT, avisar } from "./state.js";

// a lista muda pelo CorrerIA ou em outro aparelho: a tela vê pela revisão (a cada 20 s, com a tela à vista) (o cursor no Procurar da barra do lado
// não segura: o pintarLado guarda o campo)
setInterval(async () => {
  const a = document.activeElement;
  if (!S.e || document.visibilityState !== 'visible' || a && /^(INPUT|TEXTAREA)$/.test(a.tagName) && a.id !== 'lado-q') return;
  try { await conferirRev(); religar(); } catch { /* sem conexão agora */ }
}, 20000);
addEventListener('online', () => { if (S.e) religar(); else if ($('#app [data-a="abrir-de-novo"]')) abrir(); });

// A barra lateral aparece ou some com a largura (o styles.css); a tela desenha de novo junto (o Mais sem o que a barra já tem; Os Filtros como
// começam em cada um e a ficha em pares)
try { matchMedia(LADO_MQ).addEventListener('change', render); } catch { /* navegador antigo */ }

history.replaceState({ t: 'agora' }, '');
// Sem conexão na abertura, a frase e o Tentar de novo (era uma tela vazia, com o erro em inglês). Sem conexão ou com o app reiniciando,
// tenta de novo sozinho a cada 5 segundos
export function abrir() {
  clearTimeout(abrir.t);
  return carregar().catch(err => {
    if (S.e) return;
    const h = `<div class="boot">${deNovo(err.semRede ? err.message : 'Não consegui abrir o OdisseIA. ' + err.message, 'abrir-de-novo')}</div>`;
    if (abrir.h !== h || !$('#app [data-a="abrir-de-novo"]')) $('#app').innerHTML = abrir.h = h;
    if (err.semRede) abrir.t = setTimeout(abrir, 5000);
  }).finally(() => opening(false));
}
abrir();
// O Tab preso na janela de cima e as setas nas escolhas, no computador (o teclas.js, o mesmo em todos os apps). O Abrir tudo e o Fechar
// tudo; Nas janelas também, numa linha no alto
if (window.dobrarTudo) window.dobrarTudo.observar(document, { janelas: [{ janela: '.folha-corpo', topo: '.folha-cab', cabecas: '.campo > .dobra-campo[aria-expanded]' }] });  // o botão no .folha-cab, antes do X
// Por um instante, as Configurações desenham os cartões de todas as abas, e o Abrir tudo e o Fechar tudo tocam em todos
document.addEventListener('dobrartudo-todas', (e) => { S.cfgTodas = !!e.detail.liga; semPular('#app .dobrar-tudo', render); });
/* O botão do meio do mouse (ou Ctrl + clique) numa linha da barra lateral abre a tela numa aba nova (o abanova.js, o mesmo em todos os apps), pelo
   painel do Home Assistant (/app/<slug>/<caminho>), que passa o resto do endereço por mensagem (home-assistant/properties) */
if (window.abaNova) window.abaNova.ligar(document);
if (window.appsDoSite) window.appsDoSite.ligar(document); // No site do CorrerIA, o nome do app no alto abre a lista de apps
// Sem o ícone, a linha de baixo, a letra menor (o semcorte.js, o mesmo em todos os apps)
if (window.semCorte) window.semCorte.observar(document, { botoes: '.seg > button, .modo > button, .temas > button, .btn, .escolha, .chip, .f-chip' });
// A ordem da página em volta (o CorrerIA), só dela e da mesma origem: fechar é o mesmo que tocar no X (o + daqui não tem Salvar: nunca pergunta)
if (JANELA) {
  window.addEventListener('message', e => {
    if (e.source !== window.parent || e.origin !== location.origin || !e.data || e.data.novo !== 'fechar' || JANELA.fim) return;
    if (!JANELA.aberta) { JANELA.fim = true; avisar('fechou'); return; }  // ainda abrindo
    guardaFechar();
  });
} else if (window.parent !== window) {
  caminhoDoHA(p => {
    const m = /^\/buscar\/([a-z]+)$/.exec(p), nv = /^\/novo\/([a-z_]{1,20})$/.exec(p), ct = /^\/categoria\/(\w+)$/.exec(p), tt = /^\/titulo\/(\w+)$/.exec(p);
    if (nv) abrirNovo(nv[1]);
    else if (m && SIT[m[1]]) soSituacao(m[1]);
    else if (ct) soCategoria(ct[1]);
    else if (tt) abrirTitulo(tt[1]);
    else if (p.startsWith('/ir/')) { try { window.abreCaminho.ir(p.slice(4).split('/').map(decodeURIComponent).filter(Boolean).slice(0, 8), mapaTelas()); } catch { /* um endereço quebrado */ } }  // O Abrir da Conversa do CorrerIA
    else if (p === '/juntos') abrirJuntos();  // O toque no aviso do celular
    else if (/^\/(agora|buscar|vistos|mais|config|sobre|categorias|graficos|relatorio|pesquisas|biblioteca)$/.test(p)) ir(p.slice(1));
  });
}
if (window.tecladoComputador) window.tecladoComputador({ raiz: () => document, janelas: '#janela .folha, #janela .sair-caixa', grupos: '.escolhas, .modo, .cores, .temas, [role=radiogroup], [role=group]', adicionar: '.add-top, #nav [data-a="adicionar"]' });
// O teclas.js (igual em todos os apps) abre pelo Conversar e, com uma janela aberta, deixa a tecla passar; aqui, com a Conversa por cima, o F3 fecha
// pelo mesmo caminho do X dela (o guardaFechar)
/* A tecla «/» leva ao Procurar da tela, como no ResolvIA; sem ele, ao das Mídias. Não vale com uma janela aberta nem enquanto se escreve. */
document.addEventListener('keydown', ev => {
  if (ev.key !== '/' || ev.ctrlKey || ev.metaKey || ev.altKey || ev.defaultPrevented || S.folha || S.sair || (window.__selectSheet && window.__selectSheet.isOpen())) return;
  if (ev.target.closest && ev.target.closest('input, textarea, select, [contenteditable]')) return;
  ev.preventDefault();
  const campo = () => [...document.querySelectorAll('#app input[type=search]')].find(i => i.offsetWidth);
  if (!campo()) ir('buscar');
  const c = campo(); if (c) { c.focus(); c.select(); }
});
document.addEventListener('keydown', ev => {
  if (ev.key !== 'F3' || ev.shiftKey || ev.ctrlKey || ev.altKey || ev.metaKey || ev.repeat || ev.defaultPrevented) return;
  if (!(S.folha && S.folha.tipo === 'conversa') || S.sair || (window.__selectSheet && window.__selectSheet.isOpen())) return;
  ev.preventDefault();
  guardaFechar();
});
