/* Ler com IA: conferir e aplicar o que foi lido. */
import { dateField, ic } from "../components/date-field.js";
import { DEMO_PHOTOS, bankByName, noAccent } from "../components/photos.js";
import { iaOn, keyRow } from "../components/search.js";
import { TOP_SHEET, closeSheet, renderSheet } from "../components/sheet.js";
import { AIS, setAIS } from "../components/voice.js";
import { $, BANK_COLORS, DEMO, IDX, KINDS } from "../core/constants.js";
import { render } from "../core/render.js";
import { api, persist } from "../core/save.js";
import { S } from "../core/state.js";
import { accountOf, accounts, cashDate, isRec, accountName, monthName, sumMonths, ymFrom } from "../helpers/cash-math.js";
import { NF2, brl, outsideBrl, colorOk, fData, fDataC, today, iso, pData, plural, uid } from "../helpers/format.js";
import { bankOf, idxOf, peopleList, rateLabel, kindOf, todayValue } from "../helpers/investments-math.js";
import { bankNames } from "../helpers/known-banks.js";
import { asText, html, doMerge, live, chunks, valorVivo } from "../shared/lit.js";
import { openIA, checkRepeated, markPaidOff, aiPickFile, sameName } from "./ai-reader.js";
import { collapsed, noCard } from "./bank-form.js";
import { ADDED, otherButton, afterTheOther } from "./benefit-form.js";
import { BLER, benOf, blerPickFile, buildReadBenefits } from "./benefits-reader.js";
import { dayOfMonth, postToRecurring } from "./bill-emails.js";
import { CH, attachChat, markChatAction, buildChat } from "./chat.js";
import { BENEFIT_MODES, round2 } from "./entry-form-parts.js";
import { setValue, buildInvForm } from "./investment-form.js";
import { followsQuote, missingQuantity, moveQuantity, quantityField, quantityOf } from "./investment-quantity.js";
import { optionsField } from "./settings.js";
import { NAME } from "../shared/text-sizes.js";
import { pastedFiles } from "../shared/pasted-files.js";

// Conferir o que a IA leu: lançamentos e investimentos juntos, um botão salva tudo o que estiver marcado
export function aiReview() {
  const s = AIS, nl = s.itens.length, ni = s.invs.length;
  const ml = s.itens.filter(i => i.marcado), mi = s.invs.filter(i => i.marcado);
  const didFind = [nl ? plural(nl, 'lançamento', 'lançamentos') : '', ni ? plural(ni, 'investimento', 'investimentos') : ''].filter(Boolean).join(' e ');
  const already = s.extrato ? s.itens.filter(i => i.dup && !i.desconsiderado).length : 0;
  let body = doMerge(html`<p class="da-intro short">Achei <b style="color:var(--text)">${s.saldos ? plural(ni, 'saldo', 'saldos') : didFind}</b>${already ? `, ${already === nl ? (nl > 1 ? 'todos já lançados' : 'já lançado') : plural(already, 'já lançado', 'já lançados')}` : ''}.${already && already === nl ? '' : ' Desmarque o que não quiser.'}</p>`);
  if (s.faltou) body = doMerge(body, html`<div class="status error" role="status">${s.faltou}</div>`);
  body = doMerge(body, nl ? chunks([ni ? html`<h3 class="ai-sec">${ic('fluxo', 'ic-s')}Lançamentos</h3>` : '', cashReview()]) : '');
  body = doMerge(body, ni ? chunks([nl ? html`<h3 class="ai-sec">${ic('wallet', 'ic-s')}Investimentos</h3>` : '', investReview()]) : '');
  body = doMerge(body, s.itens.some(i => i.parcelas_total > i.parcela_atual) ? optionsField(keyRow('iac-futuras', s.futuras, 'Lançar as próximas parcelas', 'Aparecem nas faturas dos próximos meses.', 'iac-futuras')) : '');
  const total = ml.reduce((a, i) => a + (i.tipo === 'receita' ? i.valor : -i.valor), 0);
  const n = ml.length + mi.length;
  const labelText = s.saldos ? `Atualizar ${n}` : nl && !ni ? `Adicionar ${n}\u00a0· ${total < 0 ? '−' : ''}${brl(Math.abs(total), 0)}` : `Adicionar ${n}`;
  return { titulo: s.saldos ? 'Conferir os saldos' : nl && ni ? 'Conferir o que a IA leu' : nl ? 'Conferir lançamentos' : 'Conferir investimentos', corpo: body,
    // O Adicionar e abrir outro também no que a IA leu (grava e volta para a leitura, limpa); não nos saldos (atualiza), na fatura do e-mail (tem o
    // Ignorar) nem no que veio da Conversa. Com ele, o Voltar fica só com a seta, para os dois do mesmo tamanho caberem
    pe: s.email ? html`<button class="btn" data-a="email-ignorar">${ic('x')}Ignorar</button><button class="btn pri" data-a="ia-salvar" ?disabled=${!n}>${ic(s.saldos ? 'check' : 'plus')}${labelText}</button>`
      : s.saldos || s.chat ? html`<button class="btn" data-a="ia-voltar">${ic('back')}Voltar</button><button class="btn pri" data-a="ia-salvar" ?disabled=${!n}>${ic(s.saldos ? 'check' : 'plus')}${labelText}</button>`
      : html`<button class="btn only-ic" data-a="ia-voltar" aria-label="Voltar" title="Voltar">${ic('back')}</button>${otherButton('ia-outro', undefined, !n)}<button class="btn pri" data-a="ia-salvar" ?disabled=${!n}>${ic('plus')}${labelText}</button>` };
}
// o lançamento fica pago ou pendente: Automática segue o que a IA viu (conta a pagar, a receber) e, sem isso, a data
function aiPaid(it, data) {
  const s = AIS;
  if (s.situacao === 'pago') return true;
  if (s.situacao === 'apagar') return false;
  // compra no cartão segue a fatura (paga quando a fatura vence), não o que a IA achou
  const card = aiOnCard(it);
  if (!card && it.situacao === 'feito') return true;
  if (!card && it.situacao === 'pendente') return false;
  return cashDate({ data, conta: it.conta, cartao: card }) <= iso(today());
}
// no cartão: cada linha escolhe a conta e, se ela tiver cartão, se foi no cartão de crédito; o Lançar todos em muda todas
export const canAICard = it => it.tipo === 'despesa' || (!!it.cartao && !it.desconsiderado);  // a receita, só o estorno
function aiOnCard(it) {
  return !!it.noCartao && !!accountOf(it.conta)?.cartao;
}
function aiAccountOptions(it) {
  const v = it.conta ? it.conta + (aiOnCard(it) ? '|c' : '') : '';
  const op = (val, txt) => html`<option value="${val}" .selected=${live(val === v)}>${txt}</option>`;
  // O tipo primeiro («Crédito · Banco Lua · Ana»): é o que se confere aqui, e num nome comprido era o que o campo cortava
  const name = (c, kind) => (kind ? kind + ' · ' : '') + accountName(c);
  return chunks([op('', 'Sem conta'), accounts().map(c => chunks([op(c.id, name(c, c.cartao && it.tipo === 'despesa' ? (c.debito === false ? 'Pix' : 'Débito') : '')), c.cartao ? op(c.id + '|c', name(c, it.tipo === 'despesa' ? 'Crédito' : 'Estorno')) : '']))]);
}
function cashReview() {
  const s = AIS;
  // o Lançar todos em fica marcado quando todas as linhas estão na mesma conta
  const everyOne = [...new Set(s.itens.map(i => i.conta || ''))], single = everyOne.length === 1 ? everyOne[0] : null;
  const account = single != null ? accountOf(single) : null, wakeAlarm = s.itens.filter(i => i.tipo === 'despesa');
  const allCard = wakeAlarm.length && wakeAlarm.every(aiOnCard), noneCard = wakeAlarm.every(i => !aiOnCard(i));
  return html`<div class="form-field"><div class="lbl">Lançar todos em</div><div class="chips" style="margin:0">
      <button class="chip${single === '' ? ' on' : ''}" data-a="iac-conta" data-v="">${ic('x', 'ic-s')}Sem conta</button>
      ${accounts().map(k => html`<button class="chip${single === k.id ? ' on' : ''}" data-a="iac-conta" data-v="${k.id}" style="--c:${colorOk(k.cor) || '#B5B9C2'}"><span class="boleto"></span>${accountName(k)}</button>`)}
      <button class="chip add" data-a="iac-banco-novo">${ic('plus', 'ic-s')}${s.bancoNovo || 'Banco'}</button></div>
      ${s.bancoNovo ? html`<div class="help-text">${s.bancoNovo} não está nos seus bancos.</div>` : ''}
      ${account?.cartao && wakeAlarm.length ? html`<div class="seg mini under"><button class="${noneCard ? 'on' : ''}" data-a="iac-cartao" data-v="">${ic('wallet', 'ic-s')}${noCard(account)}</button><button class="${allCard ? 'on' : ''}" data-a="iac-cartao" data-v="1">${ic('card', 'ic-s')}Cartão de crédito</button></div>` : ''}</div>
    ${s.extrato ? '' : html`<div class="form-field"><div class="lbl">Situação</div><div class="seg mini" style="margin:0">
      <button class="${s.situacao === 'auto' ? 'on' : ''}" data-a="iac-sit" data-v="auto">${ic('auto')}Automática</button>
      <button class="${s.situacao === 'pago' ? 'on' : ''}" data-a="iac-sit" data-v="pago">${ic('check')}Tudo pago</button>
      <button class="${s.situacao === 'apagar' ? 'on' : ''}" data-a="iac-sit" data-v="apagar">${ic('clock')}Tudo pendente</button></div>
      ${s.situacao === 'auto' ? html`<div class="help-text">Contas a pagar e a receber ficam pendentes; o resto, pela data.</div>` : ''}</div>`}
    ${(() => {
    // os pagamentos da própria fatura (Pagamento online, pagamento recebido...) ficam no fim, desmarcados: não são recebimento
    const row = (it, k) => {
      const cats = S.d.categorias.filter(c => c.tipo === it.tipo);
      return html`<div class="ai-item${it.marcado ? '' : ' off'}">
        <button class="ai-check${it.marcado ? ' on' : ''}" data-a="ia-marca" data-i="${k}" aria-label="${it.marcado ? 'Desmarcar' : 'Marcar'}">${it.marcado ? ic('check', 'ic-s') : ''}</button>
        <div class="ai-item-t"><b>${it.descricao}</b>
          <span>${fDataC(pData(it.data))}${it.parcelas_total ? ` · parcela ${it.parcela_atual}/${it.parcelas_total}` : ''}${aiOnCard(it) ? ' · na fatura' : aiPaid(it, it.data) ? '' : html` · <b class="ai-pending">${it.tipo === 'receita' ? 'a receber' : 'a pagar'}</b>`}${it.dup ? html` · <em>${!it.ja ? 'parece já lançado' : sameName(it.ja, it.descricao) ? 'já lançado' : `já lançado como ${asText(it.ja)}`}</em>` : ''}${it.confianca === 'baixa' ? html` · <em>confira</em>` : ''}</span>
          ${it.estava ? html`<button class="ai-fixed" data-a="ia-estava" data-i="${k}">${ic(it.separado ? 'plus' : 'clock', 'ic-s')}${it.separado ? 'Separado de' : isRec(it) ? 'Estava a receber:' : 'Estava a pagar:'} ${it.estava.descricao}, ${fDataC(pData(it.estava.data))}</button>`
            : it.fixo ? html`<button class="ai-fixed" data-a="ia-fixo" data-i="${k}">${ic('repeat', 'ic-s')}${it.fixo === 'novo' ? `Novo fixo · todo dia ${dayOfMonth(it.data)}` : `Fixo ${asText(it.fixoNome)} · ${monthName(it.fixoMes, true)}`}</button>`
            : it.tipo === 'despesa' && !it.parcelas_total ? html`<button class="ai-pin" data-a="ia-fixo" data-i="${k}">${ic('repeat', 'ic-s')}Fixo</button>` : ''}</div>
        <b class="${it.tipo === 'receita' ? 'incoming' : 'outgoing'}">${it.tipo === 'receita' ? '+' : '−'} ${brl(it.valor)}</b>
        <div class="ai-item-x two-cols">
          ${it.estava && it.estava._partes && !it.separado ? html`<span class="ai-refresh">Em ${it.estava._partes.length} categorias</span>` : html`<select class="inp ai-cat" data-iai="categoria" data-i="${k}" aria-label="Categoria">${cats.map(c => html`<option value="${c.id}" .selected=${live(c.id === it.categoria)}>${c.nome}</option>`)}</select>`}
          <select class="inp ai-cat" data-iai="contasel" data-i="${k}" aria-label="Conta">${aiAccountOptions(it)}</select></div></div>`;
    };
    const ks = s.itens.map((it, k) => k), outside = ks.filter(k => s.itens[k].desconsiderado);
    // Marcar todos e Desmarcar todos (com muitas linhas, uma por uma não dá): marcar deixa de fora os que parecem já lançados
    // e os pagamentos da fatura, que a pessoa marca um por um se quiser
    const princ = s.itens.filter(i => !i.desconsiderado), markables = princ.filter(i => !i.dup);
    const allItems = princ.length > 1 ? html`<div class="btns-2 ai-all"><button class="btn out" data-a="ia-todos" data-v="1" ?disabled=${markables.every(i => i.marcado)}>${ic('check', 'ic-s')}Marcar todos</button>
      <button class="btn out" data-a="ia-todos" data-v="" ?disabled=${!s.itens.some(i => i.marcado)}>${ic('x', 'ic-s')}Desmarcar todos</button></div>` : '';
    // no extrato, os já lançados vão para o fim, fechados: à vista fica o que é novo
    const isDupThere = k => !!s.extrato && s.itens[k].dup, sight = ks.filter(k => !s.itens[k].desconsiderado && !isDupThere(k)), rep = ks.filter(k => !s.itens[k].desconsiderado && isDupThere(k));
    return chunks([sight.length ? html`${allItems}<div class="ai-items">${sight.map(k => row(s.itens[k], k))}</div>` : '', collapsed('ia-rep', 'Já lançados', rep.length, () => html`<div class="ai-items">${rep.map(k => row(s.itens[k], k))}</div>`, 'check'), collapsed('ia-fora', 'Pagamentos desconsiderados', outside.length, html`<div class="help-text page-top">${outside.some(k => s.itens[k].tipo === 'despesa') ? 'A fatura já conta pelas compras dela. Marque se quiser lançar também o pagamento.'
        : 'O pagamento da fatura não é recebimento. Marque se quiser lançar.'}</div>
        <div class="ai-items">${outside.map(k => row(s.itens[k], k))}</div>`)]);
    })()}`;
}
// salva o que estiver marcado nos dois grupos de uma vez
export async function saveAI(isOther) {
  const s = AIS, other = !!isOther && !s.saldos && !s.email && !s.chat;
  const ml = s.itens.filter(i => i.marcado), mi = s.invs.filter(i => i.marcado);
  if ((!ml.length && !mi.length) || s.subindo) return;  // Enquanto a imagem sobe, outro toque não vale
  const qtyPairs = mi.map(it => {
    const ex = it.existente && S.d.investimentos.find(i => i.id === it.existente);
    return ex && followsQuote(ex) ? [ex, invDiff(it, ex)] : null;
  }).filter(Boolean);
  if (qtyPairs.length && missingQuantity(qtyPairs)) { renderSheet(); return; }
  const qtys = new Map(qtyPairs.map(([ex, diff]) => [ex.id, quantityOf(ex, diff)]));
  // a imagem lida fica guardada com os investimentos salvos
  if (mi.length && s.arquivo && !s.arquivo.pdf && !s.arquivo.foto) {
    s.subindo = true;
    try { const r = await api.foto(s.arquivo.dataUrl); s.arquivo.foto = r.arquivo; if (DEMO) DEMO_PHOTOS[r.arquivo] = s.arquivo.dataUrl; } catch { /* salva sem a imagem */ }
    s.subindo = false;
    if (AIS !== s) return;  // Fechou a janela antes
  }
  let msg = [ml.length ? plural(ml.length, 'lançamento', 'lançamentos') : '', mi.length ? plural(mi.length, 'investimento', 'investimentos') : ''].filter(Boolean).join(' e ') + (s.extrato ? ' do extrato' : s.celular ? ' do cartão' : ' pela IA');
  if (s.saldos) { const ap = mi.map(balanceDiff).filter(x => x && x.dif > 0).reduce((a, x) => a + x.dif, 0); msg = `${plural(mi.length, 'saldo atualizado', 'saldos atualizados')}${ap > 0 ? ` · aportes ${brl(ap, 0)}` : ''}`; }
  persist(d => {
    checkRepeated(d, s, ml, mi);
    if (ml.length) applyCashAI(d, ml);
    if (mi.length) applyInvestAI(d, mi, qtys);
  }, other ? ADDED : msg).then(ok => {
    if (!ok) return;
    if (other && AIS === s) {
      // a leitura de novo, limpa, com o que se repete (a conta, o cartão, a situação, as parcelas e de quem é)
      setAIS(Object.assign({}, s, { etapa: 'entrada', rec: 'off', arquivo: null, texto: '', itens: [], invs: [], erro: '', ouvido: '' }));
      return afterTheOther(s.extrato ? '#sheets [data-a="ext-arq"]' : '#ia-txt');
    }
    // A fatura do e-mail fica para conferir até lançar todas as linhas, só com as que ficaram (sem as que parecem já lançadas e os pagamentos da
    // fatura); o Ignorar encerra o resto
    if (s.email) {
      const rest = { lancamentos: s.itens.filter(i => !i.marcado && !i.dup && !i.desconsiderado).map(i => i._k), investimentos: s.invs.filter(i => !i.marcado).map(i => i._k) };
      rest.sem_fixo = !!s.itens.find(i => i.fixo && i.marcado); // o fixo (ou um novo) já lançado: o resto não vai para ele
      if (s.celular || s.extrato) rest.vistas = s.vistas;  // a que entrou com esta janela aberta continua para conferir
      (rest.lancamentos.length || rest.investimentos.length ? api.emailRest(s.email, rest) : api.emailAction('feito', s.email, s.vistas))
        .then(r => { S.emails = r; render(); }).catch(() => {});
    }
    if (s.chat) { closeSheet(false, true); markChatAction(s.chat.id, s.chat.chave); return; } // aberta do chat: volta para a conversa
    closeSheet();
    if (ml.length) { S.ui.tab = 'caixa'; S.ui.cxModo = 'lista'; } else S.ui.tab = 'investimentos';
    render();
  });
}
export function applyCashAI(d, items) {
  const s = AIS;
  {
    const before = S.d;
    for (const it of items) {
      if (it.estava && !it.separado && markPaidOff(d, it)) continue;
      const card = aiOnCard(it);
      const base = { tipo: it.tipo, descricao: it.descricao, valor: it.valor, categoria: it.categoria, conta: it.conta || '', cartao: card, obs: '' };
      // aplicação nos investimentos vira uma saída do tipo Aporte
      if (it.tipo === 'despesa' && it.categoria === 'c-investimentos') Object.assign(base, { aporte: true, cartao: false });
      const paid = data => aiPaid(it, data), ofBank = it.id_banco ? { id_banco: it.id_banco } : {};
      if (it.fixo === 'novo') {
        // o fixo novo, feito da linha: todo mês no dia da data, desde o mês dela
        const r = { id: 'r-' + uid(), tipo: 'despesa', descricao: String(it.descricao).slice(0, NAME), valor: it.valor, categoria: it.categoria, conta: it.conta || '', cartao: card,
          obs: '', dia: dayOfMonth(it.data), inicio: ymFrom(it.data), fim: null };
        d.recorrencias.push(r);
        postToRecurring(d, Object.assign({}, it, { fixo: r.id }), card, paid);
        continue;
      }
      if (it.fixo && d.recorrencias.some(r => r.id === it.fixo)) { postToRecurring(d, it, card, paid); continue; }
      if (it.parcelas_total && it.parcela_atual) {
        const g = 'g-' + uid();
        const last = s.futuras ? it.parcelas_total : it.parcela_atual, n = it.parcelas_total;
        // «R$ 100,00 em 3x», do aviso do banco: os centavos que sobram na última (o last_installment do purchase_notices.py)
        const ofLast = it.valor_total && Math.abs(it.valor_total - it.valor * n) < 0.01 * n ? round2(it.valor_total - it.valor * (n - 1)) : it.valor;
        for (let p = it.parcela_atual; p <= last; p++) {
          const data = sumMonths(it.data, p - it.parcela_atual);
          d.lancamentos.push(Object.assign({ id: uid() }, base, p === n ? { valor: ofLast } : {}, { data, parcela: `${p}/${n}`, grupo: g, pago: p === it.parcela_atual ? paid(data) : false }, p === it.parcela_atual ? ofBank : {}));
        }
      } else d.lancamentos.push(Object.assign({ id: uid() }, base, { data: it.data, pago: paid(it.data) }, ofBank));
    }
    S.d = before;
  }
}
const invDiff = (it, ex) => it.aporte > 0 && !(it.valor > 0) ? it.aporte : round2((+it.valor || 0) - todayValue(ex));
// diferença entre o saldo que a IA leu e o valor de hoje do investimento: o aporte (ou o resgate, se for menos)
function balanceDiff(it) {
  const ex = it.existente && S.d.investimentos.find(i => i.id === it.existente);
  if (!ex || !(it.valor > 0) || (it.aporte > 0 && !AIS.saldos)) return null;
  return { ex, antes: round2(todayValue(ex)), dif: round2(it.valor - todayValue(ex)) };
}
function invBalanceOptions(sel) {
  const mineList = S.d.investimentos.filter(i => i.titular !== 'terceiros'), groups = [['Meus', mineList], ...peopleList().map(p => [p, S.d.investimentos.filter(i => i.titular === 'terceiros' && i.terceiro === p)])];
  const op = i => html`<option value="${i.id}" .selected=${live(i.id === sel)}>${i.nome}${bankOf(i.banco) ? ' · ' + asText(bankOf(i.banco).nome) : ''}</option>`;
  return html`<option value="" .selected=${live(!sel)}>Novo investimento</option>${groups.filter(g => g[1].length).map(([n, l]) => html`<optgroup label="${n}">${l.map(op)}</optgroup>`)}`;
}
function investReview() {
  const s = AIS;
  const diffs = s.invs.filter(i => i.marcado).map(balanceDiff).filter(Boolean);
  const ap = diffs.filter(x => x.dif > 0).reduce((a, x) => a + x.dif, 0), rs = diffs.filter(x => x.dif < 0).reduce((a, x) => a - x.dif, 0);
  const newOwner = it => s.pessoa && s.pessoa !== 'meu' ? s.pessoa : s.pessoa === 'meu' ? '' : it.dono || '';
  return html`${diffs.length ? html`<div class="ai-balances-result"><span>Aportes <b class="incoming">${brl(ap)}</b></span>${rs > 0.005 ? html`<span>Resgates <b class="outgoing">${brl(rs)}</b></span>` : ''}</div>`
      : ''}
    <div class="ai-items">${s.invs.map((it, k) => {
      const ex = it.existente && S.d.investimentos.find(i => i.id === it.existente), df = balanceDiff(it);
      const row = df ? (df.dif > 0.005 ? html`Aporte de <b>${brl(df.dif)}</b>: ${brl(df.antes)} → ${brl(it.valor)}` : df.dif < -0.005 ? html`Resgate de <b>${brl(-df.dif)}</b>: ${brl(df.antes)} → ${brl(it.valor)}` : `Sem mudança: ${brl(it.valor)}`)
        : ex && it.aporte > 0 && !(it.valor > 0) ? `Aplica ${brl(it.aporte)} em ${asText(ex.nome)}: ${brl(todayValue(ex))} → ${brl(todayValue(ex) + it.aporte)}` : ex ? `Atualiza ${asText(ex.nome)}: ${brl(todayValue(ex))} → ${brl(it.valor)}` : '';
      const right = df ? html`<b class="${df.dif > 0.005 ? 'incoming' : df.dif < -0.005 ? 'outgoing' : ''}">${df.dif > 0.005 ? '+ ' : df.dif < -0.005 ? '− ' : ''}${brl(Math.abs(df.dif))}</b>` : html`<b>${brl(it.aporte > 0 && !(it.valor > 0) ? it.aporte : it.valor)}</b>`;
      return html`<div class="ai-item${it.marcado ? '' : ' off'}">
        <button class="ai-check${it.marcado ? ' on' : ''}" data-a="ia-marca-inv" data-i="${k}" aria-label="${it.marcado ? 'Desmarcar' : 'Marcar'}">${it.marcado ? ic('check', 'ic-s') : ''}</button>
        <div class="ai-item-t"><b>${s.saldos ? [it.banco, it.banco && noAccent(it.nome) === noAccent(it.banco) ? '' : it.nome].filter(Boolean).join(' · ') || it.nome : it.nome}</b>
          ${s.saldos ? '' : html`<span>${[it.banco, kindOf(it.tipo).nome, rateLabel(it), it.vencimento ? 'vence ' + fData(pData(it.vencimento)) : ''].filter(Boolean).join(' · ')}</span>`}</div>
        ${right}
        <div class="ai-item-x">
          <select class="inp ai-cat" data-iav="existente" data-i="${k}" aria-label="Investimento">${invBalanceOptions(it.existente)}</select>
          ${row ? html`<span class="ai-refresh">${row}</span>` : html`<span class="ai-refresh is-new">Novo investimento${newOwner(it) ? ` de ${asText(newOwner(it))}` : ''}${s.saldos || s.soInvest ? `, com ${brl(it.valor)}` : ''}</span>`}
          ${it.marcado && ex && followsQuote(ex) ? quantityField(ex, invDiff(it, ex)) : ''}
          ${it.dup ? html`<span><em>Já foi salvo em outro aparelho</em></span>` : it.confianca === 'baixa' ? html`<span><em>Confira os números</em></span>` : ''}
          <button class="link" data-a="iai-revisar" data-i="${k}">${ic('edit', 'ic-s')}Revisar antes</button></div></div>`;
    })}</div>`;
}
const aiOwner = it => AIS.pessoa && AIS.pessoa !== 'meu' ? AIS.pessoa : AIS.pessoa === 'meu' ? '' : it.dono || '';
export function applyInvestAI(d, items, qtys) {
  const s = AIS, hj = iso(today());
  const photo = s.arquivo?.foto;
  {
    for (const it of items) {
      const ex = it.existente && d.investimentos.find(i => i.id === it.existente);
      if (ex) {
        // "apliquei 3 mil no CDB": a IA manda o aporte sem o saldo, e ele soma ao valor de hoje
        const diff = invDiff(it, ex);
        const value = it.aporte > 0 && !(it.valor > 0) ? round2(todayValue(ex) + it.aporte) : it.valor;
        if (followsQuote(ex)) moveQuantity(ex, diff, qtys && qtys.has(ex.id) ? qtys.get(ex.id) : undefined);
        setValue(ex, value, it.aporte > 0 && !(it.valor > 0) ? hj : it.data_valor || hj);
        if (!ex.vencimento && it.vencimento) ex.vencimento = it.vencimento;
        if (photo) ex.fotos = [...(ex.fotos || []), photo];
        continue;
      }
      let b = bankByName(it.banco, d);
      if (!b && it.banco) { b = { id: 'b-' + uid(), nome: it.banco, cor: BANK_COLORS.find(c => !d.bancos.some(x => x.cor === c)) || BANK_COLORS[0], obs: '', contas: [] }; d.bancos.push(b); }
      d.investimentos.push({ id: uid(), nome: it.nome, banco: b?.id || '', tipo: it.tipo, valor: it.valor, data_valor: it.data_valor || hj, ...(it.aplicado_em ? { aplicado_em: it.aplicado_em } : {}),
        indexador: it.indexador, taxa: ['poupanca', 'parado'].includes(it.indexador) ? 0 : it.taxa, liquidez: it.liquidez, vencimento: it.vencimento || null,
        titular: aiOwner(it) ? 'terceiros' : 'meu', terceiro: aiOwner(it), obs: it.aplicado ? `Valor aplicado: ${outsideBrl(it.aplicado).replace(/\u00a0/g, ' ')}` : '', fotos: photo ? [photo] : [],
        criado_em: new Date().toISOString(), atualizado_em: new Date().toISOString() });
    }
  }
}
// Revisar antes: corrige o que a IA leu sem sair da conferência (Voltar ou Pronto voltam para a lista)
export function reviseInvestItem(k) {
  AIS.edit = { k, r: Object.assign({}, AIS.invs[k]) };
  AIS.etapa = 'item';
  renderSheet();
}
export function reviseItemHTML() {
  const r = AIS.edit.r, ex = r.existente && S.d.investimentos.find(i => i.id === r.existente), ix = idxOf(r.indexador);
  const value = html`<div class="form-field"><label for="iae-v">${ex ? 'Saldo de agora' : 'Valor de hoje'}</label><div class="prefix large"><span>R$</span><input id="iae-v" data-iae="valor" inputmode="numeric" .value=${valorVivo(r.valor ? NF2.format(r.valor) : '')} placeholder="0,00"></div>
      ${ex ? html`<div class="help-text">${ex.nome}: ${brl(todayValue(ex))} hoje.</div>` : ''}</div>${ex ? quantityField(ex, invDiff(r, ex)) : ''}`;
  let body = value;
  if (!ex) body = html`<div class="form-field"><label for="iae-nome">Nome</label><textarea id="iae-nome" class="inp grow" rows="1" data-iae="nome" autocomplete="off" .value=${valorVivo(r.nome)}></textarea></div>
      ${value}
      <div class="form-field"><label for="iae-bank">Banco</label><input id="iae-bank" class="inp" data-iae="banco" .value=${valorVivo(r.banco)} data-sug="dl-iae-banks" autocomplete="off">
        <datalist id="dl-iae-banks">${[...new Set([...S.d.bancos.map(b => b.nome), ...bankNames()])].map(n => html`<option value="${n}">`)}</datalist></div>
      <div class="fields-2"><div class="form-field"><label for="iae-kind">Tipo</label><select id="iae-kind" class="inp" data-iae="tipo">${KINDS.map(t => html`<option value="${t.id}" .selected=${live(t.id === r.tipo)}>${t.nome}</option>`)}</select></div>
        <div class="form-field"><label for="iae-idx">Rendimento</label><select id="iae-idx" class="inp" data-iae="indexador">${IDX.filter(x => !x.oculto || x.id === r.indexador).map(x => html`<option value="${x.id}" .selected=${live(x.id === r.indexador)}>${x.nome}</option>`)}</select></div></div>
      ${ix.taxa ? html`<div class="form-field"><label for="iae-rate">Taxa (${ix.suf})</label><input id="iae-rate" class="inp" data-iae="taxa" inputmode="decimal" .value=${valorVivo(r.taxa || r.taxa === 0 ? String(r.taxa).replace('.', ',') : '')} placeholder="${ix.ph}"></div>` : ''}
      <div class="form-field"><div class="lbl">Liquidez</div><div class="seg mini" style="margin:0"><button class="${r.liquidez === 'diaria' ? 'on' : ''}" data-a="iae-liq" data-v="diaria">${ic('calendar-days')}Diária</button><button class="${r.liquidez !== 'diaria' ? 'on' : ''}" data-a="iae-liq" data-v="vencimento">${ic('calendar')}No vencimento</button></div></div>
      ${dateField('iae-venc', 'Vencimento', r.vencimento || '', { 'data-iae': 'vencimento' }, { tipo: 'longe', opcional: true })}`;
  return { titulo: ex ? `Revisar ${asText(ex.nome)}` : 'Revisar investimento novo', corpo: body,
    pe: html`<button class="btn" data-a="iae-voltar">${ic('back')}Voltar</button><button class="btn pri" data-a="iae-ok">${ic('check')}Pronto</button>` };
}
document.addEventListener('paste', ev => {
  if (!iaOn()) return;
  // Com a Conversa aberta, as fotos e os PDFs colados vão junto da próxima mensagem (como o clipe); o texto colado continua indo para a caixa
  const fs = pastedFiles(ev).filter(x => /^image\//.test(x.type) || x.type === 'application/pdf');
  if (fs.length && CH && TOP_SHEET && TOP_SHEET.montar === buildChat) {
    ev.preventDefault();
    if (CH.rec !== 'on' && CH.rec !== 'starting' && CH.rec !== 'transcrevendo') { CH.fonte = CH.fonte || 'arquivo'; attachChat(fs); }
    return;
  }
  const f = fs[0];
  if (!f) return;
  if (AIS && AIS.etapa === 'entrada') { ev.preventDefault(); aiPickFile(f); return; }
  if (BLER && BLER.etapa === 'entrada' && TOP_SHEET && TOP_SHEET.montar === buildReadBenefits) { ev.preventDefault(); blerPickFile(f); return; }
  // com a Nova despesa ou o Novo investimento aberto, colar uma imagem já abre a leitura por IA com ela
  if (!AIS && TOP_SHEET && $('#sheets .imp-field')) {
    ev.preventDefault();
    if (BENEFIT_MODES.includes(tilesMode())) { benOf('', tilesMode(), f); return; }
    { const inv = TOP_SHEET.montar === buildInvForm; openIA(inv ? 'invest' : 'caixa', 'colado', { soInvest: inv, sobre: true }); }
    aiPickFile(f);
  }
});

// No computador, dá para arrastar a imagem ou o PDF para a janela (Nova despesa, Novo investimento ou Ler com IA). De qual janela são os
// quadrinhos à vista (caixa, invest, ben, milhas, metas)
const tilesMode = () => { const c = TOP_SHEET && $('#sheets .imp-field'); return c ? c.dataset.modo || '' : ''; };
const blerDrop = () => BLER && BLER.etapa === 'entrada' && TOP_SHEET && TOP_SHEET.montar === buildReadBenefits;
const canDrop = () => iaOn() && TOP_SHEET && ((AIS && AIS.etapa === 'entrada') || blerDrop() || (!AIS && $('#sheets .imp-field')));
document.addEventListener('dragover', ev => {
  if (canDrop() && [...(ev.dataTransfer?.types || [])].includes('Files')) { ev.preventDefault(); ev.dataTransfer.dropEffect = 'copy'; }
});
document.addEventListener('drop', ev => {
  if (!canDrop()) return;
  const f = [...(ev.dataTransfer?.files || [])].find(x => /^image\//.test(x.type) || x.type === 'application/pdf');
  if (!f) return;
  ev.preventDefault();
  if (blerDrop()) { blerPickFile(f); return; }
  if (!AIS && BENEFIT_MODES.includes(tilesMode())) { benOf('', tilesMode(), f); return; }
  if (!AIS) { const inv = TOP_SHEET.montar === buildInvForm; openIA(inv ? 'invest' : 'caixa', 'colado', { soInvest: inv, sobre: true }); }
  aiPickFile(f);
});
