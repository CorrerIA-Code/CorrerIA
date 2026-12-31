/* A janela de um banco. */
import { whenToReturn } from "../api/server.js";
import { ic } from "../components/date-field.js";
import { bankByName, noAccent } from "../components/photos.js";
import { tagColors, iaOn, rowTitle } from "../components/search.js";
import { TOP_SHEET, STACK, openSheet, closeSheet, renderSheet } from "../components/sheet.js";
import { AIS } from "../components/voice.js";
import { $, BANK_COLORS, colorInPalette } from "../core/constants.js";
import { api, persist } from "../core/save.js";
import { S } from "../core/state.js";
import { NF0, OC, RS, brl, outsideBrl, clone, moneyNum, plural, uid } from "../helpers/format.js";
import { todayValue } from "../helpers/investments-math.js";
import { bankNames, commonBanks, readyPage } from "../helpers/known-banks.js";
import { suggested } from "../helpers/outside-rules.js";
import { classes, draw, asText, html, live, nothing, chunks, renderInto, excerpts, valorVivo } from "../shared/lit.js";
import { accountOfBank, buildAI } from "./ai-reader.js";
import { ADDED, otherButton, afterTheOther, trashFooter } from "./benefit-form.js";
import { assetAccountButton } from "./benefits-reader.js";
import { bankSuggestions } from "./more-sections.js";
import { OFFERS_URL, loadOpportunities, urlDomain } from "./opportunities.js";
import { oportOn } from "./promotions.js";
import { subOptions } from "./settings.js";
import { NAME } from "../shared/text-sizes.js";

// sem o cartão de crédito: Débito ou Pix; numa conta sem cartão de débito (Mais › Bancos), só Pix. Os cartões globais de cada conta (débito
// e crédito, cada um na sua moeda; o de crédito com ou sem adicional)
const GLOBAL_CURRENCIES = [['USD', 'Dólar'], ['EUR', 'Euro'], ['GBP', 'Libra']];
// Editar banco: o que cada pessoa tem no banco, em abas: Conta (o nível, o próximo nível e os benefícios), Cartões (débito, crédito e adicionais) e
// Global (débito e crédito global); a aba fica até fechar a janela. Um ponto na aba diz que tem algo ligado lá (o crédito ou um global), para não
// ficar escondido.
function accountTabs(c, i) {
  const tab = c._aba || 'conta';
  const has = { conta: false, cartoes: !!c.cartao, global: !!(c.debito_global || c.credito_global) };
  return html`<div class="seg mini bank-account-tabs" role="tablist" aria-label="Conta de ${c.pessoa || 'quem'}">${[['conta', 'Conta'], ['cartoes', 'Cartões'], ['global', 'Global']].map(([v, t]) =>
    html`<button type="button" role="tab" class="${tab === v ? 'on' : ''}" aria-selected="${tab === v}" data-a="bc-aba" data-i="${i}" data-v="${v}">${ic({ conta: 'bank', cartoes: 'card', global: 'plane' }[v], 'ic-s')}${t}${has[v] ? html`<i class="bank-account-dot" aria-hidden="true"></i>` : ''}</button>`)}</div>`;
}
// Cada cartão num grupo (o quadro com o fundo), com a chave no alto e, ligada, o que é só dele embaixo: no global, a moeda e o adicional (o do
// débito também, com para quem é). O que só vale com o Tem cartão adicional ligado fica no quadro recuado (o subOptions), também os adicionais da aba
// Cartões, com a linha fina entre um e outro
const cardGroup = (g, hdr, body) => html`<div class="bank-account-group" data-grupo="${g}">${hdr}${body ? html`<div class="bank-account-op">${body}</div>` : ''}</div>`;
// A cotação de hoje da moeda do cartão global (a PTAX de venda do Banco Central), embaixo da Moeda
function loadExchange() {
  if (S.cambioPedido) return;
  S.cambioPedido = api.cambio().then(r => r, e => { if (e.semRede) whenToReturn('cambio', () => { S.cambioPedido = null; loadExchange(); }); return null; }).then(r => { S.cambio = r || { moedas: {} };
    if (TOP_SHEET && document.querySelector('.bank-account-currency-c')) renderSheet();
  });
}
function exchangeRow(codeId) {
  if (S.cambio === undefined) loadExchange();
  const m = S.cambio && S.cambio.moedas && S.cambio.moedas[codeId];
  if (!m || !m.valor) return '';
  const d = String(m.data || '');
  return html`<p class="note-text bank-account-exchange" data-moeda="${codeId}">${(GLOBAL_CURRENCIES.find(([v]) => v === codeId) || [])[1] || codeId} hoje: ${Number(m.valor).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL', minimumFractionDigits: 4 })} · Banco Central${d.length >= 10 ? ', ' + d.slice(8, 10) + '/' + d.slice(5, 7) : ''}</p>`;
}
function globalField(c, i, k, label) {
  const on = !!c[k], name = k === 'debito_global' ? 'débito' : 'crédito', ak = k + '_adicional', pk = k + '_para';
  return cardGroup(k, html`<div class="line-sw"><div>${rowTitle('plane', label)}</div><button class="sw${on ? ' on' : ''}" data-a="bc-global" data-k="${k}" data-i="${i}" aria-label="${label.replace('?', '')}"></button></div>`,
    on ? html`<div class="form-field bank-account-currency-c"><div class="lbl bank-account-currency-l">Moeda</div><div class="seg mini bank-account-currency" role="radiogroup" aria-label="Moeda do ${name} global">${GLOBAL_CURRENCIES.map(([v, t]) =>
      html`<button type="button" class="${c[k] === v ? 'on' : ''}" role="radio" aria-checked="${c[k] === v}" data-a="bc-moeda" data-k="${k}" data-i="${i}" data-v="${v}">${ic('wallet', 'ic-s')}${t}</button>`)}</div>${exchangeRow(c[k])}</div>
      <div class="line-sw"><div>${rowTitle('users', 'Tem cartão adicional?')}</div><button class="sw${c[ak] ? ' on' : ''}" data-a="bc-global-adic" data-k="${ak}" data-i="${i}" aria-label="Tem cartão adicional do ${name} global"></button></div>
      ${c[ak] ? subOptions(html`<div class="form-field bank-account-to"><div class="lbl">Para quem</div><input class="inp" data-fbc="${pk}" data-i="${i}" .value=${valorVivo(c[pk] || '')} placeholder="Nome, ex.: Beto" data-sug="dl-people" autocomplete="off" aria-label="Para quem é o adicional do ${name} global"></div>`) : ''}` : '');
}
export const noCard = k => (k && k.debito === false ? 'Pix' : 'Débito ou Pix');
export const accountPeople = () => [...new Set(S.d.bancos.flatMap(b => (b.contas || []).map(c => c.pessoa)).filter(Boolean))];
// quanto a pessoa da conta tem investido no banco: os investimentos ligados à conta (escolhida por pessoa); os de antes,
// sem a conta, pelos de um terceiro com o nome dela, senão os seus
export function investedInAccount(c, bankId, d = S.d) {
  const trd = new Set(d.investimentos.filter(i => i.titular === 'terceiros').map(i => noAccent(i.terceiro)));
  const p = noAccent(c.pessoa), ofThirdParty = p && trd.has(p);
  const bankAccounts = new Set(((d.bancos.find(b => b.id === bankId) || {}).contas || []).map(k => k.id));
  return d.investimentos.filter(i => i.banco === bankId && (i.conta && bankAccounts.has(i.conta) ? i.conta === c.id
    : ofThirdParty ? i.titular === 'terceiros' && noAccent(i.terceiro) === p : i.titular !== 'terceiros'))
    .reduce((s, i) => s + todayValue(i), 0);
}
/* Onde se escolhe o banco: um botão por pessoa quando o banco tem mais de uma conta (Banco · Ana, Banco · Beto), senão
   um por banco. [{banco, conta, nome, cor}] */
export function bankOptions(banks = S.d.bancos) {
  return banks.flatMap(b => {
    const cs = (b.contas || []).filter(c => c && c.id);
    return cs.length > 1 ? cs.map(c => ({ banco: b.id, conta: c.id, nome: b.nome + (c.pessoa ? ' · ' + c.pessoa : ''), cor: b.cor }))
      : [{ banco: b.id, conta: cs[0] ? cs[0].id : '', nome: b.nome, cor: b.cor }];
  });
}
// a conta de um investimento: a escolhida; nos de antes, num banco com várias pessoas, a do terceiro dono dele, senão a de
// quem usa o app (ou a primeira)
export function investAccount(f, banks = S.d.bancos) {
  const b = banks.find(x => x.id === f.banco), cs = (b && b.contas) || [];
  if (f.conta && cs.some(c => c.id === f.conta)) return f.conta;
  if (cs.length <= 1) return cs[0] ? cs[0].id : '';
  const who = noAccent(f.titular === 'terceiros' ? f.terceiro : (S.usuario || '').split(' ')[0]);
  return (cs.find(c => who && noAccent(c.pessoa) === who) || cs[0]).id;
}
// o banco de um investimento como aparece no card e no relatório: com a pessoa da conta quando o banco tem mais de uma
// (Banco Azul · Ana); igual ao calc.banco_do_invest
export function investBank(i, banks = S.d.bancos) {
  const b = banks.find(x => x.id === i.banco);
  if (!b) return '';
  const cs = (b.contas || []).filter(c => c && c.id), k = cs.length > 1 && cs.find(c => c.id === investAccount(i, banks));
  return b.nome + (k && k.pessoa ? ' · ' + k.pessoa : '');
}
// o próximo nível da conta (o nome e quanto ele pede): {nome, pede, tem, falta} ou null
export function goalLevel(c, bankId) {
  const asks = +c.meta_valor || 0;
  if (!c.meta_nivel || !(asks > 0)) return null;
  const has = investedInAccount(c, bankId);
  return { nome: c.meta_nivel, pede: asks, tem: has, falta: Math.max(0, asks - has) };
}
// O outsideShortBrl não esconde (o que um banco ou um cartão pede para dar o nível); o shortBrl, o dinheiro da casa, sim
export const shortBrl = v => S.oculto ? RS + OC : outsideShortBrl(v);
export const outsideShortBrl = v => v >= 1e6 ? `${RS}${(v / 1e6).toLocaleString('pt-BR', { maximumFractionDigits: 1 })}\u00a0mi` : v >= 1e4 ? `${RS}${Math.round(v / 1000)}\u00a0mil` : outsideBrl(v, 0);
/* Inativos no fim, recolhidos (padrão de todos os apps da família): o que está inativo, encerrado ou ignorado de
   propósito fica numa seção no fim, fechada, com o nome e a contagem; abre num toque (a escolha vale até sair do app) */
export const OPEN_ITEMS = new Set();
export function collapsed(id, title, n, body, iconName = 'archive', showCount = true) {
  if (!n) return '';
  const on = OPEN_ITEMS.has(id);  // A seta e o ícone antes do nome, como as outras linhas
  return html`<div class="collapsed${on ? ' on' : ''}" data-rec="${id}"><button type="button" class="collapsed-t" data-a="recolher" data-v="${id}" aria-expanded="${on}">${ic('chev', 'ic-s')}${ic(iconName, 'ic-s')}${title}${showCount ? ` (${n})` : ''}</button>
    ${on ? html`<div class="collapsed-c">${typeof body === 'function' ? body() : body}</div>` : ''}</div>`;
}
// o nível (da conta, do cartão, o próximo) em botões, com o Outro para escrever um que não está na lista; um nível escrito antes que não está na
// lista entra nela: os níveis seguem em botões na janela e cada um é um campo que fecha pelo título, como os outros; no Editar banco ele começa
// fechado, com o escolhido ao lado, e no Novo banco, aberto
const closingLevel = (c, i, k, name) => html`<div class="level-c form-field fold-c" data-fold="nivel:${i}:${k}" ?data-fechado=${FB.id}><div class="lbl">${name}</div>${levelField(c, i, k, name)}</div>`;
function levelField(c, i, k, label) {
  const v = String(c[k] || '');
  if ((c._outro || {})[k]) return html`<input class="inp" data-fbc="${k}" data-i="${i}" .value=${valorVivo(v)} placeholder="Escreva o nível" autocomplete="off" maxlength="${NAME}" aria-label="${label}">`;
  // Os níveis em botões, com o Nenhum e o Outro
  const names = suggested('niveis'), ops = !v || names.includes(v) ? names : [v, ...names];
  const icn = k === 'cartao_nivel' ? 'card' : 'gift';
  const bt = (val, name, iconName) => html`<button type="button" class="chip${val === v ? ' on' : ''}" role="radio" aria-checked="${val === v}" data-a="bc-nivel" data-k="${k}" data-i="${i}" data-v="${val}">${ic(iconName, 'ic-s')}${name}</button>`;
  return html`<div class="chips c2 levels" role="radiogroup" aria-label="${label}" data-nivel="${k}" data-i="${i}">${bt('', 'Nenhum', 'x')}${ops.map(n => bt(n, n, icn))}${bt('__outro', 'Outro', 'edit')}</div>`;
}

// um endereço de e-mail (ou um domínio) longo quebra a linha depois do @ e dos pontos, sem sair do botão
export const breakEnd = t => excerpts(t, /([@.])/g, (m) => html`${m[1]}<wbr>`);
export let FB = null;
// sobre: aberto por cima de outra janela (o + Banco do Conferir lançamentos), volta para ela ao salvar ou cancelar
// um banco novo: a próxima cor livre e, em Quem tem conta, as pessoas (de início, quem usa o app; no Adicionar e abrir
// outro, as do banco de antes)
function newBank(name, peopleList) {
  const used = S.d.bancos.map(x => x.cor);
  const me = S.usuario ? S.usuario.split(' ')[0] : (accountPeople()[0] || '');
  return { id: null, nome: name || '', cor: BANK_COLORS.find(c => !used.includes(c)) || BANK_COLORS[0], obs: '',
    contas: (peopleList && peopleList.length ? peopleList : [me]).map(p => ({ id: 'k-' + uid(), pessoa: p, cartao: false, fechamento: '', vencimento: '' })) };
}
// A lista oficial dos bancos (a do servidor, ou a dos comuns até ela chegar), os comuns primeiro
const brBanks = () => S.bancosBr || commonBanks();
const brBankByCode = c => brBanks().find(b => b.codigo === c) || null;
// pelo nome igual (o amigável ou o oficial); senão o nome de um comum dentro do nome («Inter da Ana»), o mais comprido
export function brBankByName(name) {
  const n = noAccent(name).replace(/[^a-z0-9]+/g, ' ').trim(), so = t => noAccent(t).replace(/[^a-z0-9]+/g, ' ').trim();
  if (!n) return null;
  const isEqual = brBanks().find(b => so(b.nome) === n || (b.oficial && so(b.oficial) === n));
  if (isEqual) return isEqual;
  const inside = brBanks().filter(b => b.comum && ` ${n} `.includes(` ${so(b.nome)} `));
  return inside.sort((a, b) => b.nome.length - a.nome.length)[0] || null;
}
function loadBrBanks() {
  if (S.bancosBr || S.bancosBrPedido) return;
  S.bancosBrPedido = true;
  api.banksList().then(r => {
    const l = (Array.isArray(r && r.bancos) ? r.bancos : []).filter(b => b && /^\d{3}$/.test(b.codigo) && b.nome);
    if (!l.length) return;
    S.bancosBr = [...l.filter(b => b.comum), ...l.filter(b => !b.comum)];
    const dl = document.getElementById('dl-b');
    if (dl) draw(brBankOptions(), dl);
  }).catch(() => {}).finally(() => { S.bancosBrPedido = false; });
}
// as sugestões do nome: «Inter · 077» (escolher guarda o código) e os comuns que não têm código (Rico, Viacredi)
function brBankOptions() {
  const l = brBanks(), names = new Set(l.map(b => noAccent(b.nome)));
  return chunks([...l.map(b => `${b.nome} · ${b.codigo}`), ...bankNames().filter(x => !names.has(noAccent(x)))].map(x => html`<option value="${x}">`));
}
const bankCodeText = f => f.codigo ? `Código ${f.codigo}${(brBankByCode(f.codigo) || {}).oficial ? ` · ${brBankByCode(f.codigo).oficial}` : ''}` : '';
// o nome escrito ou escolhido: «Inter · 077» fica só Inter e guarda o código; um nome da lista também guarda
export function typedBankName(el) {
  const m = /^(.+) · (\d{3})$/.exec(el.value.trim()), o = m ? brBankByCode(m[2]) : brBankByName(el.value);
  if (m) el.value = m[1];
  FB.nome = el.value;
  if (o) Object.assign(FB, { codigo: o.codigo, ispb: o.ispb || '' }); else { delete FB.codigo; delete FB.ispb; }
  const p = $('.page-sheet .bank-code');
  if (p) p.textContent = bankCodeText(FB);
}
export function openBank(id, name, about) {
  const b = id && S.d.bancos.find(x => x.id === id);
  FB = b ? clone(b) : newBank(name);
  const o = !b && name ? brBankByName(name) : null;
  if (o) Object.assign(FB, { codigo: o.codigo, ispb: o.ispb || '' });
  loadBrBanks();
  if (!FB.contas || !FB.contas.length) FB.contas = newBank().contas;
  FB.erro = ''; FB.erroOf = '';
  openSheet(() => {
    const n = FB.id ? S.d.investimentos.filter(i => i.banco === FB.id).length : 0;
    return {
      titulo: FB.id ? 'Editar banco' : 'Novo banco',
      corpo: html`<div class="form-field"><label for="b-name">Nome</label><input id="b-name" class="inp" ${classes({ error: FB.erro })} data-fb="nome" aria-required="true" .value=${valorVivo(FB.nome)} placeholder="Ex.: o nome do seu banco" data-sug="dl-b" autocomplete="off">
          <datalist id="dl-b" ${renderInto(brBankOptions())}></datalist>${FB.erro ? html`<div class="msg-error">${FB.erro}</div>` : ''}<p class="help-text bank-code" .textContent=${live(bankCodeText(FB))}></p>${FB.id ? '' : bankSuggestions()}</div>
        <div class="form-field fold-c" data-fold="banco-cor"><div class="lbl">Cor<span class="fl-val color-val" style="--c:${FB.cor}" aria-hidden="true"></span></div>${tagColors(colorInPalette(FB.cor), 'b-cor', 'Cor do banco')}</div>
        <div class="form-field" data-valor="pessoas"><div class="lbl">Quem tem conta neste banco</div>
          ${FB.contas.map((c, i) => html`<div class="account-ed">
            <div class="account-l"><input class="inp" data-fbc="pessoa" data-i="${i}" .value=${valorVivo(c.pessoa || '')} placeholder="Nome, ex.: Ana" data-sug="dl-people" autocomplete="off" aria-label="Nome da pessoa">
              ${FB.contas.length > 1 ? html`<button class="icbtn" data-a="bc-rm" data-i="${i}" tabindex="-1" aria-label="Tirar esta pessoa">${ic('trash', 'ic-s')}</button>` : ''}</div>
            ${accountTabs(c, i)}
            ${(c._aba || 'conta') === 'conta' ? html`${closingLevel(c, i, 'nivel', 'Nível da conta')}
            ${closingLevel(c, i, 'meta_nivel', 'Próximo nível')}
            <div class="level-c form-field"><div class="lbl">Investimento pedido</div><div class="prefix"><span>R$</span><input inputmode="decimal" data-fbc="meta_valor" data-i="${i}" .value=${valorVivo(typeof c.meta_valor === 'number' ? NF0.format(c.meta_valor) : c.meta_valor || '')} placeholder="0" aria-label="Investimento pedido"></div></div>
            <p class="help-text level-meta" data-meta="${i}" ${renderInto(goalText(c, FB.id))}></p>
            ${assetAccountButton(c)}` : ''}
            ${c._aba === 'cartoes' ? html`${cardGroup('debito', html`<div class="line-sw"><div>${rowTitle('card', 'Tem cartão de débito?')}</div><button class="sw${c.debito !== false ? ' on' : ''}" data-a="bc-debito" data-i="${i}" aria-label="Tem cartão de débito"></button></div>`)}
            ${cardGroup('credito', html`<div class="line-sw"><div>${rowTitle('card', 'Tem cartão de crédito?')}</div><button class="sw${c.cartao ? ' on' : ''}" data-a="bc-cartao" data-i="${i}" aria-label="Tem cartão de crédito"></button></div>`,
            c.cartao ? html`<div class="duo"><div><div class="lbl">Fecha dia</div><div class="prefix"><input inputmode="numeric" data-fbc="fechamento" data-i="${i}" aria-label="Fecha dia" .value=${valorVivo(c.fechamento || '')} placeholder="3"></div></div>
              <div><div class="lbl">Vence dia</div><div class="prefix"><input inputmode="numeric" data-fbc="vencimento" data-i="${i}" aria-label="Vence dia" .value=${valorVivo(c.vencimento || '')} placeholder="10"></div></div></div>
            ${FB.id ? html`<p class="help-text">Mudar o dia vale para as compras em aberto. As já pagas ficam na fatura delas.</p>` : ''}
            ${closingLevel(c, i, 'cartao_nivel', 'Nível do cartão')}
            <div class="duo level-l"><div><div class="lbl">Limite</div><div class="prefix"><span>R$</span><input inputmode="decimal" data-fbc="limite" data-i="${i}" .value=${valorVivo(typeof c.limite === 'number' ? NF0.format(c.limite) : c.limite || '')} placeholder="0" aria-label="Limite do cartão"></div></div></div>
            <p class="help-text limit-available" data-lim="${i}" ${renderInto(limitText(c))}></p>
            <div class="line-sw"><div>${rowTitle('users', 'Tem cartão adicional?')}</div><button class="sw${(c.adicionais || []).length ? ' on' : ''}" data-a="bc-adic" data-i="${i}" aria-label="Tem cartão adicional"></button></div>
            ${(c.adicionais || []).length ? subOptions(html`${c.adicionais.map((a, j) => html`<div class="addition-item"><div class="duo level-l addition"><div><div class="lbl">Para quem</div><input class="inp" data-fba="pessoa" data-i="${i}" data-j="${j}" .value=${valorVivo(a.pessoa || '')} placeholder="Nome, ex.: Beto" data-sug="dl-people" autocomplete="off" aria-label="Para quem é o adicional"></div>
              <div><div class="lbl">Limite</div><div class="addition-l"><div class="prefix${a.mesmo_limite ? ' ro' : ''}"><span>R$</span><input inputmode="decimal" data-fba="limite" data-i="${i}" data-j="${j}" .value=${valorVivo(a.mesmo_limite ? (moneyNum(c.limite) > 0 ? NF0.format(moneyNum(c.limite)) : '') : typeof a.limite === 'number' ? NF0.format(a.limite) : a.limite || '')} placeholder="${a.mesmo_limite ? 'o do principal' : '0'}" ?readonly=${a.mesmo_limite} aria-readonly=${a.mesmo_limite ? 'true' : nothing} aria-label="Limite do adicional"></div>
                <button class="icbtn" data-a="bc-adic-rm" data-i="${i}" data-j="${j}" tabindex="-1" aria-label="Tirar este adicional">${ic('trash', 'ic-s')}</button></div></div></div>
            <div class="line-sw addition-same"><div>${rowTitle('card', 'Mesmo limite do principal')}</div><button class="sw${a.mesmo_limite ? ' on' : ''}" data-a="bc-adic-mesmo" data-i="${i}" data-j="${j}" aria-label="Mesmo limite do cartão principal"></button></div></div>`)}
            <button class="chip add addition-add" data-a="bc-adic-add" data-i="${i}">${ic('plus', 'ic-s')}Outro adicional</button>`) : ''}` : '')}` : ''}
            ${c._aba === 'global' ? html`${globalField(c, i, 'debito_global', 'Tem cartão de débito global?')}
            ${globalField(c, i, 'credito_global', 'Tem cartão de crédito global?')}` : ''}
          </div>`)}
          <button class="chip add" data-a="bc-add">${ic('plus', 'ic-s')}Outra pessoa</button>
          <datalist id="dl-people">${accountPeople().map(p => html`<option value="${p}">`)}</datalist></div>
        <div class="form-field fold-c" data-fold="banco-obs"><div class="lbl">Observação${(FB.obs || '').trim() ? html`<span class="fl-val">· ${FB.obs.trim().split('\n')[0]}</span>` : ''}</div>
          <textarea id="b-obs" class="inp grow" rows="1" data-fb="obs" placeholder="Agência, conta, gerente…" autocomplete="off" aria-label="Observação" .value=${valorVivo(FB.obs || '')}></textarea></div>
        ${iaOn() && oportOn() ? html`<div class="form-field fold-c" data-fold="banco-ofertas"><div class="lbl">Página de ofertas${(FB.ofertas || '').trim() ? html`<span class="fl-val">· ${urlDomain(FB.ofertas.trim())}</span>` : ''}</div>
          <input id="b-offers" class="inp" ${classes({ error: FB.erroOf })} data-fb="ofertas" aria-label="Página de ofertas" type="url" inputmode="url" autocomplete="off" autocapitalize="off" spellcheck="false" .value=${valorVivo(FB.ofertas || '')}
            placeholder="${readyPage(FB.nome) ? 'Automática: ' + asText(urlDomain(readyPage(FB.nome))) : 'https://…'}">
          ${FB.erroOf ? html`<div class="msg-error">${FB.erroOf}</div>` : html`<p class="help-text">As taxas desta página entram nas Oportunidades.</p>`}</div>` : ''}
        ${n ? html`<p style="color:var(--muted);margin:0">${plural(n, 'investimento usa', 'investimentos usam')} este banco.</p>` : ''}`,
      pe: html`${FB.id ? trashFooter('b-excluir') : ''}${FB.id || about ? '' : otherButton('b-salvar')}<button class="btn pri" data-a="b-salvar">${FB.id ? html`${ic('check')}Salvar` : html`${ic('plus')}Adicionar`}</button>`,
    };
  }, null, about);
}
// o banco cadastrado do Conferir lançamentos: as linhas sem conta vão para ele (no cartão, se a IA viu compra no cartão)
function useBankInReview(b) {
  const s = AIS;
  if (!s || !s.itens) return;
  for (const it of s.itens) {
    if (it.conta) continue;
    const ofBank = bankByName(it.banco)?.id === b.id;
    const c = accountOfBank(b, ofBank ? it.cartao : s.cartaoMaioria);
    if (!c) continue;
    it.conta = c.id;
    it.noCartao = !it.desconsiderado && !!c.cartao && (ofBank ? it.cartao === true : s.cartaoMaioria && it.cartao !== false);
  }
  const c = accountOfBank(b, s.cartaoMaioria);
  if (c) Object.assign(s, { conta: c.id, cartao: s.cartaoMaioria && !!c.cartao });
  s.bancoNovo = '';
}
// o limite do cartão: o que está usado são as compras ainda não pagas nele (também as parcelas que ainda vêm), menos os
// estornos; o resto está disponível (como no app do banco, aproximado pelo que foi lançado aqui)
function usedLimit(accountId, d = S.d) {
  return Math.max(0, d.lancamentos.filter(l => l.conta === accountId && l.cartao && !l.pago && !l.pulado && !l.ajuste)
    .reduce((s, l) => s + (l.tipo === 'receita' ? -1 : 1) * (+l.valor || 0), 0));
}
export function limitText(c) {
  const lim = moneyNum(c.limite) || 0;
  if (!(lim > 0)) return '';
  const used = usedLimit(c.id), free = lim - used;
  return used > 0 ? `Usado ${brl(used, 0)}; ${free >= 0 ? `disponível ${brl(free, 0)}` : `passou ${brl(-free, 0)} do limite`}.` : `Disponível ${brl(lim, 0)}.`;
}
// "Você tem R$ 60 mil aqui; o Black pede R$ 100 mil. Faltam R$ 40 mil." (no formulário, enquanto digita)
export function goalText(c, bankId) {
  const asks = moneyNum(c.meta_valor) || 0;
  if (!bankId || !c.meta_nivel || !(asks > 0)) return bankId ? `Você tem ${brl(investedInAccount(c, bankId), 0)} investidos aqui.` : '';
  const has = investedInAccount(c, bankId), missing = asks - has;
  return `Você tem ${brl(has, 0)} aqui; o ${asText(c.meta_nivel)} pede ${brl(asks, 0)}. ${missing > 0 ? `Faltam ${brl(missing, 0)}.` : 'Já dá.'}`;
}
export function saveBank(isOther) {
  const name = (FB.nome || '').trim();
  if (!name) { FB.erro = 'Dê um nome ao banco.'; renderSheet(); return; }
  if (S.d.bancos.some(b => b.id !== FB.id && b.nome.toLowerCase() === name.toLowerCase())) { FB.erro = 'Já existe um banco com esse nome.'; renderSheet(); return; }
  // a página de ofertas do banco (o endereço sem o https:// ganha o https://)
  let offers = String(FB.ofertas || '').trim();
  if (offers && !/^[a-z]+:/i.test(offers) && /^(www\.)?[a-z0-9-]+(\.[a-z0-9-]+)+(\/\S*)?$/i.test(offers)) offers = 'https://' + offers;
  FB.erroOf = offers && !(OFFERS_URL.test(offers) && offers.length <= 400) ? 'Use o endereço da página, começando com https://' : '';
  if (FB.erroOf) { renderSheet(); return; }
  const day = (v, p) => Math.min(31, Math.max(1, parseInt(v, 10) || p));
  const b = { id: FB.id || 'b-' + uid(), nome: name, cor: FB.cor, obs: (FB.obs || '').trim(),
    contas: FB.contas.map(c => {
      const k = { id: c.id, pessoa: (c.pessoa || '').trim(), cartao: !!c.cartao, fechamento: day(c.fechamento, 1), vencimento: day(c.vencimento, 10) };
      if (c.debito === false) k.debito = false; // sem cartão de débito (de começo, tem: como antes)
      for (const g of ['debito_global', 'credito_global']) if (GLOBAL_CURRENCIES.some(([v]) => v === c[g])) k[g] = c[g];
      // O adicional do crédito global e para quem é; O do débito global também
      for (const g of ['debito_global', 'credito_global']) {
        if (k[g] && c[g + '_adicional']) k[g + '_adicional'] = true;
        if (k[g + '_adicional'] && String(c[g + '_para'] || '').trim()) k[g + '_para'] = String(c[g + '_para']).trim().slice(0, NAME);
      }
      const txt = x => String(x || '').trim().slice(0, NAME);
      if (txt(c.nivel)) k.nivel = txt(c.nivel);
      if (k.cartao && txt(c.cartao_nivel)) k.cartao_nivel = txt(c.cartao_nivel);
      const lim = Math.round((moneyNum(c.limite) || 0) * 100) / 100;
      if (k.cartao && lim > 0) k.limite = lim;
      const addl = k.cartao ? (c.adicionais || []).map(a => {
        const x = { id: a.id || 'a-' + uid(), pessoa: String(a.pessoa || '').trim().slice(0, NAME) };
        const la = Math.round((moneyNum(a.limite) || 0) * 100) / 100;
        if (a.mesmo_limite) x.mesmo_limite = true;  // Divide o limite do cartão principal
        else if (la > 0) x.limite = la;
        return x;
      }).filter(a => a.pessoa) : [];
      if (addl.length) k.adicionais = addl;
      const asks = Math.round((moneyNum(c.meta_valor) || 0) * 100) / 100;
      if (txt(c.meta_nivel) && asks > 0) Object.assign(k, { meta_nivel: txt(c.meta_nivel), meta_valor: asks });
      return k;
    }) };
  if (offers) b.ofertas = offers;
  if (/^\d{3}$/.test(FB.codigo || '')) { b.codigo = FB.codigo; if (/^\d{8}$/.test(FB.ispb || '')) b.ispb = FB.ispb; }
  const inReview = !FB.id && STACK.length && STACK[STACK.length - 1].montar === buildAI && AIS;
  const other = !FB.id && !inReview && !!isOther;
  persist(d => { const k = d.bancos.findIndex(x => x.id === b.id); if (k >= 0) d.bancos[k] = b; else d.bancos.push(b); }, FB.id ? 'Banco salvo' : other ? ADDED : 'Banco cadastrado')
    .then(ok => {
      if (!ok) return;
      if (other) {  // O próximo com as mesmas pessoas
        FB = Object.assign(newBank('', b.contas.map(c => c.pessoa).filter(Boolean)), { erro: '', erroOf: '' });
        afterTheOther('#b-name');
      } else if (inReview) { useBankInReview(b); closeSheet(false, true); } else closeSheet();
      if (S.oport !== undefined) loadOpportunities();  // um banco novo ou outra página: as ofertas dele
    });
}
