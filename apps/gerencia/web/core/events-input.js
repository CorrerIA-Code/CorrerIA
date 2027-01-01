/* Escrever, escolher, arrastar com o dedo e as teclas. */
import { failedMsg } from "../api/server.js";
import { closeCamera } from "../components/camera.js";
import { dcFocus, dcRender } from "../components/date-field.js";
import { goFetch } from "../components/nav.js";
import { byCode } from "../components/payment-code.js";
import { noAccent } from "../components/photos.js";
import { moreSection } from "../components/search.js";
import { TOP_SHEET, LEAVE, confirm, closeSheet, storeSheet, renderSheet, leaveQuestion } from "../components/sheet.js";
import { adjustTexts, drawCharts } from "../components/tabs-and-folds.js";
import { AIS, loadVoice } from "../components/voice.js";
import { OTHER_UNTIL, learnedCategory, daysTxt, capitalize, otherNumber } from "../helpers/cash-math.js";
import { NF0, NF2, brl, today, iso, moneyNum, parseNum, pct } from "../helpers/format.js";
import { dateDecides } from "../helpers/investment-tax.js";
import { rateParts, kindOf, todayValue } from "../helpers/investments-math.js";
import { isWholeEmail, providerOf } from "../helpers/mail-providers.js";
import { FB, typedBankName, limitText, goalText } from "../screens/bank-form.js";
import { FBEN, withWarranty, sourceForm } from "../screens/benefit-form.js";
import { BLER } from "../screens/benefits-reader.js";
import { FREM, chooseNoticeSensor, addingEmail } from "../screens/bill-emails.js";
import { FCOF, PIX } from "../screens/cash-flow.js";
import { CH, adjustChatHeight, speakButton2, chatMainAction, sendChat, newQuestion } from "../screens/chat.js";
import { energyAction, setEnT } from "../screens/energy.js";
import { fundTyped } from "../screens/fund-quotas.js";
import { LF, typeEach, writtenDoc, readDoc, round2 } from "../screens/entry-form-parts.js";
import { FMETA, goalSource, goalProgText } from "../screens/goals.js";
import { loadAssets } from "../screens/house-goods.js";
import { refreshLiveDiscounts } from "../screens/income-deductions.js";
import { quantityMoved, quantityTyped } from "../screens/investment-quantity.js";
import { AP, F, TR, helpsForm, applyHelp, applyLabel, partsTotal, transferLabel, transferHelp } from "../screens/investment-form.js";
import { numOp } from "../screens/opportunities.js";
import { AJ, FC, PF, PG, ajText, statementDiffHTML, statementByKey } from "../screens/pay.js";
import { AV, FFIN, FIN, purchaseResponse, finResponse } from "../screens/purchase-simulator.js";
import { FS } from "../screens/quotes-and-passwords.js";
import { RB } from "../screens/refunds.js";
import { drawReport, relTab } from "../screens/report.js";
import { HF, previewHours, saveTimeField, followSchedule } from "../screens/salary-hours.js";
import { OF, echoDA } from "../screens/saving-tips.js";
import { COUNT_DAYS_UNTIL, beforeTxt, tipsFreq } from "../screens/settings.js";
import { CAM } from "../shared/camera.js";
import { draw, html } from "../shared/lit.js";
import { dragScreens } from "../shared/swipe.js";
import { toast } from "../shared/toast.js";
import { numberTyped } from "../components/number-choice.js";
import { $, DEMO, onCellphone } from "./constants.js";
import { goTo, render } from "./render.js";
import { api, freshState, persist } from "./save.js";
import { S, normalize } from "./state.js";

// o valor em reais que se digita: só os números, os dois últimos são os centavos; escreve no campo com a vírgula e devolve o número
function typeValue(el) {
  const dig = el.value.replace(/\D/g, '').slice(0, 13), v = dig ? parseInt(dig, 10) / 100 : 0;
  el.value = dig ? NF2.format(v) : '';
  return v;
}
document.addEventListener('input', ev => {
  const el = ev.target;
  // Um número inteiro grande (as milhas) com o ponto de milhar enquanto digita, como o dinheiro
  if (el.dataset.milhar != null) { const dig = el.value.replace(/\D/g, '').slice(0, 10); el.value = dig ? NF0.format(+dig) : ''; }
  if (el.id === 'en-preco' || el.id === 'en-extra' || el.id === 'en-onde') { (S.enRasc = S.enRasc || {})[el.id.slice(3)] = el.value; return; }
  if (el.dataset.mail) {
    const asked = ({ email, servidor: server }) => [providerOf(email), isWholeEmail(email), !!server], before = asked(S.mailRasc || {});
    S.mailRasc = { ...S.mailRasc, [el.dataset.mail]: el.value };
    if (asked(S.mailRasc).some((x, k) => x !== before[k])) render();  // Cada provedor pede uma coisa
    return;
  }
  if (el.dataset.of) { S.ofRasc = { ...S.ofRasc, [el.dataset.of]: el.value }; return; }  // o que foi colado não some quando outro cartão termina de carregar
  if (el.id === 'brapi-token') { S.cotRasc = el.value; return; }  // A chave meio colada não some quando outro cartão termina de carregar
  if (el.dataset.ch === 'texto' && CH) {
    CH.texto = el.value;
    adjustChatHeight(el);
    // o microfone vira Enviar ao escrever (e volta com a caixa vazia)
    const b = $('.ch-pri');
    if (b && (b.dataset.a !== chatMainAction() || !!$('.ch-speak-2') !== !!speakButton2())) renderSheet();
    else if (b && b.dataset.a === 'ch-enviar') b.disabled = CH.enviando || !(CH.texto.trim() || CH.anexos.length);
    return;
  }
  if (el.dataset.ch === 'rascunho' && CH && CH.editando) { CH.editando.rascunho = el.value; return; }
  if (el.dataset.chEd != null && CH && CH.editando) { CH.editando.lista[+el.dataset.chEd] = el.value; return; }
  if (el.dataset.fparte && F) {
    const v = typeValue(el);
    F.partes = Object.assign({}, F.partes, { [el.dataset.fparte]: v });
        F.valor = round2(Object.values(F.partes).reduce((a, x) => a + (+x || 0), 0)); delete F.erros.valor;
    const vi = $('[data-f="valor"]'); if (vi) vi.value = F.valor ? NF2.format(F.valor) : '';
    const ps = $('#parts-sum'); if (ps) draw(partsTotal(F.valor), ps);
    return;
  }
  if (el.dataset.fundoq != null && F) { fundTyped(el.value); return; }
  if (el.dataset.f && F) {
    const k = el.dataset.f;
    if (k === 'valor') {
      F.valor = typeValue(el);
      if (F.original && !F.dataEditadaAgora && F.data_valor !== iso(today())) { F.data_valor = iso(today()); const dv = $('#f-data'); if (dv) { dv.value = F.data_valor; dcRender('f-data'); } }
      delete F.erros.valor;
    } else if (k === 'taxa') { const n = parseNum(el.value); F.taxa = isNaN(n) ? '' : n; }
    else if (k === 'aliquota') { const n = parseNum(el.value); F.aliquota = isNaN(n) ? undefined : n; delete F.erros.aliquota; }
    else if (k === 'nb-nome') F.novoBanco.nome = el.value;
    else if (k === 'data_valor') { F.data_valor = el.value; F.dataEditadaAgora = true; if (dateDecides(F.tipo) && !F.aplicado_em) { renderSheet(); return; } }  // O Aplicado em acompanha
    else F[k] = el.value;
    helpsForm();
    return;
  }
  if (el.dataset.fb === 'nome' && FB) { typedBankName(el); return; }
  if (el.dataset.fb && FB) { FB[el.dataset.fb] = el.value; return; }
  if (el.dataset.frem && FREM) {
    FREM[el.dataset.frem] = el.value; FREM.erro = '';
    if (el.dataset.frem === 'fixo') renderSheet();
    return;
  }
  if (el.dataset.bler && BLER) {
    BLER[el.dataset.bler] = el.value;
    const b = $('[data-a="bler-ler"]'); if (b) b.disabled = !BLER.arquivo && !BLER.texto.trim();
    if (BLER.erro) { BLER.erro = ''; renderSheet(); }
    return;
  }
  if (el.dataset.fmeta === 'cada' && FMETA) { typeEach(FMETA, el); FMETA.erro = ''; return; }
  if (el.dataset.fmeta && FMETA) {
    FMETA[el.dataset.fmeta] = el.value;
    if (FMETA.erro && el.dataset.fmeta === FMETA.erro) { FMETA.erro = ''; el.classList.remove('error'); el.parentElement.classList.remove('error'); }
    const st = $('#fmeta-st'); if (st && el.dataset.fmeta === 'valor') st.textContent = goalProgText(FMETA);
    return;
  }
  if (el.dataset.fben === 'cada' && FBEN) { typeEach(FBEN, el); FBEN.erro = ''; return; }
  if (el.dataset.fben === 'garN' && FBEN) { FBEN.garN = el.value = el.value.replace(/\D/g, '').slice(0, 3); FBEN.erro = ''; renderSheetLater(); return; }
  // O nome virou (ou deixou de ser) uma garantia estendida: a janela mostra (ou tira) a Garantia a mais
  if (el.dataset.fben === 'nome' && FBEN && withWarranty({ ...FBEN, nome: el.value }) !== withWarranty(FBEN)) renderSheetLater();
  if (el.dataset.fben && FBEN) { FBEN[el.dataset.fben] = el.value; if (FBEN.erro && el.dataset.fben === FBEN.erro) { FBEN.erro = ''; el.classList.remove('error'); el.parentElement.classList.remove('error'); } return; }
  if (el.dataset.fbcs && FB) {
    const k = el.dataset.fbcs, i = el.dataset.i, c = FB.contas[+i];
    if (!c) return;
    if (el.value === '__outro') {
      // Outro…: o campo vira texto, para escrever o nível
      c._outro = Object.assign({}, c._outro, { [k]: true });
      c[k] = '';
      renderSheet();
      setTimeout(() => { const t = $(`[data-fbc="${k}"][data-i="${i}"]`); if (t) t.focus(); }, 60);
      return;
    }
    c[k] = el.value;
    const m = document.querySelector(`.level-meta[data-meta="${i}"]`);
    if (m && k === 'meta_nivel') draw(goalText(c, FB.id), m);
    return;
  }
  if (el.dataset.fbc && FB) {
    const k = el.dataset.fbc, c = FB.contas[+el.dataset.i];
    if (['pessoa', 'nivel', 'cartao_nivel', 'meta_nivel', 'meta_valor', 'limite', 'credito_global_para', 'debito_global_para'].includes(k)) c[k] = el.value;
    else { c[k] = el.value.replace(/\D/g, '').slice(0, 2); el.value = c[k]; }
    // a meta do nível muda enquanto digita (sem redesenhar a janela, para não perder o teclado)
    const m = document.querySelector(`.level-meta[data-meta="${el.dataset.i}"]`);
    if (m && ['pessoa', 'meta_nivel', 'meta_valor'].includes(k)) draw(goalText(c, FB.id), m);
    const lm = document.querySelector(`.limit-available[data-lim="${el.dataset.i}"]`);
    if (lm && k === 'limite') draw(limitText(c), lm);
    return;
  }
  if (el.dataset.fba && FB) { const a = FB.contas[+el.dataset.i].adicionais[+el.dataset.j]; if (!(el.dataset.fba === 'limite' && a.mesmo_limite)) a[el.dataset.fba] = el.value; return; }
  if (el.dataset.fc && FC) {
    const had = moneyNum(FC.limite) > 0;
    FC[el.dataset.fc] = el.value;
    if (el.dataset.fc === 'limite' && had !== moneyNum(FC.limite) > 0) renderSheetLater();  // com o limite, aparece o Avisar com
    return;
  }
  if (el.dataset.fs && FS) {
    FS[el.dataset.fs] = el.value;
    if (FS.erro) { FS.erro = ''; renderSheet(); }  // ao digitar, o aviso de antes sai
    return;
  }
  if (el.dataset.ias && AIS) { AIS[el.dataset.ias] = el.value; if (el.dataset.ias === 'senha' && AIS.erro) { AIS.erro = ''; renderSheet(); } const b = $('[data-a="ia-ler"]'); if (b) b.disabled = !AIS.arquivo && !AIS.texto.trim(); return; }
  if (el.dataset.iai === 'contasel' && AIS) { const it = AIS.itens[+el.dataset.i], [c, cart] = el.value.split('|'); it.conta = c; it.noCartao = cart === 'c'; renderSheet(); return; }
  if (el.dataset.iai && AIS) { AIS.itens[+el.dataset.i][el.dataset.iai] = el.value; return; }
  if (el.dataset.iav && AIS) { AIS.invs[+el.dataset.i][el.dataset.iav] = el.value; renderSheet(); return; }
  if (el.dataset.iae && AIS && AIS.edit) {
    const r = AIS.edit.r, k = el.dataset.iae;
    if (k === 'valor') {
      r.valor = typeValue(el);
      const ex = r.existente && S.d.investimentos.find(i => i.id === r.existente);
      if (ex) quantityMoved(ex, r.valor - todayValue(ex));
      return;
    }
    r[k] = el.value;
    // trocar o tipo traz o rendimento e a liquidez de costume; trocar o rendimento mostra ou esconde a taxa
    if (k === 'tipo') Object.assign(r, kindOf(el.value).p);
    if (k === 'tipo' || k === 'indexador') renderSheet();
    return;
  }
  if (el.dataset.qty) { quantityTyped(el); return; }
  if (el.dataset.tr && TR) {
    const dig = el.value.replace(/\D/g, '').slice(0, 13);
    const before = TR.valor;
    TR.valor = dig ? parseInt(dig, 10) / 100 : 0; if (TR.erro === 'valor') TR.erro = '';
    el.value = dig ? NF2.format(TR.valor) : '';
    const src = S.d.investimentos.find(i => i.id === TR.de), aj = $('#transfer-help'), b = $('[data-a="tr-ok"]');
    const current = src ? round2(todayValue(src)) : 0, was = Math.abs(before - current) < 0.005, e = Math.abs(TR.valor - current) < 0.005;
    if (was !== e) { renderSheet(); const v = $('#transfer-v'); if (v) { v.focus(); v.setSelectionRange(v.value.length, v.value.length); } return; }
    if (aj) draw(transferHelp(), aj);
    if (b) draw(transferLabel(), b);
    quantityMoved(src, -TR.valor); quantityMoved(S.d.investimentos.find(i => i.id === TR.para), TR.valor);
    return;
  }
  if (el.dataset.hf === 'cada' && HF) { typeEach(HF, el); HF.erroCada = false; followSchedule(); return; }
  if (el.dataset.hf && HF) {
    HF[el.dataset.hf] = el.value;
    if (el.dataset.hf === 'ini' || el.dataset.hf === 'fim') followSchedule();
    if (HF.erro) { HF.erro = ''; renderSheet(); }
    const pv = $('#hf-prev'), t = previewHours();
    if (pv) { pv.hidden = !t; draw(t, pv.querySelector('span')); }
    return;
  }
  if (el.dataset.ap && AP) {
    if (el.dataset.ap === 'valor' || el.dataset.ap === 'total') {
      const dig = el.value.replace(/\D/g, '').slice(0, 13), n = dig ? parseInt(dig, 10) / 100 : 0;
      const inv = S.d.investimentos.find(i => i.id === AP.inv), aj = $('#apply-help'), b = $('[data-a="ap-ok"]');
      if (el.dataset.ap === 'total') { AP.total = n; AP.valor = inv ? Math.max(0, round2(n - todayValue(inv))) : 0; } else AP.valor = n;
      AP.erro = '';
      el.value = dig ? NF2.format(n) : '';
      if (inv && aj) draw(applyHelp(todayValue(inv)), aj);
      if (b) draw(applyLabel(), b);
      quantityMoved(inv, AP.valor);
    } else { AP.data = el.value; renderSheet(); }  // Em LCI e LCA, a data pode mudar o imposto
    return;
  }
  if (el.dataset.aj && AJ) {
    // um "-" digitado deixa negativo; apagar o "-" (com números no campo) deixa positivo; campo vazio mantém o sinal
    const dig = el.value.replace(/\D/g, '').slice(0, 13);
    if (/[-−]/.test(el.value)) AJ.neg = true; else if (dig && AJ.neg && !el.value.startsWith('-')) AJ.neg = false;
    AJ.abs = dig ? parseInt(dig, 10) / 100 : 0;
    el.value = dig ? ajText() : (AJ.neg ? '-' : '');
    document.querySelectorAll('[data-a="aj-sinal"]').forEach(b => b.classList.toggle('on', (b.dataset.v === '-') === AJ.neg));
    return;
  }
  if (el.dataset.pf && PF) {  // o total do banco: o que falta ou sobra muda embaixo, sem sair do campo
    const dig = el.value.replace(/\D/g, '').slice(0, 13), f = statementByKey(PF.k);
    PF.valor = dig ? parseInt(dig, 10) / 100 : 0;
    el.value = dig ? NF2.format(PF.valor) : '';
    if (f) draw(statementDiffHTML(f), $('#pf-difference'));
    return;
  }
  if (el.dataset.av && AV) {  // À vista ou parcelado
    const k = el.dataset.av, dig = el.value.replace(/\D/g, '');
    if (k === 'vezes') el.value = AV.vezes = dig.slice(0, 3);
    else { AV[k] = dig ? parseInt(dig.slice(0, 13), 10) / 100 : 0; el.value = dig ? NF2.format(AV[k]) : ''; }
    draw(purchaseResponse(), $('#purchase-answer'));
    return;
  }
  if (el.dataset.reemb && RB) {
    if (el.dataset.reemb === 'data') { RB.data = el.value; return; }
    RB.valor = typeValue(el);
    return;
  }
  if ('finQuanto' in el.dataset && FIN) {  // O Outro do Antecipar quanto?
    FIN.valor = typeValue(el);
    draw(finResponse(), $('#loan-answer'));
    return;
  }
  if (el.dataset.fin && FFIN) {
    const k = el.dataset.fin, dig = el.value.replace(/\D/g, '').slice(0, 13);
    if (k === 'valor') { FFIN.valor = dig ? parseInt(dig, 10) / 100 : 0; el.value = dig ? NF2.format(FFIN.valor) : ''; }
    else if (k === 'vezes' || k === 'faltam') el.value = FFIN[k] = dig.slice(0, 3);
    else if (k === 'juros') el.value = FFIN.juros = el.value.replace('.', ',').replace(/[^\d,]/g, '').replace(/(,.*),/g, '$1').slice(0, 8);
    else FFIN[k] = el.value;
    if (FFIN.erros[k]) { delete FFIN.erros[k]; renderSheetLater(); }
    return;
  }
  if (el.dataset.cof && FCOF) {
    const k = el.dataset.cof;
    if (k === 'valor') FCOF.valor = typeValue(el); else FCOF[k] = el.value;
    if (FCOF.erros[k]) { delete FCOF.erros[k]; renderSheetLater(); }
    return;
  }
  if (el.dataset.pg && PG) {
    const target = PG;
    target.valor = typeValue(el);
    quantityMoved(S.d.investimentos.find(i => i.id === target.inv), target.valor);
    return;
  }
  if (el.dataset.da && OF) {
    if (el.dataset.da === 'valor') {
      const dig = el.value.replace(/\D/g, '').slice(0, 11);
      OF.valor = dig ? parseInt(dig, 10) / 100 : 0;
      el.value = dig ? NF2.format(OF.valor) : '';
    } else OF.data = el.value;
    OF.erro = '';
    const e = $('#da-savings'); if (e) draw(echoDA(), e);
    return;
  }
  if (el.dataset.lfp && LF) {
    const p = LF.partes[+el.dataset.i]; if (!p) return;
    if (el.dataset.lfp === 'valor') p.valor = typeValue(el);
    else p.descricao = el.value;
    refreshLiveDiscounts(); return;
  }
  if (el.dataset.lfd && LF) {
    const x = LF.descontos[+el.dataset.i]; if (!x) return;
    if (el.dataset.lfd === 'valor') {
      if (x.modo === 'pct') { const n = parseNum(el.value); x.valor = isNaN(n) ? 0 : Math.min(100, Math.max(0, n)); }
      else { const dig = el.value.replace(/\D/g, '').slice(0, 11); x.valor = dig ? parseInt(dig, 10) / 100 : 0; el.value = dig ? NF2.format(x.valor) : ''; }
    } else x.descricao = el.value;
    refreshLiveDiscounts(); return;
  }
  if (el.dataset.pix && PIX) { PIX.chave = el.value; if (PIX.cod || PIX.erro) { Object.assign(PIX, { cod: null, erro: '' }); renderSheetLater(); } return; }
  if (el.dataset.lfv && LF) { LF.vinculo = el.value; renderSheet(); return; }
  if (el.dataset.lfn != null && LF && el.type === 'checkbox') { const n = (LF.ligadosNovos || [])[+el.dataset.lfn]; if (n) n.sel = el.checked; refreshLiveDiscounts(); return; }
  if (el.dataset.lfds && LF) {
    const x = LF.descontos[+el.dataset.i]; if (!x) return;
    x[el.dataset.lfds] = el.value;
    refreshLiveDiscounts(); return;
  }
  if (el.dataset.lf && LF) {
    const k = el.dataset.lf;
    if (k === 'valor') {
      LF.valor = typeValue(el);
      quantityMoved(S.d.investimentos.find(i => i.id === LF.investimento), LF.valor);
      delete LF.erros.valor;
      if (LF.descontos.length) refreshLiveDiscounts();
      if (LF.repete === 'parcelado') renderSheetLater();
    } else if (k === 'vezes') { LF.vezes = el.value.replace(/\D/g, '').slice(0, 3); el.value = LF.vezes; delete LF.erros.vezes; renderSheetLater(); }
    else if (k === 'cada') { typeEach(LF, el); delete LF.erros.cada; }
    else if (k === 'descricao') {
      LF.descricao = el.value;
      // Enquanto a pessoa não escolhe, a categoria segue o que a casa costuma dar a essa descrição (catAuto); a conta, a do igual
      if (!LF.id && !LF.aporte && (!LF.categoria || LF.catAuto)) {
        const isEqual = S.d.lancamentos.filter(l => l.tipo === LF.tipo && noAccent(l.descricao) === noAccent(el.value)).pop();
        const cat = learnedCategory(LF.tipo, el.value) || (isEqual ? isEqual.categoria : '');
        const changed = cat !== (LF.categoria || '') || (isEqual && !LF.contaAuto);
        if (cat || LF.catAuto) { LF.categoria = cat; LF.catAuto = !!cat; }
        if (isEqual && !LF.contaAuto) { LF.conta = isEqual.conta; LF.cartao = !!isEqual.cartao; LF.contaAuto = true; }
        if (changed) renderSheetLater();
      }
    } else if (k === 'data') { LF.data = el.value; LF.dataMexida = true; if (!LF.id || !LF.pagoMexido) LF.pagoMexido = false; renderSheetLater(); }
    else if (k === 'codigo') { byCode(el.value); renderSheetLater(); }
    else if (k === 'rbPrazoN') el.value = LF[k] = el.value.replace(/\D/g, '').slice(0, 4);
    else if (k === 'irVolta' || k === 'rxValor' || k === 'rbEspera') LF[k] = typeValue(el);
    else if (k === 'irDoc') { const doc = readDoc(el.value); LF.irDoc = doc ? writtenDoc(doc) : el.value; if (doc && el.value !== LF.irDoc) el.value = LF.irDoc; if (LF.erros.irDoc) { delete LF.erros.irDoc; renderSheetLater(); } }
    else LF[k] = el.value;
    return;
  }
  if (el.dataset.ui === 'busca') { S.ui.busca = el.value; render(); return; }
  if (el.dataset.ui === 'cx-busca') { S.ui.cxBusca = el.value; render(); return; }
  if (el.dataset.ui === 'ini-busca') { S.ui.agoraBusca = el.value; render(); return; }  // O Procurar do Agora
});

// Arrastar para o lado troca de aba no celular, como no ResolvIA, no CronologIA e no InventarIA: Início ⇄ Caixa ⇄ Invest ⇄ Mais
// (numa tela de Mais, para a direita volta ao menu).
// Não vale começando na borda da tela (é o Voltar do celular), num campo, num gráfico (lá o dedo mostra os valores),
// numa fileira que rola para o lado, com uma janela aberta ou no computador (lá há a barra lateral).
const DRAG_TABS = ['inicio', 'caixa', 'investimentos', 'mais'];
export let comesInFrom = 0;
export function setJoinsFrom(v) { return (comesInFrom = v); }
dragScreens({ pode: () => S.d && !TOP_SHEET && !matchMedia('(min-width: 1000px)').matches, fora: '.chart, #nav', trocar: d => {
  // numa tela de Mais (Bancos, Configurações...), arrastar para a direita volta para o menu
  if (moreSection()) { if (d < 0) { comesInFrom = d; goTo('mais'); } return; }
  const i = DRAG_TABS.indexOf(S.ui.tab), j = i + d;
  if (i < 0 || j < 0 || j >= DRAG_TABS.length) return;
  comesInFrom = d;
  goTo(DRAG_TABS[j]);
} });

document.addEventListener('keydown', ev => {
  if (ev.key === 'Escape' && CAM) closeCamera();
  else if (ev.key === 'Escape' && LEAVE) leaveQuestion();
  else if (ev.key === 'Escape' && TOP_SHEET) { if (!storeSheet()) closeSheet(false, true); }
  if (ev.key === '/' && !TOP_SHEET && !ev.ctrlKey && !ev.metaKey && !/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName || '')) {
    // o Procurar da tela em que a pessoa está; sem ele, o dos investimentos
    const q = [...document.querySelectorAll('#app input[type="search"]')].find(i => i.offsetParent);
    if (q) { ev.preventDefault(); q.focus(); } else if (S.d && S.d.investimentos.length) { ev.preventDefault(); goFetch(); }
  }
  if (ev.key === 'Escape' && document.activeElement?.id === 'q' && S.ui.busca) { S.ui.busca = ''; render(); }
  if (ev.key === 'Escape' && document.activeElement?.id === 'cash-q' && S.ui.cxBusca) { S.ui.cxBusca = ''; render(); }
  if (ev.key === 'Escape' && document.activeElement?.id === 'home-q' && S.ui.agoraBusca) { S.ui.agoraBusca = ''; render(); }
  if ((ev.key === 'Enter' || ev.key === ' ') && ev.target.matches && ev.target.matches('div[role="button"][data-a]')) { ev.preventDefault(); ev.target.click(); }
  // No celular (o teclado da tela), o Enter da Conversa vai para a próxima linha e quem envia é o botão
  if (ev.key === 'Enter' && !ev.shiftKey && !ev.isComposing && ev.target.id === 'ch-txt' && CH && !onCellphone()) { ev.preventDefault(); sendChat(CH.texto); }
  if (ev.key === 'Enter' && ev.target.id === 'email-from') { ev.preventDefault(); addingEmail(); }
  if (ev.key === 'Enter' && !ev.isComposing && ev.target.id === 'ch-ed-txt') { ev.preventDefault(); newQuestion(); }
  if (ev.key === 'Enter' && !ev.isComposing && ev.target.dataset && ev.target.dataset.chEd != null) { ev.preventDefault(); ev.target.blur(); }
  // um texto de uma linha numa caixa que mostra tudo: o Enter não quebra a linha
  if (ev.key === 'Enter' && !ev.shiftKey && ev.target.matches && ev.target.matches('textarea.grow')) { ev.preventDefault(); return; }
  if (ev.key === 'Enter' && ev.target.dataset && (ev.target.dataset.opAlvo || ev.target.matches('[data-op-simular], [data-op-dias]'))) { ev.preventDefault(); ev.target.blur(); return; }
  if (ev.key === 'Enter' && ev.target.matches && ev.target.matches('#per-behind, #per-front, #horizon-years')) { ev.preventDefault(); const ok = $('.dialog-footer .btn.pri'); if (ok) ok.click(); }
});
document.addEventListener('change', ev => {
  const el = ev.target;
  // um instante depois: o toque que tirou o foco do campo (o Ligar, o Buscar) acontece antes de a tela ser redesenhada
  if ('noticeSensor' in el.dataset) { if (el.value) chooseNoticeSensor(el.value, true); return; }
  if (el.dataset.noticeOwner) { chooseNoticeSensor(el.dataset.noticeOwner, true, el.value); return; }
  if (el.dataset.en) { const k = el.dataset.en, v = el.value; setEnT(setTimeout(() => { setEnT(null); energyAction({ [k]: v }, 'Guardado'); }, 250)); return; }
  if (el.dataset.bensTaxa) {
    // a % vai com o Perde ou Valoriza escolhido ao lado; digitar um número negativo também vira Valoriza
    const k = el.dataset.bensTaxa, n = Number(String(el.value).replace(',', '.').replace('−', '-')) || 0;
    const val = el.closest('.assets-tx')?.querySelector('[data-a="bens-dir"][data-v="-1"]')?.classList.contains('on');
    S.bensSign[k] = n < 0 || val ? -1 : 1;
    saveAssetRate(k, n < 0 ? n : val ? -n : n);
    return;
  }
  if (el.dataset.origemSel) { const f = sourceForm(el.dataset.origemSel.split('-')[0]); if (f) { if (f === FMETA) goalSource(el.value); else { f.origem = el.value; f.origemModo = el.value ? null : 'fixo'; } renderSheet(); } return; }
  if (el.dataset.opAlvo) { saveOpportunityTarget(el); return; }
  if (el.dataset.hora) { saveTimeField(el); return; }
  if (el.dataset.comp) {
    const k = el.dataset.comp === 'dia' ? 'mes_dia' : 'mes_fixo', v = k === 'mes_dia' ? parseInt(el.value, 10) : el.value;
    persist(d => { d.ajustes[k] = v; }, k === 'mes_dia' ? `O mês fecha no dia ${v}` : 'Recebimento escolhido').then(ok => { if (ok) { S.ui.cxMes = null; S.previsaoRev = null; render(); } });
    return;
  }
  if (el.matches('[data-op-simular]')) {
    const v = Math.round((moneyNum(el.value) || 0) * 100) / 100;
    if (!(v >= 100 && v <= 1e8)) { toast('Use um valor a partir de R$ 100.'); el.value = NF0.format(+S.d.ajustes.op_simular || 10000); return; }
    if (v !== +S.d.ajustes.op_simular) persist(d => { d.ajustes.op_simular = v; }, 'Simulação com ' + brl(v, 0));
    return;
  }
  if ('reservaMeta' in el.dataset) {  // A meta da Reserva no Outro
    const n = /^\d+$/.test(el.value.trim()) ? +el.value : 0;
    if (!(n >= 1 && n <= 60)) { toast('Use de 1 a 60 meses.'); el.value = S.d.ajustes.reserva_meta || 6; return; }
    persist(d => { d.ajustes.reserva_meta = n; });
    return;
  }
  if (el.dataset.number) { numberTyped(el); return; }
  if (el.dataset.outroDias) {
    const k = el.dataset.outroDias, n = otherNumber(/^\d+$/.test(el.value.trim()) ? +el.value : 0, 'dias');
    const account = k === 'conta_aviso_dias', max = account ? COUNT_DAYS_UNTIL : OTHER_UNTIL.dias;  // O da conta que vence, até 30 dias antes
    if (!n || n > max) { toast(`Use de 1 a ${max} dias.`); el.value = S.d.ajustes[k]; return; }
    if (n !== S.d.ajustes[k]) persist(d => { d.ajustes[k] = k === 'dicas_freq' ? tipsFreq(n) : n; }, account ? beforeTxt(n) : capitalize(daysTxt(n)));
    return;
  }
  if (el.matches('[data-op-dias]')) {
    const n = parseInt(el.value, 10);
    if (!(n >= 1 && n <= 30)) { toast('Use de 1 a 30 dias.'); el.value = S.d.ajustes.op_dias || 1; return; }
    if (n !== (S.d.ajustes.op_dias || 1)) persist(d => { d.ajustes.op_dias = n; }, n === 1 ? 'Todo dia' : `A cada ${n} dias`);
    return;
  }
  if (el.dataset.avisoHora) { const k = el.dataset.avisoHora, v = el.value; persist(d => { d.ajustes[k] = v; }, 'Horário salvo'); return; }
  if (el.matches('[data-hora-aviso-hora]')) { const v = el.value; if (/^([01]\d|2[0-3]):[0-5]\d$/.test(v)) persist(d => { d.ajustes.hora_aviso_hora = v; }, 'Horário salvo'); return; }
  if (el.matches('[data-op-hora]')) { const v = el.value; if (/^([01]\d|2[0-3]):[0-5]\d$/.test(v)) persist(d => { d.ajustes.op_hora = v; }, 'Horário salvo'); return; }
  if (el.matches('[data-ben-hora]')) { const v = el.value; if (/^([01]\d|2[0-3]):[0-5]\d$/.test(v)) persist(d => { d.ajustes.ben_hora = v; }, 'Horário salvo'); return; }
  if (el.dataset.ajusteSel) {
    const k = el.dataset.ajusteSel, v = el.value, speech = k === 'voz_motor';
    const msg = { voz_motor: 'Passar a fala para texto: escolhido', ia_entidade: 'IA para conversar escolhida', ia_fotos: 'IA para ler fotos e PDFs escolhida', ia_pesquisa: 'IA para pesquisar na internet escolhida' }[k] || 'IA escolhida';
    persist(d => { d.ajustes[k] = v; }, msg).then(() => { if (speech) loadVoice(); else S.ia = null; render(); });
  }
});
// o alvo de uma família (Mais › Invest › Oportunidades): vazio = sem alvo; fora do que faz sentido, volta ao que era
export const TARGET_RANGE = { op_cdi: [50, 300], op_pre: [1, 60], op_ipca: [0, 30] };
function saveOpportunityTarget(el) {
  const k = el.dataset.opAlvo, txt = String(el.value || '').trim();
  const n = parseNum(txt), v = txt ? Math.round(n * 100) / 100 : null, [lo, hi] = TARGET_RANGE[k];
  if (v != null && !(v >= lo && v <= hi)) { toast(`Use um número de ${numOp(lo, 0)} a ${numOp(hi, 0)}.`); el.value = S.d.ajustes[k] == null ? '' : String(S.d.ajustes[k]).replace('.', ','); return; }
  if (v === (S.d.ajustes[k] ?? null)) return;
  persist(d => { d.ajustes[k] = v; }, v == null ? 'Alvo tirado' : 'Alvo salvo');
}
// a % por ano de uma categoria de bens (negativa: valoriza, como um imóvel); vale também para os bens cadastrados aqui
export function saveAssetRate(k, v) {
  v = Math.max(-50, Math.min(100, Math.round((+v || 0) * 100) / 100));
  persist(d => {
    d.ajustes.bens_taxas = Object.assign({}, d.ajustes.bens_taxas, { [k]: v });
    for (const i of d.investimentos) {
      if (i.tipo !== 'bens') continue;
      if (i.partes && i.partes.length) { let mud = false; for (const p of i.partes) if (p.categoria === k) { p.taxa = v; mud = true; } if (mud) i.taxa = rateParts(i.partes); }
      else if ((i.categoria_bem || 'outros') === k) i.taxa = v;
    }
  }, v < 0 ? `Valoriza ${pct(-v)}% por ano` : v > 0 ? `Perde ${pct(v)}% por ano` : 'Mantém o valor').then(ok => { if (ok) { loadAssets(); render(); } });
}
let pfT;
export function renderSheetLater() {
  clearTimeout(pfT);
  pfT = setTimeout(() => {
    const active = document.activeElement, sel = active && active.dataset && (active.dataset.lf ? `[data-lf="${active.dataset.lf}"]` : active.id ? `#${active.id}` : null);
    const pos = active && active.selectionStart, dc = active && active.closest && active.closest('[data-dc]');
    renderSheet();
    if (dc) dcFocus(dc.dataset.dc);
    else if (sel) { const e = $(sel); if (e) { e.focus(); try { e.setSelectionRange(pos, pos); } catch { /* ok */ } } }
  }, 450);
}

$('#file').addEventListener('change', ev => {
  const f = ev.target.files && ev.target.files[0];
  ev.target.value = '';
  if (!f) return;
  confirm({
    titulo: 'Importar arquivo?', texto: html`Os dados de agora são trocados pelos de <b>${f.name}</b>. Antes, o GerencIA guarda uma cópia do que existe hoje.`, botao: 'Importar',
    acao: () => {
      const megabytes = n => Math.ceil(n / 1048576).toLocaleString('pt-BR');
      return api.importar(f, (sent, total) => { S.importing = sent < total ? `Enviando ${megabytes(sent)} de ${megabytes(total)} MB…` : 'Importando…'; render(); })
        .then(d => { S.d = normalize(d); goTo('inicio'); toast('Dados importados'); }).catch(e => toast(failedMsg('Não consegui importar.', e)))
        .then(() => { S.importing = ''; render(); });
    },
  });
});

document.addEventListener('visibilitychange', () => {
  if (!document.hidden && !TOP_SHEET && !DEMO) freshState().then(ok => { if (ok) loadAssets(); }).catch(() => {});
});
let rz;
window.addEventListener('resize', () => { clearTimeout(rz); rz = setTimeout(() => { drawCharts(); adjustTexts(); if (relTab() === 'graficos') drawReport(); }, 150); });
