/* A janela de um lançamento. */
import { abrirCamera, fecharCamera } from "../components/camera.js";
import { campoData, ic } from "../components/date-field.js";
import { campoCodigo, lerCodigo, porCodigo } from "../components/payment-code.js";
import { botaoObs } from "../components/photos.js";
import { iaOn } from "../components/search.js";
import { confirmar, fecharFolha, pintarFolha, restartChanges } from "../components/sheet.js";
import { $ } from "../core/constants.js";
import { INV_SUMIU, persistir, recusar } from "../core/save.js";
import { S, limparReembolso } from "../core/state.js";
import { CATEGORIAS_PADRAO, FDS, MESES_LONGOS, acharLanc, addYm, andarFixo, baixaVinculados, cadaTxt, catDe, chavePago, contaDe, contas, dataCaixa, dataFixo, diaExtenso, difYm, fdsTxt, igualarCompra, maiuscula, materializar, mesesFixo, nomeConta, nomeMes, partesDaCompra, quandoFixo, realinharFixo, recMat, recPorId, recebimentosFixos, repeticao, somaMeses, somaPartes, somaValor, textoParte, ymDe, ymHoje } from "../helpers/cash-math.js";
import { NF2, brl, clone, corOk, fData, hoje, iso, pData, uid } from "../helpers/format.js";
import { CAM } from "../shared/camera.js";
import { classes, emTexto, html, juntar, live, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { semCartao } from "./bank-form.js";
import { noticeBecameEntry } from "./bank-notices.js";
import { botaoOutro, depoisDoOutro, lixeiraPe } from "./benefit-form.js";
import { botaoBen, ehAssinatura } from "./benefits-reader.js";
import { dividirOn, rachaDe } from "./cash-flow.js";
import { LF, ajudaDesfazAporte, aplicadoDe, btOutro, cadaForm, campoFds, campoInvestimentoAporte, errosRacha, errosReemb, escolher, guardarIR, guardarRacha, guardarReemb, invsDoAporte, irDe, irDoForm, lerDoc, linkGratis, luzTravada, mesesForm, nomesFixo, opcoesLanc, outroForm, podeGratis, rachaDoForm, reembDoForm, repeteFixo, round2, setLF, somarAporte, tilesIA, tipoIR } from "./entry-form-parts.js";
import { criarLigados, limparDescontos, secaoDescontos } from "./income-deductions.js";
import { conferirAporte } from "./pay.js";
import { reembOn, reembolsoDe } from "./refunds.js";
import { ajudaHora, horaTravada, horasCfg } from "./salary-hours.js";
import { juntarE } from "./saving-tips.js";

/* A câmera do código: a do Digitalizar, sem o disparo e sem a IA. O navegador lê a imagem no próprio aparelho */
export async function lerComCamera() {
  const formatos = ['itf', 'qr_code'];
  let leitor;
  try {
    const tem = window.BarcodeDetector.getSupportedFormats ? await window.BarcodeDetector.getSupportedFormats() : formatos;
    leitor = new window.BarcodeDetector({ formats: formatos.filter(x => tem.includes(x)) });
  } catch { toast('Este navegador não lê códigos. Cole o código no campo.'); return; }
  await abrirCamera(null, true);
  const minha = CAM;
  while (CAM && CAM === minha && CAM.status === 'ao-vivo') {
    const v = $('#camera video');
    let lidos = [];
    try { if (v && v.videoWidth) lidos = await leitor.detect(v); } catch { /* o quadro seguinte tenta de novo */ }
    if (CAM !== minha) return;
    const bom = lidos.map(x => lerCodigo(x.rawValue)).find(x => !x.erro);
    if (bom) {
      try { if (navigator.vibrate) navigator.vibrate(15); } catch { /* ok */ }
      fecharCamera();
      if (LF) { porCodigo(bom.codigo); pintarFolha(); }
      return;
    }
    await new Promise(r => setTimeout(r, 200));
  }
}
export function montarFormLanc() {
  const f = LF, rec = f.tipo === 'receita', hj = iso(hoje());
  const cats = [...S.d.categorias, ...f.catsNovas].filter(c => c.tipo === f.tipo);
  const conta = contaDe(f.conta);
  const vinc = !rec && f.vinculo ? recPorId().get(f.vinculo) : null;
  const noCartao = !vinc && f.cartao && conta?.cartao;
  // a compra paga que não mudou de dia, de conta nem de cartão continua na fatura em que foi paga
  const dc = noCartao && f.pago && f.faturaPaga && f.faturaPaga[0] === chavePago(f) ? f.faturaPaga[1] : dataCaixa({ data: f.data, conta: f.conta, cartao: noCartao, grupo: f.grupo, parcela: f.parcela });
  if (!f.pagoMexido) f.pago = !f.id && !rec && f.aporte ? false : dc <= hj;
  const r = f.recorrencia ? S.d.recorrencias.find(x => x.id === f.recorrencia) : null;
  const err = k => classes({ erro: f.erros[k] });
  const msg = k => f.erros[k] ? html`<div class="msg-erro">${f.erros[k]}</div>` : '';
  const apo = !rec && !!f.aporte;
  const titulo = f.ajuste ? 'Ajuste de saldo' : f.confirmando ? 'Confirmar recebimento' : f.id ? (rec ? 'Recebimento' : apo ? 'Aporte' : 'Despesa') : (rec ? 'Novo recebimento' : apo ? 'Novo aporte' : 'Nova despesa');
  // Em toda janela, o nome (aqui, a Descrição) antes do Trazer e do resto
  const sugest = [...new Set(S.d.lancamentos.filter(l => l.tipo === f.tipo && !l.ajuste).map(l => l.descricao))].slice(-60);
  let c = juntar(html`<div class="campo"><label for="lf-desc">Descrição</label><textarea id="lf-desc" class="inp grow" rows="1" data-lf="descricao" placeholder="${rec ? 'Ex.: Salário, Pix do João' : apo ? 'Ex.: Aporte nos investimentos, Tesouro do mês' : 'Ex.: Mercado, Aluguel, iFood'}" data-sug="dl-desc" autocomplete="off" .value=${valorVivo(f.descricao)}></textarea>
    <datalist id="dl-desc">${sugest.map(n => html`<option value="${n}">`)}</datalist></div>`);
  // Também no Novo aporte (a leitura do caixa já entende «apliquei 500 no CDB»: a saída como aporte e o investimento)
  c = juntar(c, (!f.id && !f.ajuste) ? tilesIA('caixa') : '');
  if (!f.id) {
    // Toda escolha num campo com título
    c = juntar(c, html`<div class="campo"><div class="lbl">Tipo</div><div class="seg tipo-seg" style="margin:0"><button class="${!rec && !apo ? 'on sai-on' : ''}" data-a="lf-tipo" data-v="despesa">${ic('minus', 'ic-s')}Despesa</button>
      <button class="${rec ? 'on ent-on' : ''}" data-a="lf-tipo" data-v="receita">${ic('plus', 'ic-s')}Recebimento</button>
      <button class="${apo ? 'on apo-on' : ''}" data-a="lf-tipo" data-v="aporte">${ic('wallet', 'ic-s')}Aporte</button></div></div>`);
    c = juntar(c, apo ? html`<div class="aviso-fixo">${ic('wallet', 'ic-s')}<span>${repeteFixo(f) ? 'Entra no aporte por mês da projeção.' : 'Para entrar na projeção, escolha Todo mês.'}</span></div>` : '');
  }
  const nomesR = r && nomesFixo(mesesFixo(r));
  if (r && r.aporte) c = juntar(c, html`<div class="aviso-fixo">${ic('wallet', 'ic-s')}<span>Aporte nos seus investimentos, ${quandoFixo(r)}${fdsTxt(r)}. Valor padrão ${brl(r.valor)}; ele soma o aporte por mês da projeção na aba Invest.</span></div>`);
  else if (r && r.vinculo && !rec) c = juntar(c, html`<div class="aviso-fixo">${ic('repeat', 'ic-s')}<span>Gasto fixo, descontado de ${recPorId().get(r.vinculo)?.descricao || 'um recebimento'} ${cadaTxt(mesesFixo(r))}. Valor padrão ${brl(r.valor)}.</span></div>`);
  else c = juntar(c, r ? html`<div class="aviso-fixo">${ic('repeat', 'ic-s')}<span>${rec ? 'Recebimento' : 'Gasto'} fixo, ${quandoFixo(r)}${fdsTxt(r)}. ${!rec && r.id === S.luzFixo ? 'O valor vem do consumo de energia.' : rec && horasCfg().ligado && r.id === horasCfg().fixo ? 'O valor vem das horas que você lança.' : `Valor padrão ${brl(r.valor)}.`} ${f.virtual ? `Falta confirmar ${nomesR[3]}.` : ''}</span></div>` : '');
  c = juntar(c, f.parcela ? html`<div class="aviso-fixo">${ic('calendar', 'ic-s')}<span>Parcela ${f.parcela}</span></div>` : '');
  const outras = partesDaCompra(S.d, f).filter(l => l.id !== f.id);
  c = juntar(c, (f.compra && outras.length) ? html`<div class="aviso-fixo">${ic('receipt', 'ic-s')}<span>P${textoParte(f).slice(1)}, com ${juntarE(outras.map(l => `${catDe(l.categoria)?.nome || 'Sem categoria'} (${brl(+l.valor || 0)})`))}. O dia, a conta e o pagamento mudam nas ${outras.length + 1} partes.</span></div>` : '');
  const comPartes = false;
  const brutoTxt = rec && (f.descontos.length || f.descAberto) ? 'bruto' : '';
  const rotValor = f.repete === 'parcelado' ? 'Valor total' : comPartes ? 'Bruto (soma dos créditos)'
    : ['Valor', brutoTxt, r ? nomesR[0] : ''].filter(Boolean).join(' ');
  c = juntar(c, comPartes
    ? html`<div class="campo"><div class="lbl">${rotValor}</div><div class="pref grande lido"><span>R$</span><b id="lf-bruto" .textContent=${live(NF2.format(somaPartes(f.partes)))}></b></div>${msg('valor')}</div>`
    : luzTravada(f)
      ? html`<div class="campo lf-luz"><label for="lf-valor">${rotValor}</label><div class="pref grande travado"><span>R$</span><input id="lf-valor" readonly aria-readonly="true" inputmode="none" .value=${valorVivo(f.valor ? NF2.format(f.valor) : '')} placeholder="0,00">${ic('lock', 'ic-s')}</div>
        <div class="ajuda com-ic">${ic('zap', 'ic-s')}<span>${(f.competencia || '') > ymHoje() ? 'Estimativa pelo consumo deste mês. O valor entra sozinho quando o mês começar.' : 'Vem do consumo de energia e muda sozinho.'} Para pôr o valor da conta, marque como pago.</span></div></div>`
    : horaTravada(f)
      ? html`<div class="campo lf-luz lf-hora"><label for="lf-valor">${rotValor}</label><div class="pref grande travado"><span>R$</span><input id="lf-valor" readonly aria-readonly="true" inputmode="none" .value=${valorVivo(f.valor ? NF2.format(f.valor) : '')} placeholder="0,00">${ic('lock', 'ic-s')}</div>
        <div class="ajuda com-ic">${ic('clock', 'ic-s')}<span>${ajudaHora(f)}</span></div></div>`
      : html`<div class="campo"><label for="lf-valor">${rotValor}</label><div class="pref grande" ${err('valor')}><span>R$</span><input id="lf-valor" data-lf="valor" aria-required="true" inputmode="numeric" .value=${valorVivo(f.valor ? NF2.format(f.valor) : '')} placeholder="0,00"></div>${msg('valor')}</div>`);
  if (!f.ajuste && !apo) {
    let dentro = html`<div class="lbl">Categoria</div><div class="chips" style="margin:0">${cats.map(k =>
      html`<button class="chip${f.categoria === k.id ? ' on' : ''}" data-a="lf-set" data-k="categoria" data-v="${k.id}" style="--c:${corOk(k.cor) || '#B5B9C2'}"><span class="bol"></span>${k.nome}</button>`)}</div>`;
    // Sem o + Categoria; a categoria nova é criada em Mais › Categorias
    c = juntar(c, html`<div class="campo">${dentro}</div>`);
  }
  // Os Descontos na fonte só valem no Salário, então vêm logo depois da Categoria
  c = juntar(c, secaoDescontos(f));
  c = juntar(c, campoData('lf-data', f.gratisOn && podeGratis(f) ? 'O teste acaba em' : noCartao ? (rec ? 'Data do estorno' : 'Data da compra') : 'Data', f.data, { 'data-lf': 'data' }, { tipo: 'livre' }), msg('data'), r && !f.ajuste ? campoFds(f, r) : '', html`
    <div class="campo"><div class="lbl">Situação</div>${vinc ? html`<p class="vinc-st">${ic('repeat', 'ic-s')}Baixa com ${vinc.descricao}</p>` : html`<div class="seg mini" style="margin:0">
      <button class="${f.pago ? 'on' : ''}" data-a="lf-pago" data-v="1">${ic('check', 'ic-s')}${rec ? (noCartao ? 'Descontado' : 'Recebido') : apo ? 'Aplicado' : 'Pago'}</button>
      <button class="${!f.pago ? 'on' : ''}" data-a="lf-pago" data-v="">${ic('clock', 'ic-s')}${rec ? (noCartao ? 'A descontar' : 'A receber') : apo ? 'A aplicar' : 'A pagar'}</button></div>`}${ajudaDesfazAporte(f)}</div>`);
  c = juntar(c, (apo && f.pago && !f.pagoOrig) ? campoInvestimentoAporte(f) : '');
  const recsFixos = rec || apo || f.ajuste ? [] : recebimentosFixos();
  if (recsFixos.length || vinc) {
    c = juntar(c, html`<div class="campo"><label for="lf-vinc">Descontado de</label><select id="lf-vinc" class="inp" data-lfv="1">
      <option value="">Nenhum recebimento</option>${recsFixos.map(x => html`<option value="${x.id}" .selected=${live(f.vinculo === x.id)}>${x.descricao} (dia ${x.dia})</option>`)}</select>
      ${vinc ? html`<div class="ajuda">Fica pago junto com ${vinc.descricao}.</div>` : ''}</div>`);
  }
  if (!vinc) {
  c = juntar(c, html`<div class="campo"><div class="lbl">${rec ? 'Onde entrou' : apo ? 'De onde sai' : 'Como pagou'}</div><div class="chips" style="margin:0">
    <button class="chip${!f.conta ? ' on' : ''}" data-a="lf-conta" data-v="">${ic('x', 'ic-s')}Sem conta</button>
    ${contas().map(k => html`<button class="chip${f.conta === k.id ? ' on' : ''}" data-a="lf-conta" data-v="${k.id}" style="--c:${corOk(k.cor) || '#B5B9C2'}"><span class="bol"></span>${nomeConta(k)}</button>`)}</div></div>`);
  // O débito ou o cartão num campo à parte, com o título. No recebimento, o mesmo campo diz se entrou na conta ou se é o estorno de uma
  // compra no cartão
  if (!apo && conta?.cartao && !(rec && (f.ajuste || r))) {
    let dentro2 = juntar(html`<div class="lbl">${rec ? 'Na conta ou na fatura' : 'Com qual cartão'}</div><div class="seg mini" style="margin:0"><button class="${!f.cartao ? 'on' : ''}" data-a="lf-cartao" data-v="">${ic('wallet', 'ic-s')}${rec ? 'Entrou na conta' : semCartao(conta)}</button>
      <button class="${f.cartao ? 'on' : ''}" data-a="lf-cartao" data-v="1">${ic('card', 'ic-s')}${rec ? 'Estorno na fatura' : 'Cartão de crédito'}</button></div>`);
    dentro2 = juntar(dentro2, noCartao ? html`<div class="ajuda">${rec ? 'Desconta da' : 'Entra na'} fatura que vence em <b>${fData(pData(dc))}</b> (fecha dia ${conta.fechamento}, vence dia ${conta.vencimento}).</div>` : '');
    c = juntar(c, html`<div class="campo lf-cartao-campo">${dentro2}</div>`);
  }
  }
  if (!f.id) {
    const outro = f.repete === 'meses', nCada = cadaForm(f);
    let dentro3 = juntar(html`<div class="lbl">Repetir</div><div class="seg mini" style="margin:0">
      <button class="${f.repete === 'nao' ? 'on' : ''}" data-a="lf-set" data-k="repete" data-v="nao">${ic('calendar')}Uma vez</button>
      <button class="${f.repete === 'mensal' ? 'on' : ''}" data-a="lf-set" data-k="repete" data-v="mensal">${ic('repeat')}Todo mês</button>
      <button class="${f.repete === 'anual' ? 'on' : ''}" data-a="lf-set" data-k="repete" data-v="anual">${ic('repeat')}Todo ano</button>
      <button class="${f.repete === 'parcelado' ? 'on' : ''}" data-a="lf-set" data-k="repete" data-v="parcelado">${ic('card')}Parcelado</button>
      ${btOutro(outro, { 'data-a': 'lf-set', 'data-k': 'repete', 'data-v': 'meses' }, nCada && maiuscula(cadaTxt(nCada)))}</div>`);
    dentro3 = juntar(dentro3, (f.repete === 'mensal') ? html`<div class="ajuda">Todo dia ${+f.data.slice(8, 10)}, a partir de ${MESES_LONGOS[+f.data.slice(5, 7) - 1]}.</div>` : '');
    dentro3 = juntar(dentro3, (f.repete === 'anual') ? html`<div class="ajuda">Todo ano em ${+f.data.slice(8, 10)} de ${MESES_LONGOS[+f.data.slice(5, 7) - 1]}.</div>` : '');
    dentro3 = juntar(dentro3, outro ? outroForm(f, 'lf', 'lf-set', ['meses', 'anos'], { erro: f.erros.cada, ajuda: nCada && pData(f.data) ? `Depois desta, em ${diaExtenso(somaMeses(f.data, nCada))}.` : '' }) : '');
    if (f.repete === 'parcelado') {
      const n = +f.vezes || 0;
      dentro3 = juntar(dentro3, html`<div class="duo duo-vezes"><div class="pref" ${err('vezes')}><input data-lf="vezes" inputmode="numeric" .value=${valorVivo(f.vezes || '')} placeholder="10"><span>vezes</span></div>
        <div class="ajuda" style="margin:0;align-self:center">${n >= 2 && f.valor ? html`${n}x de <b>${brl(parcelaDe(f.valor, n))}</b>` : ''}</div></div>${msg('vezes')}
        ${rec || apo ? '' : html`<button class="btn out larga lf-avista" data-a="lf-avista">${ic('percent')}À vista ou parcelado?</button>`}`);
    }
    c = juntar(c, html`<div class="campo">${dentro3}</div>`);
    c = juntar(c, repeteFixo(f) ? campoFds(f, null) : '');
  }
  c = juntar(c, (!rec && !apo && !f.ajuste && !vinc && !noCartao && (!f.id || !f.pago)) ? campoCodigo(f) : '');
  c = juntar(c, html`<div class="campo">${botaoObs(f, 'lf-obs')}
    ${f.obsAberta ? html`<textarea class="inp obs-txt" data-lf="obs" rows="3" placeholder="Algo para lembrar" .value=${valorVivo(f.obs)}></textarea>` : ''}</div>`);
  c = juntar(c, (!rec && !apo && !f.ajuste) ? opcoesLanc(f) : '');
  // um gasto fixo, como uma assinatura, também dá benefícios. O Identificar só no fixo da categoria Assinaturas; o Ver os benefícios, também noutro
  // fixo que já tem algum
  if (r && !rec && !r.aporte && iaOn()) {
    const bens = botaoBen('fixo:' + r.id, ehAssinatura(f.categoria));
    c = juntar(c, bens ? html`<div class="campo">${bens}</div>` : '');
  }
  const lix = f.id ? lixeiraPe('lf-excluir') : '';
  let pe;
  // O novo e o duplicado com o Adicionar; O Adicionar e lançar outro só no novo (no duplicado, não)
  if (!f.id) pe = html`${f.duplicando ? '' : botaoOutro('lf-salvar', 'Adicionar e lançar outro')}<button class="btn pri" data-a="lf-salvar">${ic('plus')}Adicionar</button>`;
  else if (f.recorrencia) pe = html`${lix}<button class="btn" data-a="lf-salvar" data-v="este">${ic('calendar-days')}${(nomesR || nomesFixo(1))[1]}</button><button class="btn pri" data-a="lf-salvar" data-v="todos">${ic('calendar')}${(nomesR || nomesFixo(1))[2]}</button>`;
  else pe = html`${lix}<button class="btn" data-a="lf-duplicar">${ic('copy', 'ic-s')}Duplicar</button><button class="btn pri" data-a="lf-salvar">${ic('check')}Salvar</button>`;
  return { titulo, corpo: c, pe };
}

// A parcela em centavos inteiros (64,35 × 100 dá 6434,999…, e 3x saía 21,44, 21,44 e 21,47); a sobra fica na última
export const parcelaDe = (v, n) => Math.floor(Math.round((+v || 0) * 100) / n) / 100;
export function salvarLanc(alcance, eOutro) {
  const f = LF, travada = luzTravada(f) || horaTravada(f);
  f.erros = {};
  if (!(f.valor > 0) && !travada) f.erros.valor = 'Coloque o valor.';  // travado, o valor vem do consumo (zero no começo do mês)
  if (!f.id && f.repete === 'parcelado' && !(+f.vezes >= 2 && +f.vezes <= 120)) f.erros.vezes = 'De 2 a 120 vezes.';
  if (!f.id && f.repete === 'meses' && !cadaForm(f)) f.erros.cada = true;
  if (!pData(f.data)) f.erros.valor = f.erros.valor || 'Data inválida.';
  const aplicando = f.tipo !== 'receita' && !!f.aporte && !!f.pago && !f.pagoOrig;
  f.erroInv = aplicando && invsDoAporte().length && !invsDoAporte().some(i => i.id === f.investimento) ? 'Escolha em qual investimento o aporte foi aplicado.' : '';
  if (f.erroInv) f.erros.investimento = f.erroInv;
  const comCodigo = f.tipo !== 'receita' && !f.aporte && !f.ajuste && !f.vinculo && !(f.cartao && contaDe(f.conta)?.cartao) && !!f.codigo;
  if (comCodigo && !f.pago && lerCodigo(f.codigo).erro) f.erros.codigo = true;
  if (f.irOn && f.tipo !== 'receita' && !f.aporte && tipoIR(f.categoria, f.catsNovas) && (f.irDoc || '').trim() && !lerDoc(f.irDoc)) f.erros.irDoc = 'Esse número não confere. O CPF tem 11 números; o CNPJ, 14 letras e números.';
  errosRacha(f);
  errosReemb(f);
  const teste = !!f.gratisOn && podeGratis(f);
  if (teste && (f.gratisLink || '').trim() && !linkGratis(f.gratisLink)) f.erros.gratisLink = 'Use o endereço da página, começando com https://';
  if (teste && !f.id && f.data < iso(hoje())) f.erros.data = 'Escolha um dia de hoje em diante.';
  if (Object.keys(f.erros).length) { pintarFolha(); return; }
  const rx = rachaDoForm(f), mexeRx = dividirOn() && !!(rx || f.id && rachaDe(acharLanc(f.id) || {}));
  const rb = reembDoForm(f), mexeRb = reembOn() && !!(rb || f.id && reembolsoDe(acharLanc(f.id) || {}));
  const rec = f.tipo === 'receita', ir = irDoForm(f), mexeIR = !!(ir || f.id && irDe(acharLanc(f.id) || {}));
  const cats = [...S.d.categorias, ...f.catsNovas];
  const apo = !rec && !!f.aporte, noCartao = !apo && !!f.cartao && !!contaDe(f.conta)?.cartao;
  const base = {
    tipo: f.tipo, descricao: f.descricao.trim() || (apo ? 'Aporte nos investimentos' : rec && noCartao ? 'Estorno' : cats.find(c => c.id === f.categoria)?.nome || (rec ? 'Recebimento' : 'Despesa')),
    valor: round2(f.valor), categoria: f.ajuste ? '' : apo ? 'c-investimentos' : f.categoria, conta: f.conta || '',
    cartao: noCartao, data: f.data, pago: !!f.pago, obs: (f.obs || '').trim(),
  };
  if (apo) base.aporte = true;
  if (comCodigo && !lerCodigo(f.codigo).erro) base.codigo = f.codigo;
  const invAp = aplicando ? S.d.investimentos.find(i => i.id === f.investimento) : null;
  if (apo && invAp) base.investimento = invAp.id;
  if (rec && f.repete !== 'parcelado') {
    const ld = limparDescontos(f);
    if (ld.partes.length) { base.partes = ld.partes; base.valor = somaPartes(ld.partes); }
    if (ld.descontos.length) base.descontos = ld.descontos;
  }
  if (!rec && !apo && f.vinculo && recPorId().get(f.vinculo)) {
    const rr = recPorId().get(f.vinculo);
    Object.assign(base, { vinculo: f.vinculo, conta: rr.conta || base.conta, cartao: false, pago: !!recMat().get(f.vinculo + '|' + ymDe(f.data))?.pago });
  }
  const semDesc = o => { if (!base.partes) delete o.partes; if (!base.descontos) delete o.descontos; if (!base.vinculo) delete o.vinculo; if (!base.codigo) delete o.codigo; return o; };
  let recFinal = null, ridRec = rec ? f.recorrencia : null;
  const catsNovas = f.catsNovas.filter(c => c.id === f.categoria);
  const novo = !f.id;
  persistir(d => {
    let salto = 0;
    d.categorias.push(...catsNovas);
    if (apo && !d.categorias.some(c => c.id === 'c-investimentos')) d.categorias.push(clone(CATEGORIAS_PADRAO.find(c => c.id === 'c-investimentos')));
    const inv = invAp && d.investimentos.find(i => i.id === invAp.id);
    if (invAp) {
      if (!novo) conferirAporte(d, f);
      if (!inv) recusar(INV_SUMIU);
    }
    // o que entra no investimento agora: a parcela paga (a primeira) ou o valor todo
    const aplicar = x => { if (inv && x && x.pago) somarAporte(d, x, 0, inv); };
    if (novo) {
      if (repeteFixo(f)) {
        const r = { id: 'r-' + uid(), tipo: base.tipo, descricao: base.descricao, valor: base.valor, categoria: base.categoria, conta: base.conta,
          cartao: base.cartao, obs: base.obs, dia: +f.data.slice(8, 10), inicio: ymDe(f.data), fim: null };
        Object.assign(r, repeticao(mesesForm(f)));
        if (FDS.includes(f.fds)) r.fds = f.fds;
        if (base.partes) r.partes = clone(base.partes);
        if (base.descontos) r.descontos = clone(base.descontos);
        if (base.vinculo) r.vinculo = base.vinculo;
        if (apo) r.aporte = true;
        if (invAp || apo && f.anoInv) r.investimento = invAp ? invAp.id : f.anoInv;  // O Guardar todo mês das Contas do ano já diz onde
        if (ir) r.ir = { quem: ir.quem, doc: ir.doc };
        if (rx) r.racha = Object.assign({}, rx, { desde: ymDe(f.data) });
        if (rb) r.reembolso = limparReembolso(Object.assign({}, rb, { desde: ymDe(f.data) }), true);
        if (teste) r.gratis = { link: linkGratis(f.gratisLink) };
        d.recorrencias.push(r);
        const mat = Object.assign({}, base, { recorrencia: r.id, competencia: ymDe(f.data) });
        if (base.pago || base.codigo || ir && ir.volta) { d.lancamentos.push(recFinal = materializar(mat)); if (ir) guardarIR(d, recFinal, ir, r); } else recFinal = mat;
        aplicar(recFinal);
        if (rec) ridRec = r.id;
      } else if (f.repete === 'parcelado') {
        const n = +f.vezes, cada = parcelaDe(base.valor, n), g = 'g-' + uid();
        for (let k = 0; k < n; k++) {
          d.lancamentos.push(Object.assign({}, base, { id: uid(), valor: k === n - 1 ? round2(base.valor - cada * (n - 1)) : cada,
            data: somaMeses(f.data, k), parcela: `${k + 1}/${n}`, grupo: g, pago: k === 0 ? base.pago : false }));
          if (k) delete d.lancamentos.at(-1).codigo;  // cada parcela tem o seu boleto
        }
        if (ir) guardarIR(d, d.lancamentos.at(-n), ir);
        if (rx) for (let k = 0, v = Math.floor(round2(rx.valor || 0) * 100 / n) / 100; k < n; k++) {  // o valor é o da compra toda: um pedaço em cada parcela
          d.lancamentos.at(k - n).racha = Object.assign({}, rx, rx.valor ? { valor: k === n - 1 ? round2(rx.valor - v * (n - 1)) : v } : {});
        }
        if (rb) guardarReemb(d, d.lancamentos.at(-n), rb);
        aplicar(d.lancamentos.at(-n));
      } else {
        d.lancamentos.push(Object.assign({ id: uid() }, base, ir ? { ir } : {}, rx ? { racha: rx } : {}, rb ? { reembolso: rb } : {}));
        aplicar(d.lancamentos.at(-1));
        // recebimento de uma vez só (recibo lido): o plano de saúde e os outros descontos conferidos no líquido viram
        // despesas no mesmo dia e na mesma conta, para o caixa bater com o recibo
        if (rec) for (const n of (f.ligadosNovos || []).filter(x => x.sel && x.valor > 0)) {
          d.lancamentos.push({ id: uid(), tipo: 'despesa', descricao: n.descricao, valor: round2(n.valor), categoria: n.categoria || '', conta: base.conta || '', cartao: false,
            data: base.data, pago: !!base.pago, obs: '' });
        }
      }
      if (rec && ridRec && recFinal) { criarLigados(d, f, ridRec, recFinal); baixaVinculados(d, recFinal); }
      return;
    }
    if (f.recorrencia && alcance === 'todos') {
      const r = d.recorrencias.find(x => x.id === f.recorrencia), antes = r ? clone(r) : null, ymc = f.competencia || ymDe(f.data);
      // um fixo do dia 31 aparece no dia 30 num mês de 30 dias (e o do sábado, na segunda): se a data não mudou, o dia do
      // fixo continua o mesmo
      const igual = r && dataFixo(r, ymc) === f.data, dia = igual ? r.dia : +f.data.slice(8, 10);
      const mudouData = r && f.data !== (f.virtual ? dataFixo(r, ymc) : d.lancamentos.find(y => y.id === f.id)?.data);
      if (mudouData && mesesFixo(r) > 1) salto = difYm(ymc, ymDe(f.data));
      if (r) semDesc(Object.assign(r, { descricao: base.descricao, valor: travada ? r.valor : base.valor, categoria: base.categoria, conta: base.conta, cartao: base.cartao, obs: base.obs, dia },
        base.partes ? { partes: clone(base.partes) } : {}, base.descontos ? { descontos: clone(base.descontos) } : {}, base.vinculo ? { vinculo: base.vinculo } : {}));
      if (r && mexeIR) { if (ir) r.ir = { quem: ir.quem, doc: ir.doc }; else delete r.ir; }
      if (r && mexeRx) { if (rx) { const { ok, ...x } = rx, de = r.racha?.desde; r.racha = Object.assign(x, { desde: de && de < ymc ? de : ymc }); } else delete r.racha; }
      if (r && mexeRb) { const de = r.reembolso?.desde; if (rb) r.reembolso = limparReembolso(Object.assign({}, rb, { desde: de && de < ymc ? de : ymc }), true); else delete r.reembolso; }
      if (r) {
        if (FDS.includes(f.fds)) r.fds = f.fds; else delete r.fds;
        // Mudou o dia ou o fim de semana: este mês (se a data era a do fixo) e os já lançados e não pagos seguem
        if (salto) andarFixo(d, antes, r, ymc, salto);
        else if (antes.dia !== r.dia || (antes.fds || '') !== (r.fds || '')) {
          if (igual) base.data = dataFixo(r, ymc);
          realinharFixo(d, antes, r, ymc);
        }
      }
    }
    const mat = Object.assign({}, base, { recorrencia: f.recorrencia, competencia: salto ? addYm(f.competencia, salto) : f.competencia });
    const fixoIR = d.recorrencias.find(y => y.id === f.recorrencia);
    if (fixoIR && teste) fixoIR.gratis = { link: linkGratis(f.gratisLink) }; else if (fixoIR) delete fixoIR.gratis;  // é do fixo, também no Salvar só este mês
    if (f.virtual) {
      if (alcance === 'este' || base.pago || base.codigo || ir && ir.volta) { d.lancamentos.push(recFinal = materializar(mat)); if (mexeIR) guardarIR(d, recFinal, ir, fixoIR); if (mexeRx) guardarRacha(d, recFinal, rx, fixoIR); if (mexeRb) guardarReemb(d, recFinal, rb, fixoIR); } else recFinal = mat;
    } else {
      const x = d.lancamentos.find(y => y.id === f.id), tinha = x && apo ? aplicadoDe(x) : 0;
      if (x) semDesc(Object.assign(x, base));
      if (x && mexeIR) guardarIR(d, x, ir, fixoIR);
      if (x && mexeRx) guardarRacha(d, x, rx, fixoIR);
      if (x && mexeRb) guardarReemb(d, x, rb, fixoIR);
      if (tinha && !x.pago) somarAporte(d, x, tinha, d.investimentos.find(i => i.id === x.investimento));  // voltou para a aplicar
      if (x) igualarCompra(d, x);
      recFinal = x;
    }
    aplicar(recFinal);
    if (rec && ridRec && recFinal) { criarLigados(d, f, ridRec, recFinal); baixaVinculados(d, recFinal); }
  }, novo ? (repeteFixo(f) ? (apo ? `Aporte cadastrado: ${cadaTxt(mesesForm(f))}, também na projeção` : teste ? `Teste grátis cadastrado: acaba em ${diaExtenso(f.data)}` : `Fixo cadastrado: aparece ${cadaTxt(mesesForm(f))}`) : f.repete === 'parcelado' ? `${f.vezes} parcelas lançadas` : 'Lançado') : 'Salvo').then(ok => {
    if (!ok) return;
    const moreNotices = !!f.bankNotice && noticeBecameEntry(f.bankNotice, f.descricao.trim(), noCartao);
    if (eOutro) {
      setLF(Object.assign({}, LF, { id: null, bankNotice: '', valor: 0, descricao: '', obs: '', obsAberta: false, codigo: '', codAberto: undefined, gratisOn: false, gratisLink: '', irOn: false, irQuem: '', irDoc: '', irVolta: 0, irOutra: false, rxOn: false, rxCom: '', rxPagou: '', rxQuanto: '', rxValor: 0, rxOk: '', rxComOutra: false, rxPagouOutra: false, rbOn: false, rbA: '', rbNome: '', rbNomeOutra: false, rbQuanto: '', rbEspera: 0, rbPrazo: '', rbPedido: '', rbFim: null, dataMexida: false, repete: 'nao', erros: {}, pagoMexido: false, catsNovas: [], partes: [], descontos: [], descAberto: false, recibo: null, ligadosNovos: [], recorrencia: null, virtual: false }));
      depoisDoOutro('#lf-desc');
      if (f.bankNotice) restartChanges();
    } else fecharFolha(false, moreNotices);
  });
}

export function excluirLanc() {
  const f = LF;
  const removerReal = (d, id) => { d.lancamentos = d.lancamentos.filter(x => x.id !== id); };
  if (f.recorrencia) {
    // apagar um fixo: só esta vez, parar daqui para frente (fica o que já foi) ou apagar o fixo inteiro com o que ele lançou
    const ym = f.competencia, rid = f.recorrencia;
    const passo = mesesFixo(S.d.recorrencias.find(x => x.id === rid) || {}), anual = passo === 12;
    const lancados = S.d.lancamentos.filter(x => x.recorrencia === rid && !x.pulado).length;
    const mes = passo > 1 ? nomeMes(ym) : MESES_LONGOS[+ym.slice(5) - 1];
    escolher({
      titulo: 'Apagar fixo', texto: html`<b>${f.descricao}</b> é ${f.tipo === 'receita' ? 'um recebimento' : 'um gasto'} fixo, ${cadaTxt(passo)}. O que você quer apagar?`,
      opcoes: [
        { rotulo: anual ? `Só o de ${ym.slice(0, 4)}` : `Só o de ${mes}`, acao: () => persistir(d => {
          if (f.virtual) d.lancamentos.push(materializar(Object.assign({}, f, { recorrencia: rid, competencia: ym }), { pulado: true }));
          else { const x = d.lancamentos.find(y => y.id === f.id); if (x) x.pulado = true; }
        }, anual ? 'Apagado deste ano' : 'Apagado deste mês', true) },
        { rotulo: `Parar a partir de ${mes}`, acao: () => persistir(d => {
          const r = d.recorrencias.find(x => x.id === rid);
          if (r) { if (ym <= r.inicio) d.recorrencias = d.recorrencias.filter(x => x.id !== r.id); else r.fim = addYm(ym, -1); }
          d.lancamentos = d.lancamentos.filter(x => !(x.recorrencia === rid && x.competencia >= ym && !x.pago));
        }, 'Fixo encerrado: o que já foi lançado continua', true) },
        { rotulo: lancados ? `Apagar o fixo e o que ele já lançou (${lancados})` : 'Apagar o fixo', perigo: true, acao: () => persistir(d => {
          d.recorrencias = d.recorrencias.filter(x => x.id !== rid);
          d.lancamentos = d.lancamentos.filter(x => x.recorrencia !== rid);
          // despesas descontadas deste recebimento ficam por conta própria
          for (const x of [...d.recorrencias, ...d.lancamentos]) if (x.vinculo === rid) delete x.vinculo;
        }, 'Fixo apagado', true) },
      ],
    });
  } else if (f.grupo || partesDaCompra(S.d, f).length > 1) {
    const partes = partesDaCompra(S.d, f).length > 1, todas = partes ? S.d.lancamentos.filter(x => x.compra === f.compra) : [];
    const inteira = partes ? [{ rotulo: `A compra inteira, ${brl(somaValor(todas))}`, perigo: true, acao: () => persistir(d => { d.lancamentos = d.lancamentos.filter(x => x.compra !== f.compra); }, 'Compra apagada', true) }] : [];
    if (!f.grupo) escolher({
      titulo: 'Apagar lançamento', texto: html`<b>${f.descricao}</b>, ${textoParte(f)}.`,
      opcoes: [{ rotulo: `Só ${emTexto(catDe(f.categoria)?.nome || 'esta parte')}, ${brl(f.valor)}`, acao: () => persistir(d => removerReal(d, f.id), 'Lançamento apagado', true) }, ...inteira],
    });
    else escolher({
      titulo: 'Apagar parcela', texto: html`<b>${f.descricao}</b>, parcela ${f.parcela || ''}.`,
      opcoes: [
        { rotulo: 'Só esta parcela', acao: () => persistir(d => removerReal(d, f.id), 'Parcela apagada', true) },
        { rotulo: 'Esta e as próximas', perigo: true, acao: () => persistir(d => { d.lancamentos = d.lancamentos.filter(x => !(x.grupo === f.grupo && x.data >= f.data)); }, 'Parcelas apagadas', true) },
        ...inteira,
      ],
    });
  } else {
    confirmar({ titulo: 'Apagar lançamento?', texto: html`<b>${f.descricao}</b>, ${brl(f.valor)}. Uma cópia fica em Versões anteriores.`, botao: 'Apagar', perigo: true,
      acao: () => persistir(d => removerReal(d, f.id), 'Lançamento apagado', true) });
  }
}
