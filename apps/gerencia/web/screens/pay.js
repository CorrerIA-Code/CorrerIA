/* Confirmar um pagamento, pagar a fatura, ajustar o saldo e a janela de uma categoria. */
import { ic } from "../components/date-field.js";
import { etiquetasCor } from "../components/search.js";
import { abrirFolha, confirmar, fecharFolha, pintarFolha } from "../components/sheet.js";
import { CORES_BANCO, corNaPaleta } from "../core/constants.js";
import { INV_SUMIU, persistir, recusar } from "../core/save.js";
import { S, SALARIO } from "../core/state.js";
import { acharLanc, baixaVinculados, compYm, contaDe, ehAporte, ehRec, faturaDe, faturasDe, igualarCompra, juntarCompra, lancamentosEntre, materializar, mesesFixo, nomeConta, saldoCaixa } from "../helpers/cash-math.js";
import { NF2, brl, clone, fData, hoje, iso, pData, plural, uid } from "../helpers/format.js";
import { classes, html, renderInto, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { pareceLancado } from "./ai-reader.js";
import { botaoOutro, lixeiraPe } from "./benefit-form.js";
import { itensFatura, linhaLanc } from "./cash.js";
import { IND_NOMES, indicadorPeloNome } from "./charts.js";
import { marcarAcaoChat } from "./chat.js";
import { aplicadoDe, campoInvestimentoAporte, invsDoAporte, round2, somarAporte } from "./entry-form-parts.js";

/* --------- confirmar pagamento, fatura e ajuste */
export let PG = null;
// chat: aberto pelo Editar de uma conta que a IA propôs pagar (por cima da conversa, e volta para ela)
export function abrirPagar(id, chat, valor) {
  const l = acharLanc(id);
  if (!l) return;
  const r = l.recorrencia ? S.d.recorrencias.find(x => x.id === l.recorrencia) : null;
  PG = { l, valor: valor > 0 ? valor : +l.valor || 0, inv: l.investimento || r?.investimento || '', chat: chat || null };
  if (PG.inv && !S.d.investimentos.some(i => i.id === PG.inv)) PG.inv = '';
  abrirFolha(() => ({
    titulo: ehRec(l) ? 'Confirmar recebimento' : ehAporte(l) ? 'Confirmar aporte' : 'Confirmar pagamento',
    corpo: html`<p class="da-intro"><b style="color:var(--text)">${l.descricao}</b> · ${fData(pData(l.dc || l.data))}${r ? ` · fixo, padrão ${brl(r.valor)}` : ''}</p>
      <div class="campo"><label for="pg-v">Quanto ${ehRec(l) ? 'entrou' : ehAporte(l) ? 'você aplicou' : 'saiu'}</label><div class="pref grande"><span>R$</span><input id="pg-v" data-pg="valor" inputmode="numeric" .value=${valorVivo(NF2.format(PG.valor))}></div>
      ${r ? html`<div class="ajuda">${mesesFixo(r) > 1 ? 'As próximas vezes' : 'Os próximos meses'} continuam com ${brl(r.valor)}.</div>` : ''}</div>
      ${ehAporte(l) ? campoInvestimentoAporte({ get investimento() { return PG.inv; }, set investimento(x) { PG.inv = x; }, valor: PG.valor, erroInv: PG.erroInv }, 'pg-inv') : ''}`,
    pe: html`<button class="btn pri" data-a="pg-ok">${ic('check')}${ehRec(l) ? 'Recebi' : ehAporte(l) ? 'Apliquei' : 'Paguei'}</button>`,
  }), null, !!chat);
}
export function confirmarPagar() {
  const { l, valor } = PG;
  if (!(valor > 0)) { toast('Coloque o valor.'); return; }
  const apo = ehAporte(l), inv0 = apo && PG.inv ? S.d.investimentos.find(i => i.id === PG.inv) : null;
  if (apo && !inv0 && invsDoAporte().length) { PG.erroInv = 'Escolha em qual investimento o aporte foi aplicado.'; pintarFolha(); return; }
  const chat = PG.chat;
  persistir(d => mutPagar(d, l, valor, inv0), ehRec(l) ? 'Recebimento confirmado' : inv0 ? `Aplicado em ${inv0.nome}` : apo ? 'Aporte confirmado' : 'Pagamento confirmado')
    .then(ok => { if (!ok) return; if (chat) { fecharFolha(false, true); marcarAcaoChat(chat.id, chat.chave); } else fecharFolha(); });
}
// O mesmo aporte (o lançamento, ou o fixo do mês) confirmado nos dois aparelhos somava duas vezes no investimento
export function conferirAporte(d, l) {
  const x = d.lancamentos.find(y => l.recorrencia ? y.recorrencia === l.recorrencia && y.competencia === l.competencia : y.id === l.id);
  if (x && x.pago && !x.pulado) recusar('Esse aporte já foi confirmado em outro aparelho.', true);
}
// paga (ou recebe) um lançamento, ou o fixo do mês ainda não lançado; com investimento, o aporte soma nele
export function mutPagar(d, l, valor, inv0) {
  let x;
  if (inv0) { conferirAporte(d, l); if (!d.investimentos.some(i => i.id === inv0.id)) recusar(INV_SUMIU); }
  if (l.virtual) d.lancamentos.push(x = materializar(l, { valor: round2(valor), pago: true }));
  else { x = d.lancamentos.find(y => y.id === l.id); if (x) Object.assign(x, { pago: true, valor: round2(valor) }); }
  baixaVinculados(d, x);
  if (x) igualarCompra(d, x);
  if (inv0 && x) somarAporte(d, x, aplicadoDe(l), d.investimentos.find(i => i.id === inv0.id));
}
// a fatura pela chave (conta|vencimento): no mês do caixa do vencimento (com O mês fecha no dia 10, a de 05/12 é de novembro)
export function faturaPorChave(k) {
  const dc = String(k).split('|')[1] || '';
  if (!pData(dc)) return null;
  const ym = compYm(dc.slice(0, 10));
  return faturasDe(lancamentosEntre(ym, ym)).find(x => x.k === k);
}
/* A janela confere a fatura com o banco. O Total no banco já vem com o do app; com outro, ela diz quanto falta ou sobra aqui e mostra as compras, e
   a diferença entra na fatura como um lançamento (dif_fatura; a dif_da_fatura do shared_data.py) */
export let PF = null;
// chat: a fatura que a IA propôs pagar (por cima da conversa, e volta para ela), com o valor que a pessoa disse
export function pagarFatura(k, chat, valor) {
  const f0 = faturaPorChave(k);
  if (!f0) return;
  const dc = pData(k.split('|')[1]);
  if (!(f0.total > 0)) {  // só o que o cartão devolve: nada a conferir
    confirmar({
      titulo: 'Pagar fatura', botao: 'Paguei a fatura',
      texto: html`Fatura <b>${nomeConta(contaDe(f0.conta))}</b> que vence em ${fData(dc)}: <b>${brl(f0.total)}</b> em ${itensFatura(f0)}. Todas ficam pagas.`,
      acao: () => persistir(d => mutPagarFatura(d, k, null), 'Fatura paga', true),
    });
    return;
  }
  PF = { k, valor: round2(valor > 0 ? valor : f0.total), compras: false, chat: chat || null };
  abrirFolha(() => {
    const f = faturaPorChave(k) || f0;
    return {
      titulo: 'Pagar fatura',
      corpo: html`<p class="da-intro"><b style="color:var(--text)">${nomeConta(contaDe(f.conta))}</b> · vence em ${fData(dc)}<br>${brl(f.total)} em ${itensFatura(f)}</p>
        <div class="campo"><label for="pf-v">Total no banco</label><div class="pref grande"><span>R$</span><input id="pf-v" data-pf="valor" inputmode="numeric" .value=${valorVivo(NF2.format(PF.valor))}></div>
          <div id="pf-dif" ${renderInto(difFaturaHTML(f))}></div></div>`,
      pe: html`<button class="btn pri" data-a="pf-ok">${ic('check')}Paguei a fatura</button>`,
    };
  }, () => { PF = null; }, !!chat);
}
const difFatura = f => PF.valor > 0 ? round2(PF.valor - f.total) : 0;
export function difFaturaHTML(f) {
  const dif = difFatura(f), v = Math.abs(dif);
  if (!dif) return '';
  const itens = f.itens.toSorted((x, y) => x.data < y.data ? -1 : 1), pode = dif < 0 ? sobrasFatura(itens, v) : new Set();
  const lista = [...itens.filter(l => pode.has(l)), ...itens.filter(l => !pode.has(l))];
  return html`<div class="ajuda">${dif > 0 ? (v < 2 ? 'Falta' : 'Faltam') : (v < 2 ? 'Sobra' : 'Sobram')} <b>${brl(v)}</b> aqui. Ao pagar, essa diferença entra na fatura.</div>
    <button type="button" class="btn larga pf-ver" data-a="pf-compras" aria-expanded="${PF.compras}">${ic('card')}${PF.compras ? 'Esconder as compras' : 'Ver as compras'}</button>
    ${PF.compras ? html`<div class="pf-compras">${lista.map(l => linhaLanc(l, true, { tag: pode.has(l) ? 'Pode ser esta' : '' }))}</div>` : ''}`;
}
// o que pode estar sobrando na fatura: a compra repetida (a segunda) e a que tem o valor que sobra
function sobrasFatura(itens, v) {
  const ls = juntarCompra(itens.filter(l => !ehRec(l)));
  return new Set(ls.filter((l, i) => pareceLancado(ls.slice(0, i), l) || Math.abs((+l.valor || 0) - v) < 0.01).flatMap(l => l._partes || [l]));
}
// paga a fatura inteira; com o total do banco (banco), a diferença entra nela. Pela chave: o mut pode rodar de novo sobre o que
// outro aparelho gravou (S.d já é o de lá), e o total é o dessa hora
export function mutPagarFatura(d, k, banco) {
  const f = faturaPorChave(k);
  if (!f || f.itens.every(l => l.pago)) recusar('Essa fatura não está mais em aberto.', true);
  for (const l of f.itens) {
    if (l.pago) continue;
    if (l.virtual) d.lancamentos.push(materializar(l, { pago: true }));
    else { const x = d.lancamentos.find(y => y.id === l.id); if (x) x.pago = true; }
  }
  const dif = banco > 0 ? round2(banco - f.total) : 0;
  if (!dif) return;
  const tipo = dif > 0 ? 'despesa' : 'receita', cat = dif > 0 ? 'c-outros-gastos' : 'c-outros-receb';
  d.lancamentos.push({ id: uid(), tipo, descricao: 'Diferença da fatura', valor: Math.abs(dif), categoria: d.categorias.some(c => c.id === cat) ? cat : '',
    conta: f.conta, cartao: true, data: diaNaFatura(contaDe(f.conta), f.dc), pago: true, fatura: f.dc, dif_fatura: true, obs: '' });
}
// o último dia, até hoje, que cai na fatura que vence em dc (o dia_na_fatura do calc.py)
function diaNaFatura(c, dc) {
  const v = pData(dc), hj = hoje();
  for (const de of [v < hj ? v : hj, v])
    for (let n = 0; n < 75; n++) { const d = new Date(de.getFullYear(), de.getMonth(), de.getDate() - n); if (faturaDe(c, d) === dc) return iso(d); }
  return dc;
}
export function confirmarFatura() {
  const { k, valor, chat } = PF;
  if (!(valor > 0)) { toast('Coloque o total que está no banco.'); return; }
  persistir(d => mutPagarFatura(d, k, valor), 'Fatura paga', true)
    .then(ok => { if (!ok) return; if (chat) { fecharFolha(false, true); marcarAcaoChat(chat.id, chat.chave); } else fecharFolha(); });
}
export let AJ = null;
// o saldo pode estar negativo: o campo mostra o sinal, e Positivo/Negativo troca (no teclado numérico do celular não há "−")
export const ajTexto = () => (AJ.neg && AJ.abs ? '-' : '') + (AJ.abs || AJ.neg ? NF2.format(AJ.abs) : '');
export function abrirAjuste() {
  const v = round2(saldoCaixa());
  AJ = { abs: Math.abs(v), neg: v < 0, get valor() { return this.neg ? -this.abs : this.abs; } };
  abrirFolha(() => ({
    titulo: 'Ajustar saldo',
    corpo: html`<div class="campo"><label for="aj-v">Quanto você tem em conta hoje, somando tudo</label><div class="pref grande"><span>R$</span><input id="aj-v" data-aj="valor" inputmode="numeric" .value=${valorVivo(ajTexto())}></div>
      <div class="seg aj-sinal">${[['+', 'Positivo'], ['-', 'Negativo']].map(([k, n]) => html`<button class="${(k === '-') === AJ.neg ? 'on' : ''}" data-a="aj-sinal" data-v="${k}">${ic(k === '-' ? 'minus' : 'plus', 'ic-s')}${n}</button>`)}</div>
      <div class="ajuda">A diferença entra como "Ajuste de saldo", fora das entradas, saídas e categorias.</div></div>`,
    pe: html`<button class="btn pri" data-a="aj-ok">${ic('sliders')}Ajustar</button>`,
  }));
}
export function confirmarAjuste() {
  const alvo = AJ.valor, falta = () => round2(alvo - saldoCaixa());
  if (Math.abs(falta()) < 0.01) { fecharFolha(); toast('O saldo já está certo.'); return; }
  persistir(d => {
    const dif = falta();  // com o que outro aparelho gravou agora (S.d já é o dele)
    if (Math.abs(dif) >= 0.01) d.lancamentos.push({ id: uid(), tipo: dif > 0 ? 'receita' : 'despesa', descricao: 'Ajuste de saldo', valor: Math.abs(dif), categoria: '', conta: '', cartao: false,
      data: iso(hoje()), pago: true, ajuste: true, obs: '' });
  }, 'Saldo ajustado').then(ok => { if (ok) fecharFolha(); });
}

/* --------- categoria */
export let FC = null;
export function setFC(v) { return (FC = v); }
// uma categoria nova: a próxima cor que nenhuma usa
export function categoriaNova(tipo) {
  const usadas = S.d.categorias.map(x => x.cor);
  return { id: null, nome: '', tipo: tipo || 'despesa', cor: CORES_BANCO.find(x => !usadas.includes(x)) || CORES_BANCO[0] };
}
// Em que gasto a categoria conta nos indicadores do CorrerIA (mercado, farmácia e combustível, mês a mês); o Automático vai pelo nome dela e, se o
// nome não diz, pela descrição de cada gasto
function campoIndicador() {
  const v = FC.indicador || '', k0 = indicadorPeloNome(FC.nome), auto = k0 && IND_NOMES.find(([k]) => k === k0);
  return html`<div class="campo"><div class="lbl">No CorrerIA</div><div class="chips cat-ind">${IND_NOMES.map(([k, n]) =>
    html`<button class="chip${v === k ? ' on' : ''}" data-a="cat-ind" data-v="${k}" aria-pressed="${v === k}">${ic(k === '' ? 'auto' : k === 'nenhum' ? 'x' : 'chart-column', 'ic-s')}${k === '' && auto ? `${n} (${auto[1]})` : n}</button>`)}</div>
    <div class="ajuda com-ic">${ic('info', 'ic-s')}<span>Em que gasto ela conta nos números que o CorrerIA compara mês a mês.</span></div></div>`;
}
export function abrirCategoria(id, tipo) {
  const c = id && S.d.categorias.find(x => x.id === id);
  FC = c ? clone(c) : categoriaNova(tipo);
  FC.erro = '';
  abrirFolha(() => {
    const n = FC.id ? S.d.lancamentos.filter(l => l.categoria === FC.id).length + S.d.recorrencias.filter(r => r.categoria === FC.id).length : 0;
    const fixa = FC.id === SALARIO;
    return {
      titulo: FC.id ? 'Editar categoria' : 'Nova categoria',
      corpo: html`${fixa ? html`<div class="campo"><label for="cat-nome">Nome</label><div class="pref travado"><input id="cat-nome" readonly aria-readonly="true" value="Salário">${ic('lock', 'ic-s')}</div>
          <div class="ajuda com-ic">${ic('info', 'ic-s')}<span>Categoria fixa: os Descontos na fonte valem só nela. Muda só a cor.</span></div></div>`
        : html`<div class="campo"><label for="cat-nome">Nome</label><textarea id="cat-nome" rows="1" class="inp grow" ${classes({ erro: FC.erro })} data-fc="nome" aria-required="true" placeholder="${FC.tipo === 'despesa' ? 'Ex.: Farmácia, Viagens' : 'Ex.: Aluguel recebido'}" autocomplete="off" .value=${valorVivo(FC.nome)}></textarea>${FC.erro ? html`<div class="msg-erro">${FC.erro}</div>` : ''}</div>`}
        ${FC.id ? '' : html`<div class="campo"><div class="lbl">Tipo</div><div class="seg" style="margin:0"><button class="${FC.tipo === 'despesa' ? 'on' : ''}" data-a="cat-tipo" data-v="despesa">${ic('minus')}Gasto</button><button class="${FC.tipo === 'receita' ? 'on' : ''}" data-a="cat-tipo" data-v="receita">${ic('plus')}Recebimento</button></div></div>`}
        ${FC.tipo === 'despesa' ? html`<div class="campo"><label for="cat-limite">Limite por mês</label><div class="pref"><span>R$</span><input id="cat-limite" inputmode="decimal" autocomplete="off" data-fc="limite" .value=${valorVivo(typeof FC.limite === 'number' ? NF2.format(FC.limite).replace(/,00$/, '') : FC.limite || '')} placeholder="Sem limite"></div>
          <div class="ajuda">O Agora avisa quando os gastos do mês chegam a 90%.</div></div>` : ''}
        <div class="campo dobra-c" data-dobra="cat-cor"><div class="lbl">Cor<span class="fl-val cor-val" style="--c:${FC.cor}" aria-hidden="true"></span></div>${etiquetasCor(corNaPaleta(FC.cor), 'cat-cor', 'Cor da categoria')}</div>
        ${S.d.ajustes.correria === true && FC.tipo === 'despesa' ? campoIndicador() : ''}
        ${n ? html`<p style="color:var(--muted);margin:0">${plural(n, 'lançamento usa', 'lançamentos usam')} esta categoria.</p>` : ''}`,
      pe: html`${FC.id && !fixa ? lixeiraPe('cat-excluir') : ''}${FC.id ? '' : botaoOutro('cat-salvar')}<button class="btn pri" data-a="cat-salvar">${FC.id ? html`${ic('check')}Salvar` : html`${ic('plus')}Adicionar`}</button>`,
    };
  });
}
