/* A janela de um benefício. */
import { dateField, ic } from "../components/date-field.js";
import { toggleField } from "../components/fields.js";
import { noAccent } from "../components/photos.js";
import { iaOn } from "../components/search.js";
import { TOP_SHEET, openSheet, closeSheet, renderSheet } from "../components/sheet.js";
import { $, SEC_IC } from "../core/constants.js";
import { api, persist } from "../core/save.js";
import { JAN, notifyOutside, listIds, newOneName } from "../core/start.js";
import { S } from "../core/state.js";
import { accountOf, capitalize, otherNumber } from "../helpers/cash-math.js";
import { NF0, clone, fData, today, iso, moneyNum, pData, uid } from "../helpers/format.js";
import { suggested } from "../helpers/outside-rules.js";
import { attrs, classes, asText, html, live, chunks, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { accountPeople } from "./bank-form.js";
import { BLER } from "./benefits-reader.js";
import { BENEFIT_CURRENCY, benBox, cardsOfAccount, goalCards, benefitCycle, isMiles, benefitRow, milesRow, milesOf, milesName, benefitSource, benefitStep, qtyBen, renewalTxt } from "./benefits.js";
import { activeRecurrings } from "./cash-categories.js";
import { btOther, eachForm, otherRange, inUnit, otherNum, otherForm, tilesAI } from "./entry-form-parts.js";
import { FMETA, cardChips, accountChips, benefitAccountName } from "./goals.js";
import { urlDomain } from "./opportunities.js";
import { NAME, TEXT } from "../shared/text-sizes.js";

// os fixos de gasto (sem os aportes) que valem de agora em diante, e o escolhido mesmo que tenha acabado
export function benRecurrings(current) {
  const o = activeRecurrings().filter(r => r.tipo !== 'receita' && !r.aporte).map(r => ['fixo:' + r.id, r.descricao]);
  if (current && current.startsWith('fixo:') && !o.some(([v]) => v === current)) o.push([current, benefitSource({ origem: current }).nome]);
  return o.sort((a, b) => a[1].localeCompare(b[1], 'pt-BR'));
}
export function selectRecurring(current, action, name) {
  const o = benRecurrings(current);
  if (!o.length) return html`<p class="help-text" style="margin:0">Sem fixos de gasto. Cadastre em Mais › Fixos.</p>`;
  return html`<select class="inp" id="${action}" data-origem-sel="${action}" aria-label="${name}"><option value="">Escolha</option>${o.map(([v, t]) => html`<option value="${v}" .selected=${live(v === current)}>${t}</option>`)}</select>`;
}
// De onde vem: primeiro Nenhum, Conta ou Fixo, e embaixo a escolha (o modo fica na janela enquanto nada foi escolhido)
const sourceMode = f => f.origemModo != null ? f.origemModo : String(f.origem || '').startsWith('conta:') ? 'conta' : String(f.origem || '').startsWith('fixo:') ? 'fixo' : '';
export function sourceChoice(f, which, title) {
  const m = sourceMode(f), action = which + '-origem';
  const val = sourceName(f.origem) || 'Nenhum';
  return html`<div class="form-field"><div class="lbl" id="${action}-l">${title}<span class="fl-val">· ${val}</span></div>
    <div class="seg mini" role="radiogroup">${[['', 'Nenhum', 'x'], ['conta', 'Conta', 'bank'], ['fixo', 'Fixo', 'repeat']].map(([v, t, i]) =>
      html`<button type="button" class="${m === v ? 'on' : ''}" role="radio" aria-checked="${m === v}" data-a="origem-modo" data-f="${which}" data-v="${v}">${ic(i, 'ic-s')}${t}</button>`)}</div>
    ${m === 'conta' ? html`<div class="origin-choice">${accountChips(f.origem, action)}</div>` : m === 'fixo' ? html`<div class="origin-choice">${selectRecurring(f.origem, action, title)}</div>` : ''}</div>`;
}
export const sourceName = v => { const k = String(v || '').startsWith('conta:') && accountOf(v.slice(6)); return k ? benefitAccountName(k) : v ? benefitSource({ origem: v }).nome : ''; };
export const sourceForm = q => q === 'fben' ? FBEN : q === 'bler' ? BLER : q === 'fmeta' ? FMETA : null;
// O Apagar de uma janela fica no pé, só a lixeira, à esquerda do Salvar (o nome no aria-label e no title), como nos outros apps
export const trashFooter = action => html`<button class="btn risk only-ic" data-a="${action}" aria-label="Apagar" title="Apagar">${ic('trash')}</button>`;
// No pé de toda janela que cria (o lançamento, o investimento, a categoria, o banco, a oportunidade, o benefício e as horas), com contorno, à
// esquerda do Adicionar verde e do mesmo tamanho. Não aparece ao editar, no Duplicar nem no banco que se cadastra por cima do Conferir lançamentos
// (volta para ele). Também na janela do CorrerIA (afterTheOther)
export const ADDED = 'Adicionado. Pode adicionar o próximo.';
export const otherButton = (action, name = 'Adicionar e abrir outro', disabled = false) => html`<button class="btn other" data-a="${action}" data-mais="1" ?disabled=${disabled}>${ic('plus')}${name}</button>`;
// depois do Adicionar e abrir outro, a janela já com o próximo (limpa, com o que se repete): desenhada de novo, sem entrada
// nova no histórico, com o cursor no primeiro campo. Na janela do CorrerIA (JANELA), a página em volta fica sabendo de cada
// um (adicionado, com o nome) e a janela continua aberta; fechar depois só deles avisa fechou (o salvo é do Adicionar verde)
export function afterTheOther(focus) {
  if (JAN.aberta) {
    const name = newOneName();
    notifyOutside(Object.assign({ novo: 'adicionado', tipo: JAN.tipo }, name ? { nome: name } : {}));
    JAN.salvou = false;
    JAN.ids = listIds();
  }
  renderSheet();
  const el = focus && $(focus);
  if (el) el.focus();
}
// o formulário: nome, de onde vem, tipo, quanto, renova, desde, vale até e os usos do período
export let FBEN = null;
const SUG_BEN = ['Sala VIP', 'Créditos de uso', 'Seguro viagem', 'Garantia estendida', 'Cashback', 'Frete grátis', 'Streaming', 'Milhas'];
// Milhas no formulário: os campos do próximo nível e do próximo lote que vence ficam soltos (prox_*, venc_*) enquanto edita
export function dropMiles(f) {
  const p = f.proximo || {}, batches = (f.vencem || []).toSorted((a, c) => String(a.data).localeCompare(String(c.data)));
  return Object.assign(f, { prox_nivel: p.nivel || '', prox_pede: p.pede || '', prox_tem: p.tem || '', prox_unidade: p.unidade === 'trechos' ? 'trechos' : 'milhas',
    venc_qtd: batches[0] ? batches[0].qtd : '', venc_data: batches[0] ? batches[0].data : '', vencem_mais: batches.slice(1), saldo_antes: f.saldo });
}
export const numInt = v => Math.round(moneyNum(v) || 0);
// O saldo e o dia dele. Mudou: é o que o programa mostra agora, já sem os resgates de hoje, e a conta (milesOf) tira os do dia do saldo em diante. O
// _refresh_miles do assistant/benefits.py faz igual
function milesBalance(f) {
  const balance = numInt(f.saldo), h = iso(today());
  if (balance === numInt(f.saldo_antes) && f.saldo_em) return { saldo: balance, saldo_em: f.saldo_em };
  return { saldo: balance + (f.usos || []).reduce((s, u) => s + (u && u.data >= h ? +u.qtd || 0 : 0), 0), saldo_em: h };
}
function milesBody(f, sec, afterName) {
  const m = milesOf({ ...milesBalance(f), usos: f.usos, resgates: f.resgates,
    proximo: { nivel: f.prox_nivel, pede: numInt(f.prox_pede), tem: numInt(f.prox_tem), unidade: f.prox_unidade } });
  const p = m.proximo, thousand = v => String(v ?? '') === '' ? '' : NF0.format(numInt(v));
  const inp = (id, k, val, ph, extra = null) => html`<input id="${id}" class="inp" inputmode="numeric" data-milhar data-fben="${k}" .value=${valorVivo(thousand(val))} placeholder="${ph}" ${attrs(extra)}>`;
  const resg = (f.usos || []).filter(u => { const d = pData(u.data), src = pData(f.saldo_em); return d && (!src || d >= src); });
  // Fechada, a lista diz quantos tem (dizia «Nenhum»)
  const itemList = (labelText, items) => items.length ? html`<div class="form-field"><div class="lbl">${labelText}<span class="fl-val">· ${items.length}</span></div><ul class="miles-list">${items}</ul></div>` : '';
  return html`<div class="form-field"><label for="fben-nome">Nome</label><textarea id="fben-nome" rows="1" class="inp grow" ${classes({ error: f.erro === 'nome' })} data-fben="nome" aria-required="true" placeholder="Nome do programa" data-sug="dl-miles" autocomplete="off" .value=${valorVivo(f.nome)}></textarea>
      <datalist id="dl-miles">${suggested('milhas').map(x => html`<option value="${x}">`)}</datalist></div>
    ${afterName}
    <div class="form-field"><label for="fben-person">De quem</label><input id="fben-person" class="inp" data-fben="pessoa" .value=${valorVivo(f.pessoa || '')} placeholder="Ex.: Ana" data-sug="dl-miles-p" autocomplete="off">
      <datalist id="dl-miles-p">${accountPeople().map(x => html`<option value="${x}">`)}</datalist></div>
    <div class="form-field" data-junta><div class="lbl">Saldo e nível</div><div class="duo"><div><label for="fben-balance">Saldo</label><div class="prefix" ${classes({ error: f.erro === 'saldo' })}>${inp('fben-balance', 'saldo', f.saldo, '12.300')}<span>milhas</span></div></div>
      <div><label for="fben-level">Nível</label><input id="fben-level" class="inp" data-fben="nivel" .value=${valorVivo(f.nivel || '')} placeholder="Ex.: Prata" autocomplete="off"></div></div>
      ${resg.length ? html`<div class="help-text">Hoje: ${NF0.format(m.saldo)} milhas, com os resgates.</div>` : ''}</div>
    <div class="form-field" data-junta><div class="lbl">Próximo nível</div><div class="duo"><div><label for="fben-next">Nível</label><input id="fben-next" class="inp" data-fben="prox_nivel" .value=${valorVivo(f.prox_nivel || '')} placeholder="Ex.: Ouro" autocomplete="off"></div>
      <div><div class="lbl">O que se junta</div>${sec('prox_unidade', [['milhas', 'Milhas'], ['trechos', 'Trechos']])}</div></div>
      <div class="duo"><div><label for="fben-asks">Pede</label>${inp('fben-asks', 'prox_pede', f.prox_pede, '25.000', { 'data-rot': 'pede' })}</div><div><label for="fben-has">Você tem</label>${inp('fben-has', 'prox_tem', f.prox_tem, '3.200', { 'data-rot': 'tem' })}</div></div>
      ${p ? html`<div class="help-text" id="fmil-st">${p.ja ? 'Já dá para o ' + asText(p.nivel) + '.' : `Faltam ${asText(NF0.format(p.falta))} ${p.unidade} qualificáveis para o ${asText(p.nivel)}.`}</div>` : ''}</div>
    <div class="form-field"><label for="fben-due">Milhas que vencem</label>${inp('fben-due', 'venc_qtd', f.venc_qtd, '2.000')}</div>
    ${dateField('fben-venc-data', 'Vencem em', f.venc_data || '', { 'data-fben': 'venc_data' }, { tipo: 'longe', opcional: true })}
    ${(f.vencem_mais || []).length ? html`<div class="chips miles-batches">${f.vencem_mais.map((v, k) => html`<button type="button" class="chip" data-a="fmil-lote-rm" data-v="${k}" aria-label="Tirar ${NF0.format(v.qtd)} em ${fData(pData(v.data))}">${NF0.format(v.qtd)} em ${fData(pData(v.data))}${ic('x', 'ic-s')}</button>`)}</div>` : ''}
    <div class="form-field"><div class="lbl">Cartão que acumula</div>${accountChips(f.origem, 'fben-origem', k => !!k.cartao, true)}</div>
    <div class="form-field"><label for="fben-url">Página do programa</label><input id="fben-url" class="inp${f.erro === 'url' ? ' error' : ''}" type="url" inputmode="url" data-fben="url" .value=${valorVivo(f.url || '')} placeholder="https://…" autocomplete="off"></div>
    ${itemList('Do seu nível', (f.vantagens || []).map(v => html`<li>${v.nome}</li>`))}
    ${itemList('Para trocar', (f.resgates || []).toSorted((a, c) => a.milhas - c.milhas).map(r => html`<li class="${r.milhas <= m.saldo ? 'da' : ''}"><span>${r.nome}</span><b>${NF0.format(r.milhas)}</b>
      <small>${r.milhas <= m.saldo ? 'já dá' : 'faltam ' + asText(NF0.format(r.milhas - m.saldo))}</small></li>`))}
    ${itemList('Como trocar', (f.como || []).map(t => html`<li>${t}</li>`))}
    <div class="form-field"><label for="fben-obs">Observação</label><textarea id="fben-obs" class="inp grow" rows="1" data-fben="obs" placeholder="Ex.: 2 pontos por dólar no cartão" autocomplete="off" .value=${valorVivo(f.obs || '')}></textarea></div>
    ${resg.length ? html`<div class="form-field"><div class="lbl">Resgates depois do saldo<span class="fl-val">· ${resg.length}</span></div>${resg.map(u => html`<div class="benefit-usage"><span>${fData(pData(u.data))}</span><b>${NF0.format(+u.qtd || 0)}</b><button class="icbtn" data-a="fben-uso-rm" data-v="${u.id}" aria-label="Tirar este resgate">${ic('x', 'ic-s')}</button></div>`)}</div>` : ''}`;
}
// O Renova na janela: o guardado de tantos em tantos dias ou meses abre com o Outro marcado; renewalForm volta ao guardado
function dropRenewal(f) {
  const [unit, n] = benefitStep(f);
  return Object.assign(f, n && f.renova === unit ? { renova: 'outro', ...inUnit(n, [unit]) } : { renova: n ? f.renova : 'nunca', cada: '6', cadaUn: 'meses' });
}
function renewalForm(f) {
  if (f.renova !== 'outro') return { renova: f.renova };
  const n = eachForm(f);
  if (f.cadaUn === 'meses' && (n === 1 || n === 12)) return { renova: n === 1 ? 'mes' : 'ano' };
  return n ? { renova: f.cadaUn, cada: n } : { renova: 'nunca' };
}
// sobre: aberto por cima de outra janela (a lista dos benefícios de uma conta, em Editar banco), volta para ela
// um benefício novo (ini: o que já vem escolhido)
function newBenefit(ini) {
  const f = Object.assign({ id: null, nome: '', origem: '', tipo: 'contagem', total: '', moeda: 'BRL', renova: 'ano', desde: iso(today()), validade: '', obs: '', usos: [] }, ini || {});
  return Object.assign(isMiles(f) ? dropMiles(f) : f.cada ? f : dropRenewal(f), { era: '', erro: '' }, f.gar ? {} : dropWarranty({}));
}
export function openBenefit(id, about = false, ini = null) {
  const b = id && S.d.beneficios.find(x => x.id === id);
  // O Novo benefício dos Benefícios de Cartões já vem com Conta em De onde vem (e o cartão, quando há um só)
  FBEN = b ? clone(b) : newBenefit(ini);
  if (b) {
    FBEN.era = b.tipo;  // O tipo de antes (um programa de milhas já salvo não troca de tipo)
    if (isMiles(FBEN)) dropMiles(FBEN); else dropWarranty(dropRenewal(FBEN));
    FBEN.erro = '';
  }
  openSheet(() => {
    const f = FBEN, account = f.tipo !== 'vantagem', c = f.id && !isMiles(f) ? benefitCycle({ ...f, ...renewalForm(f) }) : null;
    const sec = (k, opts, end = '') => html`<div class="seg mini" role="radiogroup">${opts.map(([v, t]) => html`<button type="button" class="${f[k] === v ? 'on' : ''}" role="radio" aria-checked="${f[k] === v}" data-a="fben-seg" data-k="${k}" data-v="${v}">${ic(SEC_IC[v] || 'chev', 'ic-s')}${t}</button>`)}${end}</div>`;
    const other = f.renova === 'outro';
    const kinds = html`<div class="form-field"><div class="lbl">Tipo</div>${sec('tipo', [['contagem', 'Quantidade'], ['saldo', 'Saldo'], ['vantagem', 'Vantagem'], ['milhas', 'Milhas']])}</div>`;
    // A leitura com IA no alto (ao criar e nas milhas, onde ela atualiza o saldo), o Explicar com IA embaixo; e o mesmo título para todo tipo, com o
    // Nome e o Tipo nos mesmos lugares: no Editar benefício também, de todo tipo; o que a IA lê vai para o formulário, para conferir e salvar (como
    // nas milhas: applyAsset). Logo depois do Nome, que passou a ser o primeiro de toda janela
    const title = f.id ? 'Editar benefício' : 'Novo benefício', ia = tilesAI(isMiles(f) ? 'milhas' : 'ben');
    if (isMiles(f)) {
      return { titulo: title,
        // O Tipo some só num programa de milhas já salvo; um benefício que virou Milhas na janela pode voltar
        corpo: milesBody(f, sec, chunks([ia, f.era === 'milhas' ? '' : kinds])),
        pe: html`${f.id ? trashFooter('fben-excluir') : otherButton('fben-salvar')}<button class="btn pri" data-a="fben-salvar">${f.id ? html`${ic('check')}Salvar` : html`${ic('plus')}Adicionar`}</button>` };
    }
    const amount = html`<div class="prefix" ${classes({ error: f.erro === 'total' })}>${f.tipo === 'saldo' ? html`<span>${BENEFIT_CURRENCY[f.moeda] || 'R$'}</span>` : ''}<input id="fben-total" inputmode="decimal" data-fben="total" .value=${valorVivo(String(f.total ?? '').replace('.', ','))} placeholder="${f.tipo === 'saldo' ? '100' : '6'}"></div>`;
    const usages = (f.usos || []).filter(u => { const d = pData(u.data); return c && d && d >= pData(c.inicio) && (!c.fim || d < pData(c.fim)); });
    return {
      titulo: title,
      corpo: html`<div class="form-field"><label for="fben-nome">Nome</label><textarea id="fben-nome" rows="1" class="inp grow" ${classes({ error: f.erro === 'nome' })} data-fben="nome" aria-required="true" placeholder="Ex.: Sala VIP" data-sug="dl-ben" autocomplete="off" .value=${valorVivo(f.nome)}></textarea>
          <datalist id="dl-ben">${SUG_BEN.map(x => html`<option value="${x}">`)}</datalist></div>
        ${ia}
        ${kinds}
        ${sourceChoice(f, 'fben', 'De onde vem')}
        ${benCardsField(f)}
        ${warrantyField(f, sec)}
        ${account ? html`<div class="form-field"><label for="fben-total">${f.tipo === 'saldo' ? 'Valor' : 'Quantos'}</label>${f.tipo === 'saldo' ? html`<div class="duo">
            ${amount}
            ${sec('moeda', [['BRL', 'Reais'], ['USD', 'Dólares']])}</div>` : amount}</div>
          <div class="form-field"><div class="lbl">Renova</div>${sec('renova', [['mes', 'Todo mês'], ['ano', 'Todo ano'], ['nunca', 'Não renova']],
            btOther(other, { role: 'radio', 'aria-checked': other, 'data-a': 'fben-seg', 'data-k': 'renova', 'data-v': 'outro' }, capitalize(renewalTxt(renewalForm(f)))))}
            ${other ? otherForm(f, 'fben', 'fben-seg', ['dias', 'meses'], { erro: f.erro === 'cada' }) : ''}</div>` : ''}
        ${dateField('fben-desde', account && f.renova !== 'nunca' ? 'Renova a partir de' : 'Desde', f.desde || '', { 'data-fben': 'desde' }, { tipo: 'livre' })}
        ${dateField('fben-validade', 'Vale até', f.validade || '', { 'data-fben': 'validade' }, { tipo: 'longe', opcional: true })}
        <div class="form-field"><label for="fben-obs">Observação</label><textarea id="fben-obs" class="inp grow" rows="1" data-fben="obs" placeholder="Ex.: com 1 acompanhante" autocomplete="off" .value=${valorVivo(f.obs || '')}></textarea></div>
        ${aboutBenField(f)}
        ${f.id && account ? html`<div class="form-field benefit-usages" ?data-no-fold=${!usages.length}><div class="lbl">Usos deste período<span class="fl-val fl-fixed">· ${qtyBen(f, c.usado)} de ${qtyBen(f, +f.total || 0)}</span></div>${usages.length ? benBox(chunks(usages.map(u => html`<div class="benefit-usage"><span>${fData(pData(u.data))}</span><b>${qtyBen(f, +u.qtd || 0)}</b><button class="icbtn" data-a="fben-uso-rm" data-v="${u.id}" tabindex="-1" aria-label="Tirar este uso">${ic('x', 'ic-s')}</button></div>`))) : ''}</div>` : ''}${/* Sem usos, só o título com o «· 0 de N», sem a frase e sem fechar */ ''}
        ${explainButton(f)}`,
      pe: html`${f.id ? trashFooter('fben-excluir') : otherButton('fben-salvar')}<button class="btn pri" data-a="fben-salvar">${f.id ? html`${ic('check')}Salvar` : html`${ic('plus')}Adicionar`}</button>`,
    };
  }, null, about);
}
// Os benefícios de uma conta (ou de um fixo), por cima de Editar banco: tocar abre para editar; o Usei vale ali
export function openViewBenefits(origin) {
  openSheet(() => {
    const l = S.d.beneficios.filter(b => b.origem === origin);
    return {
      titulo: `Benefícios de ${asText(benefitSource({ origem: origin }).nome)}`, icone: 'gift', lista: true,
      corpo: l.length ? html`<div class="benefit-list benefit-see">${l.map(b => isMiles(b) ? milesRow(b) : benefitRow(b))}</div>` : html`<p class="note-text" style="margin:0">Nenhum benefício. Toque em Identificar.</p>`,
      pe: html`<button class="btn" data-a="ben-identificar" data-v="${origin}">${ic('ia', 'ic-s')}Identificar</button>`,  // Sem o Voltar no pé
    };
  }, null, true);
}
// O que é o benefício (para que serve) e o site oficial; Explicar com IA (explainButton) preenche os dois
function aboutBenField(f) {
  const site = /^https:\/\/\S+$/.test(String(f.url || '').trim()) ? String(f.url).trim() : '';
  return html`<div class="form-field"><label for="fben-desc">O que é</label><textarea id="fben-desc" class="inp grow" rows="2" data-fben="descricao" placeholder="Para que serve, como usar" autocomplete="off" .value=${valorVivo(f.descricao || '')}></textarea></div>
    <div class="form-field"><label for="fben-site">Site</label><input id="fben-site" class="inp" data-fben="url" type="url" inputmode="url" autocomplete="off" autocapitalize="off" spellcheck="false" .value=${valorVivo(f.url || '')} placeholder="https://…">
      ${site ? html`<a class="link benefit-site" href="${site}" target="_blank" rel="noopener">${ic('external-link', 'ic-s')}Abrir ${urlDomain(site)}</a>` : ''}</div>`;
}
// O Explicar com IA no fim da janela: escolhida a conta, embaixo, os cartões dela (Quais cartões, o mesmo da oportunidade): o benefício pode ser de
// um cartão (a sala VIP do crédito)
export const benAccount = f => String(f.origem || '').startsWith('conta:') ? accountOf(f.origem.slice(6)) : null;
function benCardsField(f) {
  const c = benAccount(f);
  return c && cardsOfAccount(c).length ? html`<div class="form-field"><div class="lbl" id="fben-cards-l">Quais cartões</div>${cardChips(f, c, 'fben-cartao')}</div>` : '';
}
// A garantia que o cartão dá a mais: num benefício «Garantia estendida» de uma conta com cartão de crédito, até quanto tempo ele soma à do
// fabricante. O InventarIA lê (cartoes_garantia do integracao.json). Igual ao garantia_meses do calc.py
const WARRANTY_RE = /\b(?:estend|extend|extens|prolong|ampli|dobr)\w*\W+(?:\w+\W+){0,2}garantias?\b|\bgarantias?\W+(?:\w+\W+){0,2}(?:estend|extend|extens|prolong|ampli|dobr|adiciona|a mais\b)/;
const WARRANTY_PRESETS = [['6', '6 meses'], ['12', '1 ano'], ['24', '2 anos']];
export const timeMonths = n => n % 12 === 0 ? (n === 12 ? '1 ano' : `${n / 12} anos`) : n === 1 ? '1 mês' : `${n} meses`;
export const warrantyMonths = b => isMiles(b) || !WARRANTY_RE.test(noAccent(b.nome)) ? 0 : +b.garantia_meses >= 1 && +b.garantia_meses <= 600 ? Math.round(+b.garantia_meses) : suggested('garantia_meses');
export const withWarranty = b => { const c = warrantyMonths(b) ? benAccount(b) : null; return !!(c && c.cartao); };
function dropWarranty(f) {
  const n = +f.garantia_meses || suggested('garantia_meses'), ready = WARRANTY_PRESETS.some(([v]) => +v === n);
  return Object.assign(f, { gar: ready ? String(n) : 'outro', garN: ready ? '18' : String(n) });
}
const warrantyForm = f => f.gar === 'outro' ? otherNumber(/^\d+$/.test(f.garN) ? +f.garN : 0, 'meses') : +f.gar || suggested('garantia_meses');
function warrantyField(f, sec) {
  if (!withWarranty(f)) return '';
  const other = f.gar === 'outro';
  return html`<div class="form-field"><div class="lbl">Garantia a mais, até</div>${sec('gar', WARRANTY_PRESETS, btOther(other, { role: 'radio', 'aria-checked': other, 'data-a': 'fben-seg', 'data-k': 'gar', 'data-v': 'outro' }, timeMonths(warrantyForm(f))))}
    ${other ? otherNum(f.garN, { id: 'fben-garn', 'data-fben': 'garN', 'aria-label': 'Quantos meses' }, { antes: '', depois: f.garN === '1' ? 'mês' : 'meses', erro: f.erro === 'gar' ? otherRange('meses') : '' }) : ''}
    <div class="help-text">O cartão dobra a garantia do fabricante, até esse tempo. O InventarIA soma na garantia do item.</div></div>`;
}
function explainButton(f) {
  return iaOn() ? html`<button type="button" class="btn out is-wide benefit-explain" data-a="fben-explicar" ?disabled=${f.explicando}>${ic('ia', 'ic-s')}${f.explicando ? 'Perguntando à IA…' : f.descricao ? 'Explicar de novo com IA' : 'Explicar com IA'}</button>
      ${f.erroIA && !f.explicando ? html`<p class="help-text msg-ai" role="alert">${f.erroIA}</p>` : ''}` : '';
}
// O que a IA escreveu abre o campo (fechado, só aparecia ao lado do título) e vem à vista; o que deu errado fica escrito embaixo do botão, e não só
// no aviso que some
function openFieldOf(sel) {
  const el = $(sel), c = el && el.closest('.fold-c.shut'), t = c && c.querySelector(':scope > .lbl');
  if (t) toggleField(t);
  return el;
}
export async function explainBenefit() {
  const f = FBEN, name = String((f && f.nome) || '').trim();
  if (!f || f.explicando) return;
  if (!name) { f.erro = 'nome'; renderSheet(); toast('Dê um nome ao benefício.'); return; }
  f.explicando = true; f.erroIA = ''; renderSheet();
  let ok = false, withSite = false;
  try {
    const r = await api.benefitsExplain({ nome: name, origem: f.origem || '' });
    if (FBEN !== f) return;
    f.descricao = r.descricao || f.descricao;
    if (r.url) f.url = r.url;
    ok = true; withSite = !!r.url;
    toast(r.url ? 'Explicado, com o site. Confira e salve.' : 'Explicado. Confira e salve.');
  } catch (e) {
    if (FBEN === f) f.erroIA = e.message || 'A IA não respondeu. Tente de novo.';
  }
  if (FBEN !== f) return;
  f.explicando = false; renderSheet();
  if (ok) {
    if (withSite) openFieldOf('#fben-site');
    const el = openFieldOf('#fben-desc');
    if (el) el.scrollIntoView({ block: 'nearest' });
  } else {
    const m = $('#sheets .msg-ai');
    if (m) m.scrollIntoView({ block: 'nearest' });
  }
}
function saveMiles(isOther) {
  const f = FBEN, name = String(f.nome || '').trim().slice(0, NAME);
  if (!name) { f.erro = 'nome'; renderSheet(); toast('Diga o programa.'); return; }
  const b = { id: f.id || 'bn-' + uid(), tipo: 'milhas', nome: name, origem: f.origem || '', ...milesBalance(f), usos: (f.usos || []).slice(-200) };
  for (const k of ['pessoa', 'nivel', 'obs']) if (String(f[k] || '').trim()) b[k] = String(f[k]).trim().slice(0, k === 'obs' ? 80 : 40);
  let url = String(f.url || '').trim();
  if (url && !/^[a-z]+:/i.test(url)) url = 'https://' + url;  // «programa.com.br», como a página de ofertas do banco
  if (url && !/^https?:\/\/[^\s.]+\.\S+$/i.test(url)) { f.erro = 'url'; renderSheet(); toast('Use o endereço da página, começando com https://'); return; }
  if (url) b.url = url.slice(0, 300);
  if (String(f.prox_nivel || '').trim() && numInt(f.prox_pede) > 0) b.proximo = { nivel: String(f.prox_nivel).trim().slice(0, NAME), pede: numInt(f.prox_pede), tem: numInt(f.prox_tem), unidade: f.prox_unidade === 'trechos' ? 'trechos' : 'milhas' };
  const batches = (numInt(f.venc_qtd) > 0 && f.venc_data ? [{ qtd: numInt(f.venc_qtd), data: f.venc_data }] : []).concat(f.vencem_mais || []);
  if (batches.length) b.vencem = batches.sort((a, c) => String(a.data).localeCompare(String(c.data)));
  for (const k of ['vantagens', 'resgates', 'como']) if ((f[k] || []).length) b[k] = f[k].slice(0, k === 'como' ? 5 : 15);
  writeBenefit(f, b, isOther);
}
// grava o benefício (ou o programa de milhas); no Adicionar e abrir outro, o próximo com o mesmo tipo e o mesmo De onde vem (os cartões, a moeda e o
// Renova também)
function writeBenefit(f, b, isOther) {
  const other = !f.id && !!isOther;
  persist(d => { const k = d.beneficios.findIndex(x => x.id === b.id); if (k >= 0) d.beneficios[k] = b; else d.beneficios.push(b); }, f.id ? 'Benefício salvo' : other ? ADDED : 'Benefício cadastrado')
    .then(ok => {
      if (!ok) return;
      if (!other) { closeSheet(false, true); return; }
      FBEN = newBenefit(Object.assign({ tipo: f.tipo, origem: f.origem || '' }, f.origemModo != null ? { origemModo: f.origemModo } : {},
        Array.isArray(f.cartoes) ? { cartoes: f.cartoes.slice() } : {}, isMiles(f) ? {} : { moeda: f.moeda, renova: f.renova, cada: f.cada, cadaUn: f.cadaUn }));
      afterTheOther('#fben-nome');
    });
}
export function saveBenefit(isOther) {
  if (isMiles(FBEN)) { saveMiles(isOther); return; }
  const f = FBEN, name = String(f.nome || '').trim().slice(0, NAME), account = f.tipo !== 'vantagem', total = Math.round((moneyNum(f.total) || 0) * 100) / 100;
  if (!name) { f.erro = 'nome'; renderSheet(); toast('Dê um nome ao benefício.'); return; }
  if (account && !(total > 0)) { f.erro = 'total'; renderSheet(); toast(f.tipo === 'saldo' ? 'Diga o valor.' : 'Diga quantos.'); return; }
  if (account && f.renova === 'outro' && !eachForm(f)) { f.erro = 'cada'; renderSheet(); return; }
  const b = { id: f.id || 'bn-' + uid(), nome: name, origem: f.origem || '', tipo: f.tipo, ...(account ? renewalForm(f) : { renova: 'nunca' }), desde: f.desde || iso(today()), usos: (f.usos || []).slice(-200) };
  if (account) b.total = total;
  if (f.tipo === 'saldo') b.moeda = f.moeda === 'USD' ? 'USD' : 'BRL';
  if (f.validade) b.validade = f.validade;
  if (String(f.obs || '').trim()) b.obs = String(f.obs).trim().slice(0, TEXT);
  if (String(f.descricao || '').trim()) b.descricao = String(f.descricao).trim().slice(0, TEXT);
  const site = String(f.url || '').trim();
  if (site && !/^https:\/\/\S+$/.test(site)) { f.erro = 'url'; renderSheet(); toast('Use o endereço do site, começando com https://'); return; }
  if (site) b.url = site.slice(0, 300);
  const cb = benAccount(f), qc = cb ? goalCards(f, cb) : [];
  if (qc.length) b.cartoes = qc;
  if (withWarranty(b)) {
    if (!warrantyForm(f)) { f.erro = 'gar'; renderSheet(); return; }
    b.garantia_meses = warrantyForm(f);
  }
  writeBenefit(f, b, isOther);
}
// Usei: a quantidade desconta 1 na hora; o saldo pergunta quanto
export function useBenefit(id) {
  const b = S.d.beneficios.find(x => x.id === id);
  if (!b) return;
  const thousand = isMiles(b), remains = q => thousand ? `${NF0.format(Math.max(0, milesOf(b).saldo - q))} milhas` : qtyBen(b, Math.max(0, benefitCycle(b).restante - q));
  const postEntry = qtyCount => persist(d => { const x = d.beneficios.find(y => y.id === id); if (x) x.usos = (x.usos || []).concat([{ id: 'u-' + uid(), data: iso(today()), qtd: qtyCount }]).slice(-200); },
    `${thousand ? milesName(b) : b.nome}: ${thousand ? 'ficam' : 'restam'} ${remains(qtyCount)}`).then(ok => { if (ok && TOP_SHEET) renderSheet(); return ok; });  // a lista de uma conta, aberta
  if (thousand) {  // Resgatei: quantas milhas
    FBEN = { usar: id, valor: '' };
    openSheet(() => ({ titulo: `Quantas milhas resgatou de ${asText(milesName(b))}?`, corpo: html`<div class="form-field"><label for="fben-used">Milhas</label><div class="prefix"><input id="fben-used" inputmode="numeric" data-milhar data-fben="valor" .value=${valorVivo(FBEN.valor)} placeholder="0"><span>milhas</span></div>
      <div class="help-text">Tem ${NF0.format(milesOf(b).saldo)}.</div></div>`,
      pe: html`<button class="btn pri" data-a="fben-usou">${ic('minus')}Descontar</button>` }));
    setTimeout(() => { const i = $('#fben-used'); if (i) i.focus(); }, 60);
    FBEN.lancar = postEntry;
    return;
  }
  if (b.tipo !== 'saldo') { postEntry(1); return; }
  FBEN = { usar: id, valor: '' };
  openSheet(() => ({ titulo: `Quanto usou de ${asText(b.nome)}?`, corpo: html`<div class="form-field"><label for="fben-used">Valor</label><div class="prefix"><span>${BENEFIT_CURRENCY[b.moeda] || 'R$'}</span><input id="fben-used" inputmode="decimal" data-fben="valor" .value=${valorVivo(FBEN.valor)} placeholder="0"></div>
      <div class="help-text">Restam ${qtyBen(b, benefitCycle(b).restante)}.</div></div>`,
    pe: html`<button class="btn pri" data-a="fben-usou">${ic('minus')}Descontar</button>` }));
  setTimeout(() => { const i = $('#fben-used'); if (i) i.focus(); }, 60);
  FBEN.lancar = postEntry;
}
