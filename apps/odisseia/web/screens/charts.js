/* Os Gráficos. */
import { stashes } from "../components/fields.js";
import { card, top } from "../components/header.js";
import { withSide, openFilters, stored, stash, ic } from "../components/icons.js";
import { mosaicGrid } from "../components/mosaic.js";
import { render } from "../core/render.js";
import { NAMES, S, api } from "../core/state.js";
import { colorStyle } from "../core/theme.js";
import { todayISO, enabled, noClose } from "../helpers/format.js";
import { asText, html, doMerge, nothing, chunks } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { APP_ICON, didNotOpenCard, again, listNow } from "./home.js";
import { groupFilter, filtersSummary, opsKind } from "./search.js";

/* ---------- Mais, Configurações e Sobre */
// No computador, com a barra lateral à vista (`withSide`, o mesmo 1000 px do styles.css), o Mais deixa de fora a linha cuja tela já está na barra
// (`sideScreens`); no celular, tudo. Hoje a barra tem Agora, Buscar, Concluídos e Mais (e as situações, que abrem o Buscar): nenhuma linha do Mais
// se repete, e Categorias, Configurações e Sobre ficam. No celular também, a linha cuja tela está na barra de baixo (os Gráficos, sem guardar o que
// foi concluído)
/* ----------: os Gráficos e o Relatório do OdisseIA, no Mais (no computador, na barra lateral, e o Mais não repete). A conta é a do servidor
   (relatorio.py), a mesma do PDF e da ferramenta graficos. Trocar o filtro não pisca: o de antes fica à vista, apagado se a espera passa de 150 ms,
   até o novo chegar; o esqueleto só na primeira vez */
// As opções na ordem e com os nomes de todos os apps, mais o Outro, no fim
const G_PERIODS = [['mes', 'Este mês'], ['mes-passado', 'Mês passado'], ['90d', 'Últimos 3 meses'], ['ano', 'Este ano'], ['12m', 'Último ano'], ['tudo', 'Tudo']];
export const REL_ITEMS = 'odisseia-rel-itens';  // o Mostrar itens do Relatório (o aparelho lembra; desligado de início)
export const relItems = () => stored(REL_ITEMS) === '1';
export const screenGr = () => S.tela === 'graficos' || S.tela === 'relatorio';
function grQuery(rel) {
  const q = new URLSearchParams();
  q.set('periodo', S.gr.periodo);
  if (S.gr.periodo === 'outro') { q.set('de', S.gr.de); q.set('ate', S.gr.ate); }
  if (enabled().includes(S.gr.tipo)) q.set('tipo', S.gr.tipo);
  if (rel && relItems()) q.set('itens', '1');
  return q.toString();
}
// o PDF na cor do app: a cor (o fundo das barras) e a tinta (a que se lê no branco)
function pdfQuery() {
  const q = new URLSearchParams(grQuery(true)), st = document.documentElement.style;
  const color = st.getPropertyValue('--accent').trim(), ink = st.getPropertyValue('--accent-ink').trim();
  if (/^#[0-9a-f]{6}$/i.test(color)) q.set('cor', color);
  if (/^#[0-9a-f]{6}$/i.test(ink)) q.set('tinta', ink);
  return q.toString();
}
export function loadGr(force) {
  const g = S.gr, qs = grQuery(S.tela === 'relatorio'), rev = S.e.rev, day = S.e.hoje;
  if (!force && g.qs === qs && g.rev === rev && g.day === day && (g.dados || g.lendo || g.erro)) return;  // o erro fica até mudar o filtro, a lista ou o dia
  Object.assign(g, { qs, rev, day, lendo: true, erro: '' });
  api.get('graficos?' + qs).then(r => { if (g.qs === qs) { g.dados = r; g.lendo = false; if (screenGr()) render(); } })
    .catch(err => { if (g.qs === qs) { g.erro = err.message; g.lendo = false; if (screenGr()) render(); } });
}
// o Quantos de quantos: o anel de 44 px, o feito sobre o total; a parte (37%, 4,5%) vem do servidor, a mesma do PDF
export function ring(n) {
  const c = 2 * Math.PI * 15, v = Math.min(1, n.valor / Math.max(1, n.de));
  return html`<span class="progress-ring" role="img" aria-label="${n.valor} de ${n.de}"><svg viewBox="0 0 36 36" aria-hidden="true"><circle class="a-bg" cx="18" cy="18" r="15"/><circle class="a-fg" cx="18" cy="18" r="15" stroke-dasharray="${(v * c).toFixed(1)} ${c.toFixed(1)}" opacity="${Math.ceil(v)}"/></svg><b>${n.parte}</b></span>`;
}
// os números do resumo: o ícone num quadrado e o nome em cima, o número embaixo e uma linha curta
const numG = n => html`<div class="g-num${n.de != null ? ' with-ring' : ''}"><span class="g-num-ic" aria-hidden="true">${ic(n.icone)}</span><span class="g-num-n">${n.nome}</span><b>${n.valor}</b>${n.de != null ? ring(n) : ''}<small aria-hidden=${n.sub ? nothing : 'true'}>${n.sub || ''}</small></div>`;
// Cada gráfico dos Gráficos com a frase do bom ou do ruim (a bolinha na cor do sinal); a fila × concluídos com as duas colunas de cada mês; o que
// está parado com o Continuar (abre a ficha) e o Largar (tira da lista, depois do Sim), só nos Gráficos
const grSentence = g => g.frase ? html`<p class="g-phrase s-${g.sinal}"><i aria-hidden="true"></i><span>${g.frase}</span></p>` : '';
/* Nada dentro dos cartões dos Gráficos e do Relatório se toca; os que não couberam, só quantos */
const restG = n => n < 1 ? '' : html`<p class="g-more">e mais ${n}</p>`;
const grStopped = g => chunks([g.parados.length ? html`<ul class="g-idle-list">${g.parados.map(x => html`<li class="g-idle"><span class="g-idle-t">${ic(x.icone, 'ic-s')}<span><b>${x.nome}</b><small>${x.onde} · parado há ${x.ha}</small></span></span></li>`)}</ul>` : '', restG(g.n - g.parados.length)]);
function grPair(g) {
  const mx = Math.max(1, ...g.colunas.flatMap(c => [c.n, c.entrou])), alt = v => (v ? Math.max(4, Math.round(v / mx * 100)) : 0);
  const txt = c => `${c.rotulo}/${c.ano}: entraram ${c.entrou}, concluídos ${c.n}`;
  return html`<div class="g-cols pair" role="img" aria-label="${g.colunas.map(txt).join('; ')}">${g.colunas.map(c => html`<div class="g-col" title="${txt(c)}"><span class="g-col-t2"><i class="incoming" style="height:${alt(c.entrou)}%"></i><i style="height:${alt(c.n)}%"></i></span><span class="g-col-m">${c.rotulo}</span></div>`)}</div>
      <p class="g-legend"><span><i class="incoming"></i>Entraram ${g.entraram}</span><span><i></i>Concluídos ${g.total}</span></p>`;
}
// O gráfico ainda sem dados diz quando aparece, no lugar do desenho
const grBody = g => chunks([grSentence(g), g.vazio ? html`<p class="empty-text g-still">${g.vazio}</p>` : g.dupla ? grPair(g) : g.parados ? grStopped(g) : grBodyBefore(g)]);
function grBodyBefore(g) {
  // A bolinha na cor da pessoa com a inicial, o nome, a barra e quantos; o da frente marcado. Uma pessoa só, sem placar
  if (g.placar) {
    const unit = n => n === 1 ? g.unidade[0] : g.unidade[1], av = l => html`<span class="pav" aria-hidden="true">${l.nome.charAt(0).toUpperCase()}</span>`;
    if (g.linhas.length === 1) { const l = g.linhas[0]; return html`<div class="rank-one" style="${colorStyle(l.pcor)}">${av(l)}<b>${l.nome}</b><span class="rank-pts">${l.n}<small>${unit(l.n)}</small></span></div>`; }
    const mx = Math.max(1, ...g.linhas.map(l => l.n));
    return html`<div class="ranking">${g.linhas.map((l, i) => html`<div class="rank-row${l.lider ? ' front' : ''}" style="${colorStyle(l.pcor)}"><span class="rank-n">${i + 1}</span>${av(l)}<span class="rank-main"><b><span class="rank-name">${l.nome}</span>${l.lider ? html`<span class="rank-lead">Na frente</span>` : ''}</b><span class="rank-bar"><i style="width:${Math.max(4, Math.round(l.n / mx * 100))}%"></i></span></span><span class="rank-pts">${l.n}<small>${unit(l.n)}</small></span></div>`)}</div>`;
  }
  if (g.colunas) {  // os concluídos por mês, em colunas
    const mx = Math.max(1, ...g.colunas.map(c => c.n));
    return html`<div class="g-cols" role="img" aria-label="${g.colunas.map(c => `${c.rotulo} de ${c.ano}: ${c.n}`).join(', ')}">${g.colunas.map(c => html`<div class="g-col" title="${`${c.rotulo}/${c.ano}: ${c.n}`}"><span class="g-col-n">${c.n || ''}</span><span class="g-col-t"><i style="height:${c.n ? Math.max(4, Math.round(c.n / mx * 100)) : 0}%"></i></span><span class="g-col-m">${c.rotulo}</span></div>`)}</div>`;
  }
  const mx = Math.max(1, ...g.linhas.map(l => l.n));
  return html`<div class="report-bars">${g.linhas.map(l => html`<div class="report-bar${l.cor ? ' color' : l.cor === '' ? ' no' : ''}${l.n ? '' : ' zero'}" style=${l.cor ? colorStyle(l.cor) : nothing}><div class="report-bar-top"><b>${l.icone ? ic(l.icone, 'ic-s') : ''}${l.nome}</b><span>${l.n} · ${l.parte}</span></div>
      <div class="report-track"><i class="report-fill" style="width:${Math.max(4, Math.round(l.n / mx * 100))}%"></i></div></div>`)}</div>`;
}
// As plataformas e as categorias (o rel) só no Relatório (os gêneros nos dois); o aviso dos jogos sem plataforma nos dois os nomes numa frase («Ana,
// Beto e mais 3»)
const namesG = (l, rest) => new Intl.ListFormat('pt-BR').format(rest > 0 ? [...l, 'mais ' + rest] : l);
const grAlerts = d => chunks((d.alertas || []).map(a => card('g-' + a.k, a.icone, a.titulo, html`<p class="g-phrase s-ruim"><i aria-hidden="true"></i><span>${a.texto}</span></p>
    <p class="lead">${namesG(a.titulos.map(x => x.nome), a.n - a.titulos.length)}</p>`, 'g-' + a.k)));
/* O Outro do Período abre o De e o Até embaixo dos botões, com as datas do que está na tela. Cada um é um botão que abre o mês logo embaixo dele (o
   campo de data dos outros apps, nunca a janela de data do celular); tocar no nome do mês mostra os meses do ano. Nada depois de hoje, e o Até não
   vem antes do De. */
const MONTH_C = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez'];
const MONTH_L = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro'];
const DAY_L = ['domingo', 'segunda', 'terça', 'quarta', 'quinta', 'sexta', 'sábado'];
// «1 a 15 de dez», «23 dez a 5 jan»; um dia só, «15 de dez»; com o ano quando não é o de agora (o datas_texto do relatorio.py)
function datesText(src, until) {
  const [a, b] = [src, until].map(x => x.split('-').map(Number)), thisItem = +todayISO().slice(0, 4), year = (x, before) => x[0] === thisItem ? '' : before + x[0];
  if (a[0] === b[0] && a[1] === b[1]) return `${a[2]}${src === until ? '' : ` a ${b[2]}`} de ${MONTH_C[b[1] - 1]}${year(b, ' de ')}`;
  return [a, b].map(x => `${x[2]} ${MONTH_C[x[1] - 1]}${year(x, ' ')}`).join(' a ');
}
export const yearMonth = (a, m) => { const d = new Date(a, m, 1); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`; };
// Também na janela, para o Visto em (o S.cal, com a data nele)
export const calNow = () => S.folha ? S.cal : S.gr.cal;
export function monthG(c) {
  const v = c.v || S.gr[c.qual], j = c.v ? '-j' : '', hj = todayISO(), min = c.futuro ? hj : c.qual === 'ate' ? S.gr.de : '', max = c.futuro ? yearMonth(+hj.slice(0, 4) + 2, 11) + '-31' : hj, [a, m] = c.mes.split('-').map(Number), brand = (yes, isToday) => (yes ? ' on' : '') + (isToday ? ' hoje' : '');
  const hdr = (n, before, after, hadBefore, hasAfter, name, spoken) => html`<div class="cal-header"><button type="button" class="icbtn cal-nav" id="cal-before${j}" data-a="cal-mes" data-v="${-n}" aria-label="${before}" ?disabled=${!hadBefore}>${ic('back')}</button><button type="button" class="cal-heading" id="cal-heading${j}" data-a="cal-meses" aria-label="${spoken}">${name}</button><button type="button" class="icbtn cal-nav" id="cal-after${j}" data-a="cal-mes" data-v="${n}" aria-label="${after}" ?disabled=${!hasAfter}>${ic('chev')}</button></div>`;
  if (c.meses) return html`<div class="cal" role="group" aria-label="Escolher o mês">${hdr(12, 'Ano anterior', 'Próximo ano', min.slice(0, 4) < c.mes.slice(0, 4), max.slice(0, 4) > c.mes.slice(0, 4), a, 'Voltar aos dias')}
      <div class="cal-month-list">${MONTH_C.map((t, k) => { const x = yearMonth(a, k); return html`<button type="button" class="cal-m${brand(x === v.slice(0, 7), x === hj.slice(0, 7))}" data-a="cal-ir" data-v="${x}" aria-pressed="${x === v.slice(0, 7)}" ?disabled=${x > max.slice(0, 7) || x < min.slice(0, 7)}>${t}</button>`; })}</div></div>`;
  const days = Array.from({ length: new Date(a, m, 0).getDate() }, (_, i) => {
    const x = `${c.mes}-${String(i + 1).padStart(2, '0')}`;
    return html`<button type="button" class="cal-d${brand(x === v, x === hj)}" data-a="cal-dia" data-v="${x}" aria-pressed="${x === v}" aria-current=${x === hj ? 'date' : nothing} aria-label="${DAY_L[new Date(a, m - 1, i + 1).getDay()]}, ${i + 1} de ${MONTH_L[m - 1]} de ${a}" ?disabled=${x > max || x < min}>${i + 1}</button>`;
  });
  return html`<div class="cal" role="group" aria-label="Escolher a data">${hdr(1, 'Mês anterior', 'Próximo mês', min.slice(0, 7) < c.mes, max.slice(0, 7) > c.mes, `${MONTH_L[m - 1][0].toUpperCase()}${MONTH_L[m - 1].slice(1)} de ${a}`, `${MONTH_L[m - 1]} de ${a}: escolher o mês`)}
      <div class="cal-day-grid">${DAY_L.map(t => html`<span class="cal-s" aria-hidden="true">${t[0].toUpperCase()}</span>`)}${Array.from({ length: new Date(a, m - 1, 1).getDay() }, () => html`<span></span>`)}${days}</div></div>`;
}
const grDates = () => html`<div class="fg-dates">${[['de', 'De'], ['ate', 'Até']].map(([q, t]) => {
  const isOpen = !!S.gr.cal && S.gr.cal.qual === q;
  return html`<div><button type="button" class="f-chip" id="g-${q}" data-a="g-data" data-v="${q}" aria-expanded="${isOpen}">${ic('calendar', 'ic-s')}${t} ${datesText(S.gr[q], S.gr[q])}</button>${isOpen ? monthG(S.gr.cal) : ''}</div>`;
})}</div>`;
export const storePer = () => { stash('odisseia-g-periodo', S.gr.periodo); stash('odisseia-g-datas', JSON.stringify({ de: S.gr.de, ate: S.gr.ate })); };
export function grFilter(k, v) {
  const g = S.gr, d = g.dados, hj = todayISO();
  if (k === 'g-tipo') g.tipo = v;
  else {
    if (v === 'outro' && g.periodo !== v) Object.assign(g, { de: (d && d.de) || hj.slice(0, 8) + '01', ate: (d && d.ate) || hj });
    Object.assign(g, { periodo: v, cal: null });
    storePer();
  }
  render();
}
export const focusOn = id => { const el = document.getElementById(id); if (el) el.focus({ preventScroll: true }); };
// o mês redesenhado: o foco continua na seta tocada; quando ela apaga (ou o mês foi escolhido), vai para o nome do mês
export function renderMonth(change) {
  Object.assign(calNow(), change);
  render();
  if (!document.activeElement || !document.activeElement.closest('.cal')) focusOn(S.folha ? 'cal-heading-j' : 'cal-heading');
}
// os filtros: o período e o tipo (com mais de um ligado), em botões; no Relatório, o Mostrar itens ao lado do Baixar PDF
function grFilters(rel) {
  const g = S.gr, kinds = enabled(), isOpen = openFilters('odisseia-filtros'), other = g.periodo === 'outro', kind = kinds.includes(g.tipo) ? g.tipo : '';
  const ops = G_PERIODS.map(([k, n]) => [k, n, ic('calendar', 'ic-s')]).concat([['outro', 'Outro', ic('pencil', 'ic-s')]]);
  const groups = [{ html: groupFilter('g-periodo', 'calendar', 'Período', ops, g.periodo, other ? grDates() : ''), ativo: other ? datesText(g.de, g.ate) : G_PERIODS.find(([k]) => k === g.periodo)[1] }];
  if (kinds.length > 1) groups.push({ html: groupFilter('g-tipo', 'layers', 'Tipo', opsKind(), kind), ativo: kind ? NAMES[kind] : '' });
  const fold = html`<div class="fold-all-line"><button type="button" class="fold-all-button" data-cabecas="#app .card > .rot" data-escopo="#app" hidden></button></div>`;
  // O Filtros dos Gráficos, com o Mostrar itens dentro, e só o Baixar PDF fora dele, sempre à vista
  if (rel) groups.push({ html: html`<button type="button" class="btn out report-sw" data-a="rel-itens" role="switch" aria-checked="${relItems()}"><span class="report-sw-l">${ic('list', 'ic-s')}<span>Mostrar itens</span></span><span class="sw${relItems() ? ' on' : ''}" aria-hidden="true"></span></button>`, ativo: relItems() ? 'com os itens' : '' });
  const card = html`<section class="sbar g-filters"><div class="upper-card"><button class="filters-h" tabindex="-1" data-a="filtros" aria-expanded="${isOpen}">${ic('sliders', 'ic-s')}<span>Filtros${isOpen ? '' : filtersSummary(groups)}</span>${ic('chev', 'ic-s arrow')}</button>
      <div class="sfiltros-chips" ?hidden=${!isOpen}>${groups.map(x => x.html)}</div></div></section>`;
  if (!rel) return chunks([fold, card]);
  // Sem nenhum título no período, o Baixar PDF fica apagado; Com todos os cartões escondidos, também
  const nothingVal = g.dados && !cardsOf('relatorio').some(r => !r.off), pdf = html`${ic('baixar', 'ic-s')}Baixar PDF`;
  return html`<div class="rep-tools">${card}${nothingVal ? html`<button type="button" class="btn pri rep-pdf" disabled>${pdf}</button>` : html`<a class="btn pri rep-pdf" href="api/relatorio.pdf?${pdfQuery()}" download="relatorio-da-jornada-${todayISO()}.pdf">${pdf}</a>`}</div>`;
}
// o de antes, apagado, enquanto o novo não chega (os blocos do #app ganham o .reading e o aria-busy), depois de cada pintura
export function marcarLendo() {
  const yes = S.gr.lendo && !!S.gr.dados;
  document.querySelectorAll('#app > .card, #app > .report-header, #app > .report-brand, #app > .g-mosaic, #app > .g-mosaic .card').forEach(x => {
    x.classList.toggle('reading', yes);
    if (yes) x.setAttribute('aria-busy', 'true'); else x.removeAttribute('aria-busy');
  });
}
// o Resumo antes da primeira resposta (o esqueleto ou o erro) e sem nada no período
const summaryG = body => card('g-resumo', 'layers', 'Resumo', body, 'g-resumo');
function grWaiting() {
  if (S.gr.erro) return summaryG(again(S.gr.erro, 'gr-de-novo'));
  return summaryG(html`<p class="sr-only">Fazendo as contas…</p><div class="skeleton" aria-busy="true" aria-hidden="true"><div class="skel-bar" style="width:42%"></div><div class="skel-bar" style="width:92%"></div><div class="skel-bar" style="width:70%"></div></div>`);
}
const grEmpty = () => summaryG(S.e.titulos.length ? html`<p class="empty-text">Nenhum título nesse período.</p>` : html`<p class="lead">Os números aparecem com o primeiro título na lista.</p>
      <div class="actions"><button class="btn new-button" data-a="adicionar">${ic('plus', 'ic-s')}Adicionar</button></div>`);
/* A Ordem dos cartões do ResolvIA no fim da aba. Os cartões (o Resumo, os alertas e os gráficos da aba) vêm na ordem guardada
   (graficos_ordem, a mesma para a casa toda; vazia, a de sempre; um cartão novo entra no lugar de sempre) e sem os escondidos
   (graficos_ocultos). O Relatório tem a dele, com os gráficos que só ele mostra e a lista de cada tipo; o PDF sai igual (o
   ordenar_cartoes do relatorio.py). */
function sortCards(ids, wasSaved) {
  const pos = new Map(wasSaved.map((id, i) => [id, i]));
  const out = ids.filter(id => pos.has(id)).sort((a, b) => pos.get(a) - pos.get(b));
  ids.forEach((id, i) => { if (!pos.has(id)) out.splice(Math.min(i, out.length), 0, id); });
  return out;
}
function grApiQuotas() {
  const t = S.e && S.e.gb;
  if (!(t && t.chave && t.cota && t.cota.limite && enabled().includes('livro'))) return '';
  const u = Math.max(0, Number(t.cota.usadas) || 0);
  const lim = Math.max(1, Number(t.cota.limite) || 1000);
  const rest = Math.max(0, Number(t.cota.restam != null ? t.cota.restam : lim - u) || 0);
  const pct = Math.min(100, Math.round((u * 100) / lim));
  const hue = pct >= 90 || rest === 0 ? ' error' : pct >= 70 ? ' notice' : '';
  const body = html`<p class="g-phrase">${pct >= 90 || rest === 0 ? 'Limite diário perto do fim.' : 'Consumo das integrações com limite diário.'}</p>
      <div class="api-quota${hue}"><div class="api-quota-top"><span class="api-quota-k">Livros (Google Books) · hoje</span><b class="api-quota-v">${u.toLocaleString('pt-BR')} de ${lim.toLocaleString('pt-BR')} buscas</b><span class="api-quota-r">restam ${rest.toLocaleString('pt-BR')}</span></div><div class="api-quota-bar" aria-hidden="true"><i style="width:${pct}%"></i></div></div>`;
  return card('g-cotas', 'gauge', 'Limites das integrações', body, 'g-cotas');
}
function listChart(d, rel) {
  const c = [{ id: 'resumo', icone: 'layers', nome: 'Resumo', largo: true, html: () => summaryG(html`<div class="g-nums">${d.numeros.map(numG)}</div>`) }];
  (d.alertas || []).forEach(a => c.push({ id: a.k, icone: a.icone, nome: a.titulo, largo: true, html: () => grAlerts({ alertas: [a] }) }));
  d.graficos.filter(g => rel || !g.rel).forEach(g => c.push({ id: g.k, icone: g.icone, nome: g.titulo, html: () => card('g-' + g.k, g.icone, g.titulo, grBody(g), 'g-' + g.k) }));
  if (!rel && S.e && S.e.gb && S.e.gb.chave && S.e.gb.cota && S.e.gb.cota.limite) {
    c.push({ id: 'cotas', icone: 'gauge', nome: 'Limites das integrações', html: () => grApiQuotas() });
  }
  // os títulos vêm só com o Mostrar itens ligado (desligado, os de antes ficam apagados até a resposta)
  if (rel) (d.itens || []).forEach(s => c.push({ id: 'itens_' + s.tipo, icone: s.icone, nome: s.nome, largo: true, html: () => relItemsHtml(s) }));
  return c;
}
const relItemsHtml = s => card('r-' + s.tipo, s.icone, html`${s.nome} <span class="cont">${s.titulos.length}</span>`, html`<ul class="report-list">${s.titulos.map(t => html`<li><span class="report-m"><b>${t.nome}${t.ano ? html` <span class="year">${t.ano}</span>` : ''}</b>${t.categoria ? html`<small><span class="cat-dot" style="${colorStyle(t.cor)}"></span>${t.categoria}</small>` : ''}</span><span class="report-r${t.visto ? ' watched' : ''}">${t.situacao}${t.ep ? ` · ${asText(t.ep)}` : ''}<small>${t.data}</small></span></li>`)}</ul>`, 'r-' + s.tipo);
// A mesma Ordem dos cartões nos Gráficos e no Agora (e no Relatório), cada tela com a sua ordem e os seus escondidos
const cardsGr = rel => { const d = S.gr.dados; return d && d.numeros[0].valor ? listChart(d, rel) : []; };
export const ORDER = {
  graficos: { ordem: 'graficos_ordem', ocultos: 'graficos_ocultos', texto: 'A ordem dos Gráficos e quais cartões aparecem, para todos da casa.', lista: () => cardsGr(false) },
  relatorio: { ordem: 'relatorio_ordem', ocultos: 'relatorio_ocultos', texto: 'A ordem do Relatório e do PDF e quais cartões aparecem, para todos da casa.', lista: () => cardsGr(true) },
  agora: { ordem: 'agora_ordem', ocultos: 'agora_ocultos', texto: 'A ordem do Agora e quais cartões aparecem, para todos da casa.', lista: listNow },
};
export function cardsOf(where, defaultValue) {
  const o = ORDER[where], c = o.lista(), a = S.e.ajustes, oc = new Set(a[o.ocultos] || []), by = new Map(c.map(x => [x.id, x]));
  return sortCards(c.map(x => x.id), defaultValue ? [] : a[o.ordem] || []).map(id => Object.assign(by.get(id), { off: oc.has(id) }));
}
export const orderButton = where => html`<button type="button" class="order-end" data-a="gr-ordem-abrir" data-v="${where}">${ic('sliders-horizontal')}Ordem dos cartões</button>`;
// a aba: o Resumo, os alertas e as listas do Relatório na largura toda, os gráficos em mosaico entre eles
function grTab(where) {
  let h = '', mos = '';
  const closes = () => { if (mos) h = doMerge(h, html`<div class="g-mosaic">${mos}</div>`); mos = ''; };
  cardsOf(where).filter(r => !r.off).forEach(r => { if (r.largo) { closes(); h = doMerge(h, r.html()); } else mos = doMerge(mos, r.html()); });
  closes();
  return h || html`<p class="empty-text gr-all-off">Todos os cartões estão escondidos. Mostre algum em Ordem dos cartões.</p>`;
}
// a janela: a frase, uma linha por cartão (o ícone, o nome, a alça e a chave Mostrar; o desligado, apagado) e, no pé, sempre
// à vista, o Voltar à ordem de sempre (na ordem de sempre, desativado); ele volta só a ordem
export function orderSheet(f) {
  const where = f.onde || 'graficos', rows = cardsOf(where), wasSaved = S.e.ajustes[ORDER[where].ordem] || [];
  const lines = chunks(rows.map(r => html`<li class="ord-line${r.off ? ' off' : ''}" data-cartao="${r.id}"><span class="ord-ic" aria-hidden="true">${ic(r.icone)}</span><b class="ord-name">${r.nome}</b>${rows.length > 1 ? html`<button type="button" class="icbtn grip" data-arrasta="gr" tabindex="-1" aria-label="Arrastar ${r.nome}" title="Arrastar para mudar a ordem">${ic('grip-vertical')}</button>` : ''}<button type="button" class="sw${r.off ? '' : ' on'}" data-a="gr-mostrar" data-v="${r.id}" role="switch" aria-checked="${!r.off}" aria-label="Mostrar ${r.nome}"></button></li>`));
  return { titulo: 'Ordem dos cartões', icone: 'sliders-horizontal', corpo: html`<p class="lead ord-note">${ORDER[where].texto}</p><ol class="ord-list">${lines}</ol>`,
    pe: html`<button type="button" class="btn out ord-back" data-a="gr-ordem-voltar" ?disabled=${!wasSaved.length}>${ic('rotate-ccw', 'ic-s')}Voltar à ordem de sempre</button>` };
}
export async function saveGr(body) {
  try { S.e.ajustes = (await api.post('ajustes', body)).ajustes; render(); } catch (err) { toast(err.message); }
}
// o cartão solto no lugar de outro; os guardados que a aba não tem agora (outro filtro, o Mostrar itens desligado) continuam depois do mesmo cartão
// de antes (iam para o fim da ordem)
export function dropCard(id, to) {
  const where = (S.folha && S.folha.onde) || 'graficos', key = ORDER[where].ordem;
  const ids = cardsOf(where).map(r => r.id), i = ids.indexOf(id), j = ids.indexOf(to);
  if (i < 0 || j < 0 || i === j) return;
  ids.splice(i, 1);
  ids.splice(j, 0, id);
  const wasSaved = S.e.ajustes[key] || [], rest = wasSaved.filter(x => !ids.includes(x));
  const isEqual = !rest.length && ids.join() === cardsOf(where, true).map(r => r.id).join();
  rest.forEach(x => ids.splice(ids.indexOf(wasSaved[wasSaved.indexOf(x) - 1]) + 1, 0, x));
  saveGr({ [key]: isEqual ? [] : ids });
}
export function chartsScreen() {
  const topEdge = top('Gráficos', withSide() || !stashes() ? '' : 'Mais');  // Na barra, sem o Voltar
  if (S.e.nao_abriu) return chunks([topEdge, didNotOpenCard()]);  // Os zeros de uma casa vazia não são verdade
  loadGr();
  const d = S.gr.dados, h = chunks([topEdge, grFilters(false)]);
  if (!d) return chunks([h, grWaiting()]);
  return chunks([h, d.numeros[0].valor ? chunks([grTab('graficos'), orderButton('graficos')]) : grEmpty()]);
}
// o Relatório (antes «Relatório da jornada»; o modelo é o #/relatorio do InventarIA): o cabeçalho dos relatórios dos apps, os números, os gráficos,
// os títulos de cada tipo (o Mostrar itens) e a marca CorrerIA Code; o PDF sai igual
export const reportScreen = () => noClose(reportScreenBody);
function reportScreenBody() {
  const topEdge = top('Relatório', withSide() ? '' : 'Mais');
  if (S.e.nao_abriu) return chunks([topEdge, didNotOpenCard()]);
  loadGr();
  const d = S.gr.dados, h = chunks([topEdge, grFilters(true)]);
  if (!d) return chunks([h, grWaiting()]);
  const has = d.numeros[0].valor;
  return chunks([h, html`<header class="report-header">${APP_ICON}<div class="report-header-t"><p class="report-app"><span class="sb-wm">Odisse<span>IA</span></span> · filmes, séries, jogos e livros</p>
        <h2 class="report-heading">Relatório</h2><p class="report-meta">${d.contagem} · ${d.quando}</p></div></header>
      ${has ? grTab('relatorio') : grEmpty()}
      <footer class="report-brand"><span class="report-bolt" aria-hidden="true">${ic('zap')}</span><span><b class="sb-wm">Correr<span>IA</span> Code</b><small>desenvolvimento de softwares</small></span></footer>`, has ? orderButton('relatorio') : '']);
}
// no computador, os gráficos (e os cartões do Agora) em duas colunas, em mosaico (o do GerencIA): cada um na coluna mais
// curta, sem buraco; as linhas da grade têm 2 px e cada cartão ocupa as da altura dele; no fim, o último de cada coluna
// estica até o mais comprido
export const MOSAIC_ROW = 2;
export function mosaicG() { document.querySelectorAll('#app .g-mosaic').forEach(g => mosaicGrid(g)); }
let MOS_T = 0;
addEventListener('resize', () => { clearTimeout(MOS_T); MOS_T = setTimeout(mosaicG, 120); });
