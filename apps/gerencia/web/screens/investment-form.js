/* As janelas de um investimento: cadastrar, aplicar mais, transferir e os índices. */
import { campoData, ic } from "../components/date-field.js";
import { botaoObs, fotosFormHTML, rendTexto } from "../components/photos.js";
import { etiquetasCor, rotuloCampo } from "../components/search.js";
import { FOLHA, abrirFolha, fecharFolha, pintarFolha } from "../components/sheet.js";
import { $, IDX, PAPER_KINDS, TIPOS, TIPO_IC, catsBens, corNaPaleta, nomeCatBem, taxaBem } from "../core/constants.js";
import { INV_SUMIU, persistir, recusar } from "../core/save.js";
import { S } from "../core/state.js";
import { CATEGORIAS_PADRAO, MESES_LONGOS, addYm, contaDe, contas, ehAporte, lancamentosEntre, materializar, nomeConta, ymDe, ymHoje } from "../helpers/cash-math.js";
import { NF2, brl, clone, corOk, diasEntre, fData, hoje, iso, pData, parseNum, pct, uid } from "../helpers/format.js";
import { MAX_RATE, appliedOn, dateDecides, ownRate, rulesText, taxBands, taxLabel } from "../helpers/investment-tax.js";
import { bancoDe, corrige, idxDe, partesHoje, pessoas, rendeMes, savingsMonth, taxaAnual, taxaPartes, tipoDe, valorHoje } from "../helpers/investments-math.js";
import { bankNames } from "../helpers/known-banks.js";
import { attrs, classes, desenhar, emTexto, html, juntar, nothing, pedacos, renderInto, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { contaDoInvest, opcoesBanco } from "./bank-form.js";
import { ADICIONADO, botaoOutro, depoisDoOutro, lixeiraPe } from "./benefit-form.js";
import { round2, tilesIA, ultimaConta } from "./entry-form-parts.js";
import { fundField, fundToSave, fundosAcao, quotaToast } from "./fund-quotas.js";
import { conferirAporte } from "./pay.js";

/* --------- investimento */
export let F = null;
export function setF(v) { return (F = v); }
function novoForm(base) {
  const t = tipoDe(base?.tipo || 'cdb');
  return Object.assign({
    id: null, nome: '', banco: S.d.bancos[0]?.id || '', tipo: t.id, valor: 0, data_valor: iso(hoje()),
    indexador: t.p.indexador, taxa: t.p.taxa, liquidez: t.p.liquidez, vencimento: '', titular: 'meu', terceiro: '', obs: '',
    obsAberta: false, idxEditado: false, dataEditada: false, bancosNovos: [], novoBanco: null, erros: {}, original: null, fotos: [], categoria_bem: 'outros',
  }, base || {});
}

export function abrirInvestimento(id, preset) {
  const inv = id && S.d.investimentos.find(i => i.id === id);
  if (inv) {
    F = novoForm(Object.assign(clone(inv), { original: inv, obsAberta: !!inv.obs, idxEditado: true, dataEditada: true, bancosNovos: [], erros: {}, vencimento: inv.vencimento || '' }));
    if (inv.partes && inv.partes.length) Object.assign(F, { dividir: true, partes: Object.fromEntries(inv.partes.map(p => [p.categoria, +p.valor || 0])) });
  } else {
    F = novoForm(preset);
  }
  abrirFolha(montarFormInv);
}

// Aplicar num investimento já cadastrado: soma ao valor de hoje e, se quiser, lança no caixa como aporte
// (dando baixa no aporte do mês, quando houver um a aplicar, ou como um aporte à parte).
export let AP = null;
function aportesPendentes() {
  const h = iso(hoje());
  // o aporte deste mês (ou o do mês passado, se ficou para trás) ainda a aplicar; o do mês que vem não
  return lancamentosEntre(addYm(ymHoje(), -1), ymHoje()).filter(l => ehAporte(l) && !l.pago && (l.competencia || ymDe(l.data)) <= ymHoje())
    .sort((a, b) => Math.abs(diasEntre(pData(a.data), pData(h))) - Math.abs(diasEntre(pData(b.data), pData(h))));
}
export function abrirAplicar(invId) {
  const inv = S.d.investimentos.find(i => i.id === invId);
  if (!inv) return;
  const pend = inv.titular === 'terceiros' ? [] : aportesPendentes();
  const conta = (contas().find(c => c.id === ultimaConta('despesa').conta && !c.cartao) || contas().find(c => !c.cartao) || contas()[0])?.id || '';
  AP = { inv: invId, modo: 'aplicou', valor: 0, total: 0, data: iso(hoje()), destino: pend[0] ? pend[0].id : inv.titular === 'terceiros' ? 'nenhum' : 'novo', conta, erro: '' };
  abrirFolha(montarAplicar, null, !!FOLHA); // aberto do investimento: Cancelar, X e Voltar voltam para ele
  requestAnimationFrame(() => { const v = $('#ap-v'); if (v) v.focus(); });
}
export const applyLabel = () => html`${ic('check')}Aplicar${AP.valor ? ' ' + brl(AP.valor, 0) : ''}`;
function montarAplicar() {
  const a = AP, inv = S.d.investimentos.find(i => i.id === a.inv);
  if (!inv) return { titulo: 'Aplicar', corpo: '' };
  const pend = inv.titular === 'terceiros' ? [] : aportesPendentes();
  const atual = valorHoje(inv);
  const chip = (v, txt) => html`<button class="chip${a.destino === v ? ' on' : ''}" data-a="ap-destino" data-v="${v}">${ic(v === 'novo' ? 'plus' : 'wallet', 'ic-s')}${txt}</button>`;
  const pl = pend.find(l => l.id === a.destino);
  return {
    titulo: `Aplicar em ${emTexto(inv.nome)}`,
    // às vezes só se sabe o total novo (o app do banco mostra o saldo): o aporte é a diferença para o valor de hoje
    corpo: html`<div class="campo"><div class="lbl">Valor</div><div class="seg ap-modo" style="margin:0"><button class="${a.modo !== 'total' ? 'on' : ''}" data-a="ap-modo" data-v="aplicou">${ic('wallet')}Quanto apliquei</button>
        <button class="${a.modo === 'total' ? 'on' : ''}" data-a="ap-modo" data-v="total">${ic('chart')}Quanto tem agora</button></div></div>
      <div class="campo"><label for="ap-v">${a.modo === 'total' ? 'Quanto tem agora, no total' : 'Quanto você aplicou'}</label><div class="pref grande" ${classes({ erro: a.erro })}><span>R$</span><input id="ap-v" data-ap="${a.modo === 'total' ? 'total' : 'valor'}" aria-required="true" inputmode="numeric" .value=${valorVivo(a.modo === 'total' ? (a.total ? NF2.format(a.total) : '') : (a.valor ? NF2.format(a.valor) : ''))} placeholder="0,00"></div>
        ${a.erro ? html`<div class="msg-erro">${a.erro}</div>` : ''}
        <div class="ajuda" id="ap-ajuda" ${renderInto(aplicarAjuda(atual))}></div></div>
      ${campoData('ap-data', 'Data', a.data, { 'data-ap': 'data' }, { tipo: 'passado', max: iso(hoje()), ajuda: otherTax(inv, a.data) })}
      <div class="campo"><div class="lbl">No caixa</div><div class="chips" style="margin:0">
        ${pend.map(l => chip(l.id, `Baixa no ${emTexto(l.descricao.toLowerCase().startsWith('aporte') ? 'aporte' : l.descricao)} de ${MESES_LONGOS[+String(l.competencia || l.data).slice(5, 7) - 1]} (${brl(+l.valor || 0, 0)})`))}
        ${chip('novo', pend.length ? 'Lançar à parte' : 'Lançar como aporte')}${chip('nenhum', 'Não lançar')}</div>
        ${pl ? html`<div class="ajuda">Sai de ${nomeConta(contaDe(pl.conta)) || 'sem conta'}.</div>` : inv.titular === 'terceiros' && a.destino === 'nenhum' ? html`<div class="ajuda">Dinheiro de terceiros não mexe no caixa.</div>` : ''}
        </div>${a.destino === 'novo' ? html`<div class="campo ap-conta-campo"><div class="lbl">De qual conta</div><div class="chips" style="margin:0">${contas().map(k => html`<button class="chip${a.conta === k.id ? ' on' : ''}" data-a="ap-conta" data-v="${k.id}" style="--c:${corOk(k.cor) || '#B5B9C2'}"><span class="bol"></span>${nomeConta(k)}</button>`)}</div></div>` : ''}`,
    pe: html`<button class="btn pri" data-a="ap-ok" ${renderInto(applyLabel())}></button>`,
  };
}
// O que entra numa data com outra regra (a LCI de antes de 2027) não paga o mesmo imposto do que já estava
function otherTax(inv, day) {
  const now = taxLabel(taxBands({ tipo: inv.tipo, aplicado_em: day }));
  return ownRate(inv) == null && dateDecides(inv.tipo) && now !== taxLabel(taxBands(inv)) ? `Nesta data, o imposto é outro: ${now.toLowerCase()}. Cadastre como outro investimento, para a conta sair certa.` : '';
}
export function aplicarAjuda(atual) {
  if (AP.modo === 'total') {
    if (!(AP.total > 0)) return `Hoje: ${brl(atual)}. O aporte é a diferença.`;
    return AP.total > atual + 0.005 ? html`Aporte de <b>${brl(AP.total - atual)}</b>: de ${brl(atual)} para ${brl(AP.total)}.`
      : `É menos que os ${brl(atual)} de hoje. Para corrigir o valor, edite o investimento.`;
  }
  return AP.valor > 0 ? html`${brl(atual)} → <b>${brl(atual + AP.valor)}</b>.` : `Hoje: ${brl(atual)}.`;
}
export function confirmarAplicar() {
  const a = AP, inv0 = S.d.investimentos.find(i => i.id === a.inv);
  if (!inv0) { AP = null; fecharFolha(); toast(INV_SUMIU); return; }
  if (a.modo === 'total' && a.total > 0 && !(a.valor > 0)) { a.erro = `O total precisa ser maior que os ${brl(valorHoje(inv0))} de hoje.`; pintarFolha(); return; }
  if (!(a.valor > 0)) { a.erro = a.modo === 'total' ? 'Coloque o total.' : 'Coloque o valor.'; pintarFolha(); return; }
  const pl = aportesPendentes().find(l => l.id === a.destino);
  const hj = iso(hoje());
  let posto = a.valor;
  persistir(d => {
    const inv = d.investimentos.find(i => i.id === a.inv);
    if (!inv) recusar(INV_SUMIU, true);
    if (pl) conferirAporte(d, pl);
    const antes = valorHoje(inv, hoje(), d);
    posto = round2(a.modo === 'total' ? a.total - antes : a.valor);  // o total de agora: o aporte é a diferença para o que o outro deixou
    if (!(posto > 0.005)) recusar();
    definirValor(inv, a.modo === 'total' ? round2(a.total) : round2(antes + a.valor), hj);
    if (pl) {
      const feito = { valor: posto, pago: true, investimento: inv.id, aplicado: posto };  // O aplicado, para o Desfazer saber quanto tirar
      if (pl.virtual) d.lancamentos.push(materializar(pl, feito));
      else { const x = d.lancamentos.find(y => y.id === pl.id); if (x) Object.assign(x, feito); }
      const r = pl.recorrencia && d.recorrencias.find(x => x.id === pl.recorrencia);
      if (r && !r.investimento) r.investimento = inv.id;
    } else if (a.destino === 'novo') {
      if (!d.categorias.some(c => c.id === 'c-investimentos')) d.categorias.push(clone(CATEGORIAS_PADRAO.find(c => c.id === 'c-investimentos')));
      d.lancamentos.push({ id: uid(), tipo: 'despesa', aporte: true, descricao: `Aporte: ${inv.nome}`, valor: posto, categoria: 'c-investimentos',
        conta: a.conta || '', cartao: false, data: a.data || hj, pago: (a.data || hj) <= hj, obs: '', investimento: inv.id, aplicado: posto });
    }
  }, () => `Aplicado ${brl(posto, 0)} em ${inv0.nome}`).then(ok => { if (ok) { AP = null; fecharFolha(); } });
}

// O novo valor de hoje de um investimento. Num bem separado por categoria, o valor de hoje é a soma das partes: elas
// mudam na mesma proporção (senão Aplicar e Transferir não mudariam nada nele, ou o dinheiro sumiria).
export function definirValor(inv, novo, data) {
  novo = round2(novo);
  const ps = inv.tipo === 'bens' && Array.isArray(inv.partes) && inv.partes.length ? partesHoje(inv) : null;
  if (ps) {
    const tot = ps.reduce((a, p) => a + p.v, 0);
    let resto = novo;
    inv.partes = inv.partes.map((p, k) => {
      const v = k === ps.length - 1 ? resto : tot > 0 ? round2(ps[k].v * novo / tot) : 0;
      resto = round2(resto - v);
      return Object.assign({}, p, { valor: v });
    });
  }
  if (!inv.criado_em && !inv.aplicado_em) inv.aplicado_em = appliedOn(inv);  // Sem o dia do cadastro, o do valor é o que diz de quando é a aplicação
  Object.assign(inv, { valor: novo, data_valor: data || iso(hoje()), atualizado_em: new Date().toISOString() });
}
// Transferir de um investimento para outro: sai do valor de hoje de um e soma no do outro. O caixa não muda.
export let TR = null;
export function abrirTransferir(invId) {
  const inv = S.d.investimentos.find(i => i.id === invId);
  if (!inv) return;
  TR = { de: invId, para: '', valor: 0, apagar: false, erro: '' };
  abrirFolha(montarTransferir, () => { TR = null; }, !!FOLHA);
  requestAnimationFrame(() => { const v = $('#tr-v'); if (v) v.focus(); });
}
export function transferirAjuda() {
  const de = S.d.investimentos.find(i => i.id === TR.de), para = S.d.investimentos.find(i => i.id === TR.para);
  if (!de) return '';
  const a = valorHoje(de);
  if (!(TR.valor > 0)) return `Hoje: ${brl(a)}.`;
  return html`${de.nome} fica com <b>${brl(Math.max(0, a - TR.valor))}</b>${para ? html` e ${para.nome} passa de ${brl(valorHoje(para))} para <b>${brl(valorHoje(para) + TR.valor)}</b>` : ''}.`;
}
export const transferLabel = () => html`${ic('swap')}Transferir${TR.valor ? ' ' + brl(TR.valor, 0) : ''}`;
function montarTransferir() {
  const t = TR, de = S.d.investimentos.find(i => i.id === t.de);
  if (!de) return { titulo: 'Transferir', corpo: '' };
  const atual = round2(valorHoje(de)), tudo = t.valor > 0 && Math.abs(t.valor - atual) < 0.005;
  // os do mesmo dono primeiro
  const outros = S.d.investimentos.filter(i => i.id !== de.id)
    .sort((a, b) => ((a.titular === 'terceiros') !== (de.titular === 'terceiros')) - ((b.titular === 'terceiros') !== (de.titular === 'terceiros')) || a.nome.localeCompare(b.nome, 'pt-BR'));
  const para = outros.find(i => i.id === t.para);
  const dono = i => i.titular === 'terceiros' ? (i.terceiro || 'terceiros') : '';
  return {
    titulo: `Transferir de ${emTexto(de.nome)}`,
    corpo: html`<div class="campo"><label for="tr-v">Quanto</label><div class="pref grande" ${classes({ erro: t.erro === 'valor' })}><span>R$</span><input id="tr-v" data-tr="valor" aria-required="true" inputmode="numeric" .value=${valorVivo(t.valor ? NF2.format(t.valor) : '')} placeholder="0,00"></div>
        ${t.erro === 'valor' ? html`<div class="msg-erro">${t.valor > atual ? `Passa do valor de hoje (${brl(atual)}).` : 'Coloque o valor.'}</div>` : ''}
        <div class="chips sob"><button class="chip${tudo ? ' on' : ''}" data-a="tr-tudo">${ic('layers', 'ic-s')}Tudo (${brl(atual, 0)})</button></div>
        <div class="ajuda" id="tr-ajuda" ${renderInto(transferirAjuda())}></div></div>
      <div class="campo"><div class="lbl">Para qual investimento</div>
        <div class="chips tr-para" ${classes({ erro: t.erro === 'para' })} style="margin:0">${outros.map(i => { const b = bancoDe(i.banco);
          return html`<button class="chip${t.para === i.id ? ' on' : ''}" data-a="tr-para" data-v="${i.id}" style="--c:${corOk(b?.cor) || '#B5B9C2'}"><span class="bol"></span><span>${i.nome}${dono(i) ? html` <small>· ${dono(i)}</small>` : ''}</span></button>`; })}</div>
        ${t.erro === 'para' ? html`<div class="msg-erro">Escolha para onde vai o dinheiro.</div>` : ''}
        ${para && (para.titular === 'terceiros') !== (de.titular === 'terceiros') ? html`<div class="ajuda">${de.titular === 'terceiros' ? 'Sai de um dinheiro de terceiros e entra num seu.' : 'Sai de um dinheiro seu e entra num de terceiros.'} </div>` : ''}</div>
      ${tudo ? html`<div class="campo"><div class="lbl">${de.nome} fica zerado</div><div class="chips c2" style="margin:0">
        <button class="chip${!t.apagar ? ' on' : ''}" data-a="tr-apagar" data-v="">${ic('wallet', 'ic-s')}Manter na carteira</button>
        <button class="chip${t.apagar ? ' on' : ''}" data-a="tr-apagar" data-v="1">${ic('archive', 'ic-s')}Tirar da carteira</button></div>
        ${t.apagar ? html`<div class="ajuda">Uma cópia fica em Mais › Configurações › Dados › Versões anteriores.</div>` : ''}</div>` : ''}
      <p class="nota cola">Não mexe no caixa.</p>`,
    pe: html`<button class="btn pri" data-a="tr-ok" ${renderInto(transferLabel())}></button>`,
  };
}
export function confirmarTransferir() {
  const t = TR, de0 = S.d.investimentos.find(i => i.id === t.de), para0 = S.d.investimentos.find(i => i.id === t.para);
  if (!de0) { fecharFolha(); toast(INV_SUMIU); return; }
  const atual = round2(valorHoje(de0));
  if (!(t.valor > 0) || t.valor > atual + 0.005) { t.erro = 'valor'; pintarFolha(); return; }
  if (!para0) { t.erro = 'para'; pintarFolha(); return; }
  const tudo = Math.abs(t.valor - atual) < 0.005, apagar = tudo && t.apagar;
  const hj = iso(hoje());
  persistir(d => {
    const de = d.investimentos.find(i => i.id === t.de), para = d.investimentos.find(i => i.id === t.para);
    if (!de) recusar(INV_SUMIU, true);
    const tem = round2(valorHoje(de, hoje(), d));
    if (!para || t.valor > tem + 0.005) recusar();  // o outro já passou o dinheiro, ou apagou o destino
    const resta = Math.max(0, round2(tem - t.valor));
    definirValor(para, round2(valorHoje(para, hoje(), d) + t.valor), hj);
    if (apagar && resta < 0.005) d.investimentos = d.investimentos.filter(i => i.id !== de.id);
    else definirValor(de, resta, hj);
  }, `Transferido ${brl(t.valor, 0)} de ${de0.nome} para ${para0.nome}`).then(ok => { if (ok) { TR = null; F = null; fecharFolha(); } });
}

// Bens: uma categoria para o total, ou (se quiser) o valor separado pelas categorias do InventarIA, cada uma com a sua perda por ano
export const varAno = v => v > 0.5 ? `perdem ≈ ${brl(v, 0)}/ano` : v < -0.5 ? `valorizam ≈ ${brl(-v, 0)}/ano` : 'mantêm o valor';
const rotPerda = t => t > 0 ? `Perde ${pct(t)}% por ano` : t < 0 ? `Valoriza ${pct(-t)}% por ano` : 'Mantém o valor';
export const partsTotal = total => html`Total: <b>${brl(total)}</b>. As taxas ficam em Configurações › Opções.`;
function camposBens(f) {
  if (f.dividir) {
    const soma = Object.values(f.partes || {}).reduce((a, v) => a + (+v || 0), 0);
    return html`<div class="campo"><div class="lbl">Valor por categoria</div><div class="bens-partes">${catsBens().map(([k, n]) =>
      html`<label class="bens-tx"><span>${n}<small>${rotPerda(taxaBem(k))}</small></span><span class="pref mini larga"><span>R$</span><input data-fparte="${k}" inputmode="numeric" .value=${valorVivo(f.partes && f.partes[k] ? NF2.format(f.partes[k]) : '')} placeholder="0,00" aria-label="Valor em ${n}"></span></label>`)}</div>
      <div class="ajuda" id="partes-soma" ${renderInto(partsTotal(soma))}></div>
      <button type="button" class="link" data-a="f-dividir" data-v="">${ic('tag', 'ic-s')}Usar uma categoria só</button></div>`;
  }
  const cs = catsBens(), extra = f.categoria_bem && !cs.some(c => c[0] === f.categoria_bem) ? [[f.categoria_bem, nomeCatBem(f.categoria_bem)]] : [];
  return html`<div class="campo"><div class="lbl">Categoria</div><div class="chips" style="margin:0">${[...cs, ...extra].map(([k, n]) =>
      html`<button class="chip${(f.categoria_bem || 'outros') === k ? ' on' : ''}" data-a="f-set" data-k="categoria_bem" data-v="${k}">${ic('sofa', 'ic-s')}${n}</button>`)}</div>
      <div class="ajuda">${rotPerda(taxaBem(f.categoria_bem || 'outros'))}. As taxas ficam em Configurações › Opções.</div>
      <button type="button" class="link" data-a="f-dividir" data-v="1">${ic('tag', 'ic-s')}Separar o valor por categoria</button></div>`;
}

// Um papel da bolsa (ação, fundo imobiliário, ETF, BDR): com o código e a quantidade, o valor é a quantidade vezes a cotação do dia, que o servidor
// busca na brapi (a chave fica em Configurações › Integrações › Cotações da B3)
const limparTicker = v => { let t = String(v || '').toUpperCase().replace(/[^A-Z0-9]/g, ''); if (/^[A-Z]{4}[0-9]{1,2}F$/.test(t)) t = t.slice(0, -1); return /^(?=.*[A-Z])[A-Z0-9]{4,8}$/.test(t) ? t : ''; };
const qtdPapel = v => { const n = typeof v === 'string' ? parseNum(v) : +v; return n > 0 && n < 1e9 ? Math.round(n * 1e6) / 1e6 : 0; };
export function paperHint(f) {
  const c = f.original && f.original.cotacao, t = limparTicker(f.ticker);
  const dica = t && qtdPapel(f.qtd) ? (c && c.preco && limparTicker(f.original.ticker) === t
    ? `${emTexto(t)} a ${brl(c.preco)}: o valor acompanha a cotação.` : 'O valor acompanha a cotação, com a chave posta em Configurações › Integrações › Cotações da B3.')
    : 'Com o código e a quantidade, o valor se atualiza sozinho pela cotação.';
  // O 11 no fim é dos fundos imobiliários, mas também de alguns ETFs e units: só a pessoa sabe
  return f.tipo === 'acoes' && /11$/.test(t) ? html`${dica}<br>É um fundo imobiliário? O imposto é outro. <button type="button" class="link" data-a="f-tipo" data-v="fii">${ic(TIPO_IC.fii, 'ic-s')}Mudar o tipo</button>` : dica;
}
function camposPapel(f, erro) {
  return html`<div class="campo papel" id="f-papel"><div class="papel-2">
      <div>${rotuloCampo('trend', 'Código na bolsa', 'f-ticker')}<input id="f-ticker" class="inp" data-f="ticker" .value=${valorVivo(f.ticker || '')} placeholder="Ex.: PETR4" autocomplete="off" autocapitalize="characters" maxlength="8"></div>
      <div>${rotuloCampo('layers', 'Quantidade', 'f-qtd')}<input id="f-qtd" class="inp" data-f="qtd" inputmode="decimal" .value=${valorVivo(f.qtd ? String(f.qtd).replace('.', ',') : '')} placeholder="0" autocomplete="off"></div></div>
    ${erro || ''}<div class="ajuda" id="aj-papel" ${renderInto(paperHint(f))}></div></div>`;
}
// O imposto: a data da aplicação, só no tipo em que ela muda a alíquota, e outra alíquota, para quem não segue a da tabela
const appliedDay = f => f.aplicado_em || [appliedOn(f), f.original && appliedOn(f.original)].filter(Boolean).sort()[0];
const taxed = f => ({ tipo: f.tipo, aplicado_em: appliedDay(f), aliquota: f.aliquota });
const taxChosen = f => html`· ${taxLabel(taxBands(taxed(f)))}`;
function taxFields(f, erro) {
  const byTable = taxBands({ ...taxed(f), aliquota: null });
  return html`${dateDecides(f.tipo) ? campoData('f-aplicado', 'Aplicado em', appliedDay(f), { 'data-f': 'aplicado_em' }, { tipo: 'passado', max: iso(hoje()), ajuda: rulesText(f.tipo) }) : ''}
    <div class="campo dobra-c" data-dobra="inv-imposto" data-fechado><div class="lbl">Imposto de renda<span class="fl-val" id="aj-imposto" ${renderInto(taxChosen(f))}></span></div>
      <div class="pref" ${classes({ erro: !!erro })}><input id="f-aliquota" data-f="aliquota" inputmode="decimal" aria-label="Alíquota do imposto de renda" .value=${valorVivo(typeof f.aliquota === 'number' ? String(f.aliquota).replace('.', ',') : '')} placeholder="${byTable && byTable.length === 1 ? pct(byTable[0][1]) : ''}" autocomplete="off"><span>%</span></div>
      ${erro ? html`<div class="msg-erro">${erro}</div>` : ''}<div class="ajuda">${byTable ? `Sem um número aqui, vale a alíquota da tabela: ${taxLabel(byTable).toLowerCase()}.` : 'A alíquota depende do seu plano. Sem um número aqui, o imposto não entra na conta.'}</div></div>`;
}
export function montarFormInv() {
  const f = F;
  const ix = idxDe(f.indexador);
  const bancos = [...S.d.bancos, ...f.bancosNovos];
  const ps = pessoas();
  const err = k => classes({ erro: f.erros[k] });
  const msg = k => f.erros[k] ? html`<div class="msg-erro">${f.erros[k]}</div>` : '';
  const titulo = f.id ? 'Editar investimento' : f.duplicando ? 'Duplicar investimento' : 'Novo investimento';
  const aplicar = f.id ? html`<div class="inv-aplicar"><div class="inv-acoes"><button class="btn out" data-a="inv-aplicar" data-v="${f.id}">${ic('plus', 'ic-s')}Aplicar mais</button>
    ${S.d.investimentos.length > 1 ? html`<button class="btn out" data-a="inv-transferir" data-v="${f.id}">${ic('swap', 'ic-s')}Transferir</button>` : ''}</div>
</div>` : '';
  // dinheiro em espécie e bens: sem banco, sem rendimento, sem vencimento (bens perdem a taxa da categoria)
  const especie = f.tipo === 'dinheiro' || f.tipo === 'bens', oculto = especie ? { hidden: true } : null;
  // O nome primeiro, como nas outras janelas (também antes do Trazer, do Aplicar mais e do Transferir)
  let c = juntar(html`<div class="campo"><label for="f-nome">Nome</label><textarea id="f-nome" rows="1" class="inp grow" data-f="nome" placeholder="${f.tipo === 'bens' ? 'Ex.: Carro da Carla' : especie ? 'Ex.: Dinheiro em casa' : 'Ex.: CDB 2028'}" autocomplete="off" .value=${valorVivo(f.nome)}></textarea></div>
    ${aplicar}${!f.id && !f.duplicando && !f.daIA ? tilesIA('invest') : ''}
    `);
  let dentro = juntar(html`<div class="lbl">De quem</div>
    <div class="seg dono-seg">
      <button class="${f.titular !== 'terceiros' ? 'on' : ''}" data-a="f-set" data-k="titular" data-v="meu">${ic('user', 'ic-s')}Meu</button>
      <button class="${f.titular === 'terceiros' ? 'on terc' : ''}" data-a="f-set" data-k="titular" data-v="terceiros">${ic('users', 'ic-s')}De terceiros</button></div>`);
  if (f.titular === 'terceiros') {
    dentro = juntar(dentro, html`<input class="inp" ${err('terceiro')} data-f="terceiro" aria-required="true" .value=${valorVivo(f.terceiro)} placeholder="De quem? Ex.: Carla, Pedro, condomínio" autocomplete="off">${msg('terceiro')}`);
    dentro = juntar(dentro, ps.length ? html`<div class="chips sob">${ps.map(p => html`<button class="chip${f.terceiro === p ? ' on' : ''}" data-a="f-set" data-k="terceiro" data-v="${p}">${ic('user', 'ic-s')}${p}</button>`)}</div>` : '');
  }
  c = juntar(c, html`<div class="campo">${dentro}</div>
    `);
  let dentro2 = juntar(html`<div class="lbl">Banco${(() => { const atual = f.banco ? contaDoInvest(f, bancos) : null, o = opcoesBanco(bancos).find(o => f.banco === o.banco && (!o.conta || o.conta === atual)); return o ? html`<span class="fl-val">· ${o.nome}</span>` : ''; })()}</div><div class="chips" style="margin:0">
      ${(() => { const atual = f.banco ? contaDoInvest(f, bancos) : null; return pedacos(opcoesBanco(bancos).map(o => html`<button class="chip${f.banco === o.banco && (!o.conta || o.conta === atual) ? ' on' : ''}" data-a="f-banco" data-v="${o.banco}" data-conta="${o.conta}" style="--c:${corOk(o.cor) || '#B5B9C2'}"><span class="bol"></span>${o.nome}</button>`)); })()}
      <button class="chip add" data-a="f-nb">${ic('plus', 'ic-s')}Banco</button></div>`);
  if (f.novoBanco) {
    dentro2 = juntar(dentro2, html`<div class="novo-banco">
      <input class="inp" ${err('nb')} data-f="nb-nome" aria-required="true" .value=${valorVivo(f.novoBanco.nome)} placeholder="Nome do banco ou corretora" data-sug="dl-bancos" autocomplete="off">${msg('nb')}
      <datalist id="dl-bancos">${bankNames().map(n => html`<option value="${n}">`)}</datalist>
      ${etiquetasCor(corNaPaleta(f.novoBanco.cor), 'f-nbcor', 'Cor do banco')}
      <button class="btn out" data-a="f-nbok">${ic('check')}Usar este banco</button></div>`);
  }
  c = juntar(c, html`<div class="campo dobra-c" data-dobra="inv-banco" ${attrs(oculto)}>${dentro2}</div>
    <div class="campo dobra-c" data-dobra="inv-tipo"><div class="lbl">Tipo${(TIPOS.find(t => t.id === f.tipo) || {}).nome ? html`<span class="fl-val">· ${TIPOS.find(t => t.id === f.tipo).nome}</span>` : ''}</div><div class="chips" style="margin:0">${TIPOS.map(t =>
      html`<button class="chip${f.tipo === t.id ? ' on' : ''}" data-a="f-tipo" data-v="${t.id}">${ic(TIPO_IC[t.id] || 'wallet', 'ic-s')}${t.nome}</button>`)}</div></div>
    <div class="campo"><label for="f-valor">Valor atual</label>
        <div class="pref" ${err('valor')}><span>R$</span><input id="f-valor" data-f="valor" aria-required="true" inputmode="numeric" .value=${valorVivo(f.valor ? NF2.format(f.valor) : '')} placeholder="0,00" ?readonly=${f.tipo === 'bens' && f.dividir} aria-readonly=${f.tipo === 'bens' && f.dividir ? 'true' : nothing} title=${f.tipo === 'bens' && f.dividir ? 'A soma das categorias' : nothing}></div>
        ${msg('valor')}<div class="ajuda" id="aj-valor"></div></div>
    ${campoData('f-data', 'Valor em', f.data_valor, { 'data-f': 'data_valor' }, { tipo: 'passado', max: iso(hoje()) })}
    ${PAPER_KINDS.includes(f.tipo) ? camposPapel(f, msg('ticker')) : ''}
    ${f.tipo === 'fundo' ? fundField(f, msg('fundo')) : ''}
    ${f.tipo === 'bens' ? camposBens(f) : ''}
    <div class="campo dobra-c" data-dobra="inv-rend" ${attrs(oculto)}><div class="lbl">Rendimento${ix.nome ? html`<span class="fl-val">· ${rendTexto(ix, f.taxa)}</span>` : ''}</div><div class="chips">${IDX.filter(x => !x.oculto || x.id === f.indexador).map(x =>
      html`<button class="chip${f.indexador === x.id ? ' on' : ''}" data-a="f-idx" data-v="${x.id}">${ic('percent', 'ic-s')}${x.nome}</button>`)}</div>
      ${ix.taxa ? html`<div class="pref" ${err('taxa')}>${ix.pre ? html`<span>${ix.pre}</span>` : ''}<input data-f="taxa" aria-required="true" inputmode="decimal" .value=${valorVivo(f.taxa === '' || f.taxa == null ? '' : String(f.taxa).replace('.', ','))} placeholder="${ix.ph}"><span>${ix.suf}</span></div>` : ''}
      ${msg('taxa')}<div class="ajuda" id="aj-taxa"></div></div>
    <div class="campo" ${attrs(oculto)}><div class="lbl">Liquidez</div><div class="seg" style="margin:0">
      <button class="${f.liquidez === 'diaria' ? 'on' : ''}" data-a="f-set" data-k="liquidez" data-v="diaria">${ic('calendar-days')}Diária</button>
      <button class="${f.liquidez !== 'diaria' ? 'on' : ''}" data-a="f-set" data-k="liquidez" data-v="vencimento">${ic('calendar')}No vencimento</button></div></div>
    ${oculto ? '' : campoData('f-venc', 'Vencimento', f.vencimento || '', { 'data-f': 'vencimento' }, { tipo: 'longe', opcional: true, dobra: 'inv-venc' })}
    ${oculto ? '' : taxFields(f, f.erros.aliquota)}
    ${fotosFormHTML()}
    <div class="campo">${botaoObs(f, 'f-obs')}
      ${f.obsAberta ? html`<textarea class="inp obs-txt" data-f="obs" rows="3" placeholder="Algo para lembrar sobre este investimento" .value=${valorVivo(f.obs)}></textarea>` : ''}</div>`);
  const pe = f.id
    ? html`${lixeiraPe('f-excluir')}<button class="btn" data-a="f-duplicar">${ic('copy', 'ic-s')}Duplicar</button><button class="btn pri" data-a="f-salvar">${ic('check')}Salvar</button>`
    : html`${f.duplicando ? '' : botaoOutro('f-salvar')}<button class="btn pri" data-a="f-salvar">${ic('plus')}Adicionar</button>`;
  return { titulo, corpo: c, pe, depois: ajudasForm };
}

export function ajudasForm() {
  if (!F) return;
  if ($('#aj-papel')) desenhar(paperHint(F), $('#aj-papel'));
  if ($('#aj-imposto')) desenhar(taxChosen(F), $('#aj-imposto'));
  const I = S.d.indices;
  const inv = { indexador: F.indexador, taxa: F.taxa };
  const r = taxaAnual(inv);
  const ix = idxDe(F.indexador);
  const aj = $('#aj-taxa');
  if (aj) {
    let t = '';
    const ok = !ix.taxa || (F.taxa !== '' && !isNaN(F.taxa));
    if (F.indexador === 'parado') t = 'O valor fica parado, sem render.';
    else if (F.indexador === 'estimado') t = ok ? html`Estimativa sua, ≈ <b>${pct(r * 100)}% a.a.</b> Entra na projeção, mas o valor de hoje não é corrigido sozinho.` : 'Quanto você espera que renda por ano.';
    else if (ok) {
      const base = { cdi_pct: `CDI de ${pct(I.cdi)}%`, cdi_mais: `CDI de ${pct(I.cdi)}%`, ipca_mais: `IPCA de ${pct(I.ipca)}%`, selic_mais: `Selic de ${pct(I.selic)}%`, poupanca: savingsMonth(I) ? `${pct(savingsMonth(I))}% no mês, do Banco Central` : `Selic de ${pct(I.selic)}% e TR de ${pct(I.tr)}% a.m.`, pre: 'taxa fixa' }[F.indexador];
      t = html`≈ <b>${pct(r * 100)}% ao ano</b> hoje, com ${base}`;
    }
    t = juntar(t, (ok && r > 0 && F.valor > 0) ? html` · rende ≈ <b>${brl(rendeMes(F.valor, r))}</b> por mês` : '');
    desenhar(t, aj);
  }
  const av = $('#aj-valor');
  if (av) {
    let t = '';
    const o = F.original;
    if (o && corrige(F) && S.d.ajustes.corrigir !== false && F.data_valor && F.data_valor < iso(hoje())) {
      const est = valorHoje({ valor: F.valor, data_valor: F.data_valor, indexador: F.indexador, taxa: F.taxa });
      if (est - F.valor >= 0.01) t = html`Hoje: ≈ <b>${brl(est)}</b>, corrigido desde ${fData(pData(F.data_valor))}. <button class="link" data-a="f-usar-est">${ic('check', 'ic-s')}Usar este valor</button>`;
    } else if (F.tipo === 'bens' && F.dividir) t = 'A soma das categorias abaixo.';
    // com Corrigir valores pelo rendimento desligado, o valor de hoje não muda sozinho
    else if (!o && F.tipo === 'bens') t = S.d.ajustes.corrigir !== false ? 'O valor de hoje; a taxa da categoria conta daqui para a frente.' : 'O valor de hoje.';
    else if (!o && corrige(F)) t = S.d.ajustes.corrigir !== false ? 'O saldo de hoje; o rendimento conta daqui para a frente.' : 'O saldo de hoje.';
    desenhar(t, av);
  }
}

export function salvarInvestimento(eOutro) {
  const f = F;
  f.erros = {};
  if (f.tipo === 'bens' && f.dividir) f.valor = round2(Object.values(f.partes || {}).reduce((a, v) => a + (+v || 0), 0));
  const ix = idxDe(f.indexador);
  const ticker = PAPER_KINDS.includes(f.tipo) ? limparTicker(f.ticker) : '', qtd = ticker ? qtdPapel(f.qtd) : 0;
  if (PAPER_KINDS.includes(f.tipo) && String(f.ticker || '').trim() && !ticker) f.erros.ticker = 'O código é como PETR4 ou MXRF11.';
  else if (ticker && !qtd) f.erros.ticker = 'Coloque a quantidade.';
  const fund = fundToSave(f);
  if (fund.error) f.erros.fundo = fund.error;
  if (!(f.valor > 0) && !(ticker && qtd) && !fund.search && !fund.error && !fund.fields.valor) f.erros.valor = 'Coloque o valor.';
  if (ix.taxa && (f.taxa === '' || f.taxa == null || isNaN(f.taxa))) f.erros.taxa = 'Coloque a taxa.';
  const rate = ['dinheiro', 'bens'].includes(f.tipo) || typeof f.aliquota !== 'number' ? null : f.aliquota;
  if (rate != null && ownRate(f) == null) f.erros.aliquota = `De 0 a ${MAX_RATE}%.`;
  // O dia da aplicação se guarda onde ele decide o imposto, ou quando nada mais diz de quando ela é
  const applied = dateDecides(f.tipo) || (f.original && !f.original.criado_em) ? appliedDay(f) : f.aplicado_em;
  if (f.titular === 'terceiros' && !String(f.terceiro || '').trim()) f.erros.terceiro = 'Diga de quem é.';
  if (Object.keys(f.erros).length) { pintarFolha(); toast('Falta preencher ' + Object.keys(f.erros).length + (Object.keys(f.erros).length === 1 ? ' campo' : ' campos')); return; }
  const bancos = [...S.d.bancos, ...f.bancosNovos];
  const nomeBanco = bancos.find(b => b.id === f.banco)?.nome || '';
  const inv = {
    id: f.id || uid(),
    nome: (f.nome || '').trim() || `${tipoDe(f.tipo).nome}${nomeBanco && f.tipo !== 'dinheiro' && f.tipo !== 'bens' ? ' ' + nomeBanco : ''}`,
    banco: f.tipo === 'dinheiro' || f.tipo === 'bens' ? '' : f.banco || '', conta: f.tipo === 'dinheiro' || f.tipo === 'bens' || !f.banco ? '' : contaDoInvest(f, bancos), tipo: f.tipo, valor: Math.round(f.valor * 100) / 100, data_valor: f.data_valor || iso(hoje()),
    indexador: f.indexador, taxa: ix.taxa ? +f.taxa : 0, liquidez: f.liquidez, vencimento: f.vencimento || null,
    // bens: a taxa vem da tabela de perda por categoria (Configurações › Opções)
    ...(f.tipo === 'bens' ? { indexador: 'deprecia', taxa: taxaBem(f.categoria_bem || 'outros'), categoria_bem: f.categoria_bem || 'outros', liquidez: 'diaria', vencimento: null } : {}),
    ...(f.tipo === 'bens' && f.dividir ? (() => {
      const partes = Object.keys(f.partes || {}).filter(k => +f.partes[k] > 0).map(k => ({ categoria: k, valor: round2(+f.partes[k]), taxa: taxaBem(k) }));
      return partes.length ? { partes, valor: round2(partes.reduce((a, p) => a + p.valor, 0)), taxa: taxaPartes(partes), categoria_bem: partes.length === 1 ? partes[0].categoria : 'varias' } : {};
    })() : { partes: undefined }),
    titular: f.titular === 'terceiros' ? 'terceiros' : 'meu', terceiro: f.titular === 'terceiros' ? String(f.terceiro).trim() : '',
    ...(ticker && qtd ? { ticker, qtd, ...(f.original?.cotacao && limparTicker(f.original.ticker) === ticker ? { cotacao: f.original.cotacao } : {}) } : {}),
    ...(applied ? { aplicado_em: applied } : {}), ...(rate != null ? { aliquota: rate } : {}),
    ...fund.fields,
    obs: (f.obs || '').trim(), fotos: (f.fotos || []).slice(), criado_em: f.original?.criado_em || new Date().toISOString(), atualizado_em: new Date().toISOString(),
  };
  const novosBancos = f.bancosNovos.filter(b => b.id === inv.banco || S.d.investimentos.some(i => i.banco === b.id));
  const editando = !!f.id;
  persistir(d => {
    d.bancos.push(...novosBancos.map(({ id, nome, cor }) => ({ id, nome, cor, obs: '' })));
    const k = d.investimentos.findIndex(i => i.id === inv.id);
    if (k >= 0) d.investimentos[k] = inv; else d.investimentos.push(inv);
  }, editando ? 'Investimento salvo' : (eOutro ? ADICIONADO : 'Investimento cadastrado')).then(ok => {
    if (!ok) return;
    if (fund.search) fundosAcao({ atualizar: true }, quotaToast);
    if (eOutro) {
      F = novoForm({ banco: inv.banco, tipo: inv.tipo, titular: inv.titular, terceiro: inv.terceiro, indexador: inv.indexador, taxa: inv.taxa, liquidez: inv.liquidez });
      depoisDoOutro('#f-nome');
    } else fecharFolha();
  });
}

/* --------- índice */
export function abrirIndice(k) {
  const nomes = { cdi: ['CDI', '% a.a.'], selic: ['Selic', '% a.a.'], ipca: ['IPCA em 12 meses', '%'], tr: ['TR', '% a.m.'] };
  const [n, suf] = nomes[k];
  abrirFolha(() => ({
    titulo: n,
    corpo: html`<div class="campo"><label for="i-v">Valor</label><div class="pref"><input id="i-v" inputmode="decimal" .value=${valorVivo(String(S.d.indices[k]).replace('.', ','))}><span>${suf}</span></div>
      <div class="ajuda">Mudar à mão desliga a atualização pelo Banco Central.</div></div>`,
    pe: html`<button class="btn pri" data-a="i-salvar" data-v="${k}">${ic('check')}Salvar</button>`,
  }));
}
