/* As dicas de economia e o plano anual. */
import { FALTA, faltaCartao, faltou } from "../api/server.js";
import { campoData, ic } from "../components/date-field.js";
import { semAcento } from "../components/photos.js";
import { iaOn, maisCab, maisLead, rotIc } from "../components/search.js";
import { FOLHA, abrirFolha, fecharFolha, pintarFolha } from "../components/sheet.js";
import { render } from "../core/render.js";
import { api, persistir, recusar } from "../core/save.js";
import { S } from "../core/state.js";
import { MESES_LONGOS, addYm, catDe, corCat, dataNoMes, ehAporte, ehRec, lancamentosCompetencia, memo, temCaixa, ymDe, ymHoje } from "../helpers/cash-math.js";
import { NF0, NF2, brl, fData, fDataC, hoje, iso, pData, pct, uid } from "../helpers/format.js";
import { classes, emTexto, html, juntar, renderInto, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { round2 } from "./entry-form-parts.js";
import { economiaReal, realDe } from "./purchase-simulator.js";

/* ------------------------------------------------------------------ Mais: categorias, fixos, IA e bancos com pessoas */
/* ------------------------------------------------------------------ dicas de economia */
// Assinaturas conferidas na página oficial (feito no servidor, com a IA do Home Assistant)
// e categorias acima da média (dos seus próprios lançamentos).
let dicasTimer = null, dicasPedido = null, dicasAgenda = null;
// As dicas, as oportunidades e as promoções que não chegaram: o que havia continua na tela, e o Conferir agora volta a ser tocado (ficava em
// Conferindo…, desligado, até recarregar o app)
export function naoConferiu(nome, e, pediu, carregar) {
  if (S[nome]) { S[nome].conferindo = false; if (pediu !== undefined) toast(e.message); }
  if (!S[nome] || e.semRede) faltou(nome, e, () => carregar());
  if (!FOLHA && S.ui.tab === 'mais') render();
}
export function carregarDicas(forcar) {
  if (dicasPedido && !forcar) return dicasPedido;
  dicasPedido = (forcar ? api.dicasConferir() : api.dicas()).then(r => {
    S.dicas = r;
    clearTimeout(dicasTimer);
    if (r.conferindo) dicasTimer = setTimeout(() => carregarDicas(), 6000);
    if (!FOLHA && (S.ui.tab === 'inicio' || S.ui.tab === 'mais')) render();
  }).catch(e => naoConferiu('dicas', e, forcar, carregarDicas)).finally(() => { dicasPedido = null; });
  return dicasPedido;
}
export function agendarDicas() { clearTimeout(dicasAgenda); dicasAgenda = setTimeout(() => carregarDicas(), 1200); }

const SIMBOLO = { BRL: 'R$', USD: 'US$', EUR: '€', GBP: '£' };
const fmtPreco = (v, moeda) => `${SIMBOLO[moeda] || ''}\u00a0${Math.abs(v - Math.round(v)) < 0.005 ? NF0.format(Math.round(v)) : NF2.format(v)}`;
export const juntarE = l => l.length > 1 ? l.slice(0, -1).join(', ') + ' e ' + l[l.length - 1] : (l[0] || '');
function mesesGratis(x) {
  const m = (12 * x.mensal - x.anual) / x.mensal, r = Math.round(m);
  return r >= 1 && Math.abs(m - r) < 0.12 ? r : 0;
}

function dicaCategoria() {
  return memo('dicaCat', () => {
    const ym = addYm(ymHoje(), -1), ant = [1, 2, 3].map(k => addYm(ym, -k));
    const tot = m => {
      const o = {};
      for (const l of lancamentosCompetencia(m)) if (!l.ajuste && !ehRec(l) && !ehAporte(l) && !l.desconto && l.categoria) o[l.categoria] = (o[l.categoria] || 0) + (+l.valor || 0);
      return o;
    };
    const atual = tot(ym), antes = ant.map(tot);
    let melhor = null;
    for (const [cat, v] of Object.entries(atual)) {
      const vs = antes.map(o => o[cat] || 0);
      if (vs.filter(x => x > 0).length < 2) continue;
      const media = vs.reduce((a, b) => a + b, 0) / 3, dif = v - media;
      if (v >= media * 1.25 && dif >= 150 && (!melhor || dif > melhor.dif)) melhor = { cat, v, media, dif, ym, ant };
    }
    return melhor ? Object.assign(melhor, { id: `cat:${melhor.cat}:${ym}` }) : null;
  });
}

function dicasVisiveis() {
  const fora = new Set(S.d.ajustes.dicas_fora || []);
  // os planos anuais vêm do preço conferido pela IA: com Usar IA desligado, ficam só as dicas de categoria
  const subs = (iaOn() && S.dicas && S.dicas.dicas || []).filter(x => !fora.has(x.id) && realDe(x).real >= 10)
    .sort((a, b) => realDe(b).real - realDe(a).real);
  const cat = dicaCategoria();
  return { subs, cat: cat && !fora.has(cat.id) ? cat : null };
}

function linhaDicaAssinatura(x) {
  const mg = mesesGratis(x);
  const quando = x.conferido ? fData(pData(x.conferido)) : '';
  return html`<div class="dica">
    <div class="dica-cab"><span class="dica-ic">${ic('percent')}</span>
      <div class="dica-t"><b>${x.nome} no plano anual</b>
        <span>${fmtPreco(x.anual, x.moeda)} por ano em vez de ${fmtPreco(x.mensal, x.moeda)} por mês, ${mg ? (mg === 1 ? '1 mês grátis' : mg + ' meses grátis') : pct(x.pct) + '% a menos'}.</span></div>
      <div class="dica-v">${x.estimado ? html`<i>cerca de</i>` : ''}${brl(realDe(x).real, 0)}<small>por ano</small></div></div>
    <div class="dica-calc">${ic('wallet', 'ic-s')}<span>Desconto de ${brl(realDe(x).desconto, 0)} menos ${brl(realDe(x).rende, 0)} que o dinheiro das mensalidades renderia ${realDe(x).rs.onde}, já com IR.</span></div>
    <div class="dica-fonte">${ic('check', 'ic-s')}<span>Preço conferido em <a href="${x.fonte}" target="_blank" rel="noopener">${x.dominio}</a>${quando ? ' em ' + quando : ''}${x.origem === 'fixo' ? '' : ' · cobrança das suas faturas'}</span></div>
    <div class="dica-acoes"><button class="btn peq pri" data-a="dica-anual" data-v="${x.id}">${ic('calendar', 'ic-s')}Mudar para anual</button><button class="btn peq" data-a="dica-fora" data-v="${x.id}">${ic('x', 'ic-s')}Agora não</button></div>
  </div>`;
}

function linhaDicaCategoria(c) {
  const k = catDe(c.cat);
  const per = `${MESES_LONGOS[+c.ant[2].slice(5) - 1]} a ${MESES_LONGOS[+c.ant[0].slice(5) - 1]}`;
  return html`<div class="dica">
    <div class="dica-cab"><span class="dica-ic alerta">${ic('trend')}</span>
      <div class="dica-t"><b>${k?.nome || 'Categoria'} acima da média</b>
        <span>Em ${MESES_LONGOS[+c.ym.slice(5) - 1]} foram ${brl(c.v, 0)}, ${brl(c.dif, 0)} a mais que a média de ${per}.</span></div>
      <div class="dica-v alerta">+${brl(c.dif, 0)}<small>no mês</small></div></div>
    <div class="dica-fonte">${ic('fluxo', 'ic-s')}<span>Pelos seus lançamentos</span></div>
    <div class="dica-acoes"><button class="btn peq out" data-a="dica-cat" data-v="${c.ym}">${ic('list-checks', 'ic-s')}Ver categorias</button><button class="btn peq" data-a="dica-fora" data-v="${c.id}">${ic('x', 'ic-s')}Agora não</button></div>
  </div>`;
}

// Enquanto confere, a da vez («Conferindo Netflix · 3 de 8») e a barra do que já foi, como as Pesquisas da IA do InventarIA; o servidor manda o
// progresso ({atual, feitos, total})
export function progConf(p) {
  if (!p || !p.total) return '';
  const n = Math.min(p.total, (+p.feitos || 0) + 1), pct = Math.round(((+p.feitos || 0) / p.total) * 100);
  return html`<div class="conf-prog" aria-live="polite"><p><span class="giro mini" aria-hidden="true"></span><span>Conferindo <b>${p.atual || ''}</b> · ${n} de ${p.total}</span></p>
    <div class="prog" role="progressbar" aria-label="Progresso" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${pct}"><i style="width:${pct}%"></i></div></div>`;
}
export function cardDicas() {
  if (!temCaixa() || S.d.ajustes.dicas === false) return '';
  const { subs, cat } = dicasVisiveis();
  // os preços só são conferidos com a IA: desligada, o servidor só abre as páginas e não confere nada
  const conferindo = iaOn() && S.dicas && S.dicas.conferindo && (S.dicas.assinaturas || []).some(a => a.status === 'conferindo');
  if (!subs.length && !cat) {
    return conferindo ? html`<div class="card dicas"><div class="rot">${rotIc('percent', 'bom')}<span class="rot-t">Dicas de economia</span></div>
      <div class="dica-conf"><span class="giro"></span>Conferindo os preços das suas assinaturas nas páginas oficiais…</div></div>` : '';
  }
  const total = subs.reduce((s, x) => s + realDe(x).real, 0);
  return html`<div class="card dicas"><div class="rot">${rotIc('percent', 'bom')}<span class="rot-t">Dicas de economia</span>${total ? html`<b>${subs.length > 1 ? 'até ' : ''}${brl(total, 0)} por ano</b>` : ''}</div>
    ${subs.slice(0, 3).map(linhaDicaAssinatura)}${cat ? linhaDicaCategoria(cat) : ''}
    ${subs.length > 3 ? html`<button class="link" data-a="tab" data-v="mais" data-ancora="dicas">${ic('chev', 'ic-s')}Ver as ${subs.length} dicas</button>` : ''}</div>`;
}

// Em Mais › Invest, depois das Oportunidades
export function cardDicasMais() {
  const st = S.dicas;
  const catalogo = (st && st.catalogo) || ['Home Assistant Cloud', 'Claude', 'Spotify', 'Microsoft 365', 'Deezer'];
  const fora = (S.d.ajustes.dicas_fora || []).length;
  const subs = (st && st.assinaturas) || [];
  let h = juntar(html`${maisCab('percent', 'Dicas de economia')}
    ${maisLead(`Assinaturas dos fixos e faturas com plano anual mais barato, pelo preço da página oficial. Reconhece ${emTexto(juntarE(catalogo))}.`)}`);
  if (S.d.ajustes.dicas === false) return html`<section class="card" id="dicas">${h}<div class="status manual">Desligadas em Mais › Configurações › Opções.</div></section>`;
  // conferir o plano anual depende da IA; as dicas de categoria acima da média, não
  if (!iaOn()) return html`<section class="card" id="dicas">${h}<div class="status manual">Com a IA desligada, os planos anuais não são conferidos.</div></section>`;
  if (!st && FALTA.has('dicas')) return html`<section class="card" id="dicas">${h}${faltaCartao('dicas')}</section>`;
  if (!st) h = juntar(h, html`<p class="sr-only">Carregando…</p><div class="skeleton" aria-busy="true" aria-hidden="true"><div class="skel-bar" style="width:52%"></div><div class="skel-bar" style="width:86%"></div></div>`);
  else if (!subs.length) h = juntar(h, html`<div class="status manual">Nenhuma dessas assinaturas nos seus fixos ou faturas.</div>`);
  else {
    h = juntar(h, subs.map(a => {
      const er = a.status === 'ok' ? economiaReal(a.valor, a.preco_anual) : null;
      const txt = !er ? a.texto : er.real >= 10
        ? `No plano anual você economiza ${a.estimado ? 'cerca de ' : ''}${brl(er.real, 0)} por ano, já descontando o que o dinheiro renderia ${er.rs.onde}.`
        : `O anual tem ${brl(er.desconto, 0)} de desconto, mas o dinheiro rendendo ${er.rs.onde} daria quase o mesmo. Não vale trocar.`;
      const quando = a.conferido && !['conferindo', 'ja_anual'].includes(a.status) ? ` Conferido em ${fData(pData(a.conferido))}.` : '';
      const mesmoNome = semAcento(a.descricao) === semAcento(a.nome);
      return html`<div class="ass-row"><span class="ini" style="--c:${corCat(a)}">${(a.nome || '?').slice(0, 1)}</span>
        <div class="op-t"><b>${a.descricao}</b><span>${brl(a.valor)} ${a.freq_anual ? 'por ano' : 'por mês'}${mesmoNome ? '' : ' · ' + emTexto(a.nome)}${a.origem === 'lancamentos' ? ' · nas faturas' : ''}</span><span class="ass-st ${a.status === 'ok' ? 'ok' : ''}">${txt}${quando}</span></div></div>`;
    }));
  }
  // quando o app procurou assinaturas e conferiu os preços pela última vez (sozinho, uma vez por dia, ou no Conferir agora)
  if (st && st.conferindo && st.progresso) h = juntar(h, progConf(st.progresso));
  else h = juntar(h, st ? html`<p class="dica-quando">${ic('clock', 'ic ic-s')}<span>${st.conferindo ? 'Conferindo agora…' : st.atualizado ? `Última verificação: ${quandoLongo(st.atualizado)}.` : 'Ainda não verificado. Toque em Conferir agora.'}</span></p>` : '');
  h = juntar(h, html`<div class="dica-btns"><button class="btn out" data-a="dicas-conferir" ?disabled=${st && st.conferindo}>${ic('refresh')}${st && st.conferindo ? 'Conferindo…' : 'Conferir agora'}</button>
    ${fora ? html`<button class="btn" data-a="dicas-voltar">${ic('eye')}Mostrar dispensadas (${fora})</button>` : ''}</div>`);
  h = juntar(h, (st && st.dolar && st.dolar.valor) ? html`<p class="nota solta">Planos em dólar: dólar do Banco Central (${brl(st.dolar.valor)} em ${st.dolar.data || ''}) mais IOF e câmbio do cartão.</p>` : '');
  return html`<section class="card" id="dicas">${h}</section>`;
}

// "hoje às 15:45", "ontem às 09:10", "28/10 às 14:20"
function quandoLongo(isoTxt) {
  const d = new Date(isoTxt);
  if (!Number.isFinite(d.getTime())) return '';
  const hm = d.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });
  const k = iso(d), hj = iso(hoje()), on = iso(new Date(hoje().getTime() - 864e5));
  return k === hj ? `hoje às ${hm}` : k === on ? `ontem às ${hm}` : `${fDataC(d)}${d.getFullYear() !== hoje().getFullYear() ? '/' + d.getFullYear() : ''} às ${hm}`;
}

/* --------- mudar para o plano anual */
export let DA = null;
export function abrirDicaAnual(id) {
  const x = ((S.dicas && S.dicas.dicas) || []).find(d => d.id === id);
  if (!x) { toast('Essa dica não está mais disponível.'); return; }
  const hj = iso(hoje());
  let data = dataNoMes(ymHoje(), x.dia);
  if (data <= hj) data = dataNoMes(addYm(ymHoje(), 1), x.dia);
  DA = { x, valor: x.preco_anual, data, erro: '', vistos: new Set(S.d.recorrencias.map(r => r.id)) };
  abrirFolha(montarDicaAnual);
}
export function ecoDA() {
  const e = economiaReal(DA.x.valor, +DA.valor || 0);
  if (e.desconto <= 0.005) return 'Com esse valor, o anual não sai mais barato.';
  if (e.real <= 0.005) return `O desconto é de ${brl(e.desconto)}, mas deixar o dinheiro rendendo ${emTexto(e.rs.onde)} e pagar por mês sai melhor.`;
  return html`Você economiza <b>${brl(e.real)}</b> por ano: ${brl(e.desconto)} de desconto menos ${brl(e.rende)} que o dinheiro renderia ${e.rs.onde}, já com IR.`;
}
function montarDicaAnual() {
  const { x } = DA, mes = MESES_LONGOS[+DA.data.slice(5, 7) - 1];
  const corpo = html`<p class="da-intro">Troque para o plano anual em <a href="${x.fonte}" target="_blank" rel="noopener">${x.dominio}</a> e confirme aqui: ${x.origem === 'fixo' ? 'o fixo mensal para e entra um anual.' : 'entra um fixo anual.'}</p>
    <div class="cmp-anual"><div><span>Hoje</span><b>${brl(x.valor)}</b><small>por mês · ${brl(12 * x.valor, 0)} por ano</small></div>
      <div><span>No anual</span><b>${fmtPreco(x.anual, x.moeda)}</b><small>por ano, na página oficial</small></div></div>
    <div class="campo"><label for="da-valor">Valor da cobrança anual</label><div class="pref grande" ${classes({ erro: DA.erro })}><span>R$</span><input id="da-valor" data-da="valor" aria-required="true" inputmode="numeric" .value=${valorVivo(DA.valor ? NF2.format(DA.valor) : '')}></div>
      <div class="ajuda">${x.estimado ? `Estimado no câmbio de hoje: ${fmtPreco(x.anual, x.moeda)}.` : `Preço da página oficial.`}</div>${DA.erro ? html`<div class="msg-erro">${DA.erro}</div>` : ''}</div>
    ${campoData('da-data', 'Primeira cobrança anual', DA.data, { 'data-da': 'data' }, { ajuda: `Todo ano em ${mes}${x.cartao ? ', na fatura do cartão' : ''}.` })}
    <div class="eco-linha" id="da-eco" ${renderInto(ecoDA())}></div>`;
  return { titulo: `${emTexto(x.nome)} no plano anual`, corpo, pe: html`<button class="btn pri" data-a="da-ok">${ic('calendar')}Mudar para anual</button>` };
}
export function confirmarDicaAnual() {
  const { x, vistos } = DA;
  if (!(DA.valor > 0)) { DA.erro = 'Coloque o valor.'; pintarFolha(); return; }
  if (!pData(DA.data)) { DA.erro = 'Data inválida.'; pintarFolha(); return; }
  const ym = ymDe(DA.data);
  persistir(d => {
    const r = x.rid ? d.recorrencias.find(y => y.id === x.rid) : null, nome = semAcento((r || x).descricao || x.nome);
    // A mesma dica confirmada nos dois aparelhos deixava dois anuais
    if (d.recorrencias.some(y => !vistos.has(y.id) && y.freq === 'anual' && semAcento(y.descricao) === nome)) recusar('Essa assinatura já mudou para anual em outro aparelho.', true);
    if (x.rid && !r) recusar('Essa dica não está mais disponível.', true);
    if (r) {
      if (ym <= r.inicio) d.recorrencias = d.recorrencias.filter(y => y.id !== r.id); else r.fim = addYm(ym, -1);
      d.lancamentos = d.lancamentos.filter(l => !(l.recorrencia === r.id && l.competencia >= ym && !l.pago));
    }
    const base = r || x;
    d.recorrencias.push({ id: 'r-' + uid(), tipo: 'despesa', descricao: base.descricao || x.nome, valor: round2(DA.valor), categoria: base.categoria || '',
      conta: base.conta || '', cartao: !!base.cartao, obs: '', dia: +DA.data.slice(8, 10), inicio: ym, fim: null, freq: 'anual' });
  }, 'Pronto: agora é anual').then(ok => { if (ok) { fecharFolha(); carregarDicas(); } });
}
