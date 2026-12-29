/* Os pedaços da janela de um lançamento: aporte, imposto, racha e reembolso. */
import { DIAS_LONGOS, campoData, ic } from "../components/date-field.js";
import { semAcento } from "../components/photos.js";
import { iaOn, linhaChave, rotuloCampo } from "../components/search.js";
import { FOLHA, abrirFolha, pintarFolha } from "../components/sheet.js";
import { vozPronta } from "../components/voice.js";
import { $ } from "../core/constants.js";
import { pintarFolhaDepois } from "../core/events-input.js";
import { REEMB_PRAZO, S, limparReembolso } from "../core/state.js";
import { FDS, MESES_LONGOS, OUTRO_ATE, acharLanc, addYm, ajustaFds, catDe, chaveDescricao, chavePago, contaDe, contas, dataNoMes, diaExtenso, diaUtil, ehAporte, ehEstorno, feriado, maiuscula, mesesFixo, numeroOutro, recPorId, ymDe, ymHoje } from "../helpers/cash-math.js";
import { NF2, brl, clone, corOk, fData, hoje, iso, pData, plural } from "../helpers/format.js";
import { bancoDe, porEscopo, valorHoje } from "../helpers/investments-math.js";
import { planRefundDays } from "../helpers/outside-rules.js";
import { camOk } from "../shared/camera.js";
import { attrs, classes, emTexto, html, juntar, nothing, pedacos, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { pessoasContas } from "./bank-form.js";
import { dividirOn, parteRacha, rachaDe, semDesde } from "./cash-flow.js";
import { montarFormLanc } from "./entry-form.js";
import { acabaGratis } from "./home.js";
import { F, definirValor } from "./investment-form.js";
import { URL_OFERTAS } from "./opportunities.js";
import { PF } from "./pay.js";
import { finOn } from "./purchase-simulator.js";
import { prazoReemb, reembOn, reembolsoDe } from "./refunds.js";
import { estadoHoras } from "./salary-hours.js";
import { campoOpcoes } from "./settings.js";

/* ------------------------------------------------------------------ Caixa: formulários */
export const round2 = v => Math.round((+v || 0) * 100) / 100;
export function ultimaConta(tipo) {
  const l = S.d.lancamentos.filter(x => x.tipo === tipo && x.conta && !x.ajuste && !ehEstorno(x)).sort((a, b) => a.data < b.data ? 1 : -1)[0];
  if (l) return { conta: l.conta, cartao: !!l.cartao };
  const c = contas().find(x => tipo === 'despesa' && x.cartao) || contas()[0];
  return { conta: c?.id || '', cartao: false };
}

// aberta de dentro de outra janela (Apagar fixo do formulário, por exemplo), fica por cima dela: Cancelar, X e Voltar voltam
// para a de baixo; escolher uma opção fecha todas e faz
export function escolher({ titulo, texto, opcoes }) {
  abrirFolha(() => ({
    titulo,
    corpo: html`<p class="conf-txt">${texto}</p>`,
    pe: html`<div class="pe-col">${opcoes.map((o, i) => html`<button class="btn${o.perigo ? ' perigo' : o.pri ? ' pri' : ''}" data-a="escolha" data-v="${i}">${ic(o.icone || (o.perigo ? 'trash' : o.pri ? 'check' : 'chev'), 'ic-s')}${o.rotulo}</button>`)}
      <button class="btn" data-a="fechar">${ic('x')}Cancelar</button></div>`,
  }), null, !!FOLHA);
  FOLHA.opcoes = opcoes;
}

// O Adicionar de Mais › Benefícios, no lugar do Novo benefício e do Nova oportunidade do fim dos cartões
export function abrirEscolhaBen() {
  abrirFolha(() => ({
    titulo: 'Adicionar',
    corpo: html`<div class="escolhas">
      <button class="op" data-a="ben-novo"><span class="op-ic ok">${ic('gift')}</span><span class="op-t"><b>Benefício</b><span>Crédito, vantagem, seguro ou milhas de um plano, conta ou cartão</span></span>${ic('chev', 'chev')}</button>
      <button class="op" data-a="meta-nova"><span class="op-ic neutro">${ic('trend')}</span><span class="op-t"><b>Oportunidade</b><span>O que falta para ganhar mais: investindo, gastando ou mudando de plano</span></span>${ic('chev', 'chev')}</button>
    </div>`,
  }));
}
export function abrirEscolhaNovo() {
  abrirFolha(() => ({
    titulo: 'Adicionar',
    corpo: html`<div class="escolhas">
      <button class="op" data-a="lanc-novo" data-v="despesa"><span class="op-ic alerta">${ic('minus')}</span><span class="op-t"><b>Despesa</b><span>Conta, compra, gasto fixo ou parcelado</span></span>${ic('chev', 'chev')}</button>
      <button class="op" data-a="lanc-novo" data-v="receita"><span class="op-ic ok">${ic('plus')}</span><span class="op-t"><b>Recebimento</b><span>Salário, freelance, pix recebido</span></span>${ic('chev', 'chev')}</button>
      ${estadoHoras().pronto ? html`<button class="op" data-a="horas-nova"><span class="op-ic ok">${ic('clock')}</span><span class="op-t"><b>Horas trabalhadas</b><span>As horas de um dia, para o salário por hora</span></span>${ic('chev', 'chev')}</button>` : ''}
      <button class="op" data-a="aporte-novo"><span class="op-ic apo">${ic('wallet')}</span><span class="op-t"><b>Aporte</b><span>Compromisso de aplicar nos seus investimentos</span></span>${ic('chev', 'chev')}</button>
      <button class="op" data-a="ia" data-v="caixa"><span class="op-ic">${ic('ia')}</span><span class="op-t"><b>Ler com IA</b><span>Fatura em PDF, print, foto de papel ou texto do WhatsApp</span></span>${ic('chev', 'chev')}</button>
      <button class="op" data-a="extrato"><span class="op-ic neutro">${ic('sheet')}</span><span class="op-t"><b>Trazer o extrato</b><span>O arquivo OFX ou CSV que o banco deixa baixar</span></span>${ic('chev', 'chev')}</button>
      <button class="op" data-a="novo-inv"><span class="op-ic neutro">${ic('wallet')}</span><span class="op-t"><b>Investimento</b><span>CDB, Tesouro, poupança, ações</span></span>${ic('chev', 'chev')}</button>
      ${S.d.investimentos.length ? html`<button class="op" data-a="ia-saldos" data-v=""><span class="op-ic">${ic('ia')}</span><span class="op-t"><b>Atualizar investimentos</b><span>Lista com o valor de agora de cada investimento; a IA calcula os aportes</span></span>${ic('chev', 'chev')}</button>` : ''}
      <button class="op" data-a="ben-novo"><span class="op-ic ok">${ic('gift')}</span><span class="op-t"><b>Benefício</b><span>Crédito, vantagem, seguro ou milhas de um plano, conta ou cartão</span></span>${ic('chev', 'chev')}</button>
      <button class="op" data-a="meta-nova"><span class="op-ic neutro">${ic('trend')}</span><span class="op-t"><b>Oportunidade</b><span>O que falta para ganhar mais: investindo, gastando ou mudando de plano</span></span>${ic('chev', 'chev')}</button>
      ${finOn() ? html`<button class="op" data-a="fin-novo"><span class="op-ic alerta">${ic('hand-coins')}</span><span class="op-t"><b>Financiamento</b><span>A casa, o carro ou um empréstimo em parcelas</span></span>${ic('chev', 'chev')}</button>` : ''}
    </div>`,
  }));
}

/* --------- lançamento */
export let LF = null;
export function setLF(v) { return (LF = v); }
// sobre: por cima da janela aberta, e o Voltar volta para ela
export function abrirLancamento(id, preset, sobre) {
  const l = id ? acharLanc(id) : null;
  if (id && !l) { toast('Esse lançamento não existe mais.'); return; }
  if (l) {
    LF = { id: l.id, virtual: !!l.virtual, recorrencia: l.recorrencia || null, competencia: l.competencia || null, grupo: l.grupo || null,
      parcela: l.parcela || null, ajuste: !!l.ajuste, tipo: l.tipo, valor: +l.valor || 0, descricao: l.descricao || '', categoria: l.categoria || '',
      data: l.data, pago: !!l.pago, pagoMexido: true, conta: l.conta || '', cartao: !!l.cartao, obs: l.obs || '', obsAberta: !!l.obs, codigo: l.codigo || '', compra: l.compra || '',
      repete: 'nao', vezes: 12, cada: '3', cadaUn: 'meses', erros: {}, catsNovas: [],
      partes: clone(l.partes || []), descontos: clone(l.descontos || []), descAberto: String(id).startsWith('d:'), recibo: null, lendoRecibo: false,
      vinculo: l.vinculo || '', ligadosNovos: [], aporte: ehAporte(l), pagoOrig: !!l.pago, valorOrig: +l.valor || 0,
      faturaPaga: l.pago && l.fatura ? [chavePago(l), l.fatura] : null,
      investimento: l.investimento || (l.recorrencia && recPorId().get(l.recorrencia)?.investimento) || '',
      fds: (l.recorrencia && recPorId().get(l.recorrencia)?.fds) || '' };
    const rb = reembolsoDe(l);
    if (rb) Object.assign(LF, reembNoForm(rb));
    const ir = irDe(l);
    const rx = rachaDe(l);
    if (rx) Object.assign(LF, { rxOn: true, rxCom: rx.com || '', rxQuanto: rx.quanto || 'metade', rxValor: +rx.valor || 0, rxPagou: rx.pagou || '', rxOk: rx.ok || '' });
    const teste = l.recorrencia && recPorId().get(l.recorrencia)?.gratis;
    if (teste) Object.assign(LF, { gratisOn: true, gratisLink: teste.link || '' });
    if (ir) Object.assign(LF, { irOn: true, irQuem: ir.quem || '', irDoc: docEscrito(ir.doc || ''), irVolta: +ir.volta || 0 });
    if (luzTravada(LF) && LF.virtual && (LF.competencia || '') > ymHoje()) { const m = luzDoMes(LF.recorrencia); if (m) LF.valor = LF.valorOrig = +m.valor || 0; }
  } else {
    const tipo = preset?.tipo || 'despesa';
    LF = Object.assign({ id: null, tipo, valor: 0, descricao: '', categoria: '', data: iso(hoje()), pago: true, pagoMexido: false,
      obs: '', obsAberta: false, repete: 'nao', vezes: 10, cada: '3', cadaUn: 'meses', erros: {}, catsNovas: [],
      partes: [], descontos: [], descAberto: false, recibo: null, lendoRecibo: false, vinculo: '', ligadosNovos: [], pagoOrig: false, investimento: '', fds: '' }, ultimaConta(tipo), preset || {});
  }
  abrirFolha(montarFormLanc, null, !!PF || !!sobre);  // a compra vista ao pagar a fatura: por cima, e o Voltar volta para ela
}

/* a conta do aporte é uma só, aqui e no shared_data.py (o aplicado e o somar_aporte). O lançamento guarda em qual investimento entrou
   (investimento) e quanto somou (aplicado): pagar de novo não soma outra vez, e voltar para a aplicar tira só isso. O que a tela pagou
   antes não tem o aplicado: vale o valor dele */
export const aplicadoDe = l => (l.aplicado != null ? Math.max(0, +l.aplicado || 0) : l.pago && l.investimento ? +l.valor || 0 : 0);
// x: o lançamento, já como ficou; tinha: o que ele já tinha somado (o aplicadoDe de antes de mudar); inv: em qual investimento
export function somarAporte(d, x, tinha, inv) {
  const quanto = x.pago ? +x.valor || 0 : 0, dif = round2(quanto - tinha);
  if (x.pago) Object.assign(x, { investimento: inv.id, aplicado: quanto }); else delete x.aplicado;
  if (dif && inv) definirValor(inv, Math.max(0, round2(valorHoje(inv, hoje(), d) + dif)), iso(hoje()));
  const r = x.pago && x.recorrencia && d.recorrencias.find(y => y.id === x.recorrencia);
  if (r) r.investimento = inv.id;
}
// no formulário, o aplicado que volta para a aplicar: quanto sai do investimento
export function ajudaDesfazAporte(f) {
  const x = f.aporte && f.pagoOrig && !f.pago ? S.d.lancamentos.find(l => l.id === f.id) : null, v = x ? aplicadoDe(x) : 0;
  const inv = v ? S.d.investimentos.find(i => i.id === x.investimento) : null;
  return inv ? html`<div class="ajuda">${inv.nome}: ${brl(valorHoje(inv))} → ${brl(Math.max(0, valorHoje(inv) - v))}.</div>` : '';
}
// Aporte aplicado: para onde foi o dinheiro. No cadastro do compromisso (a aplicar) não precisa;
// para dar como aplicado, sim (se houver investimentos), e o valor soma a ele.
export function invsDoAporte() { return porEscopo('meu'); }
export function campoInvestimentoAporte(o, chave = 'lf-inv') {
  const lista = invsDoAporte();
  if (!lista.length) return html`<div class="campo"><div class="lbl">Em qual investimento</div><p class="ajuda" style="margin:0">Cadastre o investimento em Invest primeiro.</p></div>`;
  if (!o.investimento && lista.length === 1) o.investimento = lista[0].id;
  const sel = lista.find(i => i.id === o.investimento);
  return html`<div class="campo"><div class="lbl">Em qual investimento</div><div class="chips" style="margin:0">
    ${lista.map(i => html`<button class="chip${o.investimento === i.id ? ' on' : ''}" data-a="${chave}" data-v="${i.id}" style="--c:${corOk(bancoDe(i.banco)?.cor) || 'var(--c0)'}"><span class="bol"></span>${i.nome}</button>`)}</div>
    ${o.erroInv ? html`<div class="msg-erro">${o.erroInv}</div>` : ''}
    ${sel ? html`<div class="ajuda">${sel.nome}: ${brl(valorHoje(sel))} → ${brl(valorHoje(sel) + (+o.valor || 0))}.</div>` : ''}</div>`;
}

// Adicionar › Nova despesa e Novo investimento: trazer de mensagem, arquivo ou fala, em quadrinhos tracejados logo depois do nome, como no ResolvIA
// e no CronologIA (Ler com IA mora aqui, não no cabeçalho). Também no Novo benefício (modo ben), nas milhas (milhas) e na Nova oportunidade (metas),
// sempre no mesmo lugar; a leitura dos benefícios (abrirLerBeneficios) abre por cima da janela
export const MODOS_BEN = ['ben', 'milhas', 'metas'];
export function tilesIA(modo) {
  // O extrato por arquivo não usa a IA: aparece também com ela desligada
  const ext = modo === 'caixa' ? html`<button type="button" class="link imp-saldos" data-a="extrato" data-sobre="1">${ic('sheet', 'ic-s')}Trazer o extrato</button>` : '';
  if (!iaOn()) return ext && html`<div class="campo imp-campo sem-ia">${ext}</div>`;
  const ben = MODOS_BEN.includes(modo), pdf = modo === 'caixa' || ben, voz = !ben && vozPronta();
  const t = (inicio, icone, txt, nota) => html`<button type="button" class="imp-tile" data-a="ia-de" data-v="${modo}" data-ini="${inicio}">${ic(icone)}<span>${txt}${nota ? html`<small>${nota}</small>` : ''}</span></button>`;
  return html`<div class="campo imp-campo" data-modo="${modo}"><div class="lbl">Trazer de mensagem ou imagem</div>
    <div class="imp-tiles${voz ? ' quatro' : ''}">${t('texto', 'clipboard-paste', 'Colar mensagem')}${t('arquivo', modo === 'caixa' ? 'receipt' : 'image', pdf ? 'Escolher fotos ou PDF' : 'Escolher fotos')}${t('camera', 'scan', 'Digitalizar com\u00a0IA', camOk() ? '' : 'Precisa de endereço seguro')}${voz ? t('voz', 'mic', 'Falar') : ''}</div>
    ${modo === 'invest' && S.d.investimentos.length && !(F && F.id) ? html`<button type="button" class="link imp-saldos" data-a="ia-saldos" data-sobre="1" data-v="${F && F.titular === 'terceiros' ? F.terceiro || '' : ''}">${ic('ia', 'ic-s')}Atualizar vários investimentos</button>` : ''}${ext}</div>`;
}

// Com a Conta de luz ligada, o valor deste mês do fixo dela vem do consumo e muda sozinho até ser pago (atualizar_energia): todo mês ainda não pago
// do fixo, também os próximos (o toque no Fixos abre o mês que vem)
export function luzTravada(f) {
  return !!S.luzFixo && !!f.id && f.tipo !== 'receita' && f.recorrencia === S.luzFixo && !f.pago;
}
// o lançamento deste mês do fixo da luz, com a projeção que o atualizar_energia escreve
export const luzDoMes = rid => S.d.lancamentos.find(l => l.recorrencia === rid && l.competencia === ymHoje() && !l.pulado && /(?:^| · )Energia: /.test(l.obs || ''));
// O Repetir da janela: o que se repete, de quantos em quantos meses, e os nomes de cada caso no pé e nos avisos
export const repeteFixo = f => ['mensal', 'anual', 'meses'].includes(f.repete);
export const mesesForm = f => f.repete === 'anual' ? 12 : f.repete === 'meses' && cadaForm(f) || 1;
export const nomesFixo = n => n === 1 ? ['deste mês', 'Salvar só este mês', 'Salvar todos os meses', 'este mês'] : n === 12 ? ['deste ano', 'Salvar só este ano', 'Salvar todos os anos', 'este ano']
  : ['desta vez', 'Salvar só esta vez', 'Salvar todas as vezes', 'esta vez'];
// O Outro, com o lápis, no fim das opções; marcado, o número e, quando há mais de uma, a unidade em botões, logo abaixo. O data-diz é o escolhido em
// palavras: o título fechado nunca diz só «Outro»
export const btOutro = (on, attributes, diz) => html`<button type="button" class="${on ? 'on' : ''}" data-diz=${on && diz != null ? diz || 'Nenhum' : nothing} ${attrs(attributes)}>${ic('edit', 'ic-s')}Outro</button>`;
export function numOutro(valor, attributes, { antes = 'A cada', depois = '', unidades = '', erro = '', ajuda = '' } = {}) {
  const campo = html`<div class="pref" ${classes({ erro })}>${antes ? html`<span>${antes}</span>` : ''}<input inputmode="numeric" maxlength="3" autocomplete="off" .value=${valorVivo(String(valor || ''))} ${attrs(attributes)}>${depois ? html`<span>${depois}</span>` : ''}</div>`;
  return html`<div class="outro-n">${unidades ? html`<div class="duo">${campo}<div><div class="seg mini" role="radiogroup" aria-label="Unidade">${unidades}</div></div></div>` : campo}${erro ? html`<div class="msg-erro">${erro}</div>` : ''}${ajuda ? html`<div class="ajuda">${ajuda}</div>` : ''}</div>`;
}
// numa janela: f.cada é o que foi digitado e f.cadaUn a unidade (form: o data- do campo; acao: a dos botões). cadaForm dá o
// número como fica guardado (em minutos, dias ou meses; 0: fora da faixa) e naUnidade faz o caminho de volta (24 meses: 2 anos)
const UN_VALE = { horas: 60, anos: 12 };
export const cadaForm = f => numeroOutro(/^\d+$/.test(f.cada) ? +f.cada : 0, f.cadaUn) * (UN_VALE[f.cadaUn] || 1);
export const faixaOutro = un => `De 1 a ${OUTRO_ATE[un]} ${un}.`;
export function naUnidade(n, uns) {
  const [un, maior] = uns;
  return UN_VALE[maior] && n % UN_VALE[maior] === 0 ? { cada: String(n / UN_VALE[maior]), cadaUn: maior } : { cada: String(n), cadaUn: un };
}
export function outroForm(f, form, acao, uns, { antes = 'A cada', erro = false, ajuda = '' } = {}) {
  const un = u => html`<button type="button" class="${f.cadaUn === u ? 'on' : ''}" role="radio" aria-checked="${f.cadaUn === u}" data-a="${acao}" data-k="cadaUn" data-v="${u}">${ic(uns[0] === 'minutos' ? 'clock' : 'calendar', 'ic-s')}${maiuscula(u)}</button>`;
  return numOutro(f.cada, { id: `${form}-cada`, [`data-${form}`]: 'cada', 'aria-label': `${antes ? 'A cada quantos' : f.cadaUn === 'horas' ? 'Quantas' : 'Quantos'} ${f.cadaUn}` },
    { antes, unidades: pedacos(uns.map(un)), erro: erro ? faixaOutro(f.cadaUn) : '', ajuda });
}
export const digitarCada = (f, el) => { f.cada = el.value = el.value.replace(/\D/g, '').slice(0, 3); pintarFolhaDepois(); };
// nas Configurações, que gravam na hora: tocar no Outro começa em 10 dias, e o número grava ao sair dele (data-outro-dias)
export function escolhaDias(k, acao, prontas, vale, rotulo, antes = '', cls = '', fim = '') {
  const outro = !prontas.some(([v]) => v === vale);
  return html`<div class="seg mini${cls}" data-sc-grade role="radiogroup" aria-label="${rotulo}">${prontas.map(([v, t, icone]) =>
    html`<button class="${v === vale ? 'on' : ''}" role="radio" aria-checked="${v === vale}" data-a="${acao}" data-v="${v}">${ic(icone || (v ? 'calendar' : 'x'), 'ic-s')}${t}</button>`)}${
    btOutro(outro, { role: 'radio', 'aria-checked': outro, 'data-a': acao, 'data-v': outro ? vale : 10 })}</div>${
    outro ? numOutro(vale, { 'data-outro-dias': k, 'aria-label': fim ? `Quantos dias${fim}` : 'A cada quantos dias' }, { antes, depois: (vale === 1 ? 'dia' : 'dias') + fim }) : ''}`;
}
// Se cair no fim de semana, no fixo novo (Todo mês, Todo ano, Outro) e no que já existe (vale no Salvar todos os meses). O exemplo é a próxima vez
// que o dia cai num sábado, domingo ou feriado, a partir do mês da data.
export function campoFds(f, r) {
  const v = FDS.includes(f.fds) ? f.fds : '', passo = r ? mesesFixo(r) : mesesForm(f);
  const dia = r ? +r.dia || 1 : +String(f.data).slice(8, 10) || 1, ym0 = ymDe(f.data);
  const b = (k, icone, txt) => html`<button class="${v === k ? 'on' : ''}" data-a="lf-set" data-k="fds" data-v="${k}">${ic(icone, 'ic-s')}${txt}</button>`;
  let ex = '';
  for (let k = 0; v && !ex && k < (passo > 1 ? 8 : 12); k++) {
    const ym = addYm(ym0, k * passo), d0 = dataNoMes(ym, dia), w = pData(d0).getDay(), fer = feriado(d0);
    if (diaUtil(d0)) continue;
    const d1 = ajustaFds(d0, v), ano = ym.slice(0, 4) !== iso(hoje()).slice(0, 4) ? ` de ${ym.slice(0, 4)}` : '';
    ex = `Em ${MESES_LONGOS[+ym.slice(5) - 1]}${ano}, o dia ${+d0.slice(8)} ${fer && w !== 0 && w !== 6 ? `é feriado (${fer})` : `cai num ${DIAS_LONGOS[w]}`}: fica para ${DIAS_LONGOS[pData(d1).getDay()]}, ${+d1.slice(8)}${d1.slice(0, 7) !== d0.slice(0, 7) ? ` de ${MESES_LONGOS[+d1.slice(5, 7) - 1]}` : ''}.`;
  }
  const mudou = r && v !== (FDS.includes(r.fds) ? r.fds : '');
  return html`<div class="campo lf-fds"><div class="lbl">Se cair no fim de semana ou feriado</div><div class="seg mini" style="margin:0">
    ${b('', 'calendar', 'No mesmo dia')}${b('seg', 'chev', 'No dia útil seguinte')}${b('sex', 'back', 'No dia útil anterior')}</div>
    ${ex || mudou ? html`<div class="ajuda">${ex}${ex && mudou ? ' ' : ''}${mudou ? `Vale no ${nomesFixo(passo)[2]}.` : ''}</div>` : ''}</div>`;
}
/* O Abate no imposto, na despesa de Saúde ou de Educação. O lançamento (ou o fixo, para todos os meses dele) guarda ir {quem, doc: o CPF ou CNPJ de
   quem recebeu, volta: o que o plano devolveu}; num mês do fixo, ir null é não abater. As mesmas contas do income_tax.py, que faz o cartão do
   Relatório. O número nunca vai para a IA */
export function tipoIR(categoria, novas = []) {
  const c = catDe(categoria) || novas.find(x => x.id === categoria);
  if (!c || c.tipo === 'receita') return '';
  if (c.id === 'c-saude' || c.id === 'c-educacao') return c.id.slice(2);
  const n = semAcento(c.nome);
  return /saude|\bmedic[oa]s?\b|dentista|psicolog|hospital/.test(n) ? 'saude' : /educa|escola|colegio|faculdade|creche/.test(n) ? 'educacao' : '';
}
export const irDe = l => ('ir' in l ? l.ir : (l.recorrencia && recPorId().get(l.recorrencia)?.ir)) || null;
export function lerDoc(texto) {
  const s = String(texto || '').toUpperCase().replace(/[^0-9A-Z]/g, '');
  const dv = (t, pesos) => { const r = [...t].reduce((a, c, i) => a + (c.charCodeAt(0) - 48) * pesos[i], 0) % 11; return String(r < 2 ? 0 : 11 - r); };
  if (new Set(s).size < 2) return '';
  if (/^\d{11}$/.test(s)) { const p = [11, 10, 9, 8, 7, 6, 5, 4, 3, 2], a = dv(s.slice(0, 9), p.slice(1)); return s.slice(9) === a + dv(s.slice(0, 9) + a, p) ? s : ''; }
  if (/^[0-9A-Z]{12}\d{2}$/.test(s)) { const p = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2], a = dv(s.slice(0, 12), p.slice(1)); return s.slice(12) === a + dv(s.slice(0, 12) + a, p) ? s : ''; }
  return '';
}
export const docEscrito = s => s.length === 11 ? s.replace(/^(.{3})(.{3})(.{3})(..)$/, '$1.$2.$3-$4') : s.length === 14 ? s.replace(/^(..)(.{3})(.{3})(.{4})(..)$/, '$1.$2.$3/$4-$5') : s;
const pessoasIR = () => [...new Map([...pessoasContas(), ...[...S.d.lancamentos, ...S.d.recorrencias].map(x => x.ir && x.ir.quem)].filter(Boolean).map(p => [semAcento(p), p])).values()];
// ao ligar: de quem é e o CPF ou CNPJ do último gasto com o mesmo nome
export function ligarIR(f) {
  f.irOn = !f.irOn;
  if (!f.irOn || f.irQuem || f.irDoc) return;
  const k = chaveDescricao(f.descricao), u = k && [...S.d.lancamentos, ...S.d.recorrencias].filter(x => x.tipo !== 'receita' && chaveDescricao(x.descricao) === k && irDe(x)).pop();
  if (u) { const i = irDe(u); f.irQuem = i.quem || ''; f.irDoc = docEscrito(i.doc || ''); }
}
// as chaves da despesa, no campo Opções: o Dividir este gasto e o Abate no imposto. O Teste grátis na despesa nova (vira fixo) e no fixo
// que ainda não cobrou
export const podeGratis = f => f.tipo === 'despesa' && !f.aporte && !f.ajuste && !f.vinculo && (f.id ? !!f.recorrencia && (f.gratisOn || acabaGratis(recPorId().get(f.recorrencia) || { inicio: '2000-01', dia: 1 }) >= iso(hoje())) : !f.duplicando);
function linhasGratis(f) {
  if (!podeGratis(f)) return '';
  const h = linhaChave('lf-gratis', !!f.gratisOn, 'Teste grátis', S.d.ajustes.conta_aviso ? 'O Agora e o celular avisam 3 dias antes de a cobrança começar.' : 'O Agora avisa 3 dias antes de a cobrança começar.', 'lf-gratis');
  if (!f.gratisOn) return h;
  return html`${h}<div class="campo ir-l">${rotuloCampo('external-link', 'Página para cancelar', 'lf-gratis-link')}<input id="lf-gratis-link" class="inp" ${classes({ erro: f.erros.gratisLink })} data-lf="gratisLink" type="url" inputmode="url" .value=${valorVivo(f.gratisLink || '')} placeholder="https://…" maxlength="400" autocomplete="off" autocapitalize="off" spellcheck="false">${f.erros.gratisLink ? html`<div class="msg-erro">${f.erros.gratisLink}</div>` : ''}</div>`;
}
export const linkGratis = v => { const s = String(v || '').trim(), u = !s.includes('://') && s.split('/')[0].includes('.') ? 'https://' + s : s; return URL_OFERTAS.test(u) && u.length <= 400 ? u : ''; };
export const opcoesLanc = f => { const h = pedacos([linhasGratis(f), linhasRacha(f), linhasReemb(f), linhasIR(f)]); return h ? campoOpcoes(h) : ''; };
// uma pessoa: os nomes que a casa já usa e o Outra pessoa, que abre o campo. sem: quem não entra (não se divide consigo)
function escolhaPessoa(f, titulo, k, outraK, acao, ps, atual, erro) {
  const outra = !ps.length || f[outraK] || !!atual && !ps.some(p => semAcento(p) === semAcento(atual)), campo = acao;
  const bt = pedacos(ps.map(p => { const on = !outra && semAcento(p) === semAcento(atual); return html`<button type="button" class="${on ? 'on' : ''}" data-a="${acao}" data-v="${p}" aria-pressed="${on}">${ic('user', 'ic-s')}${p}</button>`; }));
  return html`<div class="campo ir-l">${rotuloCampo('user', titulo, ps.length ? '' : campo)}${ps.length ? html`<div class="seg mini">${bt}<button type="button" class="${outra ? 'on' : ''}" data-a="${acao}" data-v="" aria-pressed="${outra}">${ic('edit', 'ic-s')}Outra pessoa</button></div>` : ''}
    ${outra ? html`<input id="${campo}" class="inp" ${classes({ erro })} data-lf="${k}" .value=${valorVivo(atual || '')} placeholder="Nome" aria-label="${titulo}" autocomplete="off">` : ''}${erro ? html`<div class="msg-erro">${erro}</div>` : ''}</div>`;
}
export const pessoasRacha = () => [...new Map([...pessoasContas(), ...[...S.d.lancamentos, ...S.d.recorrencias].flatMap(x => x.racha ? [x.racha.pagou, x.racha.com] : [])].filter(Boolean).map(p => [semAcento(p), p])).values()];
const podeRacha = f => dividirOn() && f.tipo !== 'receita' && !f.aporte && !f.ajuste && !f.vinculo;
const pagouForm = f => (f.rxPagouOutra || f.rxPagou ? f.rxPagou : contaDe(f.conta)?.pessoa) || '';
export function ligarRacha(f) {
  f.rxOn = !f.rxOn;
  if (!f.rxOn || f.rxCom) return;
  f.rxQuanto = f.rxQuanto || 'metade';
  const pagou = semAcento(pagouForm(f)), outros = pagou ? pessoasRacha().filter(p => semAcento(p) !== pagou) : [];
  if (outros.length === 1) f.rxCom = outros[0];  // numa casa de duas pessoas, é sempre a outra
}
function linhasRacha(f) {
  if (!podeRacha(f)) return '';
  let h = juntar(linhaChave('lf-racha', !!f.rxOn, 'Dividir este gasto', 'O Acerto, no Caixa, diz quem deve a quem.', 'lf-racha'));
  if (!f.rxOn) return h;
  if (f.rxOk) return juntar(h, html`<div class="ajuda">Dividido com ${f.rxCom}. Acertado em ${fData(pData(f.rxOk))}.</div><div class="campo ir-l"><button type="button" class="btn out larga" data-a="lf-racha-volta">${ic('rotate-ccw')}Voltar para o Acerto</button></div>`);
  const ps = pessoasRacha(), pagou = pagouForm(f), outros = ps.filter(p => semAcento(p) !== semAcento(pagou)), com = f.rxCom || '';
  const parte = f.valor > 0 && f.rxQuanto !== 'valor' ? brl(parteRacha(f.valor, { quanto: f.rxQuanto })) : '';
  h = juntar(h, escolhaPessoa(f, 'Quem pagou', 'rxPagou', 'rxPagouOutra', 'lf-racha-pagou', ps, pagou, f.erros.rxPagou),
    escolhaPessoa(f, 'Dividir com', 'rxCom', 'rxComOutra', 'lf-racha-com', outros, com, f.erros.rxCom),
    html`<div class="campo ir-l">${rotuloCampo('wallet', com ? 'Quanto é de ' + emTexto(com) : 'Quanto é da outra pessoa')}<div class="seg mini">${[['metade', 'Metade', 'percent'], ['tudo', 'Tudo', 'wallet'], ['valor', 'Outro valor', 'edit']].map(([k, n, i]) =>
      html`<button type="button" class="${f.rxQuanto === k ? 'on' : ''}" data-a="lf-racha-quanto" data-v="${k}" aria-pressed="${f.rxQuanto === k}">${ic(i, 'ic-s')}${n}</button>`)}</div>
      ${f.rxQuanto === 'valor' ? html`<div class="pref" ${classes({ erro: f.erros.rxValor })}><span>R$</span><input id="lf-racha-valor" data-lf="rxValor" inputmode="numeric" .value=${valorVivo(f.rxValor ? NF2.format(f.rxValor) : '')} placeholder="0,00" aria-label="Quanto é da outra pessoa"></div>${f.erros.rxValor ? html`<div class="msg-erro">${f.erros.rxValor}</div>` : ''}` : parte ? html`<div class="ajuda">${parte}</div>` : ''}</div>`);
  return juntar(h, f.recorrencia || repeteFixo(f) ? html`<div class="ajuda">Num fixo, vale deste mês em diante.</div>` : '');
}
export function errosRacha(f) {
  if (!podeRacha(f) || !f.rxOn || f.rxOk) return;
  const pagou = semAcento(pagouForm(f).trim()), com = semAcento((f.rxCom || '').trim());
  if (!pagou) f.erros.rxPagou = 'Diga quem pagou.';
  if (!com) f.erros.rxCom = 'Diga com quem dividir.'; else if (com === pagou) f.erros.rxCom = 'Escolha outra pessoa: essa é quem pagou.';
  if (f.rxQuanto === 'valor' && !(f.rxValor > 0 && f.rxValor <= f.valor)) f.erros.rxValor = f.rxValor > 0 ? 'É mais do que o valor do gasto.' : 'Diga o valor.';
}
export function rachaDoForm(f) {
  if (!podeRacha(f) || !f.rxOn) return null;
  const pagou = pagouForm(f).trim(), daConta = contaDe(f.conta)?.pessoa || '';
  return Object.assign({ com: f.rxCom.trim(), quanto: f.rxQuanto }, f.rxQuanto === 'valor' ? { valor: round2(f.rxValor) } : {},
    semAcento(pagou) !== semAcento(daConta) ? { pagou } : {}, f.rxOk ? { ok: f.rxOk } : {});
}
// depois de salvar, como o guardarIR; o que já teve o Acertado nas outras parcelas fica
export function guardarRacha(d, x, rx, r) {
  if (!x) return;
  const igual = (a, b) => JSON.stringify(a || null) === JSON.stringify(b || null), ym = x.competencia || ymDe(x.data);
  if (igual(rx, r && r.racha && ym >= (r.racha.desde || '') ? semDesde(r.racha) : null)) delete x.racha; else x.racha = rx;
  if (x.grupo) for (const y of d.lancamentos) if (y.grupo === x.grupo && y !== x && !(y.racha && y.racha.ok)) { if (rx) { y.racha = Object.assign({}, rx); delete y.racha.ok; } else delete y.racha; }
}
/* A chave Vou pedir de volta. Num fixo, vale do mês em diante, como o racha; nas parcelas, é da compra inteira */
export const QUEM_REEMB = [['plano', 'Plano de saúde', 'stethoscope'], ['empresa', 'Empresa', 'briefcase'], ['pessoa', 'Uma pessoa', 'user'], ['outro', 'Outro', 'edit']];
export const REEMB_NOVO = { rbOn: true, rbA: '', rbQuanto: 'tudo', rbPrazo: REEMB_PRAZO };
const podeReemb = f => reembOn() && f.tipo !== 'receita' && !f.aporte && !f.ajuste && !f.vinculo;
const quemForm = f => f.rbA || (tipoIR(f.categoria, f.catsNovas) === 'saude' ? 'plano' : 'empresa');
const prazoForm = f => f.rbPrazo === 'outro' ? +f.rbPrazoN || 0 : +f.rbPrazo;
const reembNoForm = x => ({ rbOn: true, rbA: x.a, rbNome: x.nome || '', rbQuanto: x.espera ? 'valor' : 'tudo', rbEspera: x.espera || 0, rbPrazo: (x.a === 'plano' ? x.prazo == null : [0, 15, 30, 60].includes(prazoReemb(x))) ? x.prazo ?? REEMB_PRAZO : 'outro',
  rbPrazoN: String(prazoReemb(x)), rbPedido: x.pedido || '', rbFim: x.desistiu ? { desistiu: x.desistiu } : x.ok ? { entrada: x.entrada, ok: x.ok, voltou: x.voltou } : null });
const pessoasReemb = () => [...new Map([...pessoasContas(), ...[...S.d.lancamentos, ...S.d.recorrencias].map(x => x.reembolso && x.reembolso.a === 'pessoa' && x.reembolso.nome)].filter(Boolean).map(p => [semAcento(p), p])).values()];
const numPrazo = f => numOutro(f.rbPrazoN, { id: 'lf-reemb-prazo-n', 'data-lf': 'rbPrazoN', 'aria-label': 'Avisar se demorar mais de quantos dias' }, { antes: '', depois: 'dias', erro: f.erros.rbPrazo });
function linhasReemb(f) {
  if (!podeReemb(f)) return '';
  let h = juntar(linhaChave('lf-reemb', !!f.rbOn, 'Vou pedir de volta', 'Mais › Reembolsos acompanha até o dinheiro cair.', 'lf-reemb'));
  if (!f.rbOn) return h;
  if (f.rbFim) return juntar(h, html`<div class="ajuda">${f.rbFim.desistiu ? `Fechado em ${diaExtenso(f.rbFim.desistiu)}: não vai voltar.` : `Voltou ${brl(f.rbFim.voltou || S.d.lancamentos.find(l => l.id === f.rbFim.entrada)?.valor)}. Fechado em ${diaExtenso(f.rbFim.ok)}.`}</div>
    <div class="campo ir-l"><button type="button" class="btn out larga" data-a="lf-reemb-abrir">${ic('rotate-ccw')}Reabrir o reembolso</button></div>`);
  const quem = quemForm(f), seg = (acao, ops, vale, fim = '') => html`<div class="seg mini">${ops.map(([k, n, i]) => html`<button type="button" class="${vale === k ? 'on' : ''}" data-a="${acao}" data-v="${k}" aria-pressed="${vale === k}">${ic(i, 'ic-s')}${n}</button>`)}${fim}</div>`;
  const erro = k => f.erros[k] ? html`<div class="msg-erro">${f.erros[k]}</div>` : '';
  h = juntar(h, html`<div class="campo ir-l">${rotuloCampo('banknote-down', 'Quem devolve')}${seg('lf-reemb-a', QUEM_REEMB, quem)}</div>`);
  h = juntar(h, (quem === 'pessoa') ? escolhaPessoa(f, 'Nome', 'rbNome', 'rbNomeOutra', 'lf-reemb-nome', pessoasReemb(), f.rbNome, f.erros.rbNome) : '');
  h = juntar(h, (quem === 'outro') ? html`<div class="campo ir-l">${rotuloCampo('user', 'Nome', 'lf-reemb-nome')}<input id="lf-reemb-nome" class="inp" ${classes({ erro: f.erros.rbNome })} data-lf="rbNome" .value=${valorVivo(f.rbNome || '')} placeholder="Ex.: Condomínio" maxlength="60" autocomplete="off">${erro('rbNome')}</div>` : '');
  h = juntar(h, html`<div class="campo ir-l">${rotuloCampo('wallet', 'Quanto deve voltar')}${seg('lf-reemb-quanto', [['tudo', 'Tudo', 'wallet'], ['valor', 'Outro valor', 'edit']], f.rbQuanto)}
    ${f.rbQuanto === 'valor' ? html`<div class="pref" ${classes({ erro: f.erros.rbEspera })}><span>R$</span><input id="lf-reemb-espera" data-lf="rbEspera" inputmode="numeric" .value=${valorVivo(f.rbEspera ? NF2.format(f.rbEspera) : '')} placeholder="0,00" aria-label="Quanto deve voltar"></div>${erro('rbEspera')}` : ''}</div>`);
  h = juntar(h, f.rbPedido ? campoData('lf-reemb-pedido', 'Dia do pedido', f.rbPedido, { 'data-lf': 'rbPedido' }, { tipo: 'passado', max: iso(hoje()), opcional: true }) : '');
  if (quem === 'plano') h = juntar(h, html`<div class="campo ir-l">${rotuloCampo('hourglass', 'Avisar se demorar mais de')}${seg('lf-reemb-prazo', [['ans', plural(planRefundDays(), 'dia', 'dias'), 'calendar']], f.rbPrazo === 'outro' ? '' : 'ans',
      btOutro(f.rbPrazo === 'outro', { 'data-a': 'lf-reemb-prazo', 'data-v': 'outro', 'aria-pressed': f.rbPrazo === 'outro' }, prazoForm(f) ? plural(prazoForm(f), 'dia', 'dias') : ''))}
      ${f.rbPrazo === 'outro' ? numPrazo(f) : ''}
      <div class="ajuda">Contados do dia do pedido. O prazo é o da ANS: se o seu contrato diz outro, toque em Outro.</div></div>`);
  else h = juntar(h, html`<div class="campo ir-l">${rotuloCampo('hourglass', 'Avisar se demorar mais de')}${seg('lf-reemb-prazo', [[15, '15 dias', 'calendar'], [30, '30 dias', 'calendar'], [60, '60 dias', 'calendar'], [0, 'Não avisar', 'x']], f.rbPrazo,
      btOutro(f.rbPrazo === 'outro', { 'data-a': 'lf-reemb-prazo', 'data-v': 'outro', 'aria-pressed': f.rbPrazo === 'outro' }, prazoForm(f) ? plural(prazoForm(f), 'dia', 'dias') : ''))}
      ${f.rbPrazo === 'outro' ? numPrazo(f) : ''}
      ${prazoForm(f) ? html`<div class="ajuda">Contados do dia do pedido.</div>` : ''}</div>`);
  return juntar(h, f.recorrencia || repeteFixo(f) ? html`<div class="ajuda">Num fixo, vale deste mês em diante.</div>` : f.grupo || f.repete === 'parcelado' ? html`<div class="ajuda">Vale para a compra inteira.</div>` : '');
}
export function errosReemb(f) {
  if (!podeReemb(f) || !f.rbOn || f.rbFim) return;
  const quem = quemForm(f);
  if ((quem === 'pessoa' || quem === 'outro') && !(f.rbNome || '').trim()) f.erros.rbNome = 'Diga quem devolve.';
  if (f.rbQuanto === 'valor' && !(f.rbEspera > 0)) f.erros.rbEspera = 'Diga o valor.';
  if (f.rbPrazo === 'outro' && !(prazoForm(f) >= 1 && prazoForm(f) <= OUTRO_ATE.dias)) f.erros.rbPrazo = faixaOutro('dias');
}
export const reembDoForm = f => !podeReemb(f) || !f.rbOn ? null
  : limparReembolso(Object.assign({ a: quemForm(f), nome: f.rbNome, espera: f.rbQuanto === 'valor' ? +f.rbEspera : 0, prazo: quemForm(f) === 'plano' && f.rbPrazo !== 'outro' ? null : prazoForm(f), pedido: f.rbPedido }, f.rbFim));
// depois de salvar, como o guardarRacha; numa compra em parcelas, o mesmo em todas
export function guardarReemb(d, x, rb, r) {
  if (!x) return;
  const igual = (a, b) => JSON.stringify(a || null) === JSON.stringify(b || null), ym = x.competencia || ymDe(x.data), doFixo = r && r.reembolso && ym >= (r.reembolso.desde || '') ? semDesde(r.reembolso) : null;
  for (const y of x.grupo ? d.lancamentos.filter(y => y.grupo === x.grupo) : [x]) if (igual(rb, doFixo)) delete y.reembolso; else y.reembolso = rb && Object.assign({}, rb);
}
export function acaoFormReemb(a, v) {
  const f = LF;
  for (const k of ['rbNome', 'rbEspera', 'rbPrazo']) delete f.erros[k];
  if (a === 'lf-reemb') Object.assign(f, f.rbOn ? { rbOn: false } : Object.assign({}, REEMB_NOVO, f.rbQuanto ? { rbA: f.rbA, rbQuanto: f.rbQuanto, rbPrazo: f.rbPrazo } : {}));
  else if (a === 'lf-reemb-a') { if (quemForm(f) !== v) Object.assign(f, { rbNome: '', rbNomeOutra: false }); f.rbA = v; }
  else if (a === 'lf-reemb-nome') Object.assign(f, { rbNome: v, rbNomeOutra: !v });
  else if (a === 'lf-reemb-quanto') f.rbQuanto = v;
  else if (a === 'lf-reemb-prazo') { if (v === 'outro') f.rbPrazoN = String((quemForm(f) !== 'plano' && prazoForm(f)) || prazoReemb({ a: quemForm(f) })); f.rbPrazo = v === 'outro' ? v : v === 'ans' ? REEMB_PRAZO : +v; }
  else f.rbFim = null;  // Reabrir o reembolso: vale ao salvar
  pintarFolha();
  const foco = a === 'lf-reemb-nome' && !v || a === 'lf-reemb-a' && v === 'outro' ? '#lf-reemb-nome' : a === 'lf-reemb-quanto' && v === 'valor' ? '#lf-reemb-espera' : a === 'lf-reemb-prazo' && v === 'outro' ? '#lf-reemb-prazo-n' : '';
  if (foco) $(foco)?.focus();
}
function linhasIR(f) {
  const t = tipoIR(f.categoria, f.catsNovas);
  if (!t) return '';
  let h = juntar(linhaChave('lf-ir', !!f.irOn, 'Abate no imposto', 'Entra no Imposto de renda do Relatório.', 'lf-ir'));
  if (f.irOn) {
    h = juntar(h, escolhaPessoa(f, 'De quem é o gasto', 'irQuem', 'irOutra', 'lf-ir-quem', pessoasIR(), f.irQuem), html`
      <div class="campo ir-l">${rotuloCampo('receipt', 'CPF ou CNPJ de quem recebeu', 'lf-ir-doc')}<input id="lf-ir-doc" class="inp" ${classes({ erro: f.erros.irDoc })} data-lf="irDoc" .value=${valorVivo(f.irDoc || '')} placeholder="O do recibo ou da nota" maxlength="24" autocomplete="off" spellcheck="false">${f.erros.irDoc ? html`<div class="msg-erro">${f.erros.irDoc}</div>` : ''}</div>`);
    if (t === 'saude' && f.rbOn && f.rbFim && f.rbFim.ok) h = juntar(h, html`<div class="ajuda">O reembolso que caiu já sai da conta.</div>`);
    else h = juntar(h, (t === 'saude') ? html`<div class="campo ir-l">${rotuloCampo('rotate-ccw', 'O plano devolveu', 'lf-ir-volta')}<div class="pref"><span>R$</span><input id="lf-ir-volta" data-lf="irVolta" inputmode="numeric" .value=${valorVivo(f.irVolta ? NF2.format(f.irVolta) : '')} placeholder="0,00"></div></div>` : '');
    h = juntar(h, html`<div class="ajuda">${t === 'saude' ? 'Remédio e vacina de farmácia não abatem.' : 'Idiomas, material, uniforme e transporte não abatem.'}</div>`);
  }
  return h;
}
// o ir que se guarda; null: não abate
export const irDoForm = f => f.tipo !== 'receita' && !f.aporte && !f.ajuste && f.irOn && tipoIR(f.categoria, f.catsNovas)
  ? Object.assign({ quem: (f.irQuem || '').trim(), doc: lerDoc(f.irDoc) }, f.irVolta > 0 && tipoIR(f.categoria, f.catsNovas) === 'saude' ? { volta: round2(f.irVolta) } : {}) : null;
// depois de salvar: x, o lançamento; ir, o do formulário. Num fixo, o que é igual ao dele não se repete no mês. Na compra parcelada,
// vale em todas as parcelas (o que o plano devolveu, só nesta)
export function guardarIR(d, x, ir, r) {
  const sem = o => { const { volta, ...resto } = o || {}; return o ? resto : null; }, igual = (a, b) => JSON.stringify(a || null) === JSON.stringify(b || null);
  if (!x) return;
  if (r ? igual(ir, r.ir) : !ir) delete x.ir; else x.ir = ir;
  if (x.grupo) for (const y of d.lancamentos) if (y.grupo === x.grupo && y !== x) { if (ir) y.ir = Object.assign(sem(ir), y.ir && y.ir.volta ? { volta: y.ir.volta } : {}); else delete y.ir; }
}
