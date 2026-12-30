/* A tela Agora. */
import { askFor } from "../api/server.js";
import { modelRows } from "../components/ai-card.js";
import { capitalize } from "../components/ai-usage.js";
import { ic } from "../components/icons.js";
import { WAS_MISSING, ENABLE_APPS, cardAgain, toSee, came } from "../components/news-badge.js";
import { backupRow, googleLine, urgentRow } from "../components/quota.js";
import { render } from "../core/render.js";
import { S, lateral } from "../core/state.js";
import { hdr, foldAllBt } from "../core/theme.js";
import { PRODUCTS_LIST, brandName } from "../shared/about.js";
import { asText, html, nothing, chunks, svg } from "../shared/lit.js";
import { PALETTE } from "../shared/palette.js";
import { airText, isAirBad } from "./settings-services.js";
import { toast } from "../shared/toast.js";
import { addButton, findButton } from "./add-menu.js";
import { IC_RECURRING, IC_MODEL } from "./boards.js";
import { NO_CARDS, orderButton, loadHome, chartCards, homeError } from "./charts.js";
import { fullScreenButton } from "./chat.js";
import { boardsOn } from "./find-things.js";
import { govCard } from "./gov-emails.js";
import { eyebrowApp, screenTitle, screenTop } from "./more.js";
import { iaOn } from "./rounds-ask.js";
import { dataNotice, pendingItems } from "./settings.js";

/* ----------: a tela Agora. Sem a IA, é onde o app abre; com ela, a primeira linha do Mais. No alto, Hoje nos apps (a ferramenta agora de cada app);
   depois as listas ligadas do Quadro, as mesmas da Tela cheia (o Tempo, a energia, o Placar e as listas de sensores). Lê ao abrir e ao tocar de novo no
   ícone; com a tela aberta, nada muda sozinho. */
let readingNow = false, onCharts = false;
export function loadNow(newItem) {
  if (readingNow) return;
  readingNow = true;
  askFor('agora' + (newItem ? '?novo=1' : ''), { cache: 'no-store', priority: 'low' })
    .then(r => { S.ag = toSee(r); S.agEm = Date.now(); came('agora'); })
    .catch(err => { if (S.ag && !WAS_MISSING.agora) toast(err.message); WAS_MISSING.agora = err; })  // Com os de antes na tela, avisa uma vez
    .finally(() => { readingNow = false; if (inNow()) render(); });
}
export const inNow = () => !!S.e && (S.tela === 'agora' || (!S.tela && !iaOn(S.e)));
export function rereadCharts() {
  loadNow(true);
  if (S.e.apps.length) loadHome(true);
}
/* O render conta por aqui em que tela se está. Quem volta aos Gráficos lê de novo, com os números de antes à vista enquanto isso; na primeira
   vez, quem lê é o screenNow. */
export function arriveCharts() {
  const here = inNow(), arrived = here && !onCharts;
  onCharts = here;
  if (arrived && S.ag !== undefined) rereadCharts();
}
// pelo id (resolvia) ou pelo nome (ResolvIA); as etapas e as ferramentas da casa vêm com o nome Home Assistant. O InventarIA se apresenta como
// 'inventario', o id de sempre, e a tabela tem a pasta dele
export const icApp = id => {
  const n = id === 'inventario' ? 'inventaria' : String(id || '-').toLowerCase();
  return ['casa', 'home assistant'].includes(n) ? 'casa' : (PRODUCTS_LIST.find(p => p[0].toLowerCase() === n || p[1].toLowerCase().startsWith(n)) || [])[2] || 'layers';
};
// De, a escala da linha (a bateria e a umidade vão de 0 a 100), em vez do maior do quadro
const bar = (n, max, src) => { const t = src > 0 ? src : max; return n != null && t > 0 ? html`<span class="now-bar" aria-hidden="true"><i style="width:${Math.max(2, Math.min(100, Math.round((n / t) * 100)))}%"></i></span>` : ''; };
// O que é cada linha (o tipo que o app manda no agora) vira o ícone; sem o tipo (um app de antes), o ícone do app
const KIND_IC = { remedio: 'pill', rotina: 'spray-can', conta: 'receipt', manutencao: 'wrench', evento: 'calendar', tarefa: 'list-checks',
  lista: 'list-checks', compras: 'cart', repor: 'refresh', consumivel: 'package', garantia: 'shield', fatura: 'mail', aviso: 'alert',
  beneficio: 'gift', oportunidade: 'chart', saldo: 'wallet', bloco: 'book-open', serie: 'tv', filme: 'clapperboard', jogo: 'gamepad', livro: 'book',
  horas: 'clock', nota: 'receipt', novidade: 'sparkles', recall: 'alert', vacina: 'syringe', documento: 'id-card' };
export function todayAppsCard(A) {
  const app = a => html`<div class="now-app" data-app="${a.app}"><div class="now-app-h"><span class="rot-ic">${ic(icApp(a.app))}</span><b>${brandName(a.nome)}</b></div>
      <ul class="now-lines">${a.linhas.map(l => html`<li class=${l.tom || nothing}><span class="now-l-ic" aria-hidden="true">${ic(KIND_IC[l.tipo] || icApp(a.app))}</span><span class="now-t">${l.texto}</span>${l.detalhe ? html`<small>${l.detalhe}</small>` : ''}</li>`)}</ul>
      ${a.total > a.linhas.length ? html`<p class="now-more">e mais ${a.total - a.linhas.length}</p>` : ''}</div>`;
  // Em duas colunas no computador (.two-across). O app que não respondeu aparece com uma frase, em vez de sumir
  const missing = A.sem_resposta ? html`<p class="chart-${A.apps.length ? 'missing' : 'empty'}">${ic('info', 'ic-s')}${A.sem_resposta}</p>` : '';
  return html`<section class="card" id="ag-apps">${hdr('layers', 'Hoje nos módulos')}
      ${A.apps.length ? html`<div class="now-apps-cols${A.apps.length > 1 ? ' two-across' : ''}">${A.apps.map(app)}</div>` : ''}${missing}</section>`;
}
/* O desenho do placar da CronologIA (o _renderScoreboardNow): com duas pessoas, o duelo (a barra de cabo de guerra e a coroa em quem está na
   frente); com mais, o ranking. Uma cor do CorrerIA por pessoa, na ordem da CronologIA. O compacto: o ranking, sem a linha de baixo nem
   o prêmio */
const PERSON_COLOR = ['var(--accent)', '#5b8def', '#3fbf8f', '#b07cf0', '#e86f9a', '#4fb3d9', '#d9a441', '#8a94a2'];
export function scoreboardNowCard(p) {
  const P = p.placar, comp = p.tamanho === 'compacto', color = i => PERSON_COLOR[i % PERSON_COLOR.length];
  const folks = P.pessoas.map((x, i) => ({ ...x, i })), ord = [...folks].sort((a, b) => b.pontos - a.pontos);
  const leader = /^(empate|ningu)/i.test(P.lider || '') ? '' : P.lider || '';
  const av = (x, big) => html`<span class="score-av${big ? ' xl' : ''}" aria-hidden="true">${(x.nome.trim()[0] || '?').toUpperCase()}${big && x.nome === leader ? html`<span class="score-crown">${ic('coroa')}</span>` : ''}</span>`;
  let body;
  if (!comp && folks.length === 2) {
    const [a, b] = folks, lo = Math.min(0, a.pontos, b.pontos), gap = a.pontos - lo + (b.pontos - lo), part = gap ? (a.pontos - lo) / gap : 0.5;
    const side = x => html`<div class="score-side${x.nome === leader ? ' leader' : ''}" style="--c:${color(x.i)}">${av(x, true)}<b class="score-name">${x.nome}</b><span class="score-pts">${String(x.pontos)}</span></div>`;
    body = html`<div class="score-duel">${side(a)}<span class="score-x" aria-hidden="true">×</span>${side(b)}</div>
        <div class="score-stem" style="--a:${color(0)};--b:${color(1)}" role="img" aria-label="${a.nome} ${a.pontos} pontos, ${b.nome} ${b.pontos} pontos"><span style="width:${(part * 100).toFixed(1)}%"></span></div>`;
  } else {
    const max = Math.max(1, ...folks.map(x => x.pontos));
    body = html`<ul class="score-rank">${ord.map((x, n) => html`<li class=${x.nome === leader ? 'leader' : nothing} style="--c:${color(x.i)}"><span class="score-n">${n + 1}</span>${av(x)}<span class="score-m"><b>${x.nome}</b><span class="score-bar" aria-hidden="true"><i style="width:${Math.max(0, (x.pontos / max) * 100).toFixed(1)}%"></i></span></span><span class="score-pts">${String(x.pontos)}</span></li>`)}</ul>`;
  }
  const diff = ord[1] ? ord[0].pontos - ord[1].pontos : 0;
  const foot = comp ? '' : leader ? html`${ic('coroa', 'ic-s')}<span><b>${leader}</b> na frente${diff > 0 ? ` por ${diff} ${diff === 1 ? 'ponto' : 'pontos'}` : ''}</span>`
    : /^empate/i.test(P.lider || '') ? html`<span>Empatados</span>` : /^ningu/i.test(P.lider || '') ? html`<span>Ninguém pontuou</span>` : '';
  return html`<section class="card now-page${comp ? ' is-compact' : ''}" id="ag-${p.id}">${hdr('trofeu', p.titulo, P.periodo ? html`<small class="now-sub">${P.periodo}</small>` : '')}
      ${body}${foot ? html`<p class="score-footer">${foot}</p>` : ''}${P.premio && !comp ? html`<p class="now-prize">${ic('trofeu', 'ic-s')}${P.premio}</p>` : ''}</section>`;
}
// A condição do Home Assistant vira o ícone; de noite, o céu limpo é a lua
const WEATHER_IC = { sunny: 'sun', 'clear-night': 'moon', partlycloudy: 'cloud-sun', cloudy: 'cloud', fog: 'cloud-fog', rainy: 'cloud-rain',
  pouring: 'cloud-rain', 'lightning-rainy': 'cloud-lightning', lightning: 'cloud-lightning', snowy: 'cloud-snow', 'snowy-rainy': 'cloud-snow',
  hail: 'cloud-snow', windy: 'wind', 'windy-variant': 'wind', exceptional: 'alert' };
const degree = n => (n == null ? '' : `${n}°`);
function timeCard(p) {
  const T = p.tempo, a = T.agora, today = T.dias[0] && T.dias[0].nome === 'Hoje' ? T.dias[0] : null;
  const extra = [a.sensacao != null && a.sensacao !== a.temp ? `Sensação de ${a.sensacao}°` : '', a.umidade != null ? `Umidade ${a.umidade}%` : '',
    a.vento != null ? `Vento ${a.vento} ${asText(a.vento_un || 'km/h')}` : ''].filter(Boolean);
  const day = d => html`<li class=${d.chuva >= 50 ? 'raining' : nothing}><span class="weather-day">${d.curto}</span><span class="weather-icon" title="${d.texto}">${ic(WEATHER_IC[d.cond] || 'cloud')}</span>
        <span class="weather-max">${degree(d.max)}</span><span class="weather-min">${degree(d.min)}</span><span class="weather-rain">${d.chuva ? html`${ic('droplet', 'ic-s')}${d.chuva}%` : ''}</span></li>`;
  return html`<section class="card now-page now-weather" id="ag-${p.id}">${hdr(WEATHER_IC[a.cond] || 'sun', p.titulo)}
      <div class="weather-now"><span class="tp-ic" aria-hidden="true">${ic(WEATHER_IC[a.cond] || 'cloud')}</span>
        <div class="weather-num"><b>${a.temp != null ? html`${a.temp}<small>${T.un}</small>` : '–'}</b><span>${a.texto}</span></div>
        ${today && (today.max != null || today.min != null) ? html`<div class="weather-today"><span aria-label="Máxima">${ic('seta-cima', 'ic-s')}${degree(today.max)}</span><span class="mn" aria-label="Mínima">${ic('seta-baixo', 'ic-s')}${degree(today.min)}</span>${today.chuva ? html`<span class="ch">${ic('droplet', 'ic-s')}${today.chuva}%</span>` : ''}</div>` : ''}</div>
      ${extra.length ? html`<p class="weather-extra">${extra.join(' · ')}</p>` : ''}
      ${T.ar ? html`<p class="weather-air${isAirBad(T.ar) ? ' bad' : ''}">${ic('wind', 'ic-s')}<span>Ar: <b>${airText(T.ar)}</b>${T.ar.evitar ? html`<small>${T.ar.evitar}</small>` : ''}</span></p>` : ''}
      ${T.dias.length > 1 ? html`<ul class="weather-days" style="--n:${T.dias.length}">${T.dias.map(day)}</ul>` : ''}</section>`;
}
/* A rosca com o total no meio e, ao lado (embaixo no celular), cada parte com a cor, os watts e a porcentagem do total. O que não coube nas linhas
   (os menores) vira «Outros», em cinza. A cor de cada parte vem da ordem dos nomes, para não pular de cor quando o gasto muda. */
const EN_COLORS = ['ouro', 'turquesa', 'coral', 'indigo', 'verde', 'rosa', 'azul', 'laranja', 'lilas', 'menta', 'vermelho']
  .map(id => PALETTE.find(c => c.id === id));
const fmtW = w => (w >= 1000 ? `${(w / 1000).toFixed(2).replace('.', ',')} kW` : `${Math.round(w)} W`);
function energyCard(p) {
  const E = p.energia, parts = p.linhas.filter(l => !l.destaque && l.n > 0).map(l => ({ nome: l.nome, valor: l.valor, n: l.n, outros: l.nome === 'Outros' }));
  const grandTotal = parts.reduce((t, l) => t + l.n, 0), total = Math.max(E.total || 0, grandTotal), outside = total - grandTotal;
  if (outside >= Math.max(1, total * 0.005)) {
    const o = parts.find(l => l.outros);
    if (o) { o.n += outside; o.valor = fmtW(o.n); } else parts.push({ nome: 'Outros', valor: fmtW(outside), n: outside, outros: true });
  }
  parts.sort((x, y) => (x.outros - y.outros) || (y.n - x.n));
  const names = parts.filter(l => !l.outros).map(l => l.nome).sort((a, b) => a.localeCompare(b, 'pt'));
  const color = l => (l.outros ? 'var(--muted)' : EN_COLORS[names.indexOf(l.nome) % EN_COLORS.length].fill);
  const R = 52, C = 2 * Math.PI * R, gap = parts.length > 1 ? 2.2 : 0;
  let ini = 0;
  const arcs = total > 0 ? chunks(parts.map(l => {
    const size = (l.n / total) * C, d = Math.max(0.6, size - gap);
    const arc = svg`<circle cx="64" cy="64" r="${R}" stroke="${color(l)}" stroke-dasharray="${d.toFixed(2)} ${C.toFixed(2)}" stroke-dashoffset="${(-ini).toFixed(2)}"><title .textContent=${`${l.nome}: ${l.valor}`}></title></circle>`;
    ini += size;
    return arc;
  })) : '';
  const pct = l => { const v = (l.n / total) * 100; return v >= 10 || v === 0 ? `${Math.round(v)}%` : `${v.toFixed(1).replace('.', ',')}%`; };
  const [num, unit] = String(E.valor || fmtW(total)).split(' ');
  return html`<section class="card now-page now-en" id="ag-${p.id}">${hdr('zap', p.titulo)}
      <div class="en-dist">
        <div class="en-donut" role="img" aria-label="${p.titulo}: ${E.valor || fmtW(total)}">
          <svg viewBox="0 0 128 128" aria-hidden="true"><circle class="en-rail" cx="64" cy="64" r="${R}"/>${arcs}</svg>
          <div class="en-center"><b>${num}<small>${unit || ''}</small></b><span>agora</span></div>
        </div>
        <ul class="en-leg">${parts.map(l => html`<li class=${l.outros ? 'others' : nothing}><i style="--c:${color(l)}"></i><span class="en-n">${l.nome}</span><b>${l.valor}</b><span class="en-p">${pct(l)}</span>
          <span class="en-bar" aria-hidden="true"><s style="--c:${color(l)};width:${Math.max(1.5, Math.round((l.n / total) * 1000) / 10)}%"></s></span></li>`)}</ul>
      </div></section>`;
}
export const photoUrl = id => new URL('api/fotos/' + id, location.href).pathname;  // A cópia de uma foto do quadro Fotos
const SAMPLE_PHOTO = html`<svg class="board-preview-photo" viewBox="0 0 320 180" aria-hidden="true"><rect width="320" height="180" fill="#8fc7e8"/><circle cx="246" cy="46" r="20" fill="#ffd76a"/><path d="M0 132 78 62l54 50 44-36 144 84v20H0z" fill="#5c8f7b"/><path d="M0 150c70-22 150-18 320 6v24H0z" fill="#3f6f57"/></svg>`;
export function pageCard(p) {
  if (p.fotos) return html`<section class="card now-page" id="ag-${p.id}">${hdr('image', p.titulo)}${p.fotos.uma ? html`<img class="board-preview-photo" src="${photoUrl(p.fotos.uma)}" alt="Uma foto">` : SAMPLE_PHOTO}</section>`;  // Só a Prévia
  if (p.nasa) return html`<section class="card now-page" id="ag-${p.id}">${hdr('image', p.titulo)}${p.nasa.id ? html`<img class="board-preview-photo" src="${photoUrl(p.nasa.id)}" alt="${p.nasa.titulo}"><p class="board-preview-legend"><b>${p.nasa.titulo}</b>${p.nasa.credito ? html`<small>Crédito: ${p.nasa.credito}</small>` : ''}</p>` : SAMPLE_PHOTO}</section>`;
  if (p.tempo && p.tempo.agora) return timeCard(p);
  if (p.energia && p.linhas.some(l => l.n > 0)) return energyCard(p);
  const ns = p.linhas.filter(l => l.n != null).map(l => l.n), max = ns.length ? Math.max(...ns) : 0;
  const iconName = p.id === 'tempo' ? 'sun' : p.id === 'energia' || p.id === 'comodos' ? 'zap' : IC_MODEL[p.id] || IC_RECURRING[p.id] || 'gauge';  // O do quadro pronto
  if (p.estilo === 'cartoes' || (p.estilo === 'proprio' && p.vis === 'cartoes')) return html`<section class="card now-page" id="ag-${p.id}">${hdr(iconName, p.titulo)}${cardsQd(p)}</section>`;
  if (p.estilo === 'proprio' && VIS_DRAWING[p.vis]) return html`<section class="card now-page vis-page" id="ag-${p.id}">${hdr(iconName, p.titulo)}${VIS_DRAWING[p.vis](p)}</section>`;
  return html`<section class="card now-page" id="ag-${p.id}">${hdr(iconName, p.titulo)}
      <dl class="now-board${p.colunas > 1 ? ' cols' : ''}" style="--c:${p.colunas || 1}">${p.linhas.map(l => html`<div class="${l.destaque ? 'big' : ''}"><dt>${l.nome}</dt><dd>${valueQd(l)}</dd>${bar(l.n, max, l.de)}</div>`)}</dl></section>`;
}
/* A linha com partes (o Clima da casa) leva o ícone de cada uma (PART_IC); sem partes, o valor em texto */
const PART_IC = { temperatura: 'thermometer', umidade: 'droplet' };
/* O modo Cartões: cada linha vira um cartão com o ícone (o da linha, cartao.ic, ou o do quadro, p.ic), o nome, o grande (a temperatura,
   a bateria; sem ele, um valor curto) e o pequeno; a linha em destaque fica em cima, como o resumo. O ícone se mexe, a não ser com o
   «reduzir movimento» do aparelho. */
const CARD_IC = { ...KIND_IC, frio: 'snowflake', calor: 'sun', seco: 'droplet', vento: 'wind', auto: 'refresh', ligado: 'wind',
  temperatura: 'thermometer', umidade: 'droplet', luz: 'luz', porta: 'lock', trava: 'lock', bateria: 'battery', tocando: 'tv',
  sem_sinal: 'unlink', atualizar: 'refresh', combustivel: 'fuel', dinheiro: 'wallet', entrada: 'entra', saida: 'sai', energia: 'zap', sensor: 'gauge', voo: 'plane' };
const inSummary = l => (l.valor ? html`<span>${l.nome}</span><b>${l.valor}</b>` : html`<b>${l.nome}</b>`);  // O resumo que é uma frase só (as Cotas)
function cardsQd(p) {
  const emphasis = p.linhas.filter(l => l.destaque), rest = p.linhas.filter(l => !l.destaque);
  const letters = v => v.length + (v.match(/[mw%]/gi) || []).length / 2; // as largas (o W, o m e o %) contam por uma e meia
  const short = l => String(l.valor || '').length <= (/^-?R\$/.test(l.valor) ? 13 : 10), bigOf = l => String((l.cartao || {}).grande || (short(l) ? l.valor || '' : ''));
  const one = l => {
    const c = l.cartao || {}, k = CARD_IC[c.ic] ? c.ic : p.ic;
    const big = bigOf(l), small = c.pequeno || (short(l) ? '' : l.valor);
    return html`<div class="board-card${l.tom ? ` ${l.tom}` : ''}${k ? ` ic-${k}` : ''}"><span class="board-c-ic" aria-hidden="true">${ic(CARD_IC[k] || 'gauge')}</span>
        <span class="board-c-n">${l.nome}</span>${big ? html`<b class="board-c-g">${big}</b>` : ''}${c.titulo ? html`<span class="board-c-t">${c.titulo}</span>` : ''}
        ${small ? html`<span class="board-c-p">${small}</span>` : ''}</div>`;
  };
  return html`${emphasis.map(l => html`<p class="board-c-summary">${inSummary(l)}</p>`)}
      <div class="board-cards" style="--c:${p.colunas || 2};--n:${Math.max(4, ...rest.map(l => letters(bigOf(l))))}">${rest.map(one)}</div>`;
}
/* O desenho próprio de cada quadro pronto (estilo proprio; o servidor diz qual, vis). numeros: cada valor grande num quadrinho; barras:
   quanto cada um; estado: o que está ligado, aberto ou em casa; agenda: a hora à esquerda e a linha do dia; lista: o que fazer, com a
   faixa da cor do prazo; capas: os filmes, as séries, os jogos e os livros. O mesmo desenho está na Tela cheia (o _pnOwn da
   CronologIA): mudou aqui, muda lá. */
const VIS_ALERT = /destrancad|abert[ao]|desarmad|vazamento|fumaça|monóxido|sem resposta|regar|fraca|atrasad/i;
// O que está seguro ou em paz fica verde (trancado, fechado, armado, em casa, nenhum); destrancado e desarmado não entram (a letra antes)
const VIS_OK = /(^|[^\p{L}])(trancad|fechad|armad|em casa|tudo certo|nenhum)/iu;
const visSegs = v => String(v || '').split(' · ').map(x => x.trim()).filter(Boolean);
const visSummary = p => chunks(p.linhas.filter(l => l.destaque).map(l => html`<p class="vis-hero">${inSummary(l)}</p>`));
const visIcon = (l, p) => { const k = (l.cartao && CARD_IC[l.cartao.ic]) ? l.cartao.ic : p.ic; return CARD_IC[k] || 'gauge'; };
const visColor = name => { let h = 0; for (const ch of String(name)) h = (h * 31 + ch.charCodeAt(0)) >>> 0; return EN_COLORS[h % EN_COLORS.length].fill; };
const visInitials = name => String(name).replace(/^(o|a|os|as)\s+/i, '').split(/\s+/).filter(w => /^[\p{L}\p{N}]/u.test(w)).slice(0, 2).map(w => w[0].toUpperCase()).join('');
const VIS_DRAWING = {
  numeros: p => {
    const one = l => {
      const ps = Array.isArray(l.partes) ? l.partes.filter(x => x && x.texto) : [], sg = visSegs(l.valor), c = l.cartao || {};
      const big = c.grande || (ps[0] && ps[0].texto) || sg[0] || '', rest = c.pequeno || (ps.length ? ps.slice(1).map(x => x.texto) : sg.slice(1)).join(' · ');
      /* a letra pelo tamanho do número: o mais comprido do quadro cabe na largura do quadrinho (--k em cqi), e todos ficam do
         mesmo tamanho; o resumo, sozinho na largura toda */
      const k = l.destaque ? Math.min(40, Math.floor(190 / Math.max(4, big.length))) : 0;
      return html`<div class="vis-n${l.destaque ? ' hero' : ''}${l.tom ? ` ${l.tom}` : ''}" style=${k ? `--k:${k}` : nothing}><span class="vis-n-t">${ic(visIcon(l, p), 'ic-s')}<span>${l.nome}</span></span>
          <span class="vis-n-c"><b class="vis-n-g">${big}</b>${rest ? html`<small>${rest}</small>` : ''}</span></div>`;
    };
    const big = p.linhas.filter(l => !l.destaque).map(l => { const ps = Array.isArray(l.partes) ? l.partes.filter(x => x && x.texto) : [];
      return String((l.cartao && l.cartao.grande) || (ps[0] && ps[0].texto) || visSegs(l.valor)[0] || ''); });
    const k = Math.min(40, Math.floor(190 / Math.max(4, ...big.map(g => g.length))));
    return html`<div class="vis-num" style="--k:${k}">${p.linhas.map(one)}</div>`;
  },
  /* De, a escala da linha (a bateria, a umidade: de 0 a 100); ref, a marca de outro dia (o de ontem dos medidores), que entra na escala: um medidor
     só não enche mais a barra toda */
  barras: p => {
    const num = v => typeof v === 'number' && v >= 0;
    const ls = p.linhas.filter(l => !l.destaque), ns = ls.filter(l => num(l.n)).map(l => Math.max(l.n, num(l.ref) ? l.ref : 0)), max = ns.length ? Math.max(...ns) : 0;
    const pc = (v, t) => Math.min(100, Math.round((v / t) * 100));
    return html`${visSummary(p)}<ul class="vis-bar">${ls.map((l, k) => { const sg = visSegs(l.valor), t = l.de > 0 ? l.de : max;
      return html`<li class="${l.tom || ''}"><span class="vis-b-l"><span>${l.nome}</span><b>${sg[0] || ''}</b></span>${sg.length > 1 ? html`<small>${capitalize(sg.slice(1).join(' · '))}</small>` : ''}
          ${num(l.n) && t > 0 ? html`<span class="vis-b-t" aria-hidden="true"><i style="--c:${l.tom === 'atrasado' ? 'var(--danger)' : EN_COLORS[k % EN_COLORS.length].fill};width:${Math.max(2, pc(l.n, t))}%"></i>${num(l.ref) ? html`<u style="left:${pc(l.ref, t)}%"></u>` : ''}</span>` : ''}</li>`; })}</ul>`;
  },
  estado: p => {
    const ls = p.linhas.filter(l => !l.destaque);
    // O tom que o servidor manda decide (o Tocando agora manda o dele: o nome da música não é alerta); sem ele, as palavras: o alerta em vermelho, o
    // seguro em verde, o resto na cor do app
    const one = l => { const hue = l.tom || (VIS_ALERT.test(`${l.nome} ${l.valor}`) ? 'atrasado' : VIS_OK.test(l.valor) ? 'hoje' : '');
      return html`<li class="${hue === 'atrasado' ? 'warning' : hue === 'hoje' ? 'ok' : ''}"><i class="vis-dot" aria-hidden="true"></i><span><b>${l.nome}</b>${l.valor ? html`<small>${l.valor}</small>` : ''}</span></li>`; };
    const summary = chunks(p.linhas.filter(l => l.destaque).map(l => { const alert = VIS_ALERT.test(l.valor) && !/tudo|nenhum|em dia/i.test(l.valor);
      return html`<p class="vis-hero${ls.length ? '' : ' only'}${alert ? ' warning' : ''}"><span>${ls.length ? '' : ic(alert ? 'alert' : 'check', 'ic-s')}${l.nome}</span><b>${l.valor}</b></p>`; }));
    return chunks([summary, ls.length ? html`<ul class="vis-estimate">${ls.map(one)}</ul>` : '']);
  },
  agenda: p => html`${visSummary(p)}<ol class="vis-ag">${p.linhas.filter(l => !l.destaque).map(l => { const sg = visSegs(l.valor), h = String(sg[0] || '').replace(/^às\s+/i, '');
    return html`<li class="${l.tom || ''}"><span class="vis-ag-h">${h}</span><i class="vis-ag-p" aria-hidden="true"></i><span class="vis-ag-t"><b>${l.nome}</b>${sg.length > 1 ? html`<small>${sg.slice(1).join(' · ')}</small>` : ''}</span></li>`; })}</ol>`,
  lista: p => html`${visSummary(p)}<ul class="vis-lst">${p.linhas.filter(l => !l.destaque).map(l => { const sg = visSegs(l.valor), right = sg[0] && sg[0].length <= 14 && /R\$|\d/.test(sg[0]) && !/^(há|em|até|às)\b/i.test(sg[0]);
    return html`<li class="${l.tom || ''}"><span class="vis-l-ic" aria-hidden="true">${ic(visIcon(l, p), 'ic-s')}</span><span class="vis-l-t"><b>${l.nome}</b>${(right ? sg.slice(1) : sg).length ? html`<small>${(right ? sg.slice(1) : sg).join(' · ')}</small>` : ''}</span>${right ? html`<b class="vis-l-v">${sg[0]}</b>` : ''}</li>`; })}</ul>`,
  capas: p => html`${visSummary(p)}<div class="vis-covers">${p.linhas.filter(l => !l.destaque).map(l => html`<div class="vis-cover${l.tom ? ` ${l.tom}` : ''}" style="--c:${visColor(l.nome)}">
      <span class="vis-cover-art" aria-hidden="true">${ic(visIcon(l, p))}<b>${visInitials(l.nome)}</b></span><b class="vis-cover-n">${l.nome}</b>${l.valor ? html`<small>${l.valor}</small>` : ''}</div>`)}</div>`,
  // Cartão de embarque com contagem regressiva em destaque, rota ORIGEM ✈ DESTINO, linha picotada e terminal/portão; demais voos abaixo
  voo: p => {
    const ls = p.linhas.filter(l => l.voo);
    if (!ls.length) return html`<p class="vis-hero only"><span>${ic('plane', 'ic-s')}${(p.linhas[0] && (p.linhas[0].valor || p.linhas[0].nome)) || 'Nenhum voo acompanhado'}</span></p>`;
    const one = ls[0], v = one.voo, rest = ls.slice(1);
    const cls = one.tom === 'atrasado' ? ' warning' : one.tom === 'hoje' ? ' hoje' : '';
    const hasRoute = v.origem || v.destino;
    const meta = [
      v.data ? ['Data', v.data] : null,
      v.hora ? ['Partida', v.hora] : null,
      v.terminal ? ['Terminal', v.terminal] : null,
      v.portao ? ['Portão', v.portao, true] : null,
    ].filter(Boolean);
    return html`<div class="vis-flight${cls}">
        <div class="vis-flight-pass">
          <div class="vis-flight-top">
            <span class="vis-flight-code">${ic('plane', 'ic-s')}<b>${v.codigo}</b>${v.nota ? html`<em class="vis-flight-note">${v.nota}</em>` : ''}</span>
            <span class="vis-flight-st">${v.situacao || 'Programado'}</span>
          </div>
          <div class="vis-flight-time">
            <small>Embarque</small>
            <b>${v.falta}</b>
          </div>
          ${hasRoute ? html`<div class="vis-flight-route">
            <div class="vis-flight-pt"><b>${v.origem || '—'}</b>${v.origem_nome ? html`<span>${v.origem_nome}</span>` : ''}${v.hora ? html`<small>${v.hora}</small>` : ''}</div>
            <div class="vis-flight-track" aria-hidden="true"><i></i>${ic('plane', 'vis-flight-av')}<i></i></div>
            <div class="vis-flight-pt at-right"><b>${v.destino || '—'}</b>${v.destino_nome ? html`<span>${v.destino_nome}</span>` : ''}${v.chegada ? html`<small>${v.chegada}</small>` : ''}</div>
          </div>` : html`<div class="vis-flight-waiting">${ic('clock', 'ic-s')}<span>${v.data ? `Voo em ${v.data} · atualiza na véspera` : 'Aguardando dados do voo'}</span></div>`}
          ${meta.length ? html`<div class="vis-flight-perforation" aria-hidden="true"></div><div class="vis-flight-meta">${meta.map(([k, val, dest]) => html`<div class=${dest ? 'dest' : nothing}><span>${k}</span><b>${val}</b></div>`)}</div>` : ''}
        </div>
        ${rest.length ? html`<ul class="vis-flight-next">${rest.map(l => { const x = l.voo; const rt = x.origem && x.destino ? `${x.origem} → ${x.destino}` : x.destino || x.origem || x.data;
        return html`<li class=${l.tom || nothing}>${ic('plane', 'ic-s')}<span class="vis-vp-t"><b>${x.codigo}${x.nota ? ` · ${asText(x.nota)}` : ''}</b>${rt ? html`<small>${rt}${x.destino_nome ? ` (${asText(x.destino_nome)})` : ''}</small>` : ''}</span><b class="vis-vp-f">${x.falta}</b></li>`; })}</ul>` : ''}
      </div>`;
  },
};
function valueQd(l) {
  const ps = Array.isArray(l.partes) ? l.partes.filter(x => x && PART_IC[x.ic] && x.texto) : [];
  return ps.length ? chunks(ps.map(x => html`<span class="board-p">${ic(PART_IC[x.ic], 'ic-s')}${x.texto}</span>`)) : l.valor;
}
/* Os gráficos da casa, no fim dos Gráficos, dos números que cada app manda (a ferramenta indicadores). Cada um com a frase do bom ou do
   ruim e o «Abrir o <app>» onde agir; sem os números, o porquê. O servidor guarda 10 minutos: ao abrir, os guardados aparecem na
   hora e os de agora entram em seguida. A Saúde da casa que já está nos quadros não aparece duas vezes. */
export function screenNow(e, start) {
  if (S.ag === undefined) { S.ag = null; loadNow(); } else if (!readingNow && !S.agEm && !WAS_MISSING.agora) loadNow();
  if (S.casaG === undefined && e.apps.length) { S.casaG = null; loadHome().then(() => loadHome(true)); }
  const A = S.ag;
  const top = start ? html`<header class="header"><div class="header-l">${eyebrowApp()}<h1>${screenTitle('Gráficos')}</h1></div>
        <div class="header-bts">${findButton(e)}${fullScreenButton(e)}${addButton(e)}${lateral() || S.cheia ? '' : html`<button class="bt-icon" data-a="mais" aria-label="Mais" title="Mais">${ic('mais')}</button>`}</div></header>${pendingItems(e)}${dataNotice(e)}`
    // Com a barra lateral, os Gráficos vêm dela, sem o ‹ Mais
    : screenTop('Gráficos', lateral() ? '' : 'Mais');
  const missing = !A && !!WAS_MISSING.agora;  // Não carregou: o porquê no alto e, embaixo, o que veio (o Uso da IA, os da casa)
  const hasLeft = chunks([urgentRow(), backupRow(), googleLine(e), modelRows(e), govCard(e)]);  // e a do Google; E os e-mails do governo, sem a Conversa
  if (!A && !missing) return html`${top}${hasLeft}<p class="empty-text">Abrindo…</p>`;
  // Os da CronologIA só na Tela cheia; Na Ordem dos cartões, sem os escondidos
  const rows = chartCards(e, A || { paginas: [], apps: [], em_dia: [] }), cards = chunks(rows.filter(r => r.html && !r.off).map(r => r.html()));
  const concealedOnes = e.apps.length && rows.length && rows.every(r => r.off);  // A frase da família, a do Relatório
  const time = S.agEm ? new Date(S.agEm).toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' }) : '';
  return html`${top}${hasLeft}${missing ? cardAgain('agora') : ''}${cards ? html`${foldAllBt('.now-grid .card > .rot')}<div class="now-grid">${cards}</div>` : missing ? '' : concealedOnes ? html`<section class="card" id="ag-nada"><p class="empty-text">${NO_CARDS}</p></section>` : html`<div class="ch-empty now-empty"><p>${e.apps.length ? (boardsOn(e) ? 'Nada para mostrar. Escolha os quadros em Mais › Quadros.' : 'Nada para mostrar.') : `Nenhum módulo ligado. ${ENABLE_APPS}`}</p>
        <button class="btn out" data-a="ir-quadro">${e.apps.length && boardsOn(e) ? html`${ic('gauge', 'ic-s')}Quadros` : html`${ic('gear', 'ic-s')}Configurações`}</button></div>`}
      ${missing ? '' : homeError()}${cards && time ? html`<p class="now-in">Atualizado às ${time}</p>` : ''}
      ${rows.length ? orderButton('gr') : ''}`;
}
