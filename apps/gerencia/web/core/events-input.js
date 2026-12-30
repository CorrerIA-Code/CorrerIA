/* Escrever, escolher, arrastar com o dedo e as teclas. */
import { naoDeu } from "../api/server.js";
import { fecharCamera } from "../components/camera.js";
import { dcFoco, dcPintar } from "../components/date-field.js";
import { irBuscar } from "../components/nav.js";
import { porCodigo } from "../components/payment-code.js";
import { semAcento } from "../components/photos.js";
import { maisTela } from "../components/search.js";
import { FOLHA, SAIR, confirmar, fecharFolha, guardaFolha, pintarFolha, sairDaPergunta } from "../components/sheet.js";
import { ajustarTextos, desenharGraficos } from "../components/tabs-and-folds.js";
import { IAS, carregarVoz } from "../components/voice.js";
import { OUTRO_ATE, categoriaAprendida, diasTxt, maiuscula, numeroOutro } from "../helpers/cash-math.js";
import { NF0, NF2, brl, hoje, iso, numDinheiro, parseNum, pct } from "../helpers/format.js";
import { dateDecides } from "../helpers/investment-tax.js";
import { taxaPartes, tipoDe, valorHoje } from "../helpers/investments-math.js";
import { isWholeEmail, providerOf } from "../helpers/mail-providers.js";
import { FB, bancoNomeDigitado, textoLimite, textoMeta } from "../screens/bank-form.js";
import { FBEN, comGarantia, formOrigem } from "../screens/benefit-form.js";
import { BLER } from "../screens/benefits-reader.js";
import { FREM, chooseNoticeSensor, emailDeAdicionar } from "../screens/bill-emails.js";
import { FCOF, PIX } from "../screens/cash-flow.js";
import { CH, ajustarAlturaChat, botaoFalar2, chatMainAction, enviarChat, perguntaNova } from "../screens/chat.js";
import { energiaAcao, setEnT } from "../screens/energy.js";
import { fundTyped } from "../screens/fund-quotas.js";
import { LF, digitarCada, docEscrito, lerDoc, round2 } from "../screens/entry-form-parts.js";
import { FMETA, origemMeta, textoProgMeta } from "../screens/goals.js";
import { carregarBens } from "../screens/house-goods.js";
import { atualizarDescontosVivo } from "../screens/income-deductions.js";
import { AP, F, TR, ajudasForm, aplicarAjuda, applyLabel, partsTotal, transferLabel, transferirAjuda } from "../screens/investment-form.js";
import { numOp } from "../screens/opportunities.js";
import { AJ, FC, PF, PG, ajTexto, difFaturaHTML, faturaPorChave } from "../screens/pay.js";
import { AV, FFIN, FIN, respostaCompra, respostaFin } from "../screens/purchase-simulator.js";
import { FS } from "../screens/quotes-and-passwords.js";
import { RB } from "../screens/refunds.js";
import { pintarRelatorio, relAba } from "../screens/report.js";
import { HF, previaHoras, salvarCampoHora, seguirHorario } from "../screens/salary-hours.js";
import { DA, ecoDA } from "../screens/saving-tips.js";
import { CONTA_DIAS_ATE, antesTxt, freqDicas } from "../screens/settings.js";
import { CAM } from "../shared/camera.js";
import { desenhar, html } from "../shared/lit.js";
import { arrastarTelas } from "../shared/swipe.js";
import { toast } from "../shared/toast.js";
import { $, DEMO, noCelular } from "./constants.js";
import { irPara, render } from "./render.js";
import { api, persistir } from "./save.js";
import { S, normalizar } from "./state.js";

// o valor em reais que se digita: só os números, os dois últimos são os centavos; escreve no campo com a vírgula e devolve o número
function digitarValor(el) {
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
    const asked = ({ email, servidor }) => [providerOf(email), isWholeEmail(email), !!servidor], before = asked(S.mailRasc || {});
    S.mailRasc = { ...S.mailRasc, [el.dataset.mail]: el.value };
    if (asked(S.mailRasc).some((x, k) => x !== before[k])) render();  // Cada provedor pede uma coisa
    return;
  }
  if (el.dataset.of) { S.ofRasc = { ...S.ofRasc, [el.dataset.of]: el.value }; return; }  // o que foi colado não some quando outro cartão termina de carregar
  if (el.id === 'brapi-token') { S.cotRasc = el.value; return; }  // A chave meio colada não some quando outro cartão termina de carregar
  if (el.dataset.ch === 'texto' && CH) {
    CH.texto = el.value;
    ajustarAlturaChat(el);
    // o microfone vira Enviar ao escrever (e volta com a caixa vazia)
    const b = $('.ch-pri');
    if (b && (b.dataset.a !== chatMainAction() || !!$('.ch-falar2') !== !!botaoFalar2())) pintarFolha();
    else if (b && b.dataset.a === 'ch-enviar') b.disabled = CH.enviando || !(CH.texto.trim() || CH.anexos.length);
    return;
  }
  if (el.dataset.ch === 'rascunho' && CH && CH.editando) { CH.editando.rascunho = el.value; return; }
  if (el.dataset.chEd != null && CH && CH.editando) { CH.editando.lista[+el.dataset.chEd] = el.value; return; }
  if (el.dataset.fparte && F) {
    const v = digitarValor(el);
    F.partes = Object.assign({}, F.partes, { [el.dataset.fparte]: v });
        F.valor = round2(Object.values(F.partes).reduce((a, x) => a + (+x || 0), 0)); delete F.erros.valor;
    const vi = $('[data-f="valor"]'); if (vi) vi.value = F.valor ? NF2.format(F.valor) : '';
    const ps = $('#partes-soma'); if (ps) desenhar(partsTotal(F.valor), ps);
    return;
  }
  if (el.dataset.fundoq != null && F) { fundTyped(el.value); return; }
  if (el.dataset.f && F) {
    const k = el.dataset.f;
    if (k === 'valor') {
      F.valor = digitarValor(el);
      if (F.original && !F.dataEditadaAgora && F.data_valor !== iso(hoje())) { F.data_valor = iso(hoje()); const dv = $('#f-data'); if (dv) { dv.value = F.data_valor; dcPintar('f-data'); } }
      delete F.erros.valor;
    } else if (k === 'taxa') { const n = parseNum(el.value); F.taxa = isNaN(n) ? '' : n; }
    else if (k === 'aliquota') { const n = parseNum(el.value); F.aliquota = isNaN(n) ? undefined : n; delete F.erros.aliquota; }
    else if (k === 'nb-nome') F.novoBanco.nome = el.value;
    else if (k === 'data_valor') { F.data_valor = el.value; F.dataEditadaAgora = true; if (dateDecides(F.tipo) && !F.aplicado_em) { pintarFolha(); return; } }  // O Aplicado em acompanha
    else F[k] = el.value;
    ajudasForm();
    return;
  }
  if (el.dataset.fb === 'nome' && FB) { bancoNomeDigitado(el); return; }
  if (el.dataset.fb && FB) { FB[el.dataset.fb] = el.value; return; }
  if (el.dataset.frem && FREM) {
    FREM[el.dataset.frem] = el.value; FREM.erro = '';
    if (el.dataset.frem === 'fixo') pintarFolha();
    return;
  }
  if (el.dataset.bler && BLER) {
    BLER[el.dataset.bler] = el.value;
    const b = $('[data-a="bler-ler"]'); if (b) b.disabled = !BLER.arquivo && !BLER.texto.trim();
    if (BLER.erro) { BLER.erro = ''; pintarFolha(); }
    return;
  }
  if (el.dataset.fmeta === 'cada' && FMETA) { digitarCada(FMETA, el); FMETA.erro = ''; return; }
  if (el.dataset.fmeta && FMETA) {
    FMETA[el.dataset.fmeta] = el.value;
    if (FMETA.erro && el.dataset.fmeta === FMETA.erro) { FMETA.erro = ''; el.classList.remove('erro'); el.parentElement.classList.remove('erro'); }
    const st = $('#fmeta-st'); if (st && el.dataset.fmeta === 'valor') st.textContent = textoProgMeta(FMETA);
    return;
  }
  if (el.dataset.fben === 'cada' && FBEN) { digitarCada(FBEN, el); FBEN.erro = ''; return; }
  if (el.dataset.fben === 'garN' && FBEN) { FBEN.garN = el.value = el.value.replace(/\D/g, '').slice(0, 3); FBEN.erro = ''; pintarFolhaDepois(); return; }
  // O nome virou (ou deixou de ser) uma garantia estendida: a janela mostra (ou tira) a Garantia a mais
  if (el.dataset.fben === 'nome' && FBEN && comGarantia({ ...FBEN, nome: el.value }) !== comGarantia(FBEN)) pintarFolhaDepois();
  if (el.dataset.fben && FBEN) { FBEN[el.dataset.fben] = el.value; if (FBEN.erro && el.dataset.fben === FBEN.erro) { FBEN.erro = ''; el.classList.remove('erro'); el.parentElement.classList.remove('erro'); } return; }
  if (el.dataset.fbcs && FB) {
    const k = el.dataset.fbcs, i = el.dataset.i, c = FB.contas[+i];
    if (!c) return;
    if (el.value === '__outro') {
      // Outro…: o campo vira texto, para escrever o nível
      c._outro = Object.assign({}, c._outro, { [k]: true });
      c[k] = '';
      pintarFolha();
      setTimeout(() => { const t = $(`[data-fbc="${k}"][data-i="${i}"]`); if (t) t.focus(); }, 60);
      return;
    }
    c[k] = el.value;
    const m = document.querySelector(`.nivel-meta[data-meta="${i}"]`);
    if (m && k === 'meta_nivel') desenhar(textoMeta(c, FB.id), m);
    return;
  }
  if (el.dataset.fbc && FB) {
    const k = el.dataset.fbc, c = FB.contas[+el.dataset.i];
    if (['pessoa', 'nivel', 'cartao_nivel', 'meta_nivel', 'meta_valor', 'limite', 'credito_global_para', 'debito_global_para'].includes(k)) c[k] = el.value;
    else { c[k] = el.value.replace(/\D/g, '').slice(0, 2); el.value = c[k]; }
    // a meta do nível muda enquanto digita (sem redesenhar a janela, para não perder o teclado)
    const m = document.querySelector(`.nivel-meta[data-meta="${el.dataset.i}"]`);
    if (m && ['pessoa', 'meta_nivel', 'meta_valor'].includes(k)) desenhar(textoMeta(c, FB.id), m);
    const lm = document.querySelector(`.limite-disp[data-lim="${el.dataset.i}"]`);
    if (lm && k === 'limite') desenhar(textoLimite(c), lm);
    return;
  }
  if (el.dataset.fba && FB) { const a = FB.contas[+el.dataset.i].adicionais[+el.dataset.j]; if (!(el.dataset.fba === 'limite' && a.mesmo_limite)) a[el.dataset.fba] = el.value; return; }
  if (el.dataset.fc && FC) { FC[el.dataset.fc] = el.value; return; }
  if (el.dataset.fs && FS) {
    FS[el.dataset.fs] = el.value;
    if (FS.erro) { FS.erro = ''; pintarFolha(); }  // ao digitar, o aviso de antes sai
    return;
  }
  if (el.dataset.ias && IAS) { IAS[el.dataset.ias] = el.value; if (el.dataset.ias === 'senha' && IAS.erro) { IAS.erro = ''; pintarFolha(); } const b = $('[data-a="ia-ler"]'); if (b) b.disabled = !IAS.arquivo && !IAS.texto.trim(); return; }
  if (el.dataset.iai === 'contasel' && IAS) { const it = IAS.itens[+el.dataset.i], [c, cart] = el.value.split('|'); it.conta = c; it.noCartao = cart === 'c'; pintarFolha(); return; }
  if (el.dataset.iai && IAS) { IAS.itens[+el.dataset.i][el.dataset.iai] = el.value; return; }
  if (el.dataset.iav && IAS) { IAS.invs[+el.dataset.i][el.dataset.iav] = el.value; pintarFolha(); return; }
  if (el.dataset.iae && IAS && IAS.edit) {
    const r = IAS.edit.r, k = el.dataset.iae;
    if (k === 'valor') { r.valor = digitarValor(el); return; }
    r[k] = el.value;
    // trocar o tipo traz o rendimento e a liquidez de costume; trocar o rendimento mostra ou esconde a taxa
    if (k === 'tipo') Object.assign(r, tipoDe(el.value).p);
    if (k === 'tipo' || k === 'indexador') pintarFolha();
    return;
  }
  if (el.dataset.tr && TR) {
    const dig = el.value.replace(/\D/g, '').slice(0, 13);
    const antes = TR.valor;
    TR.valor = dig ? parseInt(dig, 10) / 100 : 0; if (TR.erro === 'valor') TR.erro = '';
    el.value = dig ? NF2.format(TR.valor) : '';
    const de = S.d.investimentos.find(i => i.id === TR.de), aj = $('#tr-ajuda'), b = $('[data-a="tr-ok"]');
    const atual = de ? round2(valorHoje(de)) : 0, era = Math.abs(antes - atual) < 0.005, e = Math.abs(TR.valor - atual) < 0.005;
    if (era !== e) { pintarFolha(); const v = $('#tr-v'); if (v) { v.focus(); v.setSelectionRange(v.value.length, v.value.length); } return; }
    if (aj) desenhar(transferirAjuda(), aj);
    if (b) desenhar(transferLabel(), b);
    return;
  }
  if (el.dataset.hf === 'cada' && HF) { digitarCada(HF, el); HF.erroCada = false; seguirHorario(); return; }
  if (el.dataset.hf && HF) {
    HF[el.dataset.hf] = el.value;
    if (el.dataset.hf === 'ini' || el.dataset.hf === 'fim') seguirHorario();
    if (HF.erro) { HF.erro = ''; pintarFolha(); }
    const pv = $('#hf-prev'), t = previaHoras();
    if (pv) { pv.hidden = !t; desenhar(t, pv.querySelector('span')); }
    return;
  }
  if (el.dataset.ap && AP) {
    if (el.dataset.ap === 'valor' || el.dataset.ap === 'total') {
      const dig = el.value.replace(/\D/g, '').slice(0, 13), n = dig ? parseInt(dig, 10) / 100 : 0;
      const inv = S.d.investimentos.find(i => i.id === AP.inv), aj = $('#ap-ajuda'), b = $('[data-a="ap-ok"]');
      if (el.dataset.ap === 'total') { AP.total = n; AP.valor = inv ? Math.max(0, round2(n - valorHoje(inv))) : 0; } else AP.valor = n;
      AP.erro = '';
      el.value = dig ? NF2.format(n) : '';
      if (inv && aj) desenhar(aplicarAjuda(valorHoje(inv)), aj);
      if (b) desenhar(applyLabel(), b);
    } else { AP.data = el.value; pintarFolha(); }  // Em LCI e LCA, a data pode mudar o imposto
    return;
  }
  if (el.dataset.aj && AJ) {
    // um "-" digitado deixa negativo; apagar o "-" (com números no campo) deixa positivo; campo vazio mantém o sinal
    const dig = el.value.replace(/\D/g, '').slice(0, 13);
    if (/[-−]/.test(el.value)) AJ.neg = true; else if (dig && AJ.neg && !el.value.startsWith('-')) AJ.neg = false;
    AJ.abs = dig ? parseInt(dig, 10) / 100 : 0;
    el.value = dig ? ajTexto() : (AJ.neg ? '-' : '');
    document.querySelectorAll('[data-a="aj-sinal"]').forEach(b => b.classList.toggle('on', (b.dataset.v === '-') === AJ.neg));
    return;
  }
  if (el.dataset.pf && PF) {  // o total do banco: o que falta ou sobra muda embaixo, sem sair do campo
    const dig = el.value.replace(/\D/g, '').slice(0, 13), f = faturaPorChave(PF.k);
    PF.valor = dig ? parseInt(dig, 10) / 100 : 0;
    el.value = dig ? NF2.format(PF.valor) : '';
    if (f) desenhar(difFaturaHTML(f), $('#pf-dif'));
    return;
  }
  if (el.dataset.av && AV) {  // À vista ou parcelado
    const k = el.dataset.av, dig = el.value.replace(/\D/g, '');
    if (k === 'vezes') el.value = AV.vezes = dig.slice(0, 3);
    else { AV[k] = dig ? parseInt(dig.slice(0, 13), 10) / 100 : 0; el.value = dig ? NF2.format(AV[k]) : ''; }
    desenhar(respostaCompra(), $('#av-resposta'));
    return;
  }
  if (el.dataset.reemb && RB) {
    if (el.dataset.reemb === 'data') { RB.data = el.value; return; }
    RB.valor = digitarValor(el);
    return;
  }
  if ('finQuanto' in el.dataset && FIN) {  // O Outro do Antecipar quanto?
    FIN.valor = digitarValor(el);
    desenhar(respostaFin(), $('#fin-resposta'));
    return;
  }
  if (el.dataset.fin && FFIN) {
    const k = el.dataset.fin, dig = el.value.replace(/\D/g, '').slice(0, 13);
    if (k === 'valor') { FFIN.valor = dig ? parseInt(dig, 10) / 100 : 0; el.value = dig ? NF2.format(FFIN.valor) : ''; }
    else if (k === 'vezes' || k === 'faltam') el.value = FFIN[k] = dig.slice(0, 3);
    else if (k === 'juros') el.value = FFIN.juros = el.value.replace('.', ',').replace(/[^\d,]/g, '').replace(/(,.*),/g, '$1').slice(0, 8);
    else FFIN[k] = el.value;
    if (FFIN.erros[k]) { delete FFIN.erros[k]; pintarFolhaDepois(); }
    return;
  }
  if (el.dataset.cof && FCOF) {
    const k = el.dataset.cof;
    if (k === 'valor') FCOF.valor = digitarValor(el); else FCOF[k] = el.value;
    if (FCOF.erros[k]) { delete FCOF.erros[k]; pintarFolhaDepois(); }
    return;
  }
  if (el.dataset.pg && PG) {
    const alvo = PG;
    alvo.valor = digitarValor(el);
    return;
  }
  if (el.dataset.da && DA) {
    if (el.dataset.da === 'valor') {
      const dig = el.value.replace(/\D/g, '').slice(0, 11);
      DA.valor = dig ? parseInt(dig, 10) / 100 : 0;
      el.value = dig ? NF2.format(DA.valor) : '';
    } else DA.data = el.value;
    DA.erro = '';
    const e = $('#da-eco'); if (e) desenhar(ecoDA(), e);
    return;
  }
  if (el.dataset.lfp && LF) {
    const p = LF.partes[+el.dataset.i]; if (!p) return;
    if (el.dataset.lfp === 'valor') p.valor = digitarValor(el);
    else p.descricao = el.value;
    atualizarDescontosVivo(); return;
  }
  if (el.dataset.lfd && LF) {
    const x = LF.descontos[+el.dataset.i]; if (!x) return;
    if (el.dataset.lfd === 'valor') {
      if (x.modo === 'pct') { const n = parseNum(el.value); x.valor = isNaN(n) ? 0 : Math.min(100, Math.max(0, n)); }
      else { const dig = el.value.replace(/\D/g, '').slice(0, 11); x.valor = dig ? parseInt(dig, 10) / 100 : 0; el.value = dig ? NF2.format(x.valor) : ''; }
    } else x.descricao = el.value;
    atualizarDescontosVivo(); return;
  }
  if (el.dataset.pix && PIX) { PIX.chave = el.value; if (PIX.cod || PIX.erro) { Object.assign(PIX, { cod: null, erro: '' }); pintarFolhaDepois(); } return; }
  if (el.dataset.lfv && LF) { LF.vinculo = el.value; pintarFolha(); return; }
  if (el.dataset.lfn != null && LF && el.type === 'checkbox') { const n = (LF.ligadosNovos || [])[+el.dataset.lfn]; if (n) n.sel = el.checked; atualizarDescontosVivo(); return; }
  if (el.dataset.lfds && LF) {
    const x = LF.descontos[+el.dataset.i]; if (!x) return;
    x[el.dataset.lfds] = el.value;
    atualizarDescontosVivo(); return;
  }
  if (el.dataset.lf && LF) {
    const k = el.dataset.lf;
    if (k === 'valor') {
      LF.valor = digitarValor(el);
      delete LF.erros.valor;
      if (LF.descontos.length) atualizarDescontosVivo();
      if (LF.repete === 'parcelado') pintarFolhaDepois();
    } else if (k === 'vezes') { LF.vezes = el.value.replace(/\D/g, '').slice(0, 3); el.value = LF.vezes; delete LF.erros.vezes; pintarFolhaDepois(); }
    else if (k === 'cada') { digitarCada(LF, el); delete LF.erros.cada; }
    else if (k === 'descricao') {
      LF.descricao = el.value;
      // Enquanto a pessoa não escolhe, a categoria segue o que a casa costuma dar a essa descrição (catAuto); a conta, a do igual
      if (!LF.id && !LF.aporte && (!LF.categoria || LF.catAuto)) {
        const igual = S.d.lancamentos.filter(l => l.tipo === LF.tipo && semAcento(l.descricao) === semAcento(el.value)).pop();
        const cat = categoriaAprendida(LF.tipo, el.value) || (igual ? igual.categoria : '');
        const mudou = cat !== (LF.categoria || '') || (igual && !LF.contaAuto);
        if (cat || LF.catAuto) { LF.categoria = cat; LF.catAuto = !!cat; }
        if (igual && !LF.contaAuto) { LF.conta = igual.conta; LF.cartao = !!igual.cartao; LF.contaAuto = true; }
        if (mudou) pintarFolhaDepois();
      }
    } else if (k === 'data') { LF.data = el.value; LF.dataMexida = true; if (!LF.id || !LF.pagoMexido) LF.pagoMexido = false; pintarFolhaDepois(); }
    else if (k === 'codigo') { porCodigo(el.value); pintarFolhaDepois(); }
    else if (k === 'rbPrazoN') el.value = LF[k] = el.value.replace(/\D/g, '').slice(0, 3);
    else if (k === 'irVolta' || k === 'rxValor' || k === 'rbEspera') LF[k] = digitarValor(el);
    else if (k === 'irDoc') { const doc = lerDoc(el.value); LF.irDoc = doc ? docEscrito(doc) : el.value; if (doc && el.value !== LF.irDoc) el.value = LF.irDoc; if (LF.erros.irDoc) { delete LF.erros.irDoc; pintarFolhaDepois(); } }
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
const ABAS_ARRASTE = ['inicio', 'caixa', 'investimentos', 'mais'];
export let entraDe = 0;
export function setEntraDe(v) { return (entraDe = v); }
arrastarTelas({ pode: () => S.d && !FOLHA && !matchMedia('(min-width: 1000px)').matches, fora: '.chart, #nav', trocar: d => {
  // numa tela de Mais (Bancos, Configurações...), arrastar para a direita volta para o menu
  if (maisTela()) { if (d < 0) { entraDe = d; irPara('mais'); } return; }
  const i = ABAS_ARRASTE.indexOf(S.ui.tab), j = i + d;
  if (i < 0 || j < 0 || j >= ABAS_ARRASTE.length) return;
  entraDe = d;
  irPara(ABAS_ARRASTE[j]);
} });

document.addEventListener('keydown', ev => {
  if (ev.key === 'Escape' && CAM) fecharCamera();
  else if (ev.key === 'Escape' && SAIR) sairDaPergunta();
  else if (ev.key === 'Escape' && FOLHA) { if (!guardaFolha()) fecharFolha(false, true); }
  if (ev.key === '/' && !FOLHA && !ev.ctrlKey && !ev.metaKey && !/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName || '')) {
    // o Procurar da tela em que a pessoa está; sem ele, o dos investimentos
    const q = [...document.querySelectorAll('#app input[type="search"]')].find(i => i.offsetParent);
    if (q) { ev.preventDefault(); q.focus(); } else if (S.d && S.d.investimentos.length) { ev.preventDefault(); irBuscar(); }
  }
  if (ev.key === 'Escape' && document.activeElement?.id === 'q' && S.ui.busca) { S.ui.busca = ''; render(); }
  if (ev.key === 'Escape' && document.activeElement?.id === 'cx-q' && S.ui.cxBusca) { S.ui.cxBusca = ''; render(); }
  if (ev.key === 'Escape' && document.activeElement?.id === 'ini-q' && S.ui.agoraBusca) { S.ui.agoraBusca = ''; render(); }
  if ((ev.key === 'Enter' || ev.key === ' ') && ev.target.matches && ev.target.matches('div[role="button"][data-a]')) { ev.preventDefault(); ev.target.click(); }
  // No celular (o teclado da tela), o Enter da Conversa vai para a próxima linha e quem envia é o botão
  if (ev.key === 'Enter' && !ev.shiftKey && !ev.isComposing && ev.target.id === 'ch-txt' && CH && !noCelular()) { ev.preventDefault(); enviarChat(CH.texto); }
  if (ev.key === 'Enter' && ev.target.id === 'email-de') { ev.preventDefault(); emailDeAdicionar(); }
  if (ev.key === 'Enter' && !ev.isComposing && ev.target.id === 'ch-ed-txt') { ev.preventDefault(); perguntaNova(); }
  if (ev.key === 'Enter' && !ev.isComposing && ev.target.dataset && ev.target.dataset.chEd != null) { ev.preventDefault(); ev.target.blur(); }
  // um texto de uma linha numa caixa que mostra tudo: o Enter não quebra a linha
  if (ev.key === 'Enter' && !ev.shiftKey && ev.target.matches && ev.target.matches('textarea.grow')) { ev.preventDefault(); return; }
  if (ev.key === 'Enter' && ev.target.dataset && (ev.target.dataset.opAlvo || ev.target.matches('[data-op-simular], [data-op-dias]'))) { ev.preventDefault(); ev.target.blur(); return; }
  if (ev.key === 'Enter' && ev.target.matches && ev.target.matches('#per-atras, #per-frente, #hz-anos')) { ev.preventDefault(); const ok = $('.folha-pe .btn.pri'); if (ok) ok.click(); }
});
document.addEventListener('change', ev => {
  const el = ev.target;
  // um instante depois: o toque que tirou o foco do campo (o Ligar, o Buscar) acontece antes de a tela ser redesenhada
  if ('noticeSensor' in el.dataset) { if (el.value) chooseNoticeSensor(el.value, true); return; }
  if (el.dataset.noticeOwner) { chooseNoticeSensor(el.dataset.noticeOwner, true, el.value); return; }
  if (el.dataset.en) { const k = el.dataset.en, v = el.value; setEnT(setTimeout(() => { setEnT(null); energiaAcao({ [k]: v }, 'Guardado'); }, 250)); return; }
  if (el.dataset.bensTaxa) {
    // a % vai com o Perde ou Valoriza escolhido ao lado; digitar um número negativo também vira Valoriza
    const k = el.dataset.bensTaxa, n = Number(String(el.value).replace(',', '.').replace('−', '-')) || 0;
    const val = el.closest('.bens-tx')?.querySelector('[data-a="bens-dir"][data-v="-1"]')?.classList.contains('on');
    S.bensSign[k] = n < 0 || val ? -1 : 1;
    salvarTaxaBem(k, n < 0 ? n : val ? -n : n);
    return;
  }
  if (el.dataset.origemSel) { const f = formOrigem(el.dataset.origemSel.split('-')[0]); if (f) { if (f === FMETA) origemMeta(el.value); else { f.origem = el.value; f.origemModo = el.value ? null : 'fixo'; } pintarFolha(); } return; }
  if (el.dataset.opAlvo) { salvarAlvoOport(el); return; }
  if (el.dataset.hora) { salvarCampoHora(el); return; }
  if (el.dataset.comp) {
    const k = el.dataset.comp === 'dia' ? 'mes_dia' : 'mes_fixo', v = k === 'mes_dia' ? parseInt(el.value, 10) : el.value;
    persistir(d => { d.ajustes[k] = v; }, k === 'mes_dia' ? `O mês fecha no dia ${v}` : 'Recebimento escolhido').then(ok => { if (ok) { S.ui.cxMes = null; S.previsaoRev = null; render(); } });
    return;
  }
  if (el.matches('[data-op-simular]')) {
    const v = Math.round((numDinheiro(el.value) || 0) * 100) / 100;
    if (!(v >= 100 && v <= 1e8)) { toast('Use um valor a partir de R$ 100.'); el.value = NF0.format(+S.d.ajustes.op_simular || 10000); return; }
    if (v !== +S.d.ajustes.op_simular) persistir(d => { d.ajustes.op_simular = v; }, 'Simulação com ' + brl(v, 0));
    return;
  }
  if ('reservaMeta' in el.dataset) {  // A meta da Reserva no Outro
    const n = /^\d+$/.test(el.value.trim()) ? +el.value : 0;
    if (!(n >= 1 && n <= 60)) { toast('Use de 1 a 60 meses.'); el.value = S.d.ajustes.reserva_meta || 6; return; }
    persistir(d => { d.ajustes.reserva_meta = n; });
    return;
  }
  if (el.dataset.outroDias) {
    const k = el.dataset.outroDias, n = numeroOutro(/^\d+$/.test(el.value.trim()) ? +el.value : 0, 'dias');
    const conta = k === 'conta_aviso_dias', max = conta ? CONTA_DIAS_ATE : OUTRO_ATE.dias;  // O da conta que vence, até 30 dias antes
    if (!n || n > max) { toast(`Use de 1 a ${max} dias.`); el.value = S.d.ajustes[k]; return; }
    if (n !== S.d.ajustes[k]) persistir(d => { d.ajustes[k] = k === 'dicas_freq' ? freqDicas(n) : n; }, conta ? antesTxt(n) : maiuscula(diasTxt(n)));
    return;
  }
  if (el.matches('[data-op-dias]')) {
    const n = parseInt(el.value, 10);
    if (!(n >= 1 && n <= 30)) { toast('Use de 1 a 30 dias.'); el.value = S.d.ajustes.op_dias || 1; return; }
    if (n !== (S.d.ajustes.op_dias || 1)) persistir(d => { d.ajustes.op_dias = n; }, n === 1 ? 'Todo dia' : `A cada ${n} dias`);
    return;
  }
  if (el.dataset.avisoHora) { const k = el.dataset.avisoHora, v = el.value; persistir(d => { d.ajustes[k] = v; }, 'Horário salvo'); return; }
  if (el.matches('[data-hora-aviso-hora]')) { const v = el.value; if (/^([01]\d|2[0-3]):[0-5]\d$/.test(v)) persistir(d => { d.ajustes.hora_aviso_hora = v; }, 'Horário salvo'); return; }
  if (el.matches('[data-op-hora]')) { const v = el.value; if (/^([01]\d|2[0-3]):[0-5]\d$/.test(v)) persistir(d => { d.ajustes.op_hora = v; }, 'Horário salvo'); return; }
  if (el.matches('[data-ben-hora]')) { const v = el.value; if (/^([01]\d|2[0-3]):[0-5]\d$/.test(v)) persistir(d => { d.ajustes.ben_hora = v; }, 'Horário salvo'); return; }
  if (el.dataset.ajusteSel) {
    const k = el.dataset.ajusteSel, v = el.value, fala = k === 'voz_motor';
    const msg = { voz_motor: 'Fala para texto escolhida', ia_entidade: 'IA para conversar escolhida', ia_fotos: 'IA para ler fotos e PDFs escolhida', ia_pesquisa: 'IA para pesquisar na internet escolhida' }[k] || 'IA escolhida';
    persistir(d => { d.ajustes[k] = v; }, msg).then(() => { if (fala) carregarVoz(); else S.ia = null; render(); });
  }
});
// o alvo de uma família (Mais › Invest › Oportunidades): vazio = sem alvo; fora do que faz sentido, volta ao que era
export const FAIXA_ALVO = { op_cdi: [50, 300], op_pre: [1, 60], op_ipca: [0, 30] };
function salvarAlvoOport(el) {
  const k = el.dataset.opAlvo, txt = String(el.value || '').trim();
  const n = parseNum(txt), v = txt ? Math.round(n * 100) / 100 : null, [lo, hi] = FAIXA_ALVO[k];
  if (v != null && !(v >= lo && v <= hi)) { toast(`Use um número de ${numOp(lo, 0)} a ${numOp(hi, 0)}.`); el.value = S.d.ajustes[k] == null ? '' : String(S.d.ajustes[k]).replace('.', ','); return; }
  if (v === (S.d.ajustes[k] ?? null)) return;
  persistir(d => { d.ajustes[k] = v; }, v == null ? 'Alvo tirado' : 'Alvo salvo');
}
// a % por ano de uma categoria de bens (negativa: valoriza, como um imóvel); vale também para os bens cadastrados aqui
export function salvarTaxaBem(k, v) {
  v = Math.max(-50, Math.min(100, Math.round((+v || 0) * 100) / 100));
  persistir(d => {
    d.ajustes.bens_taxas = Object.assign({}, d.ajustes.bens_taxas, { [k]: v });
    for (const i of d.investimentos) {
      if (i.tipo !== 'bens') continue;
      if (i.partes && i.partes.length) { let mud = false; for (const p of i.partes) if (p.categoria === k) { p.taxa = v; mud = true; } if (mud) i.taxa = taxaPartes(i.partes); }
      else if ((i.categoria_bem || 'outros') === k) i.taxa = v;
    }
  }, v < 0 ? `Valoriza ${pct(-v)}% por ano` : v > 0 ? `Perde ${pct(v)}% por ano` : 'Mantém o valor').then(ok => { if (ok) { carregarBens(); render(); } });
}
let pfT;
export function pintarFolhaDepois() {
  clearTimeout(pfT);
  pfT = setTimeout(() => {
    const ativo = document.activeElement, sel = ativo && ativo.dataset && (ativo.dataset.lf ? `[data-lf="${ativo.dataset.lf}"]` : ativo.id ? `#${ativo.id}` : null);
    const pos = ativo && ativo.selectionStart, dc = ativo && ativo.closest && ativo.closest('[data-dc]');
    pintarFolha();
    if (dc) dcFoco(dc.dataset.dc);
    else if (sel) { const e = $(sel); if (e) { e.focus(); try { e.setSelectionRange(pos, pos); } catch { /* ok */ } } }
  }, 450);
}

$('#arquivo').addEventListener('change', ev => {
  const f = ev.target.files && ev.target.files[0];
  ev.target.value = '';
  if (!f) return;
  confirmar({
    titulo: 'Importar arquivo?', texto: html`Os dados de agora são trocados pelos de <b>${f.name}</b>. Antes, o GerencIA guarda uma cópia do que existe hoje.`, botao: 'Importar',
    acao: () => api.importar(f).then(d => { S.d = normalizar(d); irPara('inicio'); toast('Dados importados'); }).catch(e => toast(naoDeu('Não consegui importar.', e))),
  });
});

document.addEventListener('visibilitychange', () => {
  if (!document.hidden && !FOLHA && !DEMO) api.state().then(d => { S.d = normalizar(d); render(); carregarBens(); }).catch(() => {});
});
let rz;
window.addEventListener('resize', () => { clearTimeout(rz); rz = setTimeout(() => { desenharGraficos(); ajustarTextos(); if (relAba() === 'graficos') pintarRelatorio(); }, 150); });
