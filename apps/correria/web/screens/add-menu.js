/* O menu Adicionar. */
import { $, IC, esc, ic } from "../components/icons.js";
import { acertarHistorico } from "../core/navigation.js";
import { render } from "../core/render.js";
import { S, lateral } from "../core/state.js";
import { marcaNome } from "../shared/about.js";
import { alturaDentro } from "../shared/frame-size.js";
import { irNoHA } from "../shared/go-to-panel.js";
import { focoDe, teclado, voltarFoco } from "../shared/keep-focus.js";
import { CURTO, dobrarLado } from "../shared/side-menu.js";
import { toast } from "../shared/toast.js";
import { carregarAgora, icApp, naAgora } from "./home.js";
import { rondasOn } from "./rounds-ask.js";

/* ----------: o Adicionar pelo CorrerIA. O botão laranja do alto (`botaoAdicionar`, ao lado do Tela cheia) abre o menu (`#nv-menu`, fora do `#app`)
   com os 7 apps da família (o `adicionar` do /api/estado): os ligados com o que criar, habilitados; os outros, apagados. Passar o mouse, o foco ou
   um toque num app mostra ao lado (no celular, embaixo) o que dá para criar nele; o clique abre a janela do próprio app (`#nv-janela`: o
   `<tela>/?novo=<tipo>&janela=1` num quadro) ou, sem a `tela`, leva ao app (`/app/<slug>/novo/<tipo>`, como o `abrir-app`). A janela avisa por
   postMessage (só do quadro e da mesma origem): `pronto` tira o «Abrindo…», `salvo` fecha com o «Salvo no <App>», `fechou` fecha. O Voltar, o Esc e
   o toque fora mandam {novo: 'fechar'} e esperam o `fechou` ou o `salvo` (o app pode perguntar «Salvar as mudanças?»); um app que não disse `pronto`
   (não abriu, de antes) fecha em 3 s. */
export const adApps = e => (e && e.adicionar) || [];
export const temAdicionar = e => adApps(e).some(a => a.ligado) || adCorrerIA(e).length > 0;
// O próprio CorrerIA no menu, com o Quadro (enquanto cabe mais um) e a Ronda (com as Rondas ligadas); fora da Tela cheia e, como o resto do
// Adicionar, com algum app ligado
function adCorrerIA(e) {
  if (!e || S.cheia || !(e.apps || []).length) return [];
  const Q = e.quadro, out = [];
  if (Q && Q.disponivel && (Q.listas || []).length < Q.max_listas) out.push({ a: 'qd-nova', nome: 'Quadro', ic: 'gauge' });
  if (rondasOn(e)) out.push({ a: 'rd-editar', nome: 'Ronda', ic: 'ronda' });
  return out;
}
export const adPode = a => !!(a.ligado && a.novos.length && (a.tela || a.painel));
const adPorque = a => (!a.ligado ? 'Integração desligada' : !a.novos.length ? 'Atualize o app' : 'Abra pelo Home Assistant');
/* Nas Rondas, o Adicionar é a Nova ronda; nos Quadros, o Novo quadro (enquanto cabe mais um); nas outras telas, o menu dos apps. O `data-aqui` leva
   a ação (o clique e o F2). */
function addAqui(e) {
  if (S.tela === 'rondas') return { a: 'rd-editar', nome: 'Nova ronda' };
  // O + do alto faz a Nova conversa
  if (S.tela === 'conversas') return { a: 'ch-nova', nome: 'Nova conversa' };
  const Q = e && e.quadro;
  if (S.tela === 'quadros' && Q && Q.disponivel && Q.listas.length < Q.max_listas) return { a: 'qd-nova', nome: 'Novo quadro' };
  return null;
}
// o Adicionar da tela à vista (fora da Tela cheia com o alto do painel): a Nova <coisa> do fim só com a lista vazia
export const comAddAqui = e => !cabPainel() && !!addAqui(e);
// O Procurar na casa toda. No computador, ele fica na barra lateral
export const comProcurar = e => !!(e && e.procurar && e.procurar.on && e.procurar.apps.length);
export const botaoProcurar = e => (comProcurar(e) && !lateral() && !S.cheia ? `<button class="bt-icone" data-a="tela-procurar" aria-label="Procurar" title="Procurar">${ic('busca')}</button>` : '');
export function botaoAdicionar(e) {
  // Na Tela cheia com o alto do painel (cabPainel), o Adicionar é o dele, não o da Conversa
  if (cabPainel()) return '';
  const aq = addAqui(e);
  if (!aq && !temAdicionar(e)) return '';
  const nome = lateral();  // no computador, o + e o nome; no celular, só o +
  const faz = aq ? `data-aqui="${aq.a}" data-v="" aria-label="Adicionar: ${aq.nome.toLowerCase()}" title="${aq.nome}"`
    : `aria-haspopup="true" aria-expanded="${S.add ? 'true' : 'false'}" aria-label="Adicionar" title="Adicionar"`;
  return `<button class="bt-icone bt-add${nome ? ' bt-nome' : ''}" data-a="adicionar" ${faz}>${ic('plus')}${nome ? '<span>Adicionar</span>' : ''}</button>`;
}
function menuAdicionar(e) {
  const L = adApps(e);
  const linha = a => {
    const cara = `<span class="nv-ic">${ic(icApp(a.app))}</span>`;
    if (!adPode(a)) return `<button class="nv-app" data-a="nv-app" data-v="${esc(a.app)}" disabled>${cara}<span class="nv-t"><b>${marcaNome(a.nome)}</b><small>${adPorque(a)}</small></span></button>`;
    return `<button class="nv-app" data-a="nv-app" data-v="${esc(a.app)}" aria-expanded="false" aria-controls="nv-sub-${esc(a.app)}">${cara}<span class="nv-t"><b>${marcaNome(a.nome)}</b></span>${ic('chev', 'ic-s nv-seta')}</button>
        <div class="nv-sub" id="nv-sub-${esc(a.app)}" role="group" aria-label="Adicionar no ${esc(a.nome)}" hidden>${a.novos.map(n => `<button class="nv-op" data-a="ad-novo" data-v="${esc(a.app)}:${esc(n.tipo)}">${ic(IC[n.ic] ? n.ic : icApp(a.app), 'ic-s')}<span>${esc(n.nome)}</span></button>`).join('')}</div>`;
  };
  const cor = adCorrerIA(e), proprio = cor.length ? `<button class="nv-app" data-a="nv-app" data-v="correria" aria-expanded="false" aria-controls="nv-sub-correria"><span class="nv-ic">${ic(icApp('correria'))}</span><span class="nv-t"><b>${marcaNome('CorrerIA')}</b></span>${ic('chev', 'ic-s nv-seta')}</button>
        <div class="nv-sub" id="nv-sub-correria" role="group" aria-label="Adicionar no CorrerIA" hidden>${cor.map(n => `<button class="nv-op" data-a="nv-correria" data-v="${n.a}">${ic(n.ic, 'ic-s')}<span>${n.nome}</span></button>`).join('')}</div>` : '';
  return `<div class="nv-caixa" role="dialog" aria-label="Adicionar"><div class="nv-lista" role="group" aria-label="Apps">${proprio}${L.filter(adPode).map(linha).join('')}${L.filter(a => !adPode(a)).map(linha).join('')}</div></div>`;
}
export function pintarAdd() {
  let el = document.getElementById('nv-menu');
  // Aberto pelo Adicionar do painel da Tela cheia (S.add.de, o lugar do botão de lá na tela), o menu vai embaixo dele
  const de = S.add && S.add.de && S.cheia && cabPainel() ? S.add.de : null;
  const b = S.add && !de && $('#app [data-a="adicionar"]');
  if (!b && !de) { S.add = null; if (el) el.remove(); return; }  // fechado (ou o botão saiu da tela: a Conversa recolheu)
  if (!el) { el = document.createElement('div'); el.id = 'nv-menu'; el.className = 'nv-fundo'; document.body.appendChild(el); }
  const html = menuAdicionar(S.e);
  if (el.desenho !== html) { const f = focoDe(el); el.innerHTML = html; el.desenho = html; if (f) voltarFoco(el, f); }
  const r = de ? { bottom: de.top + de.height, right: de.left + de.width } : b.getBoundingClientRect(), c = el.querySelector('.nv-caixa');
  c.style.top = `${Math.round(r.bottom + 8)}px`;
  c.style.right = `${Math.max(8, Math.round(innerWidth - r.right))}px`;
  mostrarSub();
}
// o app escolhido (o mouse, o foco ou o toque): o que dá para criar nele aparece ao lado (no celular, embaixo dele)
export function mostrarSub() {
  const el = document.getElementById('nv-menu');
  if (!el || !S.add) return;
  el.querySelectorAll('.nv-app[aria-controls]').forEach(b => {
    const on = b.dataset.v === S.add.app, sub = document.getElementById(b.getAttribute('aria-controls'));
    b.classList.toggle('on', on);
    b.setAttribute('aria-expanded', on ? 'true' : 'false');
    sub.hidden = !on;
    if (on && getComputedStyle(sub).position === 'absolute') {  // ao lado: na altura do app, sem passar do fim da tela
      const topo = el.querySelector('.nv-caixa').getBoundingClientRect().top;
      sub.style.top = `${Math.max(0, Math.min(b.offsetTop, innerHeight - topo - sub.offsetHeight - 12))}px`;
    }
  });
}
/* Na Tela cheia o alto é do painel da CronologIA; o Adicionar de lá manda {painel: "adicionar", x, y, w, h} (o lugar do botão no quadro) e o menu de
   sempre abre embaixo dele. Outro toque fecha. */
export function adicionarDoPainel(d, q) {
  if (S.add) { fecharMenu(); return; }
  if (!temAdicionar(S.e)) return;
  const f = q.getBoundingClientRect(), n = v => (Number.isFinite(+v) ? +v : 0);
  S.add = { app: null, de: { left: f.left + n(d.x), top: f.top + n(d.y), width: n(d.w), height: n(d.h) } };
  mudouMenu();
  // o toque foi dentro do quadro: o foco vem para o menu daqui (o Esc e as setas são deste documento)
  const c = document.querySelector('#nv-menu .nv-caixa');
  if (c) { c.tabIndex = -1; c.focus({ preventScroll: true }); }
}
export function escolherApp(id) {
  if (!S.add || S.add.app === id) return;
  S.add.app = id;
  mostrarSub();
}
/* O menu abre e fecha sem desenhar a tela de novo; o render da Conversa rola a lista até a última mensagem, e quem tinha subido para ler perdia o
   lugar. Muda só o aria-expanded do botão, a entrada do histórico e o menu. */
export function mudouMenu() {
  const b = $('#app [data-a="adicionar"]');
  if (b) b.setAttribute('aria-expanded', S.add ? 'true' : 'false');
  acertarHistorico();
  pintarAdd();
}
export function fecharMenu(foco) {
  S.add = null;
  mudouMenu();
  const b = foco && $('#app [data-a="adicionar"]');
  if (b) b.focus();
}
// Com = {nome, salvou}: a janela abre com o nome escrito, e quem abriu sabe quando salvou
export function adNovo(v, solo, com) {
  const [app, tipo] = String(v).split(':'), a = adApps(S.e).find(x => x.app === app), n = a && a.novos.find(x => x.tipo === tipo);
  if (!n || !adPode(a)) return;
  if (a.tela) {
    // Volta, o menu de onde a janela saiu (o app aberto nele e, na Tela cheia, o lugar do botão do painel); Aberta pelo Adicionar de uma linha do
    // Hoje nos apps (solo), fecha sem abrir o menu
    const volta = solo ? null : { app: a.app, de: S.add && S.add.de };
    S.add = null;
    S.novo = { app: a.app, nome: a.nome, tipo, rotulo: n.nome, src: `${a.tela}/?novo=${encodeURIComponent(tipo)}&janela=1${com ? `&nome=${encodeURIComponent(com.nome)}` : ''}`, salvou: com && com.salvou, pronto: false, volta };
    pintarNovo();
    render();
    return;
  }
  // sem a tela (o app ainda não foi aberto desde que instalou): o próprio app, já com a janela do cadastro aberta. A entrada do menu fica, sem a
  // marca dele (um history.back levaria a página em volta de volta para cá), e o app vai no mesmo toque; antes, ia depois do Voltar, sem um toque, e
  // o Chrome pulava essa entrada: o Voltar do outro app saía do CorrerIA
  const href = `${a.painel}/novo/${encodeURIComponent(tipo)}`;
  S.add = null;
  if (history.state && history.state.painel) {
    const { painel, ...resto } = history.state;
    history.replaceState(resto, '');
  }
  render();
  if (!irNoHA(href)) location.href = href;
}
// no computador, o quadro na altura do que há dentro, a cada 250 ms depois do pronto (um campo que abre lá muda a altura
// daqui); no celular, a tela toda
function medirNovo() {
  const el = document.getElementById('nv-janela'), q = el && el.querySelector('iframe'), box = el && el.querySelector('.nv-quadro');
  if (!q || !box) return;
  const h = matchMedia('(min-width: 1000px)').matches ? alturaDentro(q) : 0;
  box.style.height = h > 0 ? `${h}px` : '';
}
/* 1.170.1 (achado com um app fechado): a janela do Adicionar ficava em «Abrindo…» para sempre, e a Tela cheia abria toda em
   branco, sem texto nem botão, e continuava assim depois de o CronologIA voltar. Por um app fechado responde o Home Assistant, com
   uma página de erro que chega no quadro como se fosse a dele; quem abriu de verdade diz «pronto». Sem o «pronto», pergunta-se */
export async function responde(url) {
  const c = new AbortController(), t = setTimeout(() => c.abort(), 10000);
  // só a resposta interessa: o resto da página (mais de 1 MB no EconomIA) não vem
  try { return (await fetch(url, { cache: 'no-store', signal: c.signal })).ok; } catch { return false; } finally { clearTimeout(t); c.abort(); }
}
const naoRespondeu = N => `O ${N.nome} não respondeu agora. Espere um pouco e tente de novo.`;
// o app que não responde fecha a janela, com o aviso (e a volta ao menu); o que responde tem 30 s, depois de carregar, para abrir
function vigiarNovo(N, q) {
  let carregou = 0;
  q.addEventListener('load', () => { carregou = carregou || Date.now(); ouvirEmBranco(q); });
  const olhar = async () => {
    if (S.novo !== N || N.pronto) return;
    const ok = await responde(N.src);
    if (S.novo !== N || N.pronto) return;
    if (ok && !(carregou && Date.now() - carregou > 30000)) { setTimeout(olhar, 5000); return; }
    fecharNovo();
    toast(naoRespondeu(N));
  };
  setTimeout(olhar, 3000);
}
export function pintarNovo() {
  const N = S.novo;
  let el = document.getElementById('nv-janela');
  document.body.classList.toggle('com-novo', !!N);
  if (!N) { if (el) el.remove(); return; }
  if (!el || el.dataset.src !== N.src) {
    if (el) el.remove();
    el = document.createElement('div');
    el.id = 'nv-janela'; el.className = 'nv-jn'; el.dataset.src = N.src;
    el.innerHTML = `<div class="nv-quadro" role="dialog" aria-modal="true" tabindex="-1" aria-label="${esc(N.rotulo)} · ${esc(N.nome)}">
        <p class="nv-abrindo">${ic(icApp(N.app))}Abrindo…</p><iframe src="${esc(N.src)}" title="${esc(N.rotulo)} no ${esc(N.nome)}"></iframe></div>`;
    document.body.appendChild(el);
    if (teclado()) el.querySelector('.nv-quadro').focus({ preventScroll: true });
    vigiarNovo(N, el.querySelector('iframe'));
  }
  el.classList.toggle('pronto', !!N.pronto);
}
/* Fechada sem salvar (o Voltar, o X, o Cancelar, o toque fora), a janela do app volta para o menu de onde saiu, com o mesmo app aberto, como toda
   janela aberta de dentro de outra; salva (ou o app sem esse cadastro), fecha tudo. A entrada do menu no histórico ficou embaixo da janela, então o
   Voltar seguinte fecha o menu. */
function fecharNovo(fim) {
  const N = S.novo;
  if (!N) return;
  clearTimeout(N.espera);
  clearInterval(N.mede);
  S.novo = null;
  pintarNovo();
  if (!fim && N.volta && temAdicionar(S.e)) S.add = { app: N.volta.app, de: N.volta.de };
  render();
  if (!teclado()) return;
  const b = S.add ? $(`#nv-menu .nv-app[data-v="${N.volta.app}"]`) : $('#app [data-a="adicionar"]');
  if (b) b.focus();
}
/* O app caiu com a janela aberta, e ela ficou em branco por cima de tudo: não sobra botão nem campo à vista na página de lá (a janela viva tem
   sempre o X), ou o que está no quadro já nem é uma página daqui */
function novoEmBranco(q) {
  let d = null;
  try { d = q.contentDocument; } catch { /* outra origem */ }
  if (!d || !d.body) return true;
  const vive = r => [...r.querySelectorAll('*')].some(x => (x.shadowRoot && vive(x.shadowRoot))
    || (x.matches('button, input, textarea, select, a[href]') && x.getClientRects().length > 0 && getComputedStyle(x).visibility !== 'hidden'));
  return !vive(d);
}
// o Voltar, o Esc e o toque fora: a janela do app decide (pode perguntar se salva); quem não disse pronto fecha em 3 s, e a que
// ficou em branco, em 4 s, com o aviso (o app que ainda grava manda em 3 s que não salvou)
export function pedirFecharNovo() {
  const N = S.novo, q = $('#nv-janela iframe');
  if (!N) return;
  try { q.contentWindow.postMessage({ novo: 'fechar' }, location.origin); } catch { /* o quadro ainda não abriu */ }
  if (N.espera) return;
  N.espera = setTimeout(() => {
    N.espera = null;
    if (S.novo !== N || (N.pronto && !novoEmBranco(q))) return;
    fecharNovo();
    if (N.pronto) toast(naoRespondeu(N));
  }, N.pronto ? 4000 : 3000);
}
// Com o foco no quadro em branco, o Esc e o toque (no celular, ele é a tela toda) vão para lá, onde ninguém ouve
const noEmBranco = ev => {
  const N = S.novo, q = $('#nv-janela iframe');
  if (N && N.pronto && q && (ev.type === 'click' || ev.key === 'Escape') && novoEmBranco(q)) pedirFecharNovo();
};
function ouvirEmBranco(q) {
  try { ['click', 'keydown'].forEach(t => q.contentWindow.addEventListener(t, noEmBranco, true)); } catch { /* outra origem */ }
}
window.addEventListener('message', ev => {
  const N = S.novo, q = $('#nv-janela iframe'), d = ev.data;
  if (!N || !q || ev.source !== q.contentWindow || ev.origin !== location.origin || !d || typeof d !== 'object') return;
  if (d.novo === 'pronto') {
    N.pronto = true;
    clearTimeout(N.espera); N.espera = null;
    pintarNovo();
    medirNovo();
    clearInterval(N.mede);
    N.mede = setInterval(medirNovo, 250);
    // O foco que o app já pôs num campo dele fica: o focus no quadro tirava, e o Esc não chegava à janela de lá
    if (teclado() && document.activeElement !== q) q.focus();
  } else if (d.novo === 'salvo') {
    fecharNovo(true);
    if (N.salvou) N.salvou(); else toast(`Salvo no ${N.nome}`);
    if (naAgora()) carregarAgora(true);  // O Hoje nos apps já com o que acabou de entrar
  } else if (d.novo === 'adicionado') {
    // O Adicionar e abrir outro do app gravou um e a janela dele ficou aberta, limpa, para o próximo: o aviso e o Hoje de novo, sem fechar o quadro
    toast(`Adicionado no ${N.nome}`);
    if (naAgora()) carregarAgora(true);
  } else if (d.novo === 'fechou') {
    fecharNovo(d.erro === 'tipo');
    if (d.erro === 'tipo') toast(`O ${N.nome} não tem esse cadastro. Atualize o app.`);
    else if (d.erro === 'salvar') toast(`O ${N.nome} não salvou. Tente de novo.`);  // A janela de lá fechou antes de gravar, e não gravou
  }
});
document.addEventListener('pointerover', ev => {
  const b = ev.pointerType === 'mouse' && ev.target.closest && ev.target.closest('#nv-menu .nv-app[aria-controls]');
  if (b && S.add && S.add.app !== b.dataset.v) { escolherApp(b.dataset.v); S.add.peloMouse = true; }
});
// o app aberto antes do toque (o foco do toque já abre o app, e o clique do mesmo toque não pode fechar); O que o mouse acabou de abrir ao passar
// (numa janela estreita, o que criar embaixo do app) também não fecha no primeiro clique
document.addEventListener('pointerdown', ev => {
  const b = ev.target.closest && ev.target.closest('#nv-menu .nv-app[aria-controls]');
  if (b && S.add) { S.add.antes = S.add.peloMouse ? null : S.add.app; S.add.peloMouse = false; }
}, true);
document.addEventListener('focusin', ev => {
  const b = ev.target.closest && ev.target.closest('#nv-menu .nv-app[aria-controls]');
  if (b) escolherApp(b.dataset.v);
});
window.addEventListener('resize', () => { if (S.add) pintarAdd(); });
// antes do teclas.js (registrado depois, no fim): o Esc fecha a janela do app (ou o menu), e as setas para o lado passam
// do app para o que criar nele e de volta (para cima e para baixo, o teclas.js anda em cada lista)
/* A tecla «/» leva ao Procurar da tela, como no ResolvIA; sem ele, ao das conversas (com o menu recolhido, ele abre). Não vale com uma janela aberta
   nem enquanto se escreve. */
document.addEventListener('keydown', ev => {
  if (ev.key !== '/' || ev.ctrlKey || ev.metaKey || ev.altKey || ev.defaultPrevented || S.novo || S.add || S.cheia || (window.__selectSheet && window.__selectSheet.isOpen())) return;
  if ((ev.target.closest && ev.target.closest('input, textarea, select, [contenteditable]')) || [...document.querySelectorAll('[role=dialog]')].some(d => d.offsetWidth)) return;
  ev.preventDefault();
  const campo = () => [...document.querySelectorAll('#app input[type=search]'), ...document.querySelectorAll('#lado input[type=search]')].find(i => i.offsetWidth);
  if (!campo() && CURTO && lateral()) dobrarLado();
  const c = campo(); if (c) { c.focus(); c.select(); }
});
window.addEventListener('keydown', ev => {
  if (ev.key === 'Escape' && (S.novo || S.add)) {
    ev.preventDefault(); ev.stopImmediatePropagation();
    if (S.novo) pedirFecharNovo(); else fecharMenu(true);
    return;
  }
  if (!S.add || (ev.key !== 'ArrowLeft' && ev.key !== 'ArrowRight')) return;
  const a = document.activeElement, sub = a && a.closest && a.closest('.nv-sub');
  const alvo = sub ? document.querySelector(`#nv-menu [aria-controls="${sub.id}"]`)
    : a && a.matches && a.matches('.nv-app[aria-controls]') ? document.querySelector(`#${a.getAttribute('aria-controls')} .nv-op`) : null;
  if (!alvo) return;
  ev.preventDefault(); ev.stopImmediatePropagation();
  document.documentElement.setAttribute('data-foco', 'teclado');
  alvo.focus();
}, true);
/* Com a CronologIA 1.97.0 ou mais nova (painel_cabecalho), os botões da Conversa e do Sair ficam no alto do painel, sem a faixa daqui: o painel fica
   com a tela toda e a Conversa aberta toma o lugar da folha (o painel diz onde, {painel: 'lugar', x, y, w, h}); ele avisa o toque nos botões
   ({painel: 'conversa' | 'sair'}) e aqui se conta se a Conversa está aberta ou tem resposta nova ({conversa: {aberta, novidade, novas: quantas}}).
   Só as mensagens do quadro, da mesma origem. */
export const cabPainel = () => !!(S.cheia && S.e && S.e.painel_cabecalho);
