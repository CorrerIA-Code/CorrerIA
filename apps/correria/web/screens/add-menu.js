/* O menu Adicionar. */
import { $, IC, ic } from "../components/icons.js";
import { fixHistory } from "../core/navigation.js";
import { render } from "../core/render.js";
import { S, lateral } from "../core/state.js";
import { brandName } from "../shared/about.js";
import { visibleHeight } from "../shared/frame-height.js";
import { goInHA } from "../shared/go-to-panel.js";
import { keyboard } from "../shared/keep-focus.js";
import { attrs, draw, html } from "../shared/lit.js";
import { SHORT, foldSide } from "../shared/side-menu.js";
import { toast } from "../shared/toast.js";
import { loadNow, icApp, inNow } from "./home.js";
import { boardsOn } from "./find-things.js";
import { roundsOn } from "./rounds-ask.js";

/* O Adicionar pelo CorrerIA. O botão laranja do alto abre o menu (`#add-menu-list`, fora do `#app`) com os 7 apps da família: os ligados com o
   que criar, habilitados; os outros, apagados. O clique abre a janela do próprio app (`#add-menu-window`: `<tela>/?novo=<tipo>&janela=1` num
   quadro) ou, sem a `tela`, leva ao app (`/app/<slug>/novo/<tipo>`).
   A janela avisa por postMessage (só do quadro e da mesma origem): `pronto` tira o «Abrindo…», `salvo` fecha com o «Salvo no <App>»,
   `fechou` fecha. O Voltar, o Esc e o toque fora mandam {novo: 'fechar'} e esperam a resposta (o app pode perguntar «Salvar as
   mudanças?»); o app que não disse `pronto` fecha em 3 s. */
export const adApps = e => (e && e.adicionar) || [];
export const canAdd = e => adApps(e).some(a => a.ligado) || adCorrerIA(e).length > 0;
// O próprio CorrerIA no menu, com o Quadro (enquanto cabe mais um) e a Ronda (com as Rondas ligadas); fora da Tela cheia e, como o resto do
// Adicionar, com algum app ligado
function adCorrerIA(e) {
  if (!e || S.cheia || !(e.apps || []).length) return [];
  const Q = e.quadro, out = [];
  if (boardsOn(e) && (Q.listas || []).length < Q.max_listas) out.push({ a: 'qd-nova', nome: 'Quadro', ic: 'gauge' });
  if (roundsOn(e)) out.push({ a: 'rd-editar', nome: 'Ronda', ic: 'ronda' });
  return out;
}
export const adCan = a => !!(a.ligado && a.novos.length && (a.tela || a.painel));
const adWhy = a => (!a.ligado ? 'Integração desligada' : !a.novos.length ? 'Atualize o módulo' : 'Abra pelo Home Assistant');
/* Nas Rondas, o Adicionar é a Nova ronda; nos Quadros, o Novo quadro (enquanto cabe mais um); nas outras telas, o menu dos apps. O `data-aqui` leva
   a ação (o clique e o F2). */
function addHere(e) {
  if (S.tela === 'rondas') return { a: 'rd-editar', nome: 'Nova ronda' };
  // O + do alto faz a Nova conversa
  if (S.tela === 'conversas') return { a: 'ch-nova', nome: 'Nova conversa' };
  const Q = e && e.quadro;
  if (S.tela === 'quadros' && Q && Q.disponivel && Q.listas.length < Q.max_listas) return { a: 'qd-nova', nome: 'Novo quadro' };
  return null;
}
// o Adicionar da tela à vista (fora da Tela cheia com o alto do painel): a Nova <coisa> do fim só com a lista vazia
export const withAddHere = e => !panelHdr() && !!addHere(e);
// O Procurar na casa toda. No computador, ele fica na barra lateral
export const withSearch = e => !!(e && e.procurar && e.procurar.on && e.procurar.apps.length);
export const findButton = e => (withSearch(e) && !lateral() && !S.cheia ? html`<button class="bt-icon" data-a="tela-procurar" aria-label="Procurar" title="Procurar">${ic('busca')}</button>` : '');
export function addButton(e) {
  // Na Tela cheia com o alto do painel (panelHdr), o Adicionar é o dele, não o da Conversa
  if (panelHdr()) return '';
  const aq = addHere(e);
  if (!aq && !canAdd(e)) return '';
  const name = lateral();  // no computador, o + e o nome; no celular, só o +
  const does = aq ? { 'data-aqui': aq.a, 'data-v': '', 'aria-label': `Adicionar: ${aq.nome.toLowerCase()}`, title: aq.nome }
    : { 'aria-haspopup': 'true', 'aria-expanded': S.add ? 'true' : 'false', 'aria-label': 'Adicionar', title: 'Adicionar' };
  return html`<button class="bt-icon bt-add${name ? ' bt-name' : ''}" data-a="adicionar" ${attrs(does)}>${ic('plus')}${name ? html`<span>Adicionar</span>` : ''}</button>`;
}
function addMenu(e) {
  const L = adApps(e);
  const row = a => {
    const face = html`<span class="add-menu-ic">${ic(icApp(a.app))}</span>`;
    if (!adCan(a)) return html`<button class="add-menu-app" data-a="nv-app" data-v="${a.app}" disabled>${face}<span class="add-menu-t"><b>${brandName(a.nome)}</b><small>${adWhy(a)}</small></span></button>`;
    return html`<button class="add-menu-app" data-a="nv-app" data-v="${a.app}" aria-expanded="false" aria-controls="add-menu-sub-${a.app}">${face}<span class="add-menu-t"><b>${brandName(a.nome)}</b></span>${ic('chev', 'ic-s add-menu-arrow')}</button>
        <div class="add-menu-sub" id="add-menu-sub-${a.app}" role="group" aria-label="Adicionar no ${a.nome}" hidden>${a.novos.map(n => html`<button class="add-menu-op" data-a="ad-novo" data-v="${a.app}:${n.tipo}">${ic(IC[n.ic] ? n.ic : icApp(a.app), 'ic-s')}<span>${n.nome}</span></button>`)}</div>`;
  };
  const color = adCorrerIA(e), own = color.length ? html`<button class="add-menu-app" data-a="nv-app" data-v="correria" aria-expanded="false" aria-controls="add-menu-sub-correria"><span class="add-menu-ic">${ic(icApp('correria'))}</span><span class="add-menu-t"><b>${brandName('CorrerIA')}</b></span>${ic('chev', 'ic-s add-menu-arrow')}</button>
        <div class="add-menu-sub" id="add-menu-sub-correria" role="group" aria-label="Adicionar no CorrerIA" hidden>${color.map(n => html`<button class="add-menu-op" data-a="nv-correria" data-v="${n.a}">${ic(n.ic, 'ic-s')}<span>${n.nome}</span></button>`)}</div>` : '';
  return html`<div class="add-menu-box" role="dialog" aria-label="Adicionar"><div class="add-menu-list" role="group" aria-label="Módulos">${own}${L.filter(adCan).map(row)}${L.filter(a => !adCan(a)).map(row)}</div></div>`;
}
export function renderAdd() {
  let el = document.getElementById('add-menu-list');
  // Aberto pelo Adicionar do painel da Tela cheia (S.add.de, o lugar do botão de lá na tela), o menu vai embaixo dele
  const src = S.add && S.add.de && S.cheia && panelHdr() ? S.add.de : null;
  const b = S.add && !src && $('#app [data-a="adicionar"]');
  if (!b && !src) { S.add = null; if (el) el.remove(); return; }  // fechado (ou o botão saiu da tela: a Conversa recolheu)
  if (!el) { el = document.createElement('div'); el.id = 'add-menu-list'; el.className = 'add-menu-backdrop'; document.body.appendChild(el); }
  draw(addMenu(S.e), el);
  const r = src ? { bottom: src.top + src.height, right: src.left + src.width } : b.getBoundingClientRect(), c = el.querySelector('.add-menu-box');
  c.style.top = `${Math.round(r.bottom + 8)}px`;
  c.style.right = `${Math.max(8, Math.round(innerWidth - r.right))}px`;
  showSub();
}
// o app escolhido (o mouse, o foco ou o toque): o que dá para criar nele aparece ao lado (no celular, embaixo dele)
export function showSub() {
  const el = document.getElementById('add-menu-list');
  if (!el || !S.add) return;
  el.querySelectorAll('.add-menu-app[aria-controls]').forEach(b => {
    const on = b.dataset.v === S.add.app, sub = document.getElementById(b.getAttribute('aria-controls'));
    b.classList.toggle('on', on);
    b.setAttribute('aria-expanded', on ? 'true' : 'false');
    sub.hidden = !on;
    if (on && getComputedStyle(sub).position === 'absolute') {  // ao lado: na altura do app, sem passar do fim da tela
      const top = el.querySelector('.add-menu-box').getBoundingClientRect().top;
      sub.style.top = `${Math.max(0, Math.min(b.offsetTop, innerHeight - top - sub.offsetHeight - 12))}px`;
    }
  });
}
/* Na Tela cheia o alto é do painel da CronologIA; o Adicionar de lá manda {painel: "adicionar", x, y, w, h} (o lugar do botão no quadro) e o menu de
   sempre abre embaixo dele. Outro toque fecha. */
export function addFromPanel(d, q) {
  if (S.add) { closeMenu(); return; }
  if (!canAdd(S.e)) return;
  const f = q.getBoundingClientRect(), n = v => (Number.isFinite(+v) ? +v : 0);
  S.add = { app: null, de: { left: f.left + n(d.x), top: f.top + n(d.y), width: n(d.w), height: n(d.h) } };
  menuChanged();
  // o toque foi dentro do quadro: o foco vem para o menu daqui (o Esc e as setas são deste documento)
  const c = document.querySelector('#add-menu-list .add-menu-box');
  if (c) { c.tabIndex = -1; c.focus({ preventScroll: true }); }
}
export function chooseApp(id) {
  if (!S.add || S.add.app === id) return;
  S.add.app = id;
  showSub();
}
/* O menu abre e fecha sem desenhar a tela de novo: o render da Conversa rola até a última mensagem, e quem subiu para ler perderia o
   lugar. */
export function menuChanged() {
  const b = $('#app [data-a="adicionar"]');
  if (b) b.setAttribute('aria-expanded', S.add ? 'true' : 'false');
  fixHistory();
  renderAdd();
}
export function closeMenu(focus) {
  S.add = null;
  menuChanged();
  const b = focus && $('#app [data-a="adicionar"]');
  if (b) b.focus();
}
// Com = {nome, salvou}: a janela abre com o nome escrito, e quem abriu sabe quando salvou
export function adNew(v, solo, with_) {
  const [app, kind] = String(v).split(':'), a = adApps(S.e).find(x => x.app === app), n = a && a.novos.find(x => x.tipo === kind);
  if (!n || !adCan(a)) return;
  if (a.tela) {
    // Volta, o menu de onde a janela saiu (o app aberto nele e, na Tela cheia, o lugar do botão do painel); Aberta pelo Adicionar de uma linha do
    // Hoje nos apps (solo), fecha sem abrir o menu
    const back = solo ? null : { app: a.app, de: S.add && S.add.de };
    S.add = null;
    S.novo = { app: a.app, nome: a.nome, tipo: kind, rotulo: n.nome, src: `${a.tela}/?novo=${encodeURIComponent(kind)}&janela=1${with_ ? `&nome=${encodeURIComponent(with_.nome)}` : ''}`, salvou: with_ && with_.salvou, pronto: false, volta: back };
    renderNew();
    render();
    return;
  }
  // Sem a tela (o app ainda não foi aberto desde que instalou), abre o próprio app, já na janela do cadastro. A entrada do menu fica no
  // histórico, sem a marca dele, e o app abre no mesmo toque: depois de um Voltar, sem toque, o Chrome pularia essa entrada, e o Voltar do
  // outro app sairia do CorrerIA
  const href = `${a.painel}/novo/${encodeURIComponent(kind)}`;
  S.add = null;
  if (history.state && history.state.painel) {
    const { painel: dashboard, ...rest } = history.state;
    history.replaceState(rest, '');
  }
  render();
  if (!goInHA(href)) location.href = href;
}
// no computador, o quadro na altura do que há dentro, a cada 250 ms depois do pronto (um campo que abre lá muda a altura
// daqui); no celular, a tela toda
function measureNew() {
  const el = document.getElementById('add-menu-window'), q = el && el.querySelector('iframe'), box = el && el.querySelector('.add-menu-board');
  if (!q || !box) return;
  const h = matchMedia('(min-width: 1000px)').matches ? visibleHeight(q) : 0;
  box.style.height = h > 0 ? `${h}px` : '';
}
/* Por um app fechado responde o Home Assistant, com uma página de erro que chega no quadro como se fosse a dele. Quem abriu de verdade
   diz «pronto»; sem o «pronto», pergunta-se aqui, para a janela não ficar em «Abrindo…» nem a Tela cheia em branco */
export async function answers(url) {
  const c = new AbortController(), t = setTimeout(() => c.abort(), 10000);
  // só a resposta interessa: o resto da página (mais de 1 MB no EconomIA) não vem
  try { return (await fetch(url, { cache: 'no-store', signal: c.signal })).ok; } catch { return false; } finally { clearTimeout(t); c.abort(); }
}
const noAnswer = N => `O ${N.nome} não respondeu agora. Espere um pouco e tente de novo.`;
// o app que não responde fecha a janela, com o aviso (e a volta ao menu); o que responde tem 30 s, depois de carregar, para abrir
function watchNew(N, q) {
  let didLoad = 0;
  q.addEventListener('load', () => { didLoad = didLoad || Date.now(); listenBlank(q); });
  const lookAt = async () => {
    if (S.novo !== N || N.pronto) return;
    const ok = await answers(N.src);
    if (S.novo !== N || N.pronto) return;
    if (ok && !(didLoad && Date.now() - didLoad > 30000)) { setTimeout(lookAt, 5000); return; }
    closeNew();
    toast(noAnswer(N));
  };
  setTimeout(lookAt, 3000);
}
export function renderNew() {
  const N = S.novo;
  let el = document.getElementById('add-menu-window');
  document.body.classList.toggle('with-new', !!N);
  if (!N) { if (el) el.remove(); return; }
  if (!el || el.dataset.src !== N.src) {
    if (el) el.remove();
    el = document.createElement('div');
    el.id = 'add-menu-window'; el.className = 'add-menu-window'; el.dataset.src = N.src;
    draw(html`<div class="add-menu-board" role="dialog" aria-modal="true" tabindex="-1" aria-label="${N.rotulo} · ${N.nome}">
        <p class="add-menu-opening">${ic(icApp(N.app))}Abrindo…</p><iframe src="${N.src}" title="${N.rotulo} no ${N.nome}"></iframe></div>`, el);
    document.body.appendChild(el);
    if (keyboard()) el.querySelector('.add-menu-board').focus({ preventScroll: true });
    watchNew(N, el.querySelector('iframe'));
  }
  el.classList.toggle('ready', !!N.pronto);
}
/* Fechada sem salvar, a janela do app volta para o menu de onde saiu, com o mesmo app aberto; salva (ou o app sem esse cadastro), fecha
   tudo. A entrada do menu no histórico ficou embaixo da janela: o Voltar seguinte fecha o menu. */
function closeNew(end) {
  const N = S.novo;
  if (!N) return;
  clearTimeout(N.espera);
  clearInterval(N.mede);
  S.novo = null;
  renderNew();
  if (!end && N.volta && canAdd(S.e)) S.add = { app: N.volta.app, de: N.volta.de };
  render();
  if (!keyboard()) return;
  const b = S.add ? $(`#add-menu-list .add-menu-app[data-v="${N.volta.app}"]`) : $('#app [data-a="adicionar"]');
  if (b) b.focus();
}
/* O app caiu com a janela aberta, e ela ficou em branco por cima de tudo: não sobra botão nem campo à vista na página de lá (a janela viva tem
   sempre o X), ou o que está no quadro já nem é uma página daqui */
function newBlank(q) {
  let d = null;
  try { d = q.contentDocument; } catch { /* outra origem */ }
  if (!d || !d.body) return true;
  const lives = r => [...r.querySelectorAll('*')].some(x => (x.shadowRoot && lives(x.shadowRoot))
    || (x.matches('button, input, textarea, select, a[href]') && x.getClientRects().length > 0 && getComputedStyle(x).visibility !== 'hidden'));
  return !lives(d);
}
// o Voltar, o Esc e o toque fora: a janela do app decide (pode perguntar se salva); quem não disse pronto fecha em 3 s, e a que
// ficou em branco, em 4 s, com o aviso (o app que ainda grava manda em 3 s que não salvou)
export function requestCloseNew() {
  const N = S.novo, q = $('#add-menu-window iframe');
  if (!N) return;
  try { q.contentWindow.postMessage({ novo: 'fechar' }, location.origin); } catch { /* o quadro ainda não abriu */ }
  if (N.espera) return;
  N.espera = setTimeout(() => {
    N.espera = null;
    if (S.novo !== N || (N.pronto && !newBlank(q))) return;
    closeNew();
    if (N.pronto) toast(noAnswer(N));
  }, N.pronto ? 4000 : 3000);
}
// Com o foco no quadro em branco, o Esc e o toque (no celular, ele é a tela toda) vão para lá, onde ninguém ouve
const onBlank = ev => {
  const N = S.novo, q = $('#add-menu-window iframe');
  if (N && N.pronto && q && (ev.type === 'click' || ev.key === 'Escape') && newBlank(q)) requestCloseNew();
};
function listenBlank(q) {
  try { ['click', 'keydown'].forEach(t => q.contentWindow.addEventListener(t, onBlank, true)); } catch { /* outra origem */ }
}
window.addEventListener('message', ev => {
  const N = S.novo, q = $('#add-menu-window iframe'), d = ev.data;
  if (!N || !q || ev.source !== q.contentWindow || ev.origin !== location.origin || !d || typeof d !== 'object') return;
  if (d.novo === 'pronto') {
    N.pronto = true;
    clearTimeout(N.espera); N.espera = null;
    renderNew();
    measureNew();
    clearInterval(N.mede);
    N.mede = setInterval(measureNew, 250);
    // O foco que o app já pôs num campo dele fica: o focus no quadro tirava, e o Esc não chegava à janela de lá
    if (keyboard() && document.activeElement !== q) q.focus();
  } else if (d.novo === 'salvo') {
    closeNew(true);
    if (N.salvou) N.salvou(); else toast(`Salvo no ${N.nome}`);
    if (inNow()) loadNow(true);  // O Hoje nos apps já com o que acabou de entrar
  } else if (d.novo === 'adicionado') {
    // O Adicionar e abrir outro do app gravou um e a janela dele ficou aberta, limpa, para o próximo: o aviso e o Hoje de novo, sem fechar o quadro
    toast(`Adicionado no ${N.nome}`);
    if (inNow()) loadNow(true);
  } else if (d.novo === 'fechou') {
    closeNew(d.erro === 'tipo');
    if (d.erro === 'tipo') toast(`O ${N.nome} não tem esse cadastro. Atualize o módulo.`);
    else if (d.erro === 'salvar') toast(`O ${N.nome} não salvou. Tente de novo.`);  // A janela de lá fechou antes de gravar, e não gravou
  }
});
document.addEventListener('pointerover', ev => {
  const b = ev.pointerType === 'mouse' && ev.target.closest && ev.target.closest('#add-menu-list .add-menu-app[aria-controls]');
  if (b && S.add && S.add.app !== b.dataset.v) { chooseApp(b.dataset.v); S.add.peloMouse = true; }
});
// o app aberto antes do toque (o foco do toque já abre o app, e o clique do mesmo toque não pode fechar); O que o mouse acabou de abrir ao passar
// (numa janela estreita, o que criar embaixo do app) também não fecha no primeiro clique
document.addEventListener('pointerdown', ev => {
  const b = ev.target.closest && ev.target.closest('#add-menu-list .add-menu-app[aria-controls]');
  if (b && S.add) { S.add.antes = S.add.peloMouse ? null : S.add.app; S.add.peloMouse = false; }
}, true);
document.addEventListener('focusin', ev => {
  const b = ev.target.closest && ev.target.closest('#add-menu-list .add-menu-app[aria-controls]');
  if (b) chooseApp(b.dataset.v);
});
window.addEventListener('resize', () => { if (S.add) renderAdd(); });
// antes do keyboard-keys.js (registrado depois, no fim): o Esc fecha a janela do app (ou o menu), e as setas para o lado passam
// do app para o que criar nele e de volta (para cima e para baixo, o keyboard-keys.js anda em cada lista)
/* A tecla «/» leva ao Procurar da tela, como no ResolvIA; sem ele, ao das conversas (com o menu recolhido, ele abre). Não vale com uma janela aberta
   nem enquanto se escreve. */
document.addEventListener('keydown', ev => {
  if (ev.key !== '/' || ev.ctrlKey || ev.metaKey || ev.altKey || ev.defaultPrevented || S.novo || S.add || S.cheia || (window.__selectSheet && window.__selectSheet.isOpen())) return;
  if ((ev.target.closest && ev.target.closest('input, textarea, select, [contenteditable]')) || [...document.querySelectorAll('[role=dialog]')].some(d => d.offsetWidth)) return;
  ev.preventDefault();
  const field = () => [...document.querySelectorAll('#app input[type=search]'), ...document.querySelectorAll('#sidebar input[type=search]')].find(i => i.offsetWidth);
  if (!field() && SHORT && lateral()) foldSide();
  const c = field(); if (c) { c.focus(); c.select(); }
});
window.addEventListener('keydown', ev => {
  if (ev.key === 'Escape' && (S.novo || S.add)) {
    ev.preventDefault(); ev.stopImmediatePropagation();
    if (S.novo) requestCloseNew(); else closeMenu(true);
    return;
  }
  if (!S.add || (ev.key !== 'ArrowLeft' && ev.key !== 'ArrowRight')) return;
  const a = document.activeElement, sub = a && a.closest && a.closest('.add-menu-sub');
  const target = sub ? document.querySelector(`#add-menu-list [aria-controls="${sub.id}"]`)
    : a && a.matches && a.matches('.add-menu-app[aria-controls]') ? document.querySelector(`#${a.getAttribute('aria-controls')} .add-menu-op`) : null;
  if (!target) return;
  ev.preventDefault(); ev.stopImmediatePropagation();
  document.documentElement.setAttribute('data-focus', 'teclado');
  target.focus();
}, true);
/* Com o painel da CronologIA que tem cabeçalho, os botões da Conversa e do Sair ficam no alto dele, e a Conversa aberta toma o lugar da
   folha. O painel diz onde ({painel: 'lugar', x, y, w, h}) e avisa o toque ({painel: 'conversa' | 'sair'}); daqui vai se a Conversa está
   aberta ou tem resposta nova ({conversa: {aberta, novidade, novas}}). Só as mensagens do quadro, da mesma origem. */
export const panelHdr = () => !!(S.cheia && S.e && S.e.painel_cabecalho);
