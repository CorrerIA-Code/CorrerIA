/* As dicas de economia e o plano anual. */
import { MISSING, missingCard, wasMissing } from "../api/server.js";
import { dateField, ic } from "../components/date-field.js";
import { noAccent } from "../components/photos.js";
import { iaOn, moreHeader, moreLead, labelIc } from "../components/search.js";
import { TOP_SHEET, openSheet, closeSheet, renderSheet } from "../components/sheet.js";
import { render } from "../core/render.js";
import { api, persist, refuse } from "../core/save.js";
import { S } from "../core/state.js";
import { LONG_MONTHS, addYm, catOf, catColor, dateInMonth, isContribution, isRec, periodEntries, memo, hasBox, ymFrom, ymToday } from "../helpers/cash-math.js";
import { NF0, NF2, brl, fData, fDataC, today, iso, pData, pct, uid } from "../helpers/format.js";
import { classes, asText, html, doMerge, renderInto, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { round2 } from "./entry-form-parts.js";
import { actualEconomia, actualOf } from "./purchase-simulator.js";

/* ------------------------------------------------------------------ Mais: categorias, fixos, IA e bancos com pessoas */
/* ------------------------------------------------------------------ dicas de economia */
// Assinaturas conferidas na página oficial (feito no servidor, com a IA do Home Assistant)
// e categorias acima da média (dos seus próprios lançamentos).
let tipsTimer = null, tipsRequest = null, tipsSchedule = null;
// As dicas, as oportunidades e as promoções que não chegaram: o que havia continua na tela, e o Conferir agora volta a ser tocado (ficava em
// Conferindo…, desligado, até recarregar o app)
export function didNotCheck(name, e, asked, load) {
  if (S[name]) { S[name].conferindo = false; if (asked !== undefined) toast(e.message); }
  if (!S[name] || e.semRede) wasMissing(name, e, () => load());
  if (!TOP_SHEET && S.ui.tab === 'mais') render();
}
export function loadTips(force) {
  if (tipsRequest && !force) return tipsRequest;
  tipsRequest = (force ? api.checkTips() : api.dicas()).then(r => {
    S.dicas = r;
    clearTimeout(tipsTimer);
    if (r.conferindo) tipsTimer = setTimeout(() => loadTips(), 6000);
    if (!TOP_SHEET && (S.ui.tab === 'inicio' || S.ui.tab === 'mais')) render();
  }).catch(e => didNotCheck('dicas', e, force, loadTips)).finally(() => { tipsRequest = null; });
  return tipsRequest;
}
export function scheduleTips() { clearTimeout(tipsSchedule); tipsSchedule = setTimeout(() => loadTips(), 1200); }

const SYMBOL = { BRL: 'R$', USD: 'US$', EUR: '€', GBP: '£' };
const fmtPrice = (v, currency) => `${SYMBOL[currency] || ''}\u00a0${Math.abs(v - Math.round(v)) < 0.005 ? NF0.format(Math.round(v)) : NF2.format(v)}`;
export const joinAnd = l => l.length > 1 ? l.slice(0, -1).join(', ') + ' e ' + l[l.length - 1] : (l[0] || '');
function freeMonths(x) {
  const m = (12 * x.mensal - x.anual) / x.mensal, r = Math.round(m);
  return r >= 1 && Math.abs(m - r) < 0.12 ? r : 0;
}

function categoryHint() {
  return memo('dicaCat', () => {
    const ym = addYm(ymToday(), -1), ant = [1, 2, 3].map(k => addYm(ym, -k));
    const tot = m => {
      const o = {};
      for (const l of periodEntries(m)) if (!l.ajuste && !isRec(l) && !isContribution(l) && !l.desconto && l.categoria) o[l.categoria] = (o[l.categoria] || 0) + (+l.valor || 0);
      return o;
    };
    const current = tot(ym), before = ant.map(tot);
    let best = null;
    for (const [cat, v] of Object.entries(current)) {
      const vs = before.map(o => o[cat] || 0);
      if (vs.filter(x => x > 0).length < 2) continue;
      const media = vs.reduce((a, b) => a + b, 0) / 3, diff = v - media;
      if (v >= media * 1.25 && diff >= 150 && (!best || diff > best.dif)) best = { cat, v, media, dif: diff, ym, ant };
    }
    return best ? Object.assign(best, { id: `cat:${best.cat}:${ym}` }) : null;
  });
}

function visibleTips() {
  const outside = new Set(S.d.ajustes.dicas_fora || []);
  // os planos anuais vêm do preço conferido pela IA: com Usar IA desligado, ficam só as dicas de categoria
  const subs = (iaOn() && S.dicas && S.dicas.dicas || []).filter(x => !outside.has(x.id) && actualOf(x).real >= 10)
    .sort((a, b) => actualOf(b).real - actualOf(a).real);
  const cat = categoryHint();
  return { subs, cat: cat && !outside.has(cat.id) ? cat : null };
}

function subTipRow(x) {
  const mg = freeMonths(x);
  const when = x.conferido ? fData(pData(x.conferido)) : '';
  return html`<div class="tip-text">
    <div class="tip-header"><span class="tip-ic">${ic('percent')}</span>
      <div class="tip-t"><b>${x.nome} no plano anual</b>
        <span>${fmtPrice(x.anual, x.moeda)} por ano em vez de ${fmtPrice(x.mensal, x.moeda)} por mês, ${mg ? (mg === 1 ? '1 mês grátis' : mg + ' meses grátis') : pct(x.pct) + '% a menos'}.</span></div>
      <div class="tip-v">${x.estimado ? html`<i>cerca de</i>` : ''}${brl(actualOf(x).real, 0)}<small>por ano</small></div></div>
    <div class="tip-calc">${ic('wallet', 'ic-s')}<span>Você ganha ${brl(actualOf(x).desconto, 0)} de desconto e deixa de ganhar ${brl(actualOf(x).rende, 0)} de rendimento ${actualOf(x).rs.onde}, já com o imposto.</span></div>
    <div class="tip-source">${ic('check', 'ic-s')}<span>Preço conferido em <a href="${x.fonte}" target="_blank" rel="noopener">${x.dominio}</a>${when ? ' em ' + when : ''}${x.origem === 'fixo' ? '' : ' · cobrança das suas faturas'}</span></div>
    <div class="tip-actions"><button class="btn small pri" data-a="dica-anual" data-v="${x.id}">${ic('calendar', 'ic-s')}Mudar para anual</button><button class="btn small" data-a="dica-fora" data-v="${x.id}">${ic('x', 'ic-s')}Agora não</button></div>
  </div>`;
}

function categoryTipRow(c) {
  const k = catOf(c.cat);
  const per = `${LONG_MONTHS[+c.ant[2].slice(5) - 1]} a ${LONG_MONTHS[+c.ant[0].slice(5) - 1]}`;
  return html`<div class="tip-text">
    <div class="tip-header"><span class="tip-ic warning">${ic('trend')}</span>
      <div class="tip-t"><b>${k?.nome || 'Categoria'} acima da média</b>
        <span>Em ${LONG_MONTHS[+c.ym.slice(5) - 1]} foram ${brl(c.v, 0)}, ${brl(c.dif, 0)} a mais que a média de ${per}.</span></div>
      <div class="tip-v warning">+${brl(c.dif, 0)}<small>no mês</small></div></div>
    <div class="tip-source">${ic('fluxo', 'ic-s')}<span>Pelos seus lançamentos</span></div>
    <div class="tip-actions"><button class="btn small out" data-a="dica-cat" data-v="${c.ym}">${ic('list-checks', 'ic-s')}Ver categorias</button><button class="btn small" data-a="dica-fora" data-v="${c.id}">${ic('x', 'ic-s')}Agora não</button></div>
  </div>`;
}

// Enquanto confere, a da vez («Conferindo Netflix · 3 de 8») e a barra do que já foi, como as Pesquisas da IA do InventarIA; o servidor manda o
// progresso ({atual, feitos, total})
export function progConf(p) {
  if (!p || !p.total) return '';
  const n = Math.min(p.total, (+p.feitos || 0) + 1), pct = Math.round(((+p.feitos || 0) / p.total) * 100);
  return html`<div class="confirm-progress" aria-live="polite"><p><span class="turnover mini" aria-hidden="true"></span><span>Conferindo <b>${p.atual || ''}</b> · ${n} de ${p.total}</span></p>
    <div class="program" role="progressbar" aria-label="Progresso" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${pct}"><i style="width:${pct}%"></i></div></div>`;
}
export function tipsCard() {
  if (!hasBox() || S.d.ajustes.dicas === false) return '';
  const { subs, cat } = visibleTips();
  // os preços só são conferidos com a IA: desligada, o servidor só abre as páginas e não confere nada
  const verifying = iaOn() && S.dicas && S.dicas.conferindo && (S.dicas.assinaturas || []).some(a => a.status === 'conferindo');
  if (!subs.length && !cat) {
    return verifying ? html`<div class="card tips"><div class="rot">${labelIc('percent', 'bom')}<span class="rot-t">Dicas de economia</span></div>
      <div class="tip-confirm"><span class="turnover"></span>Conferindo os preços das suas assinaturas nas páginas oficiais…</div></div>` : '';
  }
  const total = subs.reduce((s, x) => s + actualOf(x).real, 0);
  return html`<div class="card tips"><div class="rot">${labelIc('percent', 'bom')}<span class="rot-t">Dicas de economia</span>${total ? html`<b>${subs.length > 1 ? 'até ' : ''}${brl(total, 0)} por ano</b>` : ''}</div>
    ${subs.slice(0, 3).map(subTipRow)}${cat ? categoryTipRow(cat) : ''}
    ${subs.length > 3 ? html`<button class="link" data-a="tab" data-v="mais" data-ancora="dicas">${ic('chev', 'ic-s')}Ver as ${subs.length} dicas</button>` : ''}</div>`;
}

// Em Mais › Invest, depois das Oportunidades
export function moreTipsCard() {
  const st = S.dicas;
  const catalog = (st && st.catalogo) || ['Home Assistant Cloud', 'Claude', 'Spotify', 'Microsoft 365', 'Deezer'];
  const outside = (S.d.ajustes.dicas_fora || []).length;
  const subs = (st && st.assinaturas) || [];
  let h = doMerge(html`${moreHeader('percent', 'Dicas de economia')}
    ${moreLead(`Assinaturas dos fixos e faturas com plano anual mais barato, pelo preço da página oficial. Reconhece ${asText(joinAnd(catalog))}.`)}`);
  if (S.d.ajustes.dicas === false) return html`<section class="card" id="dicas">${h}<div class="status manual">Desligadas em Mais › Configurações › Opções.</div></section>`;
  // conferir o plano anual depende da IA; as dicas de categoria acima da média, não
  if (!iaOn()) return html`<section class="card" id="dicas">${h}<div class="status manual">Com a IA desligada, os planos anuais não são conferidos.</div></section>`;
  if (!st && MISSING.has('dicas')) return html`<section class="card" id="dicas">${h}${missingCard('dicas')}</section>`;
  if (!st) h = doMerge(h, html`<p class="sr-only">Carregando…</p><div class="skeleton" aria-busy="true" aria-hidden="true"><div class="skel-bar" style="width:52%"></div><div class="skel-bar" style="width:86%"></div></div>`);
  else if (!subs.length) h = doMerge(h, html`<div class="status manual">Nenhuma dessas assinaturas nos seus fixos ou faturas.</div>`);
  else {
    h = doMerge(h, subs.map(a => {
      const er = a.status === 'ok' ? actualEconomia(a.valor, a.preco_anual) : null;
      const txt = !er ? a.texto : er.real >= 10
        ? `No plano anual você economiza ${a.estimado ? 'cerca de ' : ''}${brl(er.real, 0)} por ano, já descontando o que o dinheiro renderia ${er.rs.onde}.`
        : `O anual tem ${brl(er.desconto, 0)} de desconto, mas o dinheiro rendendo ${er.rs.onde} daria quase o mesmo. Não vale trocar.`;
      const when = a.conferido && !['conferindo', 'ja_anual'].includes(a.status) ? ` Conferido em ${fData(pData(a.conferido))}.` : '';
      const sameName = noAccent(a.descricao) === noAccent(a.nome);
      return html`<div class="subscription-row"><span class="home" style="--c:${catColor(a)}">${(a.nome || '?').slice(0, 1)}</span>
        <div class="op-t"><b>${a.descricao}</b><span>${brl(a.valor)} ${a.freq_anual ? 'por ano' : 'por mês'}${sameName ? '' : ' · ' + asText(a.nome)}${a.origem === 'lancamentos' ? ' · nas faturas' : ''}</span><span class="subscription-st ${a.status === 'ok' ? 'ok' : ''}">${txt}${when}</span></div></div>`;
    }));
  }
  // quando o app procurou assinaturas e conferiu os preços pela última vez (sozinho, uma vez por dia, ou no Conferir agora)
  if (st && st.conferindo && st.progresso) h = doMerge(h, progConf(st.progresso));
  else h = doMerge(h, st ? html`<p class="tip-when">${ic('clock', 'ic ic-s')}<span>${st.conferindo ? 'Conferindo agora…' : st.atualizado ? `Última verificação: ${longWhen(st.atualizado)}.` : 'Ainda não verificado. Toque em Conferir agora.'}</span></p>` : '');
  h = doMerge(h, html`<div class="tip-btns"><button class="btn out" data-a="dicas-conferir" ?disabled=${st && st.conferindo}>${ic('refresh')}${st && st.conferindo ? 'Conferindo…' : 'Conferir agora'}</button>
    ${outside ? html`<button class="btn" data-a="dicas-voltar">${ic('eye')}Mostrar dispensadas (${outside})</button>` : ''}</div>`);
  h = doMerge(h, (st && st.dolar && st.dolar.valor) ? html`<p class="note-text loose">Planos em dólar: dólar do Banco Central (${brl(st.dolar.valor)} em ${st.dolar.data || ''}) mais IOF e câmbio do cartão.</p>` : '');
  return html`<section class="card" id="dicas">${h}</section>`;
}

// "hoje às 15:45", "ontem às 09:10", "28/10 às 14:20"
function longWhen(isoTxt) {
  const d = new Date(isoTxt);
  if (!Number.isFinite(d.getTime())) return '';
  const hm = d.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });
  const k = iso(d), hj = iso(today()), on = iso(new Date(today().getTime() - 864e5));
  return k === hj ? `hoje às ${hm}` : k === on ? `ontem às ${hm}` : `${fDataC(d)}${d.getFullYear() !== today().getFullYear() ? '/' + d.getFullYear() : ''} às ${hm}`;
}

/* --------- mudar para o plano anual */
export let OF = null;
export function openYearlyTip(id) {
  const x = ((S.dicas && S.dicas.dicas) || []).find(d => d.id === id);
  if (!x) { toast('Essa dica não está mais disponível.'); return; }
  const hj = iso(today());
  let data = dateInMonth(ymToday(), x.dia);
  if (data <= hj) data = dateInMonth(addYm(ymToday(), 1), x.dia);
  OF = { x, valor: x.preco_anual, data, erro: '', vistos: new Set(S.d.recorrencias.map(r => r.id)) };
  openSheet(buildYearlyTip);
}
export function echoDA() {
  const e = actualEconomia(OF.x.valor, +OF.valor || 0);
  if (e.desconto <= 0.005) return 'Com esse valor, o anual não sai mais barato.';
  if (e.real <= 0.005) return `O desconto é de ${brl(e.desconto)}, mas deixar o dinheiro rendendo ${asText(e.rs.onde)} e pagar por mês sai melhor.`;
  return html`Você economiza <b>${brl(e.real)}</b> por ano: ${brl(e.desconto)} de desconto menos ${brl(e.rende)} que o dinheiro renderia ${e.rs.onde}, já com IR.`;
}
function buildYearlyTip() {
  const { x } = OF, month = LONG_MONTHS[+OF.data.slice(5, 7) - 1];
  const body = html`<p class="da-intro">Troque para o plano anual em <a href="${x.fonte}" target="_blank" rel="noopener">${x.dominio}</a> e confirme aqui: ${x.origem === 'fixo' ? 'o fixo mensal para e entra um anual.' : 'entra um fixo anual.'}</p>
    <div class="cmp-yearly"><div><span>Hoje</span><b>${brl(x.valor)}</b><small>por mês · ${brl(12 * x.valor, 0)} por ano</small></div>
      <div><span>No anual</span><b>${fmtPrice(x.anual, x.moeda)}</b><small>por ano, na página oficial</small></div></div>
    <div class="form-field"><label for="da-value">Valor da cobrança anual</label><div class="prefix large" ${classes({ error: OF.erro })}><span>R$</span><input id="da-value" data-da="valor" aria-required="true" inputmode="numeric" .value=${valorVivo(OF.valor ? NF2.format(OF.valor) : '')}></div>
      <div class="help-text">${x.estimado ? `Estimado no câmbio de hoje: ${fmtPrice(x.anual, x.moeda)}.` : `Preço da página oficial.`}</div>${OF.erro ? html`<div class="msg-error">${OF.erro}</div>` : ''}</div>
    ${dateField('da-data', 'Primeira cobrança anual', OF.data, { 'data-da': 'data' }, { ajuda: `Todo ano em ${month}${x.cartao ? ', na fatura do cartão' : ''}.` })}
    <div class="savings-line" id="da-savings" ${renderInto(echoDA())}></div>`;
  return { titulo: `${asText(x.nome)} no plano anual`, corpo: body, pe: html`<button class="btn pri" data-a="da-ok">${ic('calendar')}Mudar para anual</button>` };
}
export function confirmYearlyTip() {
  const { x, vistos: seenItems } = OF;
  if (!(OF.valor > 0)) { OF.erro = 'Coloque o valor.'; renderSheet(); return; }
  if (!pData(OF.data)) { OF.erro = 'Data inválida.'; renderSheet(); return; }
  const ym = ymFrom(OF.data);
  persist(d => {
    const r = x.rid ? d.recorrencias.find(y => y.id === x.rid) : null, name = noAccent((r || x).descricao || x.nome);
    // A mesma dica confirmada nos dois aparelhos deixava dois anuais
    if (d.recorrencias.some(y => !seenItems.has(y.id) && y.freq === 'anual' && noAccent(y.descricao) === name)) refuse('Essa assinatura já mudou para anual em outro aparelho.', true);
    if (x.rid && !r) refuse('Essa dica não está mais disponível.', true);
    if (r) {
      if (ym <= r.inicio) d.recorrencias = d.recorrencias.filter(y => y.id !== r.id); else r.fim = addYm(ym, -1);
      d.lancamentos = d.lancamentos.filter(l => !(l.recorrencia === r.id && l.competencia >= ym && !l.pago));
    }
    const base = r || x;
    d.recorrencias.push({ id: 'r-' + uid(), tipo: 'despesa', descricao: base.descricao || x.nome, valor: round2(OF.valor), categoria: base.categoria || '',
      conta: base.conta || '', cartao: !!base.cartao, obs: '', dia: +OF.data.slice(8, 10), inicio: ym, fim: null, freq: 'anual' });
  }, 'Pronto: agora é anual').then(ok => { if (ok) { closeSheet(); loadTips(); } });
}
