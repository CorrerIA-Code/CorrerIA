/* As metas de gasto. */
import { MISSING } from "../api/server.js";
import { ic } from "../components/date-field.js";
import { moreHeader, moreLead } from "../components/search.js";
import { openSheet, closeSheet, renderSheet } from "../components/sheet.js";
import { SEC_IC } from "../core/constants.js";
import { persist } from "../core/save.js";
import { S, clearSeen } from "../core/state.js";
import { everyTxt, accountOf, accounts, capitalize, byDuration, repetition } from "../helpers/cash-math.js";
import { NF0, NF2, brl, outsideBrl, clone, colorOk, daysBetween, fDataC, today, moneyNum, pData, uid } from "../helpers/format.js";
import { classes, html, live, nothing, chunks, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { MSG_NO_GOAL, batchBlock, goalRow } from "./benefit-cards.js";
import { ADDED, otherButton, afterTheOther, trashFooter, selectRecurring } from "./benefit-form.js";
import { cardsOfAccount, goalCards, benefitCycle, isMiles, cardList, goalMonths, accountGoals, milesGoals, milesOf, onCards, milesName, benefitSource, goalProgress, qtyBen } from "./benefits.js";
import { btOther, eachForm, inUnit, otherForm, tilesAI } from "./entry-form-parts.js";
import { notice } from "./home.js";
import { promosBlock, loadPromos, monthsTxt, newPromo, promosOn } from "./promotions.js";
import { NAME } from "../shared/text-sizes.js";

export function goalsCard() {
  const L = S.d.metas.concat(accountGoals(), milesGoals()).map(m => ({ m, p: goalProgress(m) }));
  const order = x => x.p.ja ? 2 : x.p.sem ? 1 : 0;
  L.sort((a, b) => order(a) - order(b) || b.p.pct - a.p.pct || a.p.falta - b.p.falta);
  const promos = promosOn() ? promosBlock() : '';
  const goals = L.length ? chunks(L.map(x => goalRow(x.m))) : html`<p class="empty-text">Nenhuma oportunidade. Toque em Adicionar.</p>`;
  // Sem o Nova oportunidade; o Adicionar do alto escolhe: o Vários de uma vez, como nos outros dois cartões, com o Para conferir das oportunidades
  // que a IA achou
  return html`${promos}<section class="card" id="metas">${moreHeader('trend', 'Para ganhar mais', L.length ? String(L.length) : '')}${moreLead('O que falta para ganhar mais: investindo, gastando ou mudando de plano.')}
    ${goals}${batchBlock('metas')}</section>`;
}
// o formulário: o que ganha, como (investindo, gastando, outro plano), de onde vem (a conta e os cartões dela, ou o fixo) e o valor
export let FMETA = null;
export function goalProgText(f) {
  const v = Math.round((moneyNum(f.valor) || 0) * 100) / 100;
  if (!(v > 0) || !f.origem) return '';
  const p = goalProgress(Object.assign({}, f, dateRangeForm(f), { valor: v }));
  if (p.sem) return MSG_NO_GOAL[p.sem] + '.';
  if (f.tipo === 'plano') return `Você paga ${brl(p.tem)} por mês. ${p.ja ? 'Já paga isso.' : `São ${brl(p.falta)} a mais.`}`;
  return `${f.tipo === 'gasto' ? 'Sua média ' + onCards(f.cartoes) : 'Você tem aqui'}: ${brl(p.tem, 0)}${f.tipo === 'gasto' ? ' por mês' : ''}. ${p.ja ? 'Já dá.' : `Faltam ${brl(p.falta, 0)}.`}`;
}
const newGoal = () => ({ id: null, tipo: 'investido', origem: '', valor: '', periodo: 'mes', cada: '3', cadaUn: 'meses', ganha: '', plano: '' });
// O período do valor, da janela para o guardado: por mês, por ano ou, no Outro, de quantos meses (R$ 5.000 a cada 3 meses)
const dateRangeForm = f => { const r = f.periodo === 'meses' ? repetition(eachForm(f)) : { freq: f.periodo === 'ano' ? 'anual' : '' }; return r.cada ? { periodo: 'meses', cada: r.cada } : { periodo: r.freq === 'anual' ? 'ano' : 'mes' }; };
export function openGoal(id) {
  const m = id && S.d.metas.find(x => x.id === id);
  FMETA = Object.assign(newGoal(), m ? clone(m) : {});
  if (FMETA.periodo === 'meses') Object.assign(FMETA, goalMonths(FMETA) > 1 ? inUnit(FMETA.cada, ['meses', 'anos']) : { periodo: 'mes', cada: '3' });
  // A nova começa no Nenhum; uma de gasto de antes, sem a lista, no crédito
  if (!Array.isArray(FMETA.cartoes)) FMETA.cartoes = m ? cardList(m) : [];
  FMETA.erro = '';
  openSheet(() => {
    const f = FMETA, account = f.origem.startsWith('conta:') ? accountOf(f.origem.slice(6)) : null;
    const sec = (k, opts, end = '') => html`<div class="seg mini" role="radiogroup">${opts.map(([v, t]) => html`<button type="button" class="${f[k] === v ? 'on' : ''}" role="radio" aria-checked="${f[k] === v}" data-a="fmeta-seg" data-k="${k}" data-v="${v}">${ic(SEC_IC[v] || 'chev', 'ic-s')}${t}</button>`)}${end}</div>`;
    const other = f.periodo === 'meses', nEach = eachForm(f);
    const labelText = { investido: 'Investimento pedido', gasto: 'Gasto pedido', plano: 'Preço do plano' }[f.tipo];
    return {
      titulo: f.id ? 'Editar oportunidade' : 'Nova oportunidade',
      corpo: html`<div class="form-field"><label for="fmeta-gain">O que ganha</label><input id="fmeta-gain" class="inp" ${classes({ error: f.erro === 'ganha' })} data-fmeta="ganha" aria-required="true" .value=${valorVivo(f.ganha)} autocomplete="off"></div>
        ${f.id ? '' : tilesAI('metas')}
        <div class="form-field"><div class="lbl">Como</div>${sec('tipo', [['investido', 'Investindo'], ['gasto', 'Gastando'], ['plano', 'Outro plano']])}</div>
        ${f.tipo === 'plano' ? html`<div class="form-field"><div class="lbl" id="fmeta-origin-l">Qual assinatura<span class="fl-val">· ${f.origem ? benefitSource({ origem: f.origem }).nome : 'Nenhuma'}</span></div>${selectRecurring(f.origem, 'fmeta-origem', 'Qual assinatura')}</div>`
          : html`<div class="form-field"><div class="lbl" id="fmeta-origin-l">Qual conta</div>${accountChips(f.origem, 'fmeta-origem')}</div>`}
        ${f.tipo !== 'plano' && account && cardsOfAccount(account).length ? html`<div class="form-field"><div class="lbl" id="fmeta-cards-l">Quais cartões</div>${cardChips(f, account)}</div>` : ''}
        ${f.tipo === 'plano' ? html`<div class="form-field"><label for="fmeta-plan">Plano</label><input id="fmeta-plan" class="inp" data-fmeta="plano" .value=${valorVivo(f.plano || '')} placeholder="Ex.: 2 TB" autocomplete="off"></div>` : ''}
        <div class="form-field"><label for="fmeta-value">${labelText}</label>
          <div class="prefix" ${classes({ error: f.erro === 'valor' })}><span>R$</span><input id="fmeta-value" inputmode="decimal" data-fmeta="valor" aria-required="true" .value=${valorVivo(typeof f.valor === 'number' ? NF2.format(f.valor).replace(/,00$/, '') : String(f.valor ?? ''))} placeholder="${f.tipo === 'investido' ? '50.000' : f.tipo === 'gasto' ? '3.000' : '120'}"></div>
          ${f.tipo === 'investido' ? '' : chunks([sec('periodo', [['mes', 'Por mês'], ['ano', 'Por ano']],
            btOther(other, { role: 'radio', 'aria-checked': other, 'data-a': 'fmeta-seg', 'data-k': 'periodo', 'data-v': 'meses' }, nEach && capitalize(byDuration(everyTxt(nEach))))), other ? otherForm(f, 'fmeta', 'fmeta-seg', ['meses', 'anos'], { erro: f.erro === 'cada' }) : ''])}
          <div class="help-text" id="fmeta-st" aria-live="polite" .textContent=${live(goalProgText(f))}></div></div>`,
      pe: html`${f.id ? trashFooter('fmeta-excluir') : otherButton('fmeta-salvar')}<button class="btn pri" data-a="fmeta-salvar">${f.id ? html`${ic('check')}Salvar` : html`${ic('plus')}Adicionar`}</button>`,
    };
  });
}
// a conta ou o fixo escolhido; numa conta, os cartões ficam só os que ela tem (nenhum deles: o Nenhum)
export function goalSource(v) {
  const f = FMETA; f.origem = v || '';
  if (f.tipo === 'plano' || !f.origem.startsWith('conta:')) return;
  const c = accountOf(f.origem.slice(6));
  if (c) f.cartoes = goalCards(f, c);
}
// Quais cartões (Investindo e Gastando; 1.137.0): o Nenhum, marcado de início, e o débito e o crédito que a conta tem; o Nenhum
// tira os outros, e sem nenhum cartão volta o Nenhum
export function cardChips(f, c, action = 'fmeta-cartao') {
  const has = cardsOfAccount(c), q = goalCards(f, c);
  const bt = (v, name, on, iconName) => html`<button type="button" class="chip${on ? ' on' : ''}" role="checkbox" aria-checked="${on}" data-a="${action}" data-v="${v}">${ic(iconName, 'ic-s')}${name}</button>`;
  return html`<div class="chips" role="group" style="margin:0">${bt('nenhum', 'Nenhum', !q.length, 'x')}${has.map(x => bt(x, x === 'debito' ? 'Débito' : 'Crédito' + (c.cartao_nivel ? ' ' + c.cartao_nivel : ''), q.includes(x), 'card'))}</div>`;
}
export function saveGoal(isOther) {
  const f = FMETA, wins = String(f.ganha || '').trim().slice(0, NAME), value = Math.round((moneyNum(f.valor) || 0) * 100) / 100;
  if (!wins) { f.erro = 'ganha'; renderSheet(); toast('Diga o que ganha.'); return; }
  if (!(value > 0)) { f.erro = 'valor'; renderSheet(); toast('Diga o valor.'); return; }
  if (f.tipo !== 'investido' && f.periodo === 'meses' && !eachForm(f)) { f.erro = 'cada'; renderSheet(); return; }
  if (!f.origem) { toast(f.tipo === 'plano' ? 'Escolha a assinatura.' : 'Escolha a conta.'); return; }
  const c = f.tipo !== 'plano' ? accountOf(f.origem.slice(6)) : null, q = c ? goalCards(f, c) : [];
  const m = { id: f.id || 'mt-' + uid(), tipo: f.tipo, origem: f.origem, valor: value, ganha: wins };
  if (f.tipo === 'gasto' || q.length) m.cartoes = q;
  if (f.tipo !== 'investido') Object.assign(m, dateRangeForm(f));
  if (f.tipo === 'plano' && String(f.plano || '').trim()) m.plano = String(f.plano).trim().slice(0, NAME);
  if (f.trecho) m.trecho = f.trecho;
  const other = !f.id && !!isOther;
  persist(d => { const k = d.metas.findIndex(x => x.id === m.id); if (k >= 0) d.metas[k] = m; else d.metas.push(m); }, f.id ? 'Oportunidade salva' : other ? ADDED : 'Oportunidade cadastrada')
    .then(ok => {
      if (!ok) return;
      if (!other) { closeSheet(false, true); return; }
      // A próxima com o mesmo Como, a mesma conta (ou assinatura), os cartões e o período
      FMETA = Object.assign(newGoal(), { tipo: f.tipo, origem: f.origem, periodo: f.periodo, cada: f.cada, cadaUn: f.cadaUn, cartoes: (f.cartoes || []).slice(), erro: '' });
      afterTheOther('#fmeta-gain');
    });
}
// os avisos do Início: o que sobrou para usar e vence em até 30 dias, e o que vai parar porque o pagamento acabou. A promoção, as milhas e o
// benefício para usar não têm o que resolver aqui: somam no número do Agora até a pessoa abrir os Benefícios (o viewNotices guarda em avisos_vistos,
// que vale em todos os aparelhos) e de novo quando mudam. A chave de cada um diz qual é e até quando (ou o preço, no id da promoção)
export function benefitNotices(h) {
  const av = [], hj = h, use = [], param = [], seenItems = new Set(S.d.ajustes.avisos_vistos), toView = l => l.filter(x => !seenItems.has(x.k)).length;
  for (const b of S.d.beneficios) {
    if (isMiles(b)) continue;
    const c = benefitCycle(b, hj), o = benefitSource(b);
    if (!o.ativa && b.origem) param.push(`${b.nome}: ${o.tipo === 'fixo' ? 'o fixo ' + o.nome + ' acabou' : 'a conta saiu de Bancos'}`);
    else if (c.restante > 0 && !c.vencido && c.ate && daysBetween(hj, pData(c.ate)) <= 30) use.push({ k: `usar:${b.id}:${c.ate}`, t: `${b.nome} (${qtyBen(b, c.restante)}) até ${fDataC(pData(c.ate))}` });
  }
  const row = (n, iconName, hue, title, items, keys = []) => Object.assign(notice(n, { 'data-a': 'mais-tela', 'data-v': 'beneficios' }, hue, iconName, title, items.join(', ')), { chaves: keys });
  // milhas que vencem em até 60 dias
  const areDue = S.d.beneficios.filter(isMiles).map(b => ({ b, v: milesOf(b, hj).vence })).filter(x => x.v && daysBetween(hj, pData(x.v.data)) <= 60)
    .map(({ b, v }) => ({ k: `milhas:${b.id}:${v.data}`, t: `${milesName(b)}: ${NF0.format(v.qtd)} em ${fDataC(pData(v.data))}` }));
  // assinaturas em promoção que apareceram nos últimos 7 dias
  if (promosOn() && S.promos === undefined && !MISSING.has('promos')) loadPromos();
  const newList = promosOn() && S.promos && S.promos.ligado ? (S.promos.promocoes || []).filter(x => newPromo(x, hj)) : [];
  if (newList.length) {
    const n = new Set(newList.map(x => x.nome)).size, k = x => String(x.id || `promo:${x.nome}:${x.preco}`);
    av.push(row(new Set(newList.filter(x => !seenItems.has(k(x))).map(x => x.nome)).size, 'percent', '', n === 1 ? 'Assinatura em promoção' : `${n} assinaturas em promoção`,
      newList.slice(0, 5).map(x => `${x.nome}: ${outsideBrl(x.preco)} por mês${x.meses ? ' ' + monthsTxt(x.meses) : ''}`), newList.map(k)));
  }
  const dates = (l, ...r) => { if (l.length) av.push(row(toView(l), ...r, l.map(x => x.t), l.map(x => x.k))); };
  dates(areDue, 'plane', 'third', areDue.length === 1 ? 'Milhas que vencem' : `Milhas que vencem em ${areDue.length} programas`);
  dates(use, 'gift', 'third', use.length === 1 ? 'Benefício para usar' : `${use.length} benefícios para usar`);
  if (param.length) av.push(row(param.length, 'alert', 'warning', param.length === 1 ? 'Benefício que vai parar' : `${param.length} benefícios que vão parar`, param));
  return av;
}
// abriu os Benefícios: o que estava nos Avisos fica visto. Grava calado; a mesma chave só vai de novo depois de um minuto (sem
// conexão, ela tenta outra vez num desenho seguinte)
const SEEING = new Map();
export function viewNotices() {
  const seenItems = new Set(S.d.ajustes.avisos_vistos), now = Date.now();
  const newList = benefitNotices(today()).flatMap(x => x.chaves).filter(k => !seenItems.has(k) && !(now - SEEING.get(k) < 60000));
  if (!newList.length) return;
  newList.forEach(k => SEEING.set(k, now));
  persist(d => { d.ajustes.avisos_vistos = clearSeen([...(d.ajustes.avisos_vistos || []), ...newList]); }, '', null, true);
}
// de onde vem: os fixos de despesa e as contas e cartões dos bancos (a origem que saiu continua na lista): a conta em botões, só Banco · Pessoa, com
// a cor do banco; o fixo numa caixa de seleção (com o Procurar a partir de 8). so: quais contas; nenhum: o Nenhum na frente (o Cartão que acumula
// das milhas)
export const benefitAccountName = k => k.bancoNome + (k.pessoa ? ' · ' + k.pessoa : '');
export function accountChips(current, action, so = null, noneItem = false) {
  const ks = accounts().filter(k => !so || 'conta:' + k.id === current || so(k));
  const bt = (v, t, color) => html`<button type="button" class="chip${v === (current || '') ? ' on' : ''}" role="radio" aria-checked="${v === (current || '')}" data-a="${action}" data-v="${v}" style=${color ? `--c:${color}` : nothing}>${color ? html`<span class="boleto"></span>` : ic('x', 'ic-s')}${t}</button>`;
  const hasLeft = String(current || '').startsWith('conta:') && !accountOf(current.slice(6)) ? bt(current, benefitSource({ origem: current }).nome, '#B5B9C2') : '';  // a conta que saiu continua
  if (!ks.length && !noneItem && !hasLeft) return html`<p class="help-text" style="margin:0">Cadastre a conta em Mais › Bancos.</p>`;
  return html`<div class="chips origin-ch" role="radiogroup" style="margin:0">${noneItem ? bt('', 'Nenhum') : ''}${ks.map(k => bt('conta:' + k.id, benefitAccountName(k), colorOk(k.cor) || '#B5B9C2'))}${hasLeft}</div>`;
}
